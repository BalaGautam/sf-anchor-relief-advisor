-- Unified 10-Corridor San Francisco Views (Isolated in a4i_anchor_v1)
-- Namespaces business_id, corridor_block_id, and edge_id by corridor prefix to prevent
-- all cross-corridor ID collisions and adjacent-corridor border block duplication.

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_employer_blocks_all` AS
SELECT
  CONCAT('cm:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'Central Market' AS corridor,
  'cm' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.cm_employer_blocks`
UNION ALL
SELECT
  CONCAT('ms:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'Mission Street' AS corridor,
  'ms' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ms_employer_blocks`
UNION ALL
SELECT
  CONCAT('ct:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'Chinatown' AS corridor,
  'ct' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ct_employer_blocks`
UNION ALL
SELECT
  CONCAT('mc:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'Market/Castro' AS corridor,
  'mc' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.mc_employer_blocks`
UNION ALL
SELECT
  CONCAT('us:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'Union Street' AS corridor,
  'us' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.us_employer_blocks`
UNION ALL
SELECT
  CONCAT('nb:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'North Beach' AS corridor,
  'nb' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.nb_employer_blocks`
UNION ALL
SELECT
  CONCAT('pt:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'Parkside Taraval' AS corridor,
  'pt' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.pt_employer_blocks`
UNION ALL
SELECT
  CONCAT('s24:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  '24th St' AS corridor,
  's24' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.s24_employer_blocks`
UNION ALL
SELECT
  CONCAT('gb:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'Geary Boulevard' AS corridor,
  'gb' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.gb_employer_blocks`
UNION ALL
SELECT
  CONCAT('wp:', block_id) AS corridor_block_id,
  block_id,
  tract,
  jobs,
  lat,
  lon,
  'West Portal' AS corridor,
  'wp' AS corridor_prefix
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.wp_employer_blocks`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_tract_demographics_all` AS
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'Central Market' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.cm_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'Mission Street' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ms_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'Chinatown' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ct_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'Market/Castro' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.mc_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'Union Street' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.us_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'North Beach' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.nb_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'Parkside Taraval' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.pt_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  '24th St' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.s24_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'Geary Boulevard' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.gb_tract_demographics`
UNION ALL
SELECT
  geo_id,
  total_pop,
  median_income,
  poverty_rate,
  no_vehicle_rate,
  assistance_rate,
  'West Portal' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.wp_tract_demographics`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_supplies_all` AS
SELECT
  CONCAT('cm:', edge_id) AS edge_id,
  CONCAT('cm:', supplier_id) AS supplier_id,
  CONCAT('cm:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'Central Market' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.cm_supplies`
UNION ALL
SELECT
  CONCAT('ms:', edge_id) AS edge_id,
  CONCAT('ms:', supplier_id) AS supplier_id,
  CONCAT('ms:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'Mission Street' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ms_supplies`
UNION ALL
SELECT
  CONCAT('ct:', edge_id) AS edge_id,
  CONCAT('ct:', supplier_id) AS supplier_id,
  CONCAT('ct:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'Chinatown' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ct_supplies`
UNION ALL
SELECT
  CONCAT('mc:', edge_id) AS edge_id,
  CONCAT('mc:', supplier_id) AS supplier_id,
  CONCAT('mc:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'Market/Castro' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.mc_supplies`
UNION ALL
SELECT
  CONCAT('us:', edge_id) AS edge_id,
  CONCAT('us:', supplier_id) AS supplier_id,
  CONCAT('us:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'Union Street' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.us_supplies`
UNION ALL
SELECT
  CONCAT('nb:', edge_id) AS edge_id,
  CONCAT('nb:', supplier_id) AS supplier_id,
  CONCAT('nb:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'North Beach' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.nb_supplies`
UNION ALL
SELECT
  CONCAT('pt:', edge_id) AS edge_id,
  CONCAT('pt:', supplier_id) AS supplier_id,
  CONCAT('pt:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'Parkside Taraval' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.pt_supplies`
UNION ALL
SELECT
  CONCAT('s24:', edge_id) AS edge_id,
  CONCAT('s24:', supplier_id) AS supplier_id,
  CONCAT('s24:', buyer_id) AS buyer_id,
  intensity,
  metres,
  '24th St' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.s24_supplies`
UNION ALL
SELECT
  CONCAT('gb:', edge_id) AS edge_id,
  CONCAT('gb:', supplier_id) AS supplier_id,
  CONCAT('gb:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'Geary Boulevard' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.gb_supplies`
UNION ALL
SELECT
  CONCAT('wp:', edge_id) AS edge_id,
  CONCAT('wp:', supplier_id) AS supplier_id,
  CONCAT('wp:', buyer_id) AS buyer_id,
  intensity,
  metres,
  'West Portal' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.wp_supplies`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_draws_footfall_all` AS
SELECT
  CONCAT('cm:', edge_id) AS edge_id,
  CONCAT('cm:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('cm:', business_id) AS business_id,
  worker_share,
  metres,
  'Central Market' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.cm_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('ms:', edge_id) AS edge_id,
  CONCAT('ms:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('ms:', business_id) AS business_id,
  worker_share,
  metres,
  'Mission Street' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ms_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('ct:', edge_id) AS edge_id,
  CONCAT('ct:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('ct:', business_id) AS business_id,
  worker_share,
  metres,
  'Chinatown' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ct_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('mc:', edge_id) AS edge_id,
  CONCAT('mc:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('mc:', business_id) AS business_id,
  worker_share,
  metres,
  'Market/Castro' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.mc_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('us:', edge_id) AS edge_id,
  CONCAT('us:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('us:', business_id) AS business_id,
  worker_share,
  metres,
  'Union Street' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.us_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('nb:', edge_id) AS edge_id,
  CONCAT('nb:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('nb:', business_id) AS business_id,
  worker_share,
  metres,
  'North Beach' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.nb_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('pt:', edge_id) AS edge_id,
  CONCAT('pt:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('pt:', business_id) AS business_id,
  worker_share,
  metres,
  'Parkside Taraval' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.pt_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('s24:', edge_id) AS edge_id,
  CONCAT('s24:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('s24:', business_id) AS business_id,
  worker_share,
  metres,
  '24th St' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.s24_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('gb:', edge_id) AS edge_id,
  CONCAT('gb:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('gb:', business_id) AS business_id,
  worker_share,
  metres,
  'Geary Boulevard' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.gb_draws_footfall_from`
UNION ALL
SELECT
  CONCAT('wp:', edge_id) AS edge_id,
  CONCAT('wp:', block_id) AS corridor_block_id,
  block_id,
  CONCAT('wp:', business_id) AS business_id,
  worker_share,
  metres,
  'West Portal' AS corridor
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.wp_draws_footfall_from`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_businesses_linked` AS
WITH all_businesses AS (
  SELECT
    CONCAT('cm:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'Central Market' AS corridor,
    'cm' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.cm_businesses`
UNION ALL
  SELECT
    CONCAT('ms:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'Mission Street' AS corridor,
    'ms' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ms_businesses`
UNION ALL
  SELECT
    CONCAT('ct:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'Chinatown' AS corridor,
    'ct' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ct_businesses`
UNION ALL
  SELECT
    CONCAT('mc:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'Market/Castro' AS corridor,
    'mc' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.mc_businesses`
UNION ALL
  SELECT
    CONCAT('us:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'Union Street' AS corridor,
    'us' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.us_businesses`
UNION ALL
  SELECT
    CONCAT('nb:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'North Beach' AS corridor,
    'nb' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.nb_businesses`
UNION ALL
  SELECT
    CONCAT('pt:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'Parkside Taraval' AS corridor,
    'pt' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.pt_businesses`
UNION ALL
  SELECT
    CONCAT('s24:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    '24th St' AS corridor,
    's24' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.s24_businesses`
UNION ALL
  SELECT
    CONCAT('gb:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'Geary Boulevard' AS corridor,
    'gb' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.gb_businesses`
UNION ALL
  SELECT
    CONCAT('wp:', business_id) AS business_id,
    business_id AS raw_business_id,
    name, legal_name, address, zip, naics, naics4,
    'West Portal' AS corridor,
    'wp' AS corridor_prefix,
    latitude, longitude
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.wp_businesses`
),
all_sba AS (
  SELECT
    CONCAT('cm:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.cm_borrowed_from`
UNION ALL
  SELECT
    CONCAT('ms:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ms_borrowed_from`
UNION ALL
  SELECT
    CONCAT('ct:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.ct_borrowed_from`
UNION ALL
  SELECT
    CONCAT('mc:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.mc_borrowed_from`
UNION ALL
  SELECT
    CONCAT('us:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.us_borrowed_from`
UNION ALL
  SELECT
    CONCAT('nb:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.nb_borrowed_from`
UNION ALL
  SELECT
    CONCAT('pt:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.pt_borrowed_from`
UNION ALL
  SELECT
    CONCAT('s24:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.s24_borrowed_from`
UNION ALL
  SELECT
    CONCAT('gb:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.gb_borrowed_from`
UNION ALL
  SELECT
    CONCAT('wp:', business_id) AS business_id,
    bank_name, gross_approval, charged_off
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1_raw.wp_borrowed_from`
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
  JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_employer_blocks_all` e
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
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_draws_footfall_all`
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
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_supplies_all`
  GROUP BY supplier_id
),
supplies_in AS (
  SELECT
    buyer_id AS business_id,
    COUNT(DISTINCT supplier_id) AS upstream_supplier_count,
    ROUND(SUM(intensity), 4) AS total_in_intensity
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_supplies_all`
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
LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_tract_demographics_all` t
  ON nt.tract_id = t.geo_id AND b.corridor = t.corridor
LEFT JOIN footfall_agg fa ON b.business_id = fa.business_id
LEFT JOIN supplies_out so ON b.business_id = so.business_id
LEFT JOIN supplies_in si ON b.business_id = si.business_id
LEFT JOIN sba_agg sba ON b.business_id = sba.business_id;
