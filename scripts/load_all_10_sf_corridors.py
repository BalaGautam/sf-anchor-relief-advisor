#!/usr/bin/env python3
"""Load all 10 San Francisco commercial corridors into isolated BigQuery staging dataset
`a4i_anchor_v1_raw` in parallel, then generate & deploy unified 10-corridor views and
`a4i_anchor_v1.corridor_graph` with zero key collisions and zero overlap with shared `a4i_econ`.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from google.api_core.exceptions import NotFound
from google.cloud import bigquery

PROJECT_ID = "qwiklabs-gcp-00-73b233a8c272"
RAW_DATASET = "a4i_anchor_v1_raw"
SERVING_DATASET = "a4i_anchor_v1"
LOCATION = "US"

CORRIDORS = [
    ("central-market", "cm", "Central Market"),
    ("mission-street", "ms", "Mission Street"),
    ("chinatown", "ct", "Chinatown"),
    ("market-castro", "mc", "Market/Castro"),
    ("union-street", "us", "Union Street"),
    ("north-beach", "nb", "North Beach"),
    ("parkside-taraval", "pt", "Parkside Taraval"),
    ("24th-st", "s24", "24th St"),
    ("geary-boulevard", "gb", "Geary Boulevard"),
    ("west-portal", "wp", "West Portal"),
]

TABLES = [
    "businesses",
    "employer_blocks",
    "supplies",
    "draws_footfall_from",
    "borrowed_from",
    "tract_demographics",
]


def load_one(client: bigquery.Client, slug: str, prefix: str, table: str) -> str:
    uri = f"gs://class-demo/a4i-2026/challenge-3-micro-grants/{slug}/{table}/*.parquet"
    dest = f"{PROJECT_ID}.{RAW_DATASET}.{prefix}_{table}"
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        labels={"datacloud": "antigravity", "app": "a4i_10_corridor_loader"},
    )
    try:
        job = client.load_table_from_uri(uri, dest, job_config=job_config, location=LOCATION)
        job.result()
    except NotFound:
        if table != "borrowed_from":
            raise
        # Some corridors have 0 matched SBA 7(a) loans in the snapshot; create an empty typed table.
        schema = [
            bigquery.SchemaField("business_id", "STRING"),
            bigquery.SchemaField("bank_name", "STRING"),
            bigquery.SchemaField("gross_approval", "FLOAT64"),
            bigquery.SchemaField("approval_date", "STRING"),
            bigquery.SchemaField("loan_status", "STRING"),
            bigquery.SchemaField("charged_off", "BOOL"),
        ]
        tbl_obj = bigquery.Table(dest, schema=schema)
        client.delete_table(dest, not_found_ok=True)
        client.create_table(tbl_obj)
        return f"{prefix}_{table} (empty)"
    return f"{prefix}_{table}"


def build_unified_views_sql() -> str:
    def union_sql(template: str) -> str:
        return "\nUNION ALL\n".join(
            template.format(
                proj=PROJECT_ID,
                raw=RAW_DATASET,
                prefix=prefix,
                name=name,
            )
            for _, prefix, name in CORRIDORS
        )

    employer_blocks_union = union_sql(
        """SELECT
  CONCAT('{prefix}:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  '{name}' AS corridor,
  '{prefix}' AS corridor_prefix
FROM `{proj}.{raw}.{prefix}_employer_blocks`"""
    )

    tracts_union = union_sql(
        """SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  '{name}' AS corridor
FROM `{proj}.{raw}.{prefix}_tract_demographics`"""
    )

    supplies_union = union_sql(
        """SELECT
  CONCAT('{prefix}:', edge_id) AS edge_id,
  CONCAT('{prefix}:', supplier_id) AS supplier_id,
  CONCAT('{prefix}:', buyer_id) AS buyer_id,
  intensity,
  metres,
  '{name}' AS corridor
FROM `{proj}.{raw}.{prefix}_supplies`"""
    )

    footfall_union = union_sql(
        """SELECT
  CONCAT('{prefix}:', edge_id) AS edge_id,
  CONCAT('{prefix}:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('{prefix}:', business_id) AS business_id,
  worker_share,
  metres,
  '{name}' AS corridor
FROM `{proj}.{raw}.{prefix}_draws_footfall_from`"""
    )

    businesses_union = union_sql(
        """  SELECT
    CONCAT('{prefix}:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    '{name}' AS corridor,
    '{prefix}' AS corridor_prefix,
    latitude, longitude
  FROM `{proj}.{raw}.{prefix}_businesses`"""
    )

    sba_union = union_sql(
        """  SELECT
    CONCAT('{prefix}:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `{proj}.{raw}.{prefix}_borrowed_from`"""
    )

    return f"""-- Unified 10-Corridor San Francisco Views (Isolated in {SERVING_DATASET})
-- Namespaces business_id, corridor_block_id, and edge_id by corridor prefix to prevent
-- all cross-corridor ID collisions and adjacent-corridor border block duplication.

CREATE OR REPLACE VIEW `{PROJECT_ID}.{SERVING_DATASET}.v_employer_blocks_all` AS
{employer_blocks_union};

CREATE OR REPLACE VIEW `{PROJECT_ID}.{SERVING_DATASET}.v_tract_demographics_all` AS
{tracts_union};

CREATE OR REPLACE VIEW `{PROJECT_ID}.{SERVING_DATASET}.v_supplies_all` AS
{supplies_union};

CREATE OR REPLACE VIEW `{PROJECT_ID}.{SERVING_DATASET}.v_draws_footfall_all` AS
{footfall_union};

CREATE OR REPLACE VIEW `{PROJECT_ID}.{SERVING_DATASET}.v_businesses_linked` AS
WITH all_businesses AS (
{businesses_union}
),
all_sba AS (
{sba_union}
),
nearest_tract AS (
  SELECT
    b.business_id,
    e.tract AS tract_id,
    ST_DISTANCE(
      ST_GEOGPOINT(b.longitude, b.latitude),
      ST_GEOGPOINT(e.lon, e.lat)
    ) AS nearest_block_metres
  FROM all_businesses b
  JOIN `{PROJECT_ID}.{SERVING_DATASET}.v_employer_blocks_all` e
    ON b.corridor = e.corridor
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY b.business_id
    ORDER BY ST_DISTANCE(
      ST_GEOGPOINT(b.longitude, b.latitude),
      ST_GEOGPOINT(e.lon, e.lat)
    ) ASC
  ) = 1
),
footfall_agg AS (
  SELECT
    business_id,
    COUNT(DISTINCT corridor_block_id) AS footfall_block_count,
    ROUND(SUM(worker_share), 2) AS total_worker_share
  FROM `{PROJECT_ID}.{SERVING_DATASET}.v_draws_footfall_all`
  GROUP BY business_id
),
sba_agg AS (
  SELECT
    business_id,
    COUNT(*) AS sba_loan_count,
    SUM(gross_approval) AS sba_total_approval,
    LOGICAL_OR(charged_off) AS has_sba_charge_off,
    STRING_AGG(DISTINCT bank_name, '; ') AS sba_lenders
  FROM all_sba
  GROUP BY business_id
),
supplies_out AS (
  SELECT
    supplier_id AS business_id,
    COUNT(DISTINCT buyer_id) AS downstream_buyer_count,
    ROUND(SUM(intensity), 4) AS total_out_intensity
  FROM `{PROJECT_ID}.{SERVING_DATASET}.v_supplies_all`
  GROUP BY supplier_id
),
supplies_in AS (
  SELECT
    buyer_id AS business_id,
    COUNT(DISTINCT supplier_id) AS upstream_supplier_count,
    ROUND(SUM(intensity), 4) AS total_in_intensity
  FROM `{PROJECT_ID}.{SERVING_DATASET}.v_supplies_all`
  GROUP BY buyer_id
)
SELECT
  b.business_id,
  b.raw_business_id,
  b.name,
  b.legal_name,
  b.address,
  b.zip,
  b.naics,
  b.naics4,
  b.corridor,
  b.corridor_prefix,
  b.latitude,
  b.longitude,
  nt.tract_id,
  ROUND(nt.nearest_block_metres, 1) AS tract_match_metres,
  t.total_pop AS tract_pop,
  t.median_income AS tract_median_income,
  t.poverty_rate AS tract_poverty_rate,
  t.no_vehicle_rate AS tract_no_vehicle_rate,
  t.assistance_rate AS tract_assistance_rate,
  COALESCE(fa.footfall_block_count, 0) AS footfall_block_count,
  COALESCE(fa.total_worker_share, 0.0) AS total_worker_share,
  COALESCE(so.downstream_buyer_count, 0) AS downstream_buyer_count,
  COALESCE(so.total_out_intensity, 0.0) AS total_out_intensity,
  COALESCE(si.upstream_supplier_count, 0) AS upstream_supplier_count,
  COALESCE(si.total_in_intensity, 0.0) AS total_in_intensity,
  COALESCE(sba.sba_loan_count, 0) AS sba_loan_count,
  COALESCE(sba.sba_total_approval, 0.0) AS sba_total_approval,
  COALESCE(sba.has_sba_charge_off, FALSE) AS has_sba_charge_off,
  sba.sba_lenders
FROM all_businesses b
LEFT JOIN nearest_tract nt ON b.business_id = nt.business_id
LEFT JOIN `{PROJECT_ID}.{SERVING_DATASET}.v_tract_demographics_all` t
  ON nt.tract_id = t.geo_id AND b.corridor = t.corridor
LEFT JOIN footfall_agg fa ON b.business_id = fa.business_id
LEFT JOIN supplies_out so ON b.business_id = so.business_id
LEFT JOIN supplies_in si ON b.business_id = si.business_id
LEFT JOIN sba_agg sba ON b.business_id = sba.business_id;
"""


def main() -> None:
    client = bigquery.Client(project=PROJECT_ID, location=LOCATION)

    for ds_name in (RAW_DATASET, SERVING_DATASET):
        ds = bigquery.Dataset(f"{PROJECT_ID}.{ds_name}")
        ds.location = LOCATION
        ds.labels = {"datacloud": "antigravity"}
        client.create_dataset(ds, exists_ok=True)

    tasks = [(slug, prefix, tbl) for slug, prefix, _ in CORRIDORS for tbl in TABLES]
    print(f"Loading {len(tasks)} Parquet tables across 10 SF corridors into {RAW_DATASET} in parallel...")
    done = 0
    with ThreadPoolExecutor(max_workers=12) as pool:
        futs = [pool.submit(load_one, client, slug, prefix, tbl) for slug, prefix, tbl in tasks]
        for f in as_completed(futs):
            f.result()
            done += 1
            if done % 15 == 0 or done == len(tasks):
                print(f"  loaded {done}/{len(tasks)} tables")

    views_sql = build_unified_views_sql()
    with open("scripts/create_linked_views.sql", "w", encoding="utf-8") as fh:
        fh.write(views_sql)
    print("Updated scripts/create_linked_views.sql for all 10 SF corridors.")

    print("Deploying 10-corridor unified views...")
    client.query(
        views_sql,
        job_config=bigquery.QueryJobConfig(labels={"datacloud": "antigravity"}),
    ).result()
    print("All 10-corridor unified views deployed successfully.")


if __name__ == "__main__":
    main()
