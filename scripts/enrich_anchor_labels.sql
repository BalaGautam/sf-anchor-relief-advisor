-- Enrich m_anchor_blast_radius_watchlist with human-readable street & landmark labels
-- computed strictly from the nearest real SF registered business (ST_DISTANCE),
-- preserving data honesty (Census LEHD reports jobs by census block, not company name).

CREATE OR REPLACE TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_anchor_blast_radius_watchlist` AS
WITH base AS (
  SELECT
    e.corridor_block_id,
    e.block_id,
    e.corridor,
    e.tract,
    e.jobs,
    e.lat,
    e.lon,
    COUNT(DISTINCT f.business_id) AS direct_storefronts_at_risk,
    COUNT(DISTINCT s.supplier_id) AS hop1_upstream_suppliers_at_risk,
    ROUND(AVG(t.poverty_rate) * 100, 1) AS tract_poverty_pct
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_employer_blocks_all` e
  JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_draws_footfall_all` f
    ON e.corridor_block_id = f.corridor_block_id
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_supplies_all` s
    ON f.business_id = s.buyer_id AND s.supplier_id != f.business_id
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_tract_demographics_all` t
    ON e.tract = t.geo_id AND e.corridor = t.corridor
  GROUP BY 1, 2, 3, 4, 5, 6, 7
),
nearest_landmark AS (
  SELECT
    b.corridor_block_id,
    biz.name AS nearest_landmark_name,
    biz.address AS nearest_street_address,
    ROUND(ST_DISTANCE(ST_GEOGPOINT(b.lon, b.lat), ST_GEOGPOINT(biz.longitude, biz.latitude)), 0) AS landmark_metres
  FROM base b
  JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_businesses_linked` biz
    ON b.corridor = biz.corridor
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY b.corridor_block_id
    ORDER BY ST_DISTANCE(ST_GEOGPOINT(b.lon, b.lat), ST_GEOGPOINT(biz.longitude, biz.latitude)) ASC
  ) = 1
)
SELECT
  b.*,
  nl.nearest_landmark_name,
  nl.nearest_street_address,
  nl.landmark_metres,
  CONCAT(
    COALESCE(nl.nearest_street_address, b.corridor),
    ' Hub (near ',
    COALESCE(nl.nearest_landmark_name, 'corridor center'),
    ')'
  ) AS location_label
FROM base b
LEFT JOIN nearest_landmark nl
  ON b.corridor_block_id = nl.corridor_block_id;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_anchor_blast_radius_watchlist` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_anchor_blast_radius_watchlist`;
