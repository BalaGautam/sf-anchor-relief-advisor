-- City-Wide 10-Corridor Audit Ledger, Structural Early-Warning Radar & Blast-Radius Views
-- Isolated in `a4i_anchor_v1`

CREATE TABLE IF NOT EXISTS `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.grant_recommendation_audit` (
  recommendation_id STRING NOT NULL,
  created_at TIMESTAMP NOT NULL,
  session_id STRING,
  corridor STRING,
  anchor_block_id STRING,
  budget_usd FLOAT64,
  split_strategy STRING,
  recommended_businesses_json STRING,
  runner_up_business_id STRING,
  runner_up_name STRING,
  filtered_out_corps_json STRING,
  probability_assumptions STRING,
  bea_bias_summary STRING,
  avg_tract_poverty_pct FLOAT64,
  modeled_edge_disclosure BOOL,
  officer_status STRING,
  officer_notes STRING,
  gql_parameters_json STRING
);

-- 2. Structural Early-Warning Radar across ALL 10 SF Corridors (~1,821 businesses)
CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_early_warning_signals` AS
WITH block_to_upstream AS (
  SELECT
    f.corridor_block_id,
    f.block_id,
    e.jobs AS block_jobs,
    s.supplier_id AS business_id,
    COUNT(DISTINCT f.business_id) AS hit_direct_buyers,
    ROUND(SUM(f.worker_share * s.intensity), 2) AS weighted_shock_exposure,
    ROUND(SUM(f.worker_share), 1) AS exposed_worker_share
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_draws_footfall_all` f
  JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_employer_blocks_all` e
    ON f.corridor_block_id = e.corridor_block_id
  JOIN `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_supplies_all` s
    ON f.business_id = s.buyer_id
  WHERE s.supplier_id != f.business_id
  GROUP BY f.corridor_block_id, f.block_id, e.jobs, s.supplier_id
),
worst_anchor_per_biz AS (
  SELECT
    business_id,
    corridor_block_id AS worst_corridor_block_id,
    block_id AS worst_anchor_block_id,
    block_jobs AS worst_anchor_jobs,
    hit_direct_buyers AS worst_anchor_hit_buyers,
    weighted_shock_exposure,
    exposed_worker_share
  FROM block_to_upstream
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY business_id
    ORDER BY weighted_shock_exposure DESC, hit_direct_buyers DESC
  ) = 1
),
scored AS (
  SELECT
    b.business_id,
    b.name,
    b.address,
    b.naics,
    b.naics4,
    b.corridor,
    b.tract_id,
    ROUND(b.tract_poverty_rate * 100, 1) AS tract_poverty_pct,
    ROUND(b.tract_no_vehicle_rate * 100, 1) AS tract_no_vehicle_pct,
    ROUND(b.tract_assistance_rate * 100, 1) AS tract_assistance_pct,
    b.downstream_buyer_count,
    b.upstream_supplier_count,
    b.footfall_block_count,
    b.sba_loan_count,
    b.sba_total_approval,
    b.has_sba_charge_off,
    CASE
      WHEN b.naics4 IN ('5182', '5415', '3342', '5221', '5222', '5231', '5239', '5241', '5112')
        OR REGEXP_CONTAINS(
          UPPER(b.name),
          r'STARBUCKS|ARISTA|PRO PARK|IMPARK|ACE PARKING|EXCLUSIVE PARKING|LAZ PARKING|SP\+|EUREST|WPENGINE|TRAY\.IO|MOESIF|TRADESPACE|CONVERGEONE|UPS STORE|WALGREENS|CVS|TARGET|SAFEWAY|CHASE|WELLS FARGO|BANK OF AMERICA|UBER|STRIPE|WAYMO|SUBWAY|CHIPOTLE|MCDONALD|WARFIELD|BANK OF THE WEST|CITIBANK|FIRST REPUBLIC|US BANK|PEET.?S COFFEE|BLUE BOTTLE|WHOLE FOODS|TRADER JOE|EQUINOX|SOULCYCLE|WEWORK|REGUS'
        )
      THEN TRUE
      ELSE FALSE
    END AS is_corporate_or_chain,
    w.worst_corridor_block_id,
    w.worst_anchor_block_id,
    COALESCE(w.worst_anchor_jobs, 0) AS worst_anchor_jobs,
    COALESCE(w.worst_anchor_hit_buyers, 0) AS worst_anchor_hit_buyers,
    ROUND(LEAST(1.0, SAFE_DIVIDE(COALESCE(w.worst_anchor_hit_buyers, 0), GREATEST(b.downstream_buyer_count, 1))), 2) AS single_anchor_buyer_concentration,
    COALESCE(w.weighted_shock_exposure, 0.0) AS worst_anchor_weighted_shock,
    CASE WHEN b.footfall_block_count = 0 AND COALESCE(w.worst_anchor_hit_buyers, 0) > 0 THEN TRUE ELSE FALSE END AS invisible_upstream_risk,
    ROUND(
      (LEAST(1.0, SAFE_DIVIDE(COALESCE(w.worst_anchor_hit_buyers, 0), GREATEST(b.downstream_buyer_count, 1))) * 45.0)
      + (LEAST(1.0, COALESCE(w.weighted_shock_exposure, 0.0) / 300.0) * 30.0)
      + (COALESCE(b.tract_poverty_rate, 0.0) * 50.0)
      + (CASE WHEN b.has_sba_charge_off THEN 20.0 WHEN b.sba_loan_count > 0 THEN 8.0 ELSE 0.0 END),
      1
    ) AS compound_distress_risk_score
  FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_businesses_linked` b
  LEFT JOIN worst_anchor_per_biz w ON b.business_id = w.business_id
)
SELECT
  *,
  CASE
    WHEN is_corporate_or_chain THEN 'EXCLUDED_CORP_CHAIN'
    WHEN compound_distress_risk_score >= 45.0 THEN 'CRITICAL'
    WHEN compound_distress_risk_score >= 30.0 THEN 'HIGH'
    WHEN compound_distress_risk_score >= 18.0 THEN 'WATCH'
    ELSE 'LOW'
  END AS early_warning_tier
FROM scored;

-- 3. Employer Block Blast-Radius Watchlist across ALL 10 SF Corridors
CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_anchor_blast_radius_watchlist` AS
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
GROUP BY 1, 2, 3, 4, 5, 6, 7;
