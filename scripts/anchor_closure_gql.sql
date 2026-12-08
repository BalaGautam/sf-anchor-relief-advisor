-- Block 2: Multi-Hop Anchor Closure GQL Query (Central Market)
-- Pattern: Forward on DrawsFootfall (EmployerBlock -> Storefront),
--          then BACKWARD 1..3 hops on Supplies (Storefront <-[:Supplies]- Upstream Supplier).
-- Fragility-weighted ranking avoids naive centrality (penalizes giant hubs with many unaffected buyers).

WITH direct_hits AS (
  SELECT *
  FROM GRAPH_TABLE(
    `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.corridor_graph`
    MATCH (e:EmployerBlock {block_id: '060750162002007'})-[f:DrawsFootfall]->(store:Business)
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
    `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.corridor_graph`
    MATCH (e:EmployerBlock {block_id: '060750162002007'})-[f:DrawsFootfall]->(store:Business),
          p = ANY SHORTEST (store)<-[s:Supplies]-{1,3}(upstream:Business)
    WHERE upstream.business_id != store.business_id
    COLUMNS (
      e.block_id AS anchor_block_id,
      e.jobs AS anchor_jobs,
      store.business_id AS storefront_id,
      store.name AS storefront_name,
      f.worker_share AS storefront_worker_share,
      upstream.business_id AS upstream_id,
      upstream.name AS upstream_name,
      upstream.address AS upstream_address,
      upstream.naics AS upstream_naics,
      upstream.tract_id AS tract_id,
      upstream.tract_poverty_rate AS tract_poverty_rate,
      upstream.tract_no_vehicle_rate AS tract_no_vehicle_rate,
      upstream.downstream_buyer_count AS total_corridor_buyers,
      upstream.sba_loan_count AS sba_loan_count,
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
  ANY_VALUE(u.sba_loan_count) AS sba_loans,
  -- Fragility-weighted cascade priority:
  -- Rewards high exposed worker_share * link strength * concentration * tract poverty,
  -- rather than raw degree (avoids blindly funding the biggest, most resilient hub).
  ROUND(
    SUM(u.storefront_worker_share * u.weakest_link_intensity * (1.0 / u.supply_hops_backward))
    * (1.0 + COALESCE(ANY_VALUE(u.tract_poverty_rate), 0.0))
    * (0.5 + LEAST(1.0, SAFE_DIVIDE(
        COUNT(DISTINCT CASE WHEN u.supply_hops_backward = 1 THEN u.storefront_id END),
        GREATEST(ANY_VALUE(u.total_corridor_buyers), 1)
      ))),
    2
  ) AS fragility_priority_score,
  ARRAY_AGG(DISTINCT u.storefront_name LIMIT 4) AS sample_hit_storefronts
FROM upstream_paths u
LEFT JOIN direct_hits d ON u.upstream_id = d.direct_business_id
GROUP BY 1, 2, 3, 4, 5
ORDER BY fragility_priority_score DESC
LIMIT 12;
