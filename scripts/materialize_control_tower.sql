-- Materialize heavy 10-corridor spatial & AI.FORECAST/AI.EVALUATE views into concrete serving tables
-- inside isolated `a4i_anchor_v1`, then expose thin `v_*` views on top so all GQL, MCP, and Control Tower
-- queries execute in <1.5s without recomputing TimesFM 2.0 or ST_DISTANCE on every page load.

CREATE OR REPLACE TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_businesses_linked` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_businesses_linked`;

CREATE OR REPLACE TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_corridor_early_warning_signals` AS
SELECT
  * EXCEPT (is_corporate_or_chain, early_warning_tier),
  (is_corporate_or_chain OR REGEXP_CONTAINS(UPPER(name), r'\bPARKING\b')) AS is_corporate_or_chain,
  CASE
    WHEN (is_corporate_or_chain OR REGEXP_CONTAINS(UPPER(name), r'\bPARKING\b')) THEN 'EXCLUDED_CORP_CHAIN'
    ELSE early_warning_tier
  END AS early_warning_tier
FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_early_warning_signals`;

CREATE OR REPLACE TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_anchor_blast_radius_watchlist` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_anchor_blast_radius_watchlist`;

CREATE OR REPLACE TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_corridor_closure_forecast` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_closure_forecast`;

CREATE OR REPLACE TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_corridor_forecast_backtest` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_forecast_backtest`;

-- Point serving views at materialized tables for sub-second Control Tower & GQL latency
CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_businesses_linked` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_businesses_linked`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_early_warning_signals` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_corridor_early_warning_signals`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_anchor_blast_radius_watchlist` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_anchor_blast_radius_watchlist`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_closure_forecast` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_corridor_closure_forecast`;

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_forecast_backtest` AS
SELECT * FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.m_corridor_forecast_backtest`;
