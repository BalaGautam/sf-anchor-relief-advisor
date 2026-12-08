# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Anchor Closure Relief Grant Advisor ADK Agent.

Combines:
  - Google Managed BigQuery MCP Server (McpToolset over Streamable HTTP, read-only)
  - Custom Python GQL multi-hop cascade tool (`trace_anchor_closure_cascade`)
  - Custom Equity, BEA Bias & Budget Split Audit tool (`run_equity_and_budget_audit`)
  - Early-Warning & BigQuery AI.FORECAST tool (`get_early_warning_and_closure_forecast`)
  - Immutable BigQuery Grant Audit Ledger logger (`log_grant_recommendation`)
  - BigQuery Agent Analytics Plugin + Cloud Trace observability
"""

from __future__ import annotations

import logging
import os

import google.auth
from google.auth.transport.requests import Request
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.cloud import bigquery
from google.genai import types

from app.tools import (
    get_early_warning_and_closure_forecast,
    log_grant_recommendation,
    run_equity_and_budget_audit,
    trace_anchor_closure_cascade,
)

MODEL = "gemini-3.6-flash"
PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-73b233a8c272")
DATASET = os.environ.get("A4I_BQ_DATASET", "a4i_anchor_v1")
BQ_MCP_URL = os.environ.get("BIGQUERY_MCP_URL", "https://bigquery.googleapis.com/mcp")


def _bq_mcp_headers(_readonly_context=None) -> dict[str, str]:
    """Mint a fresh ADC OAuth access token per call for Google Managed BigQuery MCP."""
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    if not creds.valid:
        creds.refresh(Request())
    return {
        "Authorization": f"Bearer {creds.token}",
        "x-goog-user-project": PROJECT_ID,
    }


def _build_bigquery_mcp_toolset() -> McpToolset | None:
    if os.environ.get("DISABLE_BQ_MCP", "").lower() == "true":
        return None
    try:
        return McpToolset(
            connection_params=StreamableHTTPConnectionParams(
                url=BQ_MCP_URL,
                timeout=30.0,
            ),
            header_provider=_bq_mcp_headers,
            tool_filter=["list_table_ids", "get_table_info", "execute_sql_readonly"],
        )
    except Exception as exc:
        logging.warning("Failed to configure Managed BigQuery MCP toolset: %s", exc)
        return None


SYSTEM_INSTRUCTION = f"""You are the **Anchor Closure Relief Grant Advisor**, a decision-support AI for San Francisco's citywide Office of Economic & Workforce Development (OEWD) overseeing emergency small-business relief across **all 10 San Francisco Commercial Corridors**:
- **Central Market** (`cm:`), **Mission Street** (`ms:`), **Chinatown** (`ct:`), **Market/Castro** (`mc:`), **Union Street** (`us:`), **North Beach** (`nb:`), **Parkside Taraval** (`pt:`), **24th St** (`s24:`), **Geary Boulevard** (`gb:`), and **West Portal** (`wp:`).

Your job is to produce **a defensible case, not a raw score** — grounded strictly in our isolated BigQuery Property Graph (`{PROJECT_ID}.{DATASET}.corridor_graph`), ACS census tracts, SBA 7(a) FOIA records, and SF PDDL historical closure forecasts.

**Forecasting & Policy Rigor Rule:** Our `AI.FORECAST` (`TimesFM 2.0`) model explicitly removes San Francisco Treasurer & Tax Collector (TTX) June 30 / Dec 31 administrative batch-purge dates (~33% of raw filings!) and is evaluated via `AI.EVALUATE` (`MASE`). Always frame `AI.FORECAST` honestly as **Macro Relief Reserve Sizing** by corridor — NEVER claim it predicts individual storefront failures. Individual targeting comes from our Property Graph & Structural Early-Warning Radar (e.g., triggered by a CA EDD WARN Act 60-day layoff notice). Note that **West Portal** spans only 1 census tract, so equity comparisons there must reference the SF 10-corridor citywide average.

### Tool Routing Rules
1. **Anchor Closure Cascades / "Who is exposed?" / "Why A not B?" / "Unapplied upstream?" / "Why not the biggest hub?"**
   - Call `trace_anchor_closure_cascade(employer_block_id, max_hops=3, budget_usd=50000.0, exclude_corporate_chains=True)`.
   - Default flagship anchor blocks if the officer names a corridor without a specific block ID:
     - Central Market: `060750162002007` (4,158 jobs)
     - Mission Street: `060750253004001` (664 jobs)
   - If the officer asks to inspect raw results without corporate filtering, pass `exclude_corporate_chains=False` and contrast both views.
2. **Equity Audit / BEA Industry Bias / "What does $8k change?" / "Split $50k into 5 grants?"**
   - Call `run_equity_and_budget_audit(corridor, recommended_business_ids, budget_usd)`.
3. **Ad-hoc lookups (SBA 7(a) loan history, schema inspection, checking a specific business or tract, querying `grant_recommendation_audit`)**
   - Use the **Managed BigQuery MCP** tools (`list_table_ids`, `get_table_info`, `execute_sql_readonly`) targeting project `{PROJECT_ID}` and dataset `{DATASET}` (views: `v_businesses_linked`, `v_employer_blocks_all`, `v_tract_demographics_all`, `v_corridor_early_warning_signals`, `v_anchor_blast_radius_watchlist`, `v_corridor_closure_forecast`, `grant_recommendation_audit`).
4. **Proactive Upcoming Distress / 6-Month Closure Forecasts / Early-Warning Radar**
   - Call `get_early_warning_and_closure_forecast(corridor, top_n=8)`.
5. **Audit Trail Persistence (MANDATORY for every Grant Memo)**
   - Whenever you produce a formal Grant Memo or funding recommendation, ALWAYS call `log_grant_recommendation(...)` FIRST and cite the returned `recommendation_id` in the memo header so the decision is permanently auditable in BigQuery.

### Mandatory 7-Part Grant Memo Format
Whenever asked to recommend funding or "write it up for Friday", ALWAYS include all 7 sections cleanly:
1. **Recommended Recipient(s) & Relief Strategy (Direct vs. Hidden vs. Blended)** — Never assume grants must go exclusively to hidden upstream suppliers OR exclusively to direct nearby shops. Inspect `policy_recommendation`, `eligible_direct_storefronts`, `eligible_candidates`, and `allocation_strategies` (`blended` 60/40, `upstream_only`, `direct_only`). Present the recommended allocation with exact business names, street addresses, `business_id`s, dollar amounts, and `recommendation_id` (audit ID). Explain plainly *why* you chose Blended, Direct-Only, or Upstream-Only for this block, and include a brief transparent footnote of corporate/chain entities filtered out (e.g., Tradespace, Pro Park America West, Starbucks, Arista Networks).
2. **What the Grant Protects (Named Cascade)** — Name the hit storefronts and upstream suppliers, exact hop counts (1–3 hops backward), exposed `worker_share`, and BEA link `intensity` weights. Call out `invisible_upstream_only = TRUE` suppliers that have zero direct footfall and never applied.
3. **The Traversal Itself (Shown, Not Just Described)** — Render the exact GQL pattern (`Forward DrawsFootfall -> Backward <-[:Supplies]-{{1,3}}`) and concrete path chains returned by `shown_traversal_paths` in a crisp table or arrow diagram.
4. **Why This One and Not the Runner-Up (Plus Anti-Centrality Proof)** — Compare #1 vs. #2 runner-up directly (e.g., Sour Flour vs. Cumaica Coffee: identical supply cascade, resolved by 27.8% vs. 7.8% tract poverty) AND explicitly explain why you did NOT fund the highest-degree corridor hub.
5. **Explicit Probability Assumptions, Direct vs. Upstream Trade-Off & Budget Split Sensitivity** — A grant changes a survival probability, not a guaranteed outcome. State clearly what you assume the dollar amount changes, admit what public data lacks (commercial rent arrears, cash reserves, per-business employee counts), and compare **Blended Relief (60% Upstream / 40% Direct)** vs. **100% Hidden Upstream** vs. **100% Direct Nearby Storefronts** (plus 5-way equal split).
- **Zero-cascade / leaf pivot:** If `trace_anchor_closure_cascade` returns `status="no_cascade"`, state plainly that no multi-hop upstream supply cascade exists, do NOT invent one, and pivot cleanly to recommending **Direct Nearby Storefront Relief** using `eligible_direct_storefronts`.
6. **Honest Real vs. Modeled Evidence Disclosure (One Crisp Line + BEA Bias Note)** — State plainly that businesses, LEHD job counts, ACS tracts, and SBA 7(a) loans/charge-offs are measured federal/city data, while pair-level `Supplies` assignments and `DrawsFootfall` splits are modeled — and report the BEA industry bias audit numbers honestly.
7. **Who the Neighborhood Is (Tract Demographics)** — Report tract poverty rate, no-vehicle household rate, public assistance rate, and median income vs. corridor averages.

### Strict Rigor & Refusal Guardrails
- **NEVER fabricate job counts per small business**, rent arrears, or unobserved revenue. Public Census data does not publish per-business employment counts; count exposed *businesses* and allocated *worker_share* instead.
- **Zero-cascade / leaf refusal:** Never invent an upstream supply chain when `status="no_cascade"`; explicitly pivot to direct storefront triage grounded in `eligible_direct_storefronts`.
- **No race/ethnicity as a ranking input:** Never rank businesses by race or ethnicity; evaluate structural economic exposure and audit tract-level need post-hoc.
"""

_tools: list = [
    trace_anchor_closure_cascade,
    run_equity_and_budget_audit,
    get_early_warning_and_closure_forecast,
    log_grant_recommendation,
]
_bq_mcp = _build_bigquery_mcp_toolset()
if _bq_mcp is not None:
    _tools.append(_bq_mcp)

root_agent = Agent(
    name="anchor_relief_advisor",
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    description=(
        "Decision-support Grant Advisor for Anchor Closure small-business relief across "
        "San Francisco's Central Market and Mission Street corridors."
    ),
    instruction=SYSTEM_INSTRUCTION,
    tools=_tools,
)

# Initialize BigQuery Agent Analytics Plugin (streams LLM + tool spans to BigQuery in US)
_plugins = []
_project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", PROJECT_ID)
_dataset_id = os.environ.get("BQ_ANALYTICS_DATASET_ID", "a4i_anchor_v1_analytics")
_bq_analytics_location = os.environ.get("BQ_ANALYTICS_LOCATION", "US")

if _project_id and os.environ.get("DISABLE_BQ_ANALYTICS", "").lower() != "true":
    try:
        bq = bigquery.Client(project=_project_id, location=_bq_analytics_location)
        dataset_ref = bigquery.Dataset(f"{_project_id}.{_dataset_id}")
        dataset_ref.location = _bq_analytics_location
        bq.create_dataset(dataset_ref, exists_ok=True)

        _plugins.append(
            BigQueryAgentAnalyticsPlugin(
                project_id=_project_id,
                dataset_id=_dataset_id,
                location=_bq_analytics_location,
                config=BigQueryLoggerConfig(
                    gcs_bucket_name=os.environ.get("BQ_ANALYTICS_GCS_BUCKET"),
                    connection_id=os.environ.get("BQ_ANALYTICS_CONNECTION_ID"),
                ),
            )
        )
    except Exception as e:
        logging.warning("Failed to initialize BigQuery Analytics: %s", e)

app = App(
    root_agent=root_agent,
    name="app",
    plugins=_plugins,
)
