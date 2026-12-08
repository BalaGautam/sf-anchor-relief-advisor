# SF Anchor Closure Relief Advisor — Agents for Impact 2026 (Challenge 3)

**Decision-support AI workbench for San Francisco's Office of Economic & Workforce Development (OEWD)** covering emergency small-business micro-grant allocation across **all 10 San Francisco commercial corridors**.

When a major neighborhood workplace hub closes, direct nearby shops apply for relief immediately—but **hidden upstream local suppliers** (wholesale bakeries, roasters, laundries, local food producers) supplying 8–12 of those shops at once often have zero direct footfall from the closing office, never apply, and can trigger secondary contagion across the corridor if they fail. At the same time, relief dollars shouldn't blindly flow only to upstream suppliers or only to direct shops—each closing block calls for an explicit, auditable policy choice.

---

## Key Capabilities Built

### 1. Citywide 10-Corridor BigQuery Property Graph (`GQL`)
- Loads **60 Parquet tables** across all **10 SF commercial corridors** (`Central Market`, `Mission Street`, `Chinatown`, `Market/Castro`, `Union Street`, `North Beach`, `Parkside Taraval`, `24th St`, `Geary Boulevard`, `West Portal`) into an isolated BigQuery data plane (`a4i_anchor_v1_raw` → `a4i_anchor_v1`): **1,821 SF businesses, 43 Census tracts, 37 FOIA SBA 7(a) loans**.
- Uses corridor-namespaced keys (`cm:` .. `wp:`) so adjacent corridors have zero ID collisions inside `a4i_anchor_v1.corridor_graph`.
- Executes native two-phase multi-hop **BigQuery GQL** (`GRAPH_TABLE` + `ANY SHORTEST (store)<-[s:Supplies]-{1,3}(upstream:Business)`) to trace both direct footfall hits and 1–3 hop upstream supply chains.

### 2. Anti-Centrality & Corporate Filter + Direct vs. Hidden Blended Relief Split
- **Anti-Centrality Fragility Scoring:** Ranks upstream suppliers by exposed footfall × BEA link strength ÷ hop distance × **single-anchor buyer concentration** × **Census tract poverty**, preventing resilient mega-hubs (100+ buyers, <10% exposure) from crowding out concentrated independent micro-businesses.
- **Corporate & Chain Exclusion:** Keeps national chains, parking operators, major banks, and VC/enterprise tech in the property graph so shock math stays accurate, while excluding them from micro-grant eligibility (transparently listed in every output).
- **Direct Nearby Storefronts vs. Hidden Suppliers (`Blended 60/40`, `Direct-Only`, `Upstream-Only`):**
  - Ranks eligible direct storefronts using `exposed worker-visits × single-hub footfall reliance × neighborhood poverty × SBA charge-off multiplier`.
  - Computes 3 live allocation strategies (**60/40 Blended Split**, **100% Direct Nearby Shops**, **100% Hidden Upstream Bottlenecks**) and automatically pivots to **100% Direct Storefront Relief** on leaf blocks with no local upstream B2B cascade.

### 3. De-Purged 6-Month Closure Forecasting (`TimesFM 2.0` + `AI.EVALUATE`)
- Pulls **10,233 real SF Registered Business closures (2018–2026)** from SF DataSF (`g8m3-pdis`).
- Identifies and strips **~33% administrative June 30 / Dec 31 SF Treasurer & Tax Collector (TTX) renewal batch-purge dates** before running native BigQuery `AI.FORECAST` (`TimesFM 2.0`) and `AI.EVALUATE` (`MASE`).
- **9 of 10 corridors achieve `RELIABLE_TREND` (`MASE < 0.75`)**. Framed strictly as **Macro Relief Reserve Sizing** by corridor—never as individual store failure prediction.

### 4. ADK Agent + Google Managed BigQuery MCP + Observability
- Built with **Google ADK (`google-adk`)** on **Gemini** (`anchor-relief-agent/app/agent.py`), combining:
  - **4 custom Python tools** (`trace_anchor_closure_cascade`, `run_equity_and_budget_audit`, `get_early_warning_and_closure_forecast`, `log_grant_recommendation`).
  - **Google Managed BigQuery MCP** (`https://bigquery.googleapis.com/mcp`, read-only `list_table_ids`, `get_table_info`, `execute_sql_readonly`) reading BigQuery semantic table/column descriptions directly.
  - **BigQuery Agent Analytics Plugin** streaming live LLM & tool telemetry into `a4i_anchor_v1_analytics` + OpenTelemetry export to Cloud Trace (`otel_to_cloud=True`).

### 5. 5-Tab Interactive Officer Workbench (`FastAPI` + `Leaflet` + SSE Streaming)
Served from `anchor-relief-agent/app/static/workbench.html` & `anchor-relief-agent/app/workbench_routes.py`:
1. **SF Map:** Keyless Esri Light Gray / OpenStreetMap basemap shading all 10 commercial corridors by At-Risk Shops, Neighborhood Poverty, or 6-Month Reserve Forecast, with double-click drill-down.
2. **Control Tower:** Corridor reserve forecast chart with interactive mouseover takeaways, landmark-labeled workplace hubs, and a structural Early-Warning Watchlist with per-business hover risk breakdowns and 1-click proactive outreach.
3. **Grant Advisor:** Live **\$10k–\$100k What-If Budget Slider**, **Supply Graph / Street-Level Ripple Heat Map (`leaflet.heat`)** toggle with ACS neighborhood resident profiles, **Side-by-Side Direct vs. Hidden Blended Relief Strategy** panel, **SSE-streamed AI Grant Advisor** (`/api/workbench/chat_stream`) with live `⚙ tool` chips, and a **Print-Ready Executive Grant Memo modal**.
4. **Governance & Access:** Server-enforced **RBAC** (`X-Officer-Role`: `Analyst` read-only, `Grant Officer ≤ $25,000`, `OEWD Director ≤ $250,000`), a **Live Policy Simulator** (`/api/workbench/rbac/simulate`), an **Immutable BigQuery Audit Ledger** (`grant_recommendation_audit` recording `approved_by_role` and `approved_amount_usd`), and live ADK observability telemetry.
5. **Overview & Architecture:** Executive 1-minute problem statement, real-vs-modeled data inventory, and GCP architecture diagram.

---

## Methodological Honesty & Data Disclosures

| Layer | Provenance |
| --- | --- |
| SF Registered Businesses, LEHD Workplace Block Jobs, ACS Tract Demographics, FOIA SBA 7(a) Loans/Charge-offs, SF Historical Closures | **Measured** federal / city public datasets |
| BEA Input-Output Industry Purchase Intensities | **Measured** federal industry-level coefficients |
| Business-to-business `Supplies` pair links & equal-share `DrawsFootfall` allocations | **Modeled** corridor graph edges |
| Per-business employee counts, worker home addresses, cash reserves, commercial rent arrears | **Not published** in US public records — never fabricated; surfaced explicitly as assumptions requiring officer verification |

---

## Repository Structure

```text
.
├── SOLUTION_README.md                 # This solution overview & runbook
├── README.md                          # Original Challenge 3 starter documentation
├── anchor-relief-agent/               # Deployable ADK + FastAPI Cloud Run application
│   ├── app/
│   │   ├── agent.py                   # ADK root_agent + Managed BigQuery MCP + BQ Analytics
│   │   ├── tools.py                   # GQL cascade, Direct vs. Hidden splits, equity audit, forecast, audit logger
│   │   ├── fast_api_app.py            # FastAPI entrypoint (ADK Web, A2A, Cloud Trace, Workbench)
│   │   ├── workbench_routes.py        # REST + SSE streaming + Server-side RBAC endpoints
│   │   └── static/workbench.html      # 5-tab interactive Leaflet + Heat Map + Memo UI
│   ├── Dockerfile                     # Cloud Run container build (uv-managed Python 3.13)
│   └── pyproject.toml / uv.lock       # Pinned Python dependencies
├── scripts/                           # Reproducible BigQuery data plane & AI/GQL SQL scripts
│   ├── load_all_10_sf_corridors.py    # Loads 60 Parquet tables across all 10 SF corridors
│   ├── create_linked_views.sql        # Unified linked business, block, tract & SBA views
│   ├── create_property_graph.sql      # Creates a4i_anchor_v1.corridor_graph
│   ├── load_sf_pddl_closures.py       # Pulls SF PDDL historical closures & tags TTX purge days
│   ├── create_closure_forecast.sql    # Native BigQuery AI.FORECAST (TimesFM 2.0) + AI.EVALUATE
│   ├── setup_audit_and_early_warning.sql
│   ├── materialize_control_tower.sql  # Materialized serving tables (m_*) for sub-2s UI loads
│   ├── enrich_anchor_labels.sql       # Nearest-landmark GIS labels for LEHD workplace blocks
│   └── add_bq_semantic_descriptions.sql
├── data/                              # Pinned BEA direct requirements & NAICS concordance CSVs
└── notebooks/                         # Starter exploration notebooks
```

---

## Quick Start (Run Locally or Deploy to Cloud Run)

### Prerequisites
- Google Cloud project with **BigQuery**, **Vertex AI**, **Cloud Run**, and **BigQuery Managed MCP** (`bigquery.googleapis.com`) enabled.
- Authenticated ADC credentials (`gcloud auth login` and `gcloud auth application-default login`).
- Python 3.13+ and [`uv`](https://docs.astral.sh/uv/).

### 1. Provision the 10-Corridor BigQuery Data Plane
Set your project ID and run the data/SQL scripts in order:
```bash
export GOOGLE_CLOUD_PROJECT="<your-gcp-project-id>"

python3 scripts/load_all_10_sf_corridors.py
bq query --use_legacy_sql=false < scripts/create_linked_views.sql
bq query --use_legacy_sql=false < scripts/create_property_graph.sql
python3 scripts/load_sf_pddl_closures.py
bq query --use_legacy_sql=false < scripts/create_closure_forecast.sql
bq query --use_legacy_sql=false < scripts/setup_audit_and_early_warning.sql
bq query --use_legacy_sql=false < scripts/materialize_control_tower.sql
bq query --use_legacy_sql=false < scripts/enrich_anchor_labels.sql
bq query --use_legacy_sql=false < scripts/add_bq_semantic_descriptions.sql
```

### 2. Run the Workbench & ADK Agent Locally
```bash
cd anchor-relief-agent
cp .env.example .env
# Edit .env with GOOGLE_CLOUD_PROJECT, A4I_BQ_DATASET=a4i_anchor_v1, BQ_ANALYTICS_DATASET_ID=a4i_anchor_v1_analytics
uv sync
uv run uvicorn app.fast_api_app:app --host 0.0.0.0 --port 8000 --reload
```
Then open `/workbench` for the Officer Workbench or `/dev-ui/` for the ADK Developer UI.

### 3. Deploy to Cloud Run
```bash
gcloud run deploy anchor-relief-v1 \
  --source anchor-relief-agent \
  --project="<your-gcp-project-id>" \
  --region=us-east1 \
  --allow-unauthenticated \
  --min-instances=1 \
  --cpu=2 \
  --memory=4Gi \
  --timeout=3600 \
  --session-affinity \
  --set-env-vars="GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=<your-gcp-project-id>,GOOGLE_CLOUD_LOCATION=global,A4I_BQ_DATASET=a4i_anchor_v1,A4I_BQ_LOCATION=US,BQ_ANALYTICS_DATASET_ID=a4i_anchor_v1_analytics,BQ_ANALYTICS_LOCATION=US"
```
