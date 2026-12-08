-- Block 4: Semantic Metadata & Business Glossary Descriptions on Isolated a4i_anchor_v1 Objects
-- Automatically read by Google Managed BigQuery MCP (`get_table_info`) so ad-hoc SQL queries
-- respect cm:/ms: namespacing, real-vs-modeled provenance, and micro-grant business logic.

ALTER VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_businesses_linked`
SET OPTIONS (
  description = "UNIFIED MULTI-CORRIDOR BUSINESS DIRECTORY (404 businesses: 230 Central Market 'cm:' + 174 Mission Street 'ms:'). REAL data: SF Registered Businesses (PDDL), ACS 5-yr tract demographics, and FOIA SBA 7(a) loans/charge-offs. MODELED aggregates: footfall_block_count, total_worker_share (allocated headcount, NOT per-business employee count), downstream_buyer_count, upstream_supplier_count. Always filter by corridor ('Central Market' or 'Mission Street') and never treat total_worker_share as business jobs."
);

ALTER VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_employer_blocks_all`
SET OPTIONS (
  description = "REAL Census LEHD LODES workplace blocks (650 blocks across Central Market and Mission Street). Each row is a census block with real job counts (jobs), NOT an individual company. Flagship demo anchors: '060750162002007' (Central Market, 4,158 jobs) and '060750253004001' (Mission Street, 664 jobs)."
);

ALTER VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_tract_demographics_all`
SET OPTIONS (
  description = "REAL American Community Survey (ACS) 5-year tract need metrics across 27 SF census tracts (7 Central Market, 20 Mission Street). Contains poverty_rate, no_vehicle_rate, assistance_rate, median_income. Race/ethnicity intentionally excluded as ranking input per Responsible AI guidelines."
);

ALTER VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_early_warning_signals`
SET OPTIONS (
  description = "PROACTIVE EARLY-WARNING RADAR across all 404 businesses. Scores pre-closure structural vulnerability (single_anchor_buyer_concentration, worst_anchor_weighted_shock, tract_poverty_pct, SBA charge-off/debt flags). Filters national chains, parking corps, and VC/enterprise tech into early_warning_tier='EXCLUDED_CORP_CHAIN' so micro-grant outreach prioritizes independent small businesses."
);

ALTER VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_anchor_blast_radius_watchlist`
SET OPTIONS (
  description = "PRE-SCORED EMPLOYER BLOCK BLAST-RADIUS WATCHLIST. Ranks employer blocks in Central Market and Mission Street by LEHD jobs, direct_storefronts_at_risk (DrawsFootfall), and hop1_upstream_suppliers_at_risk (Supplies). Use for proactive anchor monitoring or selecting a block_id to pass to trace_anchor_closure_cascade()."
);

ALTER VIEW `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.v_corridor_closure_forecast`
SET OPTIONS (
  description = "NATIVE BIGQUERY AI.FORECAST (TimesFM 2.0) 6-MONTH CLOSURE VELOCITY FORECAST trained on real SF Public Domain (PDDL) historical monthly business closures (2018-2026) for Central Market (2,146 historical closures) and Mission Street (983 historical closures). time_series_type='history' or 'forecast', with 90% confidence intervals."
);

ALTER TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.grant_recommendation_audit`
SET OPTIONS (
  description = "IMMUTABLE GRANT RECOMMENDATION AUDIT LEDGER. Records every ADK agent Grant Memo proposal with recommendation_id, corridor, anchor_block_id, budget_usd, split_strategy, winner & runner-up, filtered_out_corps_json, explicit probability_assumptions, bea_bias_summary, avg_tract_poverty_pct, modeled_edge_disclosure, and officer_status ('PROPOSED', 'APPROVED', 'OVERRIDDEN')."
);

ALTER TABLE `qwiklabs-gcp-00-73b233a8c272.a4i_anchor_v1.grant_recommendation_audit`
ALTER COLUMN recommendation_id SET OPTIONS (description = "Unique immutable audit tracking ID (e.g. REC-20261208174743-15FF7F) cited in every Grant Memo."),
ALTER COLUMN filtered_out_corps_json SET OPTIONS (description = "JSON list of corporate, chain, parking, or VC-tech entities kept in graph traversal for shock propagation but excluded from micro-grant award."),
ALTER COLUMN bea_bias_summary SET OPTIONS (description = "Summary of BEA input-output structural industry bias vs corridor baseline (e.g. food/mfg over-representation vs personal services)."),
ALTER COLUMN officer_status SET OPTIONS (description = "Human-in-the-loop governance state: PROPOSED, APPROVED, or OVERRIDDEN.");
