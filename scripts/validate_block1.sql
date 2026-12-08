-- Block 1 Exit Check: Key Uniqueness, Referential Integrity & Anchor-Closure Link Validation
-- Project: qwiklabs-gcp-00-73b233a8c272 | Dataset: a4i_econ

WITH
key_checks AS (
  SELECT 'businesses.business_id' AS check_name,
         COUNT(*) AS total_rows,
         COUNT(DISTINCT business_id) AS distinct_keys,
         COUNT(*) - COUNT(DISTINCT business_id) AS duplicates,
         COUNTIF(business_id IS NULL) AS null_keys
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.businesses`
  UNION ALL
  SELECT 'employer_blocks.block_id',
         COUNT(*), COUNT(DISTINCT block_id),
         COUNT(*) - COUNT(DISTINCT block_id), COUNTIF(block_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.employer_blocks`
  UNION ALL
  SELECT 'supplies.edge_id',
         COUNT(*), COUNT(DISTINCT edge_id),
         COUNT(*) - COUNT(DISTINCT edge_id), COUNTIF(edge_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.supplies`
  UNION ALL
  SELECT 'draws_footfall_from.edge_id',
         COUNT(*), COUNT(DISTINCT edge_id),
         COUNT(*) - COUNT(DISTINCT edge_id), COUNTIF(edge_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.draws_footfall_from`
  UNION ALL
  SELECT 'tract_demographics.geo_id',
         COUNT(*), COUNT(DISTINCT geo_id),
         COUNT(*) - COUNT(DISTINCT geo_id), COUNTIF(geo_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.tract_demographics`
  UNION ALL
  SELECT 'businesses_enriched.business_id',
         COUNT(*), COUNT(DISTINCT business_id),
         COUNT(*) - COUNT(DISTINCT business_id), COUNTIF(business_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.businesses_enriched`
),
link_checks AS (
  SELECT 'supplies.supplier_id -> businesses' AS link_name,
         COUNT(*) AS total_edges,
         COUNTIF(b.business_id IS NOT NULL) AS matched,
         COUNTIF(b.business_id IS NULL) AS orphans
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.supplies` s
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_econ.businesses` b ON s.supplier_id = b.business_id
  UNION ALL
  SELECT 'supplies.buyer_id -> businesses',
         COUNT(*), COUNTIF(b.business_id IS NOT NULL), COUNTIF(b.business_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.supplies` s
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_econ.businesses` b ON s.buyer_id = b.business_id
  UNION ALL
  SELECT 'draws_footfall_from.block_id -> employer_blocks',
         COUNT(*), COUNTIF(e.block_id IS NOT NULL), COUNTIF(e.block_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.draws_footfall_from` f
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_econ.employer_blocks` e ON f.block_id = e.block_id
  UNION ALL
  SELECT 'draws_footfall_from.business_id -> businesses',
         COUNT(*), COUNTIF(b.business_id IS NOT NULL), COUNTIF(b.business_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.draws_footfall_from` f
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_econ.businesses` b ON f.business_id = b.business_id
  UNION ALL
  SELECT 'borrowed_from.business_id -> businesses',
         COUNT(*), COUNTIF(b.business_id IS NOT NULL), COUNTIF(b.business_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.borrowed_from` l
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_econ.businesses` b ON l.business_id = b.business_id
  UNION ALL
  SELECT 'employer_blocks.tract -> tract_demographics.geo_id',
         COUNT(*), COUNTIF(t.geo_id IS NOT NULL), COUNTIF(t.geo_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.employer_blocks` e
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_econ.tract_demographics` t ON e.tract = t.geo_id
  UNION ALL
  SELECT 'businesses_enriched.tract_id -> tract_demographics.geo_id',
         COUNT(*), COUNTIF(t.geo_id IS NOT NULL), COUNTIF(t.geo_id IS NULL)
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_econ.businesses_enriched` be
  LEFT JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_econ.tract_demographics` t ON be.tract_id = t.geo_id
)
SELECT 'KEY_CHECK' AS category, check_name AS name, total_rows AS total, distinct_keys AS matched_or_distinct, duplicates + null_keys AS issues
FROM key_checks
UNION ALL
SELECT 'LINK_CHECK' AS category, link_name AS name, total_edges AS total, matched AS matched_or_distinct, orphans AS issues
FROM link_checks
ORDER BY category, name;
