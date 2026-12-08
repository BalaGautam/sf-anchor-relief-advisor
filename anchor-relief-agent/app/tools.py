"""Custom ADK Python tools for A4I 2026 Challenge 3 (Anchor Closure Relief).

Provides four deterministic, auditable tools backed by BigQuery Property Graph (GQL),
ACS tract demographics, SBA 7(a) FOIA records, BigQuery AI.FORECAST (TimesFM 2.0),
and an immutable BigQuery grant recommendation audit ledger.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import uuid
from typing import Any

from google.cloud import bigquery

PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-73b233a8c272")
DATASET = os.environ.get("A4I_BQ_DATASET", "a4i_anchor_v1")
BQ_LOCATION = os.environ.get("A4I_BQ_LOCATION", "US")

# Deterministic eligibility filter for micro-grant awards.
# Entities matched here STILL remain in the graph traversal as shock-transmitting nodes
# (so supply/footfall exposure stays physically accurate), but are excluded from receiving
# emergency small-business micro-grants and listed transparently for grant officers.
EXCLUDED_NAICS4: dict[str, str] = {
    "5182": "Enterprise Data Processing / SaaS Hosting",
    "5415": "VC-Backed / Enterprise Software & IT Services",
    "3342": "Public Communications Equipment Manufacturer",
    "5221": "Commercial Banking / Depository Institution",
    "5222": "Nondepository Credit Intermediation",
    "5231": "Securities & Brokerage",
    "5239": "Financial Investment Firm",
    "5241": "Insurance Carrier",
    "5112": "Enterprise Software Publisher",
}

EXCLUDED_NAME_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(STARBUCKS|SUBWAY|CHIPOTLE|MCDONALD|WALGREENS|CVS|TARGET|SAFEWAY|TRADER JOE|WHOLE FOODS)\b", re.I), "National Retail / Food Chain"),
    (re.compile(r"\b(PRO PARK|IMPARK|ACE PARKING|EXCLUSIVE PARKING|LAZ PARKING|PARKING|SP\+)\b", re.I), "Commercial Parking Operator"),
    (re.compile(r"\b(ARISTA|WPENGINE|TRAY\.IO|MOESIF|TRADESPACE|CONVERGEONE|STRIPE|UBER|TWITTER|WAYMO|POINT ONE NAVIGATION|INDUSTRIOUS|WEWORK|REGUS)\b", re.I), "Public / VC-Backed Corporate Tech or Coworking"),
    (re.compile(r"\b(EUREST|ARAMARK|SODEXO|COMPASS GROUP)\b", re.I), "Corporate Contract Catering Subsidiary"),
    (re.compile(r"\b(UPS STORE|FEDEX OFFICE|BANK OF AMERICA|WELLS FARGO|CHASE|CITIBANK|US BANK|BANK OF THE WEST|FIRST REPUBLIC|PEET'?S COFFEE|BLUE BOTTLE|EQUINOX|SOULCYCLE)\b", re.I), "National Franchise / Major Bank / Chain"),
    (re.compile(r"\b(WARFIELD)\b", re.I), "AEG / National Live Entertainment Venue"),
]


_BQ_CLIENT: bigquery.Client | None = None


def _get_bq_client() -> bigquery.Client:
    global _BQ_CLIENT
    if _BQ_CLIENT is None:
        _BQ_CLIENT = bigquery.Client(project=PROJECT_ID, location=BQ_LOCATION)
    return _BQ_CLIENT


def _job_config(params: list[bigquery.ScalarQueryParameter | bigquery.ArrayQueryParameter] | None = None) -> bigquery.QueryJobConfig:
    return bigquery.QueryJobConfig(
        query_parameters=params or [],
        labels={"datacloud": "antigravity", "app": "anchor_relief_agent"},
    )


def _classify_eligibility(name: str, naics: str) -> tuple[bool, str | None]:
    """Return (is_eligible_micro_business, exclusion_reason_or_none)."""
    naics4 = (naics or "")[:4]
    if naics4 in EXCLUDED_NAICS4:
        return False, f"{EXCLUDED_NAICS4[naics4]} (NAICS {naics})"
    for pattern, reason in EXCLUDED_NAME_PATTERNS:
        if pattern.search(name or ""):
            return False, reason
    return True, None


def _allocate_weighted(items: list[dict[str, Any]], score_key: str, pool_usd: float, layer: str) -> list[dict[str, Any]]:
    if not items or pool_usd <= 0:
        return []
    weights = [max(0.1, float(c.get(score_key) or 0.1)) for c in items]
    total_w = sum(weights)
    allocs: list[dict[str, Any]] = []
    running = 0.0
    for idx, (c, w) in enumerate(zip(items, weights)):
        if idx == len(items) - 1:
            amt = max(500.0, round((pool_usd - running) / 500.0) * 500.0)
        else:
            amt = max(500.0, round((pool_usd * (w / total_w)) / 500.0) * 500.0)
            running += amt
        allocs.append(
            {
                "layer": layer,
                "business_id": c.get("upstream_id") or c.get("business_id"),
                "name": c.get("upstream_name") or c.get("name"),
                "address": c.get("upstream_address") or c.get("address"),
                "tract_poverty_pct": c.get("tract_poverty_pct"),
                "suggested_grant_usd": amt,
                "score": c.get(score_key),
                "reason": (
                    f"Hidden upstream bottleneck ({c.get('hit_direct_buyers_hop1', 0)}/{c.get('total_corridor_buyers', 0)} buyers hit)"
                    if layer == "HIDDEN_UPSTREAM"
                    else f"Direct storefront ({c.get('worker_share', 0)} exposed worker-visits, {int(round((c.get('single_hub_reliance') or 0)*100))}% hub reliance)"
                ),
            }
        )
    return allocs


def _build_allocation_strategies(
    eligible_upstream: list[dict[str, Any]],
    eligible_direct: list[dict[str, Any]],
    budget_usd: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build 3 explicit policy strategies (Blended, Upstream-Only, Direct-Only) + recommendation."""
    up_pool = round((budget_usd * 0.60) / 500.0) * 500.0
    dir_pool = max(0.0, budget_usd - up_pool)

    blended_allocs = (
        _allocate_weighted(eligible_upstream[:2], "fragility_priority_score", up_pool, "HIDDEN_UPSTREAM")
        + _allocate_weighted(eligible_direct[:2], "direct_priority_score", dir_pool, "DIRECT_STOREFRONT")
        if (eligible_upstream and eligible_direct)
        else (
            _allocate_weighted(eligible_direct[:3], "direct_priority_score", budget_usd, "DIRECT_STOREFRONT")
            if eligible_direct
            else _allocate_weighted(eligible_upstream[:3], "fragility_priority_score", budget_usd, "HIDDEN_UPSTREAM")
        )
    )
    upstream_allocs = _allocate_weighted(eligible_upstream[:3], "fragility_priority_score", budget_usd, "HIDDEN_UPSTREAM")
    direct_allocs = _allocate_weighted(eligible_direct[:4], "direct_priority_score", budget_usd, "DIRECT_STOREFRONT")

    strategies = {
        "blended": {
            "label": "Blended Relief Split (60% Upstream / 40% Direct)",
            "upstream_share_pct": 60 if (eligible_upstream and eligible_direct) else (100 if eligible_upstream else 0),
            "direct_share_pct": 40 if (eligible_upstream and eligible_direct) else (100 if eligible_direct else 0),
            "when_to_use": "Protects fragile hidden upstream bottlenecks from spreading secondary contagion across the corridor while giving immediate lifeline grants to the hardest-hit direct shops.",
            "allocations": blended_allocs,
        },
        "upstream_only": {
            "label": "Hidden Upstream Bottlenecks Only (100% Upstream)",
            "upstream_share_pct": 100,
            "direct_share_pct": 0,
            "when_to_use": "Maximizes cascade multiplier per dollar when unapplied local suppliers face severe buyer concentration and direct storefronts already have walk-in relief access.",
            "allocations": upstream_allocs,
        },
        "direct_only": {
            "label": "Direct Nearby Storefronts Only (100% Direct)",
            "upstream_share_pct": 0,
            "direct_share_pct": 100,
            "when_to_use": "Best when upstream suppliers are resilient/corporate chains, on leaf blocks with no local B2B cascade, or when immediate storefront rent/SBA survival is the top priority.",
            "allocations": direct_allocs,
        },
    }

    if not eligible_upstream:
        rec = {
            "recommended_mode": "direct_only",
            "headline": "Direct Storefront Relief Recommended (No Fragile Local Upstream Cascade)",
            "rationale": (
                "No eligible fragile local upstream suppliers were found for this anchor block "
                "(either storefronts are B2C leaves or upstream vendors are corporate/chains). "
                "Direct grants to the hardest-hit nearby local shops are the highest-impact use of funds."
            ),
        }
    elif not eligible_direct:
        rec = {
            "recommended_mode": "upstream_only",
            "headline": "Hidden Upstream Bottleneck Relief Recommended",
            "rationale": (
                "Direct storefronts next to this hub are corporate chains or outside micro-grant rules, "
                "whereas fragile independent upstream suppliers face real secondary demand shock."
            ),
        }
    else:
        top_up = eligible_upstream[0]
        top_dir = eligible_direct[0]
        rec = {
            "recommended_mode": "blended",
            "headline": "Blended Split Recommended (Stop Upstream Contagion + Stabilize Top Direct Shops)",
            "rationale": (
                f"Both layers face real distress: hidden supplier {top_up['upstream_name']} supplies "
                f"{top_up['hit_direct_buyers_hop1']}/{top_up['total_corridor_buyers']} hit corridor buyers "
                f"({top_up['tract_poverty_pct']}% tract poverty), while direct storefront {top_dir['name']} "
                f"relies on this single hub for {int(round((top_dir.get('single_hub_reliance') or 0)*100))}% "
                f"of its modeled workplace footfall ({top_dir['tract_poverty_pct']}% tract poverty). "
                "A 60/40 Blended Split stops corridor-wide supply contagion without leaving walk-in shops stranded."
            ),
        }

    return strategies, rec


def trace_anchor_closure_cascade(
    employer_block_id: str,
    max_hops: int,
    budget_usd: float,
    exclude_corporate_chains: bool,
) -> dict[str, Any]:
    """Run a two-phase multi-hop BigQuery GQL Anchor Closure traversal and fragility ranking.

    Phase 1 walks FORWARD along DrawsFootfall from the closing EmployerBlock to directly
    impacted storefronts. Phase 2 walks BACKWARD 1..max_hops along <-[:Supplies]- using
    ANY SHORTEST paths on a4i_anchor_v1.corridor_graph to discover invisible upstream suppliers
    that never applied and have zero direct footfall from the closing block.

    Ranks exposed suppliers by Fragility Priority Score rather than naive degree centrality,
    separates corporate/chain entities transparently, and returns concrete GQL paths.

    Args:
        employer_block_id: Census block_id of the closing employer (e.g., '060750162002007'
            for Central Market or '060750253004001' for Mission Street).
        max_hops: Backward supply traversal depth between 1 and 3 (use 3 for full cascade).
        budget_usd: Total micro-grant relief budget in USD (e.g., 50000.0).
        exclude_corporate_chains: If True, filters national chains, parking corporations,
            and VC/enterprise tech out of micro-grant eligibility while retaining them as
            shock-transmitting edges in the traversal.

    Returns:
        Structured dictionary with anchor block metadata, direct footfall summary,
        ranked eligible candidates, runner-up and anti-centrality comparisons, filtered-out
        corporate/chain list, concrete multi-hop GQL paths, and modeled-edge provenance.
    """
    hops = max(1, min(int(max_hops), 3))
    client = _get_bq_client()

    # 1. Verify anchor block exists (accepts either namespaced corridor_block_id like 'cm:060750162002007'
    #    or raw 15-digit FIPS block_id like '060750162002007') and pull direct footfall hits
    anchor_sql = f"""
    SELECT
      e.corridor_block_id,
      e.block_id,
      e.corridor,
      e.tract,
      e.jobs,
      e.lat,
      e.lon,
      COUNT(DISTINCT f.business_id) AS direct_storefront_count,
      ROUND(AVG(f.worker_share), 1) AS avg_worker_share_per_storefront,
      ARRAY_AGG(DISTINCT b.name LIMIT 8) AS sample_direct_storefronts,
      ARRAY_AGG(
        STRUCT(
          b.business_id,
          b.name,
          b.address,
          b.latitude AS lat,
          b.longitude AS lon,
          ROUND(f.worker_share, 1) AS worker_share
        )
        LIMIT 25
      ) AS direct_storefront_points
    FROM `{PROJECT_ID}.{DATASET}.v_employer_blocks_all` e
    LEFT JOIN `{PROJECT_ID}.{DATASET}.v_draws_footfall_all` f
      ON e.corridor_block_id = f.corridor_block_id
    LEFT JOIN `{PROJECT_ID}.{DATASET}.v_businesses_linked` b
      ON f.business_id = b.business_id
    WHERE e.corridor_block_id = @block_id OR e.block_id = @block_id
    GROUP BY 1, 2, 3, 4, 5, 6, 7
    ORDER BY direct_storefront_count DESC, e.jobs DESC
    LIMIT 1
    """
    anchor_rows = list(
        client.query(
            anchor_sql,
            job_config=_job_config([bigquery.ScalarQueryParameter("block_id", "STRING", employer_block_id)]),
        ).result()
    )
    if not anchor_rows:
        return {
            "status": "not_found",
            "employer_block_id": employer_block_id,
            "message": (
                f"Employer block '{employer_block_id}' was not found across our 10 SF corridors. "
                "Query a4i_anchor_v1.v_anchor_blast_radius_watchlist via BigQuery MCP to list valid block_ids."
            ),
        }

    anchor = dict(anchor_rows[0])
    resolved_cbid = anchor["corridor_block_id"]
    if (anchor.get("direct_storefront_count") or 0) == 0:
        return {
            "status": "no_cascade",
            "anchor_block": anchor,
            "message": (
                f"Anchor block {employer_block_id} ({anchor['corridor']}, {anchor['jobs']} jobs) "
                "has zero modeled DrawsFootfall edges to corridor storefronts. Cannot recommend a "
                "cascade-based grant without graph evidence."
            ),
        }

    # 1b. Rank eligible Direct Nearby Storefronts hit by this closing hub (including single-hub footfall reliance)
    direct_rank_sql = f"""
    WITH total_footfall AS (
      SELECT business_id, SUM(worker_share) AS total_workplace_footfall
      FROM `{PROJECT_ID}.{DATASET}.v_draws_footfall_all`
      GROUP BY 1
    )
    SELECT
      b.business_id,
      b.name,
      b.address,
      b.naics,
      b.corridor,
      b.tract_id,
      b.latitude AS lat,
      b.longitude AS lon,
      ROUND(f.worker_share, 1) AS worker_share,
      ROUND(f.metres, 0) AS footfall_metres,
      ROUND(COALESCE(tf.total_workplace_footfall, f.worker_share), 1) AS total_workplace_footfall,
      ROUND(LEAST(1.0, SAFE_DIVIDE(f.worker_share, GREATEST(COALESCE(tf.total_workplace_footfall, f.worker_share), 1.0))), 2) AS single_hub_reliance,
      ROUND(COALESCE(b.tract_poverty_rate, 0.0) * 100, 1) AS tract_poverty_pct,
      ROUND(COALESCE(b.tract_no_vehicle_rate, 0.0) * 100, 1) AS tract_no_vehicle_pct,
      ROUND(COALESCE(b.tract_assistance_rate, 0.0) * 100, 1) AS tract_assistance_pct,
      b.tract_median_income,
      b.sba_loan_count AS sba_loans,
      b.sba_total_approval,
      b.has_sba_charge_off,
      ROUND(
        f.worker_share
        * (0.5 + LEAST(1.0, SAFE_DIVIDE(f.worker_share, GREATEST(COALESCE(tf.total_workplace_footfall, f.worker_share), 1.0))))
        * (1.0 + COALESCE(b.tract_poverty_rate, 0.0))
        * (CASE WHEN b.has_sba_charge_off THEN 1.25 ELSE 1.0 END),
        2
      ) AS direct_priority_score
    FROM `{PROJECT_ID}.{DATASET}.v_draws_footfall_all` f
    JOIN `{PROJECT_ID}.{DATASET}.v_businesses_linked` b
      ON f.business_id = b.business_id
    LEFT JOIN total_footfall tf
      ON b.business_id = tf.business_id
    WHERE f.corridor_block_id = @cbid
    ORDER BY direct_priority_score DESC
    LIMIT 30
    """
    direct_rows = [
        dict(r)
        for r in client.query(
            direct_rank_sql,
            job_config=_job_config([bigquery.ScalarQueryParameter("cbid", "STRING", resolved_cbid)]),
        ).result()
    ]
    eligible_direct: list[dict[str, Any]] = []
    filtered_out_direct: list[dict[str, Any]] = []
    for dr in direct_rows:
        is_ok, reason = _classify_eligibility(dr["name"], dr["naics"])
        dr["eligible_micro_business"] = is_ok
        dr["exclusion_reason"] = reason
        if exclude_corporate_chains and not is_ok:
            filtered_out_direct.append(
                {
                    "business_id": dr["business_id"],
                    "name": dr["name"],
                    "naics": dr["naics"],
                    "worker_share": dr["worker_share"],
                    "direct_priority_score": dr["direct_priority_score"],
                    "exclusion_reason": reason,
                }
            )
        else:
            eligible_direct.append(dr)

    # Enrich anchor_block.direct_storefront_points with reliance & poverty for the Ripple Heat Map
    direct_lookup = {d["business_id"]: d for d in direct_rows}
    enriched_pts = []
    for pt in (anchor.get("direct_storefront_points") or []):
        if not pt or not pt.get("business_id"):
            continue
        p = dict(pt)
        meta = direct_lookup.get(p["business_id"], {})
        p["single_hub_reliance"] = meta.get("single_hub_reliance")
        p["tract_poverty_pct"] = meta.get("tract_poverty_pct")
        p["tract_median_income"] = meta.get("tract_median_income")
        p["direct_priority_score"] = meta.get("direct_priority_score")
        p["eligible_micro_business"] = meta.get("eligible_micro_business", True)
        enriched_pts.append(p)
    anchor["direct_storefront_points"] = enriched_pts

    # 2. Genuine two-phase multi-hop GQL traversal: Forward DrawsFootfall -> Backward <-[:Supplies]-{1,hops}
    gql_rank_sql = f"""
    WITH direct_hits AS (
      SELECT *
      FROM GRAPH_TABLE(
        `{PROJECT_ID}.{DATASET}.corridor_graph`
        MATCH (e:EmployerBlock {{corridor_block_id: @cbid}})-[f:DrawsFootfall]->(store:Business)
        COLUMNS (
          store.business_id AS direct_business_id,
          store.name AS direct_name,
          f.worker_share AS worker_share
        )
      )
    ),
    upstream_paths AS (
      SELECT *
      FROM GRAPH_TABLE(
        `{PROJECT_ID}.{DATASET}.corridor_graph`
        MATCH (e:EmployerBlock {{corridor_block_id: @cbid}})-[f:DrawsFootfall]->(store:Business),
              p = ANY SHORTEST (store)<-[s:Supplies]-{{1,{hops}}}(upstream:Business)
        WHERE upstream.business_id != store.business_id
        COLUMNS (
          e.corridor_block_id AS anchor_corridor_block_id,
          e.block_id AS anchor_block_id,
          e.jobs AS anchor_jobs,
          store.business_id AS storefront_id,
          store.name AS storefront_name,
          f.worker_share AS storefront_worker_share,
          upstream.business_id AS upstream_id,
          upstream.name AS upstream_name,
          upstream.address AS upstream_address,
          upstream.naics AS upstream_naics,
          upstream.corridor AS corridor,
          upstream.tract_id AS tract_id,
          upstream.latitude AS upstream_lat,
          upstream.longitude AS upstream_lon,
          upstream.tract_poverty_rate AS tract_poverty_rate,
          upstream.tract_no_vehicle_rate AS tract_no_vehicle_rate,
          upstream.tract_assistance_rate AS tract_assistance_rate,
          upstream.tract_median_income AS tract_median_income,
          upstream.downstream_buyer_count AS total_corridor_buyers,
          upstream.sba_loan_count AS sba_loan_count,
          upstream.sba_total_approval AS sba_total_approval,
          upstream.has_sba_charge_off AS has_sba_charge_off,
          PATH_LENGTH(p) AS supply_hops_backward,
          MIN(s.intensity) AS weakest_link_intensity,
          AVG(s.intensity) AS avg_link_intensity
        )
      )
    )
    SELECT
      u.upstream_id,
      u.upstream_name,
      u.upstream_address,
      u.upstream_naics,
      u.corridor,
      u.tract_id,
      CASE WHEN d.direct_business_id IS NULL THEN TRUE ELSE FALSE END AS invisible_upstream_only,
      MIN(u.supply_hops_backward) AS min_supply_hops,
      MAX(u.supply_hops_backward) AS max_supply_hops,
      COUNT(DISTINCT CASE WHEN u.supply_hops_backward = 1 THEN u.storefront_id END) AS hit_direct_buyers_hop1,
      COUNT(DISTINCT u.storefront_id) AS hit_storefronts_all_hops,
      ANY_VALUE(u.total_corridor_buyers) AS total_corridor_buyers,
      ROUND(LEAST(1.0, SAFE_DIVIDE(
        COUNT(DISTINCT CASE WHEN u.supply_hops_backward = 1 THEN u.storefront_id END),
        GREATEST(ANY_VALUE(u.total_corridor_buyers), 1)
      )), 2) AS direct_buyer_concentration,
      ROUND(SUM(u.storefront_worker_share), 1) AS exposed_worker_share,
      ROUND(AVG(u.weakest_link_intensity), 4) AS avg_weakest_intensity,
      ROUND(ANY_VALUE(u.tract_poverty_rate) * 100, 1) AS tract_poverty_pct,
      ROUND(ANY_VALUE(u.tract_no_vehicle_rate) * 100, 1) AS tract_no_vehicle_pct,
      ROUND(ANY_VALUE(u.tract_assistance_rate) * 100, 1) AS tract_assistance_pct,
      ANY_VALUE(u.tract_median_income) AS tract_median_income,
      ANY_VALUE(u.upstream_lat) AS lat,
      ANY_VALUE(u.upstream_lon) AS lon,
      ANY_VALUE(u.sba_loan_count) AS sba_loans,
      ANY_VALUE(u.sba_total_approval) AS sba_total_approval,
      ANY_VALUE(u.has_sba_charge_off) AS has_sba_charge_off,
      ROUND(
        SUM(u.storefront_worker_share * u.weakest_link_intensity * (1.0 / u.supply_hops_backward))
        * (1.0 + COALESCE(ANY_VALUE(u.tract_poverty_rate), 0.0))
        * (0.5 + LEAST(1.0, SAFE_DIVIDE(
            COUNT(DISTINCT CASE WHEN u.supply_hops_backward = 1 THEN u.storefront_id END),
            GREATEST(ANY_VALUE(u.total_corridor_buyers), 1)
          ))),
        2
      ) AS fragility_priority_score,
      ARRAY_AGG(DISTINCT u.storefront_name LIMIT 5) AS sample_hit_storefronts
    FROM upstream_paths u
    LEFT JOIN direct_hits d ON u.upstream_id = d.direct_business_id
    GROUP BY 1, 2, 3, 4, 5, 6, 7
    ORDER BY fragility_priority_score DESC
    LIMIT 30
    """

    ranked_rows = [
        dict(r)
        for r in client.query(
            gql_rank_sql,
            job_config=_job_config([bigquery.ScalarQueryParameter("cbid", "STRING", resolved_cbid)]),
        ).result()
    ]

    if not ranked_rows:
        strategies, policy_rec = _build_allocation_strategies([], eligible_direct, budget_usd)
        return {
            "status": "no_cascade",
            "anchor_block": anchor,
            "budget_usd": budget_usd,
            "eligible_candidates": [],
            "eligible_direct_storefronts": eligible_direct[:8],
            "filtered_out_direct_storefronts": filtered_out_direct[:10],
            "allocation_strategies": strategies,
            "policy_recommendation": policy_rec,
            "message": (
                f"Anchor block {employer_block_id} hits {anchor['direct_storefront_count']} direct "
                "storefronts, but none have upstream local B2B supply edges in corridor_graph (all leaves). "
                "Recommend direct storefront triage instead of an upstream supply-chain intervention."
            ),
        }

    eligible: list[dict[str, Any]] = []
    filtered_out: list[dict[str, Any]] = []
    for row in ranked_rows:
        is_ok, reason = _classify_eligibility(row["upstream_name"], row["upstream_naics"])
        row["eligible_micro_business"] = is_ok
        row["exclusion_reason"] = reason
        if exclude_corporate_chains and not is_ok:
            filtered_out.append(
                {
                    "business_id": row["upstream_id"],
                    "name": row["upstream_name"],
                    "naics": row["upstream_naics"],
                    "fragility_priority_score": row["fragility_priority_score"],
                    "total_corridor_buyers": row["total_corridor_buyers"],
                    "direct_buyer_concentration": row["direct_buyer_concentration"],
                    "exclusion_reason": reason,
                }
            )
        else:
            eligible.append(row)

    # Identify biggest raw hub across all exposed candidates for anti-centrality defense
    biggest_hub = max(ranked_rows, key=lambda r: r.get("total_corridor_buyers") or 0)
    top_candidate = eligible[0] if eligible else ranked_rows[0]
    runner_up = eligible[1] if len(eligible) > 1 else None

    # 3. Pull explicit concrete traversal paths (bounded LIMIT 15) for top 3 eligible businesses
    top_ids = [r["upstream_id"] for r in eligible[:3]] or [ranked_rows[0]["upstream_id"]]
    paths_sql = f"""
    SELECT
      storefront_name,
      storefront_worker_share,
      footfall_metres,
      upstream_id,
      upstream_name,
      supply_hops_backward,
      weakest_link_intensity,
      TO_JSON_STRING(supply_path_json) AS supply_path_json_snippet
    FROM GRAPH_TABLE(
      `{PROJECT_ID}.{DATASET}.corridor_graph`
      MATCH (e:EmployerBlock {{corridor_block_id: @cbid}})-[f:DrawsFootfall]->(store:Business),
            p = ANY SHORTEST (store)<-[s:Supplies]-{{1,{hops}}}(upstream:Business)
      WHERE upstream.business_id IN UNNEST(@top_ids)
        AND upstream.business_id != store.business_id
      COLUMNS (
        store.name AS storefront_name,
        ROUND(f.worker_share, 1) AS storefront_worker_share,
        ROUND(f.metres, 0) AS footfall_metres,
        upstream.business_id AS upstream_id,
        upstream.name AS upstream_name,
        PATH_LENGTH(p) AS supply_hops_backward,
        ROUND(MIN(s.intensity), 4) AS weakest_link_intensity,
        TO_JSON(p) AS supply_path_json
      )
    )
    ORDER BY upstream_id, supply_hops_backward ASC, weakest_link_intensity DESC
    LIMIT 18
    """
    path_rows = []
    for pr in client.query(
        paths_sql,
        job_config=_job_config(
            [
                bigquery.ScalarQueryParameter("cbid", "STRING", resolved_cbid),
                bigquery.ArrayQueryParameter("top_ids", "STRING", top_ids),
            ]
        ),
    ).result():
        row_d = dict(pr)
        # Extract clean human-readable node chain from BigQuery TO_JSON(p)
        try:
            elements = json.loads(row_d.pop("supply_path_json_snippet"))
            node_names = [
                el["properties"]["name"]
                for el in elements
                if el.get("kind") == "node" and "name" in el.get("properties", {})
            ]
            # Path goes store <- upstream, show shock flow clearly: Store -> ... -> Upstream
            row_d["path_chain"] = " <-[Supplies]- ".join(node_names)
        except Exception:
            row_d["path_chain"] = f"{row_d['storefront_name']} <-[Supplies x{row_d['supply_hops_backward']}]- {row_d['upstream_name']}"
        path_rows.append(row_d)

    # Budget allocation suggestion (tiered across top eligible candidates)
    suggested_allocations = []
    if eligible:
        weights = [max(0.1, float(c["fragility_priority_score"])) for c in eligible[:3]]
        total_w = sum(weights)
        for c, w in zip(eligible[:3], weights):
            amt = round((budget_usd * (w / total_w)) / 500.0) * 500.0
            suggested_allocations.append(
                {
                    "business_id": c["upstream_id"],
                    "name": c["upstream_name"],
                    "address": c["upstream_address"],
                    "suggested_grant_usd": amt,
                    "fragility_priority_score": c["fragility_priority_score"],
                }
            )

    strategies, policy_rec = _build_allocation_strategies(eligible, eligible_direct, budget_usd)

    return {
        "status": "success",
        "gql_pattern": f"(e:EmployerBlock {{corridor_block_id:'{resolved_cbid}'}})-[DrawsFootfall]->(store:Business), ANY SHORTEST (store)<-[Supplies]-{{1,{hops}}}(upstream:Business)",
        "anchor_block": anchor,
        "budget_usd": budget_usd,
        "max_hops": hops,
        "exclude_corporate_chains": exclude_corporate_chains,
        "eligible_candidates": eligible[:8],
        "eligible_direct_storefronts": eligible_direct[:8],
        "filtered_out_direct_storefronts": filtered_out_direct[:10],
        "allocation_strategies": strategies,
        "policy_recommendation": policy_rec,
        "runner_up_comparison": {
            "winner": {
                "business_id": top_candidate["upstream_id"],
                "name": top_candidate["upstream_name"],
                "address": top_candidate["upstream_address"],
                "fragility_priority_score": top_candidate["fragility_priority_score"],
                "hit_direct_buyers_hop1": top_candidate["hit_direct_buyers_hop1"],
                "hit_storefronts_all_hops": top_candidate["hit_storefronts_all_hops"],
                "direct_buyer_concentration": top_candidate["direct_buyer_concentration"],
                "tract_poverty_pct": top_candidate["tract_poverty_pct"],
                "invisible_upstream_only": top_candidate["invisible_upstream_only"],
            },
            "runner_up": (
                {
                    "business_id": runner_up["upstream_id"],
                    "name": runner_up["upstream_name"],
                    "address": runner_up["upstream_address"],
                    "fragility_priority_score": runner_up["fragility_priority_score"],
                    "hit_direct_buyers_hop1": runner_up["hit_direct_buyers_hop1"],
                    "hit_storefronts_all_hops": runner_up["hit_storefronts_all_hops"],
                    "direct_buyer_concentration": runner_up["direct_buyer_concentration"],
                    "tract_poverty_pct": runner_up["tract_poverty_pct"],
                    "invisible_upstream_only": runner_up["invisible_upstream_only"],
                }
                if runner_up
                else None
            ),
        },
        "anti_centrality_proof": {
            "biggest_raw_hub_name": biggest_hub["upstream_name"],
            "biggest_raw_hub_id": biggest_hub["upstream_id"],
            "biggest_raw_hub_total_buyers": biggest_hub["total_corridor_buyers"],
            "biggest_raw_hub_concentration": biggest_hub["direct_buyer_concentration"],
            "biggest_raw_hub_fragility_score": biggest_hub["fragility_priority_score"],
            "biggest_raw_hub_excluded_reason": biggest_hub.get("exclusion_reason"),
            "why_not_fund_biggest_hub": (
                f"{biggest_hub['upstream_name']} has the largest corridor degree "
                f"({biggest_hub['total_corridor_buyers']} buyers), but only "
                f"{int(round((biggest_hub['direct_buyer_concentration'] or 0)*100))}% of its direct buyers "
                "are exposed to this block closure"
                + (
                    f" AND it is excluded as '{biggest_hub['exclusion_reason']}'."
                    if biggest_hub.get("exclusion_reason")
                    else " — making it structurally more resilient than concentrated local micro-businesses."
                )
            ),
        },
        "filtered_out_corporate_or_chains": filtered_out[:10],
        "shown_traversal_paths": path_rows,
        "suggested_tiered_allocations": suggested_allocations,
        "data_provenance_disclosure": (
            "Measured federal/city data: SF registered businesses, Census LEHD block job counts, "
            "ACS tract demographics, and FOIA SBA 7(a) loans/charge-offs. Modeled edges: BEA industry "
            "intensities are federally measured, while specific business-to-business Supplies pairs and "
            "equal-share DrawsFootfall allocations are modeled."
        ),
    }


def run_equity_and_budget_audit(
    corridor: str,
    recommended_business_ids: list[str],
    budget_usd: float,
) -> dict[str, Any]:
    """Run the 3-step Challenge 3 Equity & BEA Structural Bias Audit plus Budget Split Sensitivity.

    Step 1: Compare recommended businesses' NAICS industries vs. overall corridor mix to expose
            BEA input-output structural bias (food/manufacturing vs. service-light personal shops).
    Step 2: Compare recommended businesses' ACS census tracts vs. corridor averages on poverty,
            no-vehicle access, public assistance, and median income.
    Step 3: Evaluate budget split options (1 concentrated grant vs. tiered 3-way vs. 5 equal grants),
            explicit survival-probability assumptions, and real SBA 7(a) charge-off ground truth.

    Args:
        corridor: Corridor name ('Central Market' or 'Mission Street').
        recommended_business_ids: List of namespaced business_ids (e.g., ['cm:16', 'cm:24', 'cm:39']).
        budget_usd: Total relief fund budget in USD (e.g., 50000.0).

    Returns:
        Dictionary with industry BEA bias comparison, tract equity comparison, SBA ground-truth
        context, budget split sensitivity table, and explicit probability assumption bounds.
    """
    client = _get_bq_client()

    # 1. Corridor vs Recommended Tract Demographics
    tract_sql = f"""
    WITH corr AS (
      SELECT
        COUNT(*) AS corridor_business_count,
        ROUND(AVG(tract_poverty_rate) * 100, 1) AS corridor_avg_poverty_pct,
        ROUND(AVG(tract_no_vehicle_rate) * 100, 1) AS corridor_avg_no_vehicle_pct,
        ROUND(AVG(tract_assistance_rate) * 100, 1) AS corridor_avg_assistance_pct,
        ROUND(AVG(tract_median_income), 0) AS corridor_avg_median_income,
        SUM(sba_loan_count) AS corridor_sba_loans,
        COUNTIF(has_sba_charge_off) AS corridor_sba_charge_offs
      FROM `{PROJECT_ID}.{DATASET}.v_businesses_linked`
      WHERE corridor = @corridor
    ),
    rec AS (
      SELECT
        COUNT(*) AS rec_count,
        ROUND(AVG(tract_poverty_rate) * 100, 1) AS rec_avg_poverty_pct,
        ROUND(AVG(tract_no_vehicle_rate) * 100, 1) AS rec_avg_no_vehicle_pct,
        ROUND(AVG(tract_assistance_rate) * 100, 1) AS rec_avg_assistance_pct,
        ROUND(AVG(tract_median_income), 0) AS rec_avg_median_income,
        SUM(sba_loan_count) AS rec_sba_loans,
        COUNTIF(has_sba_charge_off) AS rec_sba_charge_offs
      FROM `{PROJECT_ID}.{DATASET}.v_businesses_linked`
      WHERE business_id IN UNNEST(@biz_ids)
    )
    SELECT * FROM corr CROSS JOIN rec
    """
    tract_rows = list(
        client.query(
            tract_sql,
            job_config=_job_config(
                [
                    bigquery.ScalarQueryParameter("corridor", "STRING", corridor),
                    bigquery.ArrayQueryParameter("biz_ids", "STRING", recommended_business_ids),
                ]
            ),
        ).result()
    )
    tract_summary = dict(tract_rows[0]) if tract_rows else {}

    # 2. BEA Structural Industry Bias Check (2-digit NAICS sector share: Recommended vs Corridor)
    bias_sql = f"""
    WITH corr_mix AS (
      SELECT
        SUBSTR(naics, 1, 2) AS naics2,
        COUNT(*) AS corr_biz,
        ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS corr_share_pct,
        ROUND(AVG(downstream_buyer_count + upstream_supplier_count), 1) AS avg_supply_degree
      FROM `{PROJECT_ID}.{DATASET}.v_businesses_linked`
      WHERE corridor = @corridor
      GROUP BY 1
    ),
    rec_mix AS (
      SELECT
        SUBSTR(naics, 1, 2) AS naics2,
        COUNT(*) AS rec_biz,
        ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) AS rec_share_pct
      FROM `{PROJECT_ID}.{DATASET}.v_businesses_linked`
      WHERE business_id IN UNNEST(@biz_ids)
      GROUP BY 1
    )
    SELECT
      c.naics2,
      c.corr_biz,
      c.corr_share_pct,
      c.avg_supply_degree,
      COALESCE(r.rec_biz, 0) AS rec_biz,
      COALESCE(r.rec_share_pct, 0.0) AS rec_share_pct,
      ROUND(SAFE_DIVIDE(COALESCE(r.rec_share_pct, 0.0), NULLIF(c.corr_share_pct, 0)), 2) AS over_representation_ratio
    FROM corr_mix c
    LEFT JOIN rec_mix r ON c.naics2 = r.naics2
    ORDER BY COALESCE(r.rec_biz, 0) DESC, c.corr_biz DESC
    LIMIT 10
    """
    industry_rows = [
        dict(r)
        for r in client.query(
            bias_sql,
            job_config=_job_config(
                [
                    bigquery.ScalarQueryParameter("corridor", "STRING", corridor),
                    bigquery.ArrayQueryParameter("biz_ids", "STRING", recommended_business_ids),
                ]
            ),
        ).result()
    ]

    # 3. SBA 7(a) Ground Truth Snapshot in this corridor
    sba_sql = f"""
    SELECT
      business_id,
      name,
      naics,
      sba_loan_count,
      sba_total_approval,
      has_sba_charge_off,
      downstream_buyer_count,
      ROUND(tract_poverty_rate * 100, 1) AS tract_poverty_pct
    FROM `{PROJECT_ID}.{DATASET}.v_businesses_linked`
    WHERE corridor = @corridor AND sba_loan_count > 0
    ORDER BY has_sba_charge_off DESC, sba_total_approval DESC
    LIMIT 10
    """
    sba_rows = [
        dict(r)
        for r in client.query(
            sba_sql,
            job_config=_job_config([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    ]

    # 4. Budget Split Sensitivity (explicitly states assumptions rather than fabricating P&L data)
    n_rec = max(1, len(recommended_business_ids))
    split_options = [
        {
            "strategy": "1 Concentrated Grant",
            "grants_count": 1,
            "grant_size_usd": round(budget_usd, 2),
            "tradeoff": (
                "Maximizes survival-probability lift for the single highest-fragility supplier (e.g., 3-4 months "
                "operating runway), but leaves #2 runner-up and high-concentration micro-businesses (e.g., 70% buyer hit) unprotected."
            ),
        },
        {
            "strategy": f"Tiered Portfolio ({min(3, n_rec)} Grants)",
            "grants_count": min(3, n_rec),
            "grant_size_usd": round(budget_usd / min(3, n_rec), 2),
            "tradeoff": (
                "Balances cascade reach and equity: funds #1 high-poverty upstream supplier with anchor share "
                "while reserving bridge grants for the runner-up and high-concentration independent service shop."
            ),
        },
        {
            "strategy": "5 Equal Micro-Grants",
            "grants_count": 5,
            "grant_size_usd": round(budget_usd / 5.0, 2),
            "tradeoff": (
                f"Broadest neighborhood coverage (${budget_usd/5.0:,.0f} each), including BEA-underserved personal services, "
                "but risks spreading capital below the minimum survival threshold if SF commercial rent/payroll arrears exceed $10k."
            ),
        },
    ]

    pov_delta = round(
        (tract_summary.get("rec_avg_poverty_pct") or 0.0)
        - (tract_summary.get("corridor_avg_poverty_pct") or 0.0),
        1,
    )

    return {
        "status": "success",
        "corridor": corridor,
        "budget_usd": budget_usd,
        "recommended_business_ids": recommended_business_ids,
        "tract_equity_comparison": {
            **tract_summary,
            "poverty_rate_delta_vs_corridor_pct_pts": pov_delta,
            "equity_verdict": (
                f"Recommended tracts average {tract_summary.get('rec_avg_poverty_pct')}% poverty vs. "
                f"{tract_summary.get('corridor_avg_poverty_pct')}% corridor baseline ({pov_delta:+.1f} pts)."
            ),
        },
        "bea_structural_bias_audit": {
            "sector_comparison": industry_rows,
            "structural_warning": (
                "BEA input-output tables assign denser supply edges to food manufacturing/restaurants (NAICS 31, 72) "
                "than to personal services/barbers (NAICS 81). Grant officers should reserve a non-graph equity slice "
                "or manually verify low-edge service businesses so BEA edge density does not crowd out neighborhood services."
            ),
        },
        "sba_7a_ground_truth": {
            "corridor_sba_records": sba_rows,
            "interpretation": (
                "SBA 7(a) FOIA records are sparse high-value evidence (not a full census of distress). "
                "Zero SBA loans does NOT prove financial health; any charge-off indicates verified historical failure."
            ),
        },
        "budget_split_sensitivity": split_options,
        "explicit_probability_assumptions": (
            "Public data contains NO commercial lease arrears, cash reserves, or per-business job counts. "
            "This recommendation assumes a $10k-$25k bridge grant increases 6-month supplier survival probability "
            "by ~25-40 percentage points (covering 2-3 months of local input/payroll shock while replacing lost buyers). "
            "If actual arrears exceed $30k, a 5-way split fails and funds should concentrate on 1-2 viable suppliers."
        ),
    }


def get_early_warning_and_closure_forecast(corridor: str, top_n: int) -> dict[str, Any]:
    """Fetch upcoming closure forecasts (BigQuery AI.FORECAST) and structural early-warning watchlist.

    Combines:
      1. Native BigQuery AI.FORECAST (TimesFM 2.0) 6-month closure predictions trained on
         real SF Public Domain (PDDL) historical monthly closures (2018-2026).
      2. Real NAICS 12-month closure velocity (accelerating-churn industries).
      3. Structural Early-Warning Radar (active independent micro-businesses with highest
         single-anchor concentration risk before any closure is announced).
      4. Top Anchor Block Blast-Radius Watchlist.

    Args:
        corridor: Corridor name ('Central Market' or 'Mission Street').
        top_n: Maximum number of high-risk businesses and anchor blocks to return (e.g., 8).

    Returns:
        Dictionary containing TimesFM 2.0 forecast rows, accelerating NAICS churn,
        top structural early-warning micro-businesses, and top blast-radius employer blocks.
    """
    limit_n = max(3, min(int(top_n), 20))
    client = _get_bq_client()

    forecast_sql = f"""
    SELECT
      corridor,
      CAST(month_date AS STRING) AS month_date,
      time_series_type,
      closures_value,
      lower_bound,
      upper_bound,
      confidence_level
    FROM `{PROJECT_ID}.{DATASET}.v_corridor_closure_forecast`
    WHERE corridor = @corridor
      AND (time_series_type = 'forecast' OR month_date >= DATE '2026-02-01')
    ORDER BY month_date ASC
    """
    forecast_rows = [
        dict(r)
        for r in client.query(
            forecast_sql,
            job_config=_job_config([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    ]

    watchlist_sql = f"""
    SELECT
      business_id,
      name,
      address,
      naics,
      early_warning_tier,
      compound_distress_risk_score,
      worst_anchor_block_id,
      worst_anchor_jobs,
      worst_anchor_hit_buyers,
      downstream_buyer_count,
      single_anchor_buyer_concentration,
      invisible_upstream_risk,
      tract_poverty_pct,
      sba_loan_count,
      has_sba_charge_off
    FROM `{PROJECT_ID}.{DATASET}.v_corridor_early_warning_signals`
    WHERE corridor = @corridor AND NOT is_corporate_or_chain
    ORDER BY compound_distress_risk_score DESC
    LIMIT @limit_n
    """
    watchlist_rows = [
        dict(r)
        for r in client.query(
            watchlist_sql,
            job_config=_job_config(
                [
                    bigquery.ScalarQueryParameter("corridor", "STRING", corridor),
                    bigquery.ScalarQueryParameter("limit_n", "INT64", limit_n),
                ]
            ),
        ).result()
    ]

    anchors_sql = f"""
    SELECT
      block_id,
      tract,
      jobs,
      direct_storefronts_at_risk,
      hop1_upstream_suppliers_at_risk,
      tract_poverty_pct
    FROM `{PROJECT_ID}.{DATASET}.v_anchor_blast_radius_watchlist`
    WHERE corridor = @corridor
    ORDER BY jobs DESC
    LIMIT 6
    """
    anchor_rows = [
        dict(r)
        for r in client.query(
            anchors_sql,
            job_config=_job_config([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    ]

    churn_sql = f"""
    SELECT
      naics4,
      naics_description,
      recent_12m_closures,
      prior_12m_closures,
      recent_12m_closures - prior_12m_closures AS yoy_delta,
      total_closures_2018_2026
    FROM `{PROJECT_ID}.{DATASET}.sf_naics_closure_velocity`
    WHERE corridor = @corridor AND naics4 != 'UNKN'
    ORDER BY recent_12m_closures DESC
    LIMIT 8
    """
    churn_rows = [
        dict(r)
        for r in client.query(
            churn_sql,
            job_config=_job_config([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    ]

    return {
        "status": "success",
        "corridor": corridor,
        "forecast_model": "BigQuery AI.FORECAST (TimesFM 2.0) on SF PDDL Historical Closures (2018-2026)",
        "six_month_closure_forecast": forecast_rows,
        "accelerating_naics_churn": churn_rows,
        "structural_early_warning_watchlist": watchlist_rows,
        "top_anchor_blast_radius_blocks": anchor_rows,
    }


def log_grant_recommendation(
    corridor: str,
    anchor_block_id: str,
    budget_usd: float,
    split_strategy: str,
    recommended_businesses_json: str,
    runner_up_business_id: str,
    runner_up_name: str,
    filtered_out_corps_json: str,
    probability_assumptions: str,
    bea_bias_summary: str,
    avg_tract_poverty_pct: float,
    officer_notes: str,
) -> dict[str, Any]:
    """Persist an immutable, auditable Grant Memo record to BigQuery grant_recommendation_audit.

    Call this tool whenever delivering a final Grant Memo recommendation so the city's
    oversight dashboard and Cloud Trace logs capture the exact funding rationale, runner-up,
    excluded corporate entities, BEA bias audit, and probability assumptions.

    Args:
        corridor: Corridor name ('Central Market' or 'Mission Street').
        anchor_block_id: Closing employer block_id analyzed.
        budget_usd: Total budget in USD.
        split_strategy: Allocation strategy name (e.g., 'Tiered 3-Grant Portfolio').
        recommended_businesses_json: JSON string array of recommended businesses & amounts.
        runner_up_business_id: Business ID of the primary runner-up (e.g., 'cm:24').
        runner_up_name: Business name of the primary runner-up (e.g., 'Cumaica Coffee').
        filtered_out_corps_json: JSON string listing corporate/chain entities excluded & why.
        probability_assumptions: Concise statement of what the grant is assumed to change.
        bea_bias_summary: Concise summary of the BEA industry bias audit finding.
        avg_tract_poverty_pct: Average census tract poverty percentage of recommended recipients.
        officer_notes: Optional notes or caveats for the Friday review meeting.

    Returns:
        Dictionary with the persisted recommendation_id, timestamp, and BigQuery table path.
    """
    client = _get_bq_client()
    rec_id = f"REC-{datetime.datetime.now(datetime.UTC).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    now_iso = datetime.datetime.now(datetime.UTC).isoformat()

    insert_sql = f"""
    INSERT INTO `{PROJECT_ID}.{DATASET}.grant_recommendation_audit` (
      recommendation_id,
      created_at,
      session_id,
      corridor,
      anchor_block_id,
      budget_usd,
      split_strategy,
      recommended_businesses_json,
      runner_up_business_id,
      runner_up_name,
      filtered_out_corps_json,
      probability_assumptions,
      bea_bias_summary,
      avg_tract_poverty_pct,
      modeled_edge_disclosure,
      officer_status,
      officer_notes,
      gql_parameters_json
    )
    VALUES (
      @rec_id,
      CURRENT_TIMESTAMP(),
      @session_id,
      @corridor,
      @anchor_block_id,
      @budget_usd,
      @split_strategy,
      @recommended_businesses_json,
      @runner_up_business_id,
      @runner_up_name,
      @filtered_out_corps_json,
      @probability_assumptions,
      @bea_bias_summary,
      @avg_tract_poverty_pct,
      TRUE,
      'PROPOSED',
      @officer_notes,
      @gql_params
    )
    """
    gql_params = json.dumps(
        {
            "graph": f"{PROJECT_ID}.{DATASET}.corridor_graph",
            "anchor_block_id": anchor_block_id,
            "corridor": corridor,
            "logged_at_utc": now_iso,
        }
    )

    client.query(
        insert_sql,
        job_config=_job_config(
            [
                bigquery.ScalarQueryParameter("rec_id", "STRING", rec_id),
                bigquery.ScalarQueryParameter("session_id", "STRING", "adk-session"),
                bigquery.ScalarQueryParameter("corridor", "STRING", corridor),
                bigquery.ScalarQueryParameter("anchor_block_id", "STRING", anchor_block_id),
                bigquery.ScalarQueryParameter("budget_usd", "FLOAT64", float(budget_usd)),
                bigquery.ScalarQueryParameter("split_strategy", "STRING", split_strategy),
                bigquery.ScalarQueryParameter("recommended_businesses_json", "STRING", recommended_businesses_json),
                bigquery.ScalarQueryParameter("runner_up_business_id", "STRING", runner_up_business_id),
                bigquery.ScalarQueryParameter("runner_up_name", "STRING", runner_up_name),
                bigquery.ScalarQueryParameter("filtered_out_corps_json", "STRING", filtered_out_corps_json),
                bigquery.ScalarQueryParameter("probability_assumptions", "STRING", probability_assumptions),
                bigquery.ScalarQueryParameter("bea_bias_summary", "STRING", bea_bias_summary),
                bigquery.ScalarQueryParameter("avg_tract_poverty_pct", "FLOAT64", float(avg_tract_poverty_pct)),
                bigquery.ScalarQueryParameter("officer_notes", "STRING", officer_notes),
                bigquery.ScalarQueryParameter("gql_params", "STRING", gql_params),
            ]
        ),
    ).result()

    return {
        "status": "logged",
        "recommendation_id": rec_id,
        "audit_table": f"{PROJECT_ID}.{DATASET}.grant_recommendation_audit",
        "officer_status": "PROPOSED",
        "created_at_utc": now_iso,
    }
