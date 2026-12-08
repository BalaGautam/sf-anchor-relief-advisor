-- City-Wide 10-Corridor De-Purged BigQuery AI.FORECAST (TimesFM 2.0) & AI.EVALUATE Backtest
-- Forecasts genuine monthly economic closures EXCLUDING SF TTX June 30 & Dec 31 administrative batch-purge dates.
-- Policy purpose: Macro Relief Reserve Sizing by corridor (NOT individual storefront failure prediction).

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_closure_forecast` AS
SELECT
  corridor,
  DATE(time_series_timestamp) AS month_date,
  time_series_type,
  ROUND(GREATEST(0.0, time_series_data), 2) AS closures_value,
  ROUND(GREATEST(0.0, prediction_interval_lower_bound), 2) AS lower_bound,
  ROUND(GREATEST(0.0, prediction_interval_upper_bound), 2) AS upper_bound,
  confidence_level,
  ai_forecast_status
FROM AI.FORECAST(
  (
    SELECT
      corridor,
      TIMESTAMP(closure_month) AS closure_ts,
      CAST(closures_count AS FLOAT64) AS closures_count
    FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.sf_corridor_closures_monthly`
    WHERE closure_month >= DATE '2018-01-01'
  ),
  data_col => 'closures_count',
  timestamp_col => 'closure_ts',
  id_cols => ['corridor'],
  horizon => 6,
  confidence_level => 0.90,
  output_historical_time_series => TRUE
);

CREATE OR REPLACE VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_forecast_backtest` AS
SELECT
  corridor,
  ROUND(mean_absolute_error, 2) AS mae,
  ROUND(root_mean_squared_error, 2) AS rmse,
  ROUND(symmetric_mean_absolute_percentage_error, 1) AS smape_pct,
  ROUND(mean_absolute_scaled_error, 2) AS mase,
  CASE
    WHEN mean_absolute_scaled_error < 0.75 THEN 'RELIABLE_TREND'
    WHEN mean_absolute_scaled_error < 1.0 THEN 'DIRECTIONAL_ONLY'
    ELSE 'LOW_VOLUME_NOISY'
  END AS forecast_reliability_grade
FROM AI.EVALUATE(
  (
    SELECT corridor, TIMESTAMP(closure_month) AS ts, CAST(closures_count AS FLOAT64) AS y
    FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.sf_corridor_closures_monthly`
    WHERE closure_month >= DATE '2018-01-01' AND closure_month < DATE '2026-02-01'
  ),
  (
    SELECT corridor, TIMESTAMP(closure_month) AS ts, CAST(closures_count AS FLOAT64) AS y
    FROM `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.sf_corridor_closures_monthly`
    WHERE closure_month >= DATE '2026-02-01'
  ),
  data_col => 'y',
  timestamp_col => 'ts',
  id_cols => ['corridor'],
  horizon => 6
);
