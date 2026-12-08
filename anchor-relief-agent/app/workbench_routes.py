"""FastAPI routes for the City-Wide 10-Corridor SF Economic Resilience Control Tower,
Interactive SF GIS Map, and Grant Officer Relief Workbench.

Served alongside ADK Web (/dev-ui) and A2A (/a2a/app) inside the same Cloud Run container.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import uuid
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from google.cloud import bigquery
from google.genai import types
from pydantic import BaseModel

from app.tools import (
    BQ_LOCATION,
    DATASET,
    PROJECT_ID,
    get_early_warning_and_closure_forecast,
    trace_anchor_closure_cascade,
)

ANALYTICS_DATASET = os.environ.get("BQ_ANALYTICS_DATASET_ID", "a4i_anchor_v1_analytics")
STATIC_DIR = pathlib.Path(__file__).parent / "static"

router = APIRouter()


# Server-side RBAC Grant Approval Authority Policy (never trusted from client JS)
RBAC_POLICIES: dict[str, dict[str, Any]] = {
    "ANALYST": {
        "label": "Economic Analyst",
        "can_approve": False,
        "max_approval_usd": 0.0,
        "summary": "Read-only governance: can analyze cascades, forecasts, and draft Grant Memos, but cannot approve or override awards.",
    },
    "GRANT_OFFICER": {
        "label": "Grant Officer",
        "can_approve": True,
        "max_approval_usd": 25000.0,
        "summary": "Delegated award authority up to $25,000. Proposals above $25,000 require OEWD Director escalation.",
    },
    "DIRECTOR": {
        "label": "OEWD Director",
        "can_approve": True,
        "max_approval_usd": 250000.0,
        "summary": "Full municipal approval & override authority up to $250,000 emergency relief cap.",
    },
}


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class AuditStatusRequest(BaseModel):
    officer_status: str
    officer_notes: str = ""
    approved_amount_usd: float | None = None


_BQ_CLIENT: bigquery.Client | None = None


def _bq() -> bigquery.Client:
    global _BQ_CLIENT
    if _BQ_CLIENT is None:
        _BQ_CLIENT = bigquery.Client(project=PROJECT_ID, location=BQ_LOCATION)
    return _BQ_CLIENT


def _cfg(params: list[bigquery.ScalarQueryParameter] | None = None) -> bigquery.QueryJobConfig:
    return bigquery.QueryJobConfig(
        query_parameters=params or [],
        labels={"datacloud": "antigravity", "app": "anchor_relief_workbench"},
    )


def _confidence_label(grade: str | None, mase: float | None) -> str:
    if grade == "RELIABLE_TREND":
        return "High Confidence"
    if grade == "DIRECTIONAL_ONLY":
        return "Moderate (Directional)"
    if mase is not None and mase < 0.75:
        return "High Confidence"
    return "Low-Volume Signal"


@router.get("/workbench", response_class=HTMLResponse)
async def workbench_page() -> HTMLResponse:
    html_path = STATIC_DIR / "workbench.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Workbench UI not found.")
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@router.get("/api/workbench/citywide")
def get_citywide_overview() -> dict[str, Any]:
    """City-Wide SF Control Tower & GIS Map rollup across all 10 commercial corridors."""
    client = _bq()
    sql = f"""
    WITH biz AS (
      SELECT
        corridor,
        COUNT(*) AS businesses,
        COUNT(DISTINCT tract_id) AS tracts,
        ROUND(AVG(tract_poverty_rate) * 100, 1) AS avg_poverty_pct,
        SUM(sba_loan_count) AS sba_loans,
        COUNTIF(has_sba_charge_off) AS sba_charge_offs,
        COUNTIF(downstream_buyer_count > 0) AS suppliers_count,
        ROUND(AVG(latitude), 6) AS center_lat,
        ROUND(AVG(longitude), 6) AS center_lon,
        ST_ASGEOJSON(
          ST_BUFFER(
            ST_CONVEXHULL(ST_UNION_AGG(ST_GEOGPOINT(longitude, latitude))),
            145,
            8
          )
        ) AS corridor_geojson
      FROM `{PROJECT_ID}.{DATASET}.v_businesses_linked`
      GROUP BY corridor
    ),
    ew AS (
      SELECT
        corridor,
        COUNTIF(early_warning_tier = 'CRITICAL') AS critical_biz,
        COUNTIF(early_warning_tier = 'HIGH') AS high_biz,
        COUNTIF(early_warning_tier = 'EXCLUDED_CORP_CHAIN') AS excluded_corps,
        ROUND(MAX(CASE WHEN NOT is_corporate_or_chain THEN compound_distress_risk_score END), 1) AS max_risk_score
      FROM `{PROJECT_ID}.{DATASET}.v_corridor_early_warning_signals`
      GROUP BY corridor
    ),
    top_ew AS (
      SELECT
        corridor,
        name AS top_at_risk_shop,
        business_id AS top_at_risk_shop_id,
        ROUND(single_anchor_buyer_concentration * 100, 0) AS top_shop_conc_pct
      FROM `{PROJECT_ID}.{DATASET}.v_corridor_early_warning_signals`
      WHERE NOT is_corporate_or_chain
      QUALIFY ROW_NUMBER() OVER (PARTITION BY corridor ORDER BY compound_distress_risk_score DESC) = 1
    ),
    fc AS (
      SELECT
        corridor,
        ROUND(SUM(closures_value), 1) AS forecast_6m_closures
      FROM `{PROJECT_ID}.{DATASET}.v_corridor_closure_forecast`
      WHERE time_series_type = 'forecast'
      GROUP BY corridor
    ),
    bt AS (
      SELECT
        corridor,
        mase,
        mae,
        smape_pct,
        forecast_reliability_grade
      FROM `{PROJECT_ID}.{DATASET}.v_corridor_forecast_backtest`
    ),
    aud AS (
      SELECT
        corridor,
        COUNT(*) AS logged_memos,
        ROUND(SUM(budget_usd), 0) AS logged_budget_usd
      FROM `{PROJECT_ID}.{DATASET}.grant_recommendation_audit`
      GROUP BY corridor
    ),
    top_anc AS (
      SELECT
        corridor,
        corridor_block_id AS top_corridor_block_id,
        block_id AS top_block_id,
        jobs AS top_anchor_jobs,
        location_label AS top_location_label,
        lat AS top_anchor_lat,
        lon AS top_anchor_lon
      FROM `{PROJECT_ID}.{DATASET}.v_anchor_blast_radius_watchlist`
      QUALIFY ROW_NUMBER() OVER (
        PARTITION BY corridor
        ORDER BY (CASE WHEN direct_storefronts_at_risk >= 5 THEN 1 ELSE 0 END) DESC, jobs DESC
      ) = 1
    )
    SELECT
      b.corridor,
      b.businesses,
      b.tracts,
      b.suppliers_count,
      b.avg_poverty_pct,
      b.sba_loans,
      b.sba_charge_offs,
      b.center_lat,
      b.center_lon,
      b.corridor_geojson,
      COALESCE(e.critical_biz, 0) AS critical_biz,
      COALESCE(e.high_biz, 0) AS high_biz,
      COALESCE(e.excluded_corps, 0) AS excluded_corps,
      COALESCE(e.max_risk_score, 0.0) AS max_risk_score,
      te.top_at_risk_shop,
      te.top_at_risk_shop_id,
      te.top_shop_conc_pct,
      COALESCE(f.forecast_6m_closures, 0.0) AS forecast_6m_closures,
      bt.mase,
      bt.mae,
      bt.smape_pct,
      bt.forecast_reliability_grade,
      COALESCE(a.logged_memos, 0) AS logged_memos,
      COALESCE(a.logged_budget_usd, 0.0) AS logged_budget_usd,
      ta.top_corridor_block_id,
      ta.top_block_id,
      ta.top_anchor_jobs,
      ta.top_location_label,
      ta.top_anchor_lat,
      ta.top_anchor_lon
    FROM biz b
    LEFT JOIN ew e ON b.corridor = e.corridor
    LEFT JOIN top_ew te ON b.corridor = te.corridor
    LEFT JOIN fc f ON b.corridor = f.corridor
    LEFT JOIN bt ON b.corridor = bt.corridor
    LEFT JOIN aud a ON b.corridor = a.corridor
    LEFT JOIN top_anc ta ON b.corridor = ta.corridor
    ORDER BY (COALESCE(e.critical_biz, 0) * 2 + COALESCE(e.high_biz, 0)) DESC, b.businesses DESC
    """
    rows = []
    for r in client.query(sql, job_config=_cfg()).result():
        d = dict(r)
        raw_geo = d.pop("corridor_geojson", None)
        d["geojson"] = json.loads(raw_geo) if raw_geo else None
        d["confidence_label"] = _confidence_label(d.get("forecast_reliability_grade"), d.get("mase"))
        rows.append(d)

    totals = {
        "corridors": len(rows),
        "businesses": sum(int(r["businesses"]) for r in rows),
        "tracts": sum(int(r["tracts"]) for r in rows),
        "critical_biz": sum(int(r["critical_biz"]) for r in rows),
        "high_biz": sum(int(r["high_biz"]) for r in rows),
        "excluded_corps": sum(int(r["excluded_corps"]) for r in rows),
        "forecast_6m_closures": round(sum(float(r["forecast_6m_closures"]) for r in rows), 1),
        "sba_loans": sum(int(r["sba_loans"]) for r in rows),
        "sba_charge_offs": sum(int(r["sba_charge_offs"]) for r in rows),
        "logged_memos": sum(int(r["logged_memos"]) for r in rows),
    }
    return {"dataset": f"{PROJECT_ID}.{DATASET}", "totals": totals, "corridors": rows}


@router.get("/api/workbench/anchors")
def list_anchors(corridor: str = Query(default="Central Market")) -> dict[str, Any]:
    client = _bq()
    sql = f"""
    SELECT
      corridor_block_id,
      block_id,
      corridor,
      tract,
      jobs,
      direct_storefronts_at_risk,
      hop1_upstream_suppliers_at_risk,
      tract_poverty_pct,
      location_label,
      nearest_landmark_name,
      nearest_street_address,
      lat,
      lon
    FROM `{PROJECT_ID}.{DATASET}.v_anchor_blast_radius_watchlist`
    WHERE corridor = @corridor
    ORDER BY (CASE WHEN direct_storefronts_at_risk >= 5 THEN 1 ELSE 0 END) DESC, jobs DESC
    LIMIT 15
    """
    rows = [
        dict(r)
        for r in client.query(
            sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    ]
    return {"corridor": corridor, "anchors": rows}


@router.get("/api/workbench/cascade")
def get_cascade(
    block_id: str = Query(default="cm:060750162002007"),
    max_hops: int = Query(default=3, ge=1, le=3),
    budget_usd: float = Query(default=50000.0, ge=1000.0, le=250000.0),
    exclude_corp: bool = Query(default=True),
) -> dict[str, Any]:
    return trace_anchor_closure_cascade(
        employer_block_id=block_id,
        max_hops=max_hops,
        budget_usd=budget_usd,
        exclude_corporate_chains=exclude_corp,
    )


@router.post("/api/workbench/chat")
async def chat_with_agent(payload: ChatRequest, request: Request) -> dict[str, Any]:
    runner = getattr(request.app.state, "runner", None)
    app_name = getattr(request.app.state, "agent_app_name", "app")
    if runner is None:
        raise HTTPException(status_code=503, detail="ADK Runner not initialized.")

    user_id = "grant_officer_ui"
    session_id = payload.session_id or f"wb-{uuid.uuid4().hex[:10]}"

    existing = await runner.session_service.get_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )
    if existing is None:
        await runner.session_service.create_session(
            app_name=app_name, user_id=user_id, session_id=session_id
        )

    tools_called: list[str] = []
    text_chunks: list[str] = []
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(
            role="user", parts=[types.Part.from_text(text=payload.message)]
        ),
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                fc = getattr(part, "function_call", None)
                if fc and getattr(fc, "name", None):
                    tools_called.append(fc.name)
                txt = getattr(part, "text", None)
                if txt:
                    text_chunks.append(txt)

    return {
        "session_id": session_id,
        "tools_called": tools_called,
        "response": "".join(text_chunks).strip(),
    }


@router.post("/api/workbench/chat_stream")
async def chat_with_agent_stream(
    payload: ChatRequest,
    request: Request,
    x_officer_role: str = Header(default="GRANT_OFFICER", alias="X-Officer-Role"),
) -> StreamingResponse:
    """Server-Sent Events (SSE) chat endpoint.

    Streams immediate keepalive + live tool-execution progress events so Safari/Chrome/Cloud Run
    never abort long multi-tool Gemini reasoning turns with 'TypeError: Load failed'.
    """
    runner = getattr(request.app.state, "runner", None)
    app_name = getattr(request.app.state, "agent_app_name", "app")
    if runner is None:
        raise HTTPException(status_code=503, detail="ADK Runner not initialized.")

    user_id = "grant_officer_ui"
    session_id = payload.session_id or f"wb-{uuid.uuid4().hex[:10]}"
    role_key = (x_officer_role or "GRANT_OFFICER").upper().strip()
    policy = RBAC_POLICIES.get(role_key, RBAC_POLICIES["GRANT_OFFICER"])

    existing = await runner.session_service.get_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )
    if existing is None:
        await runner.session_service.create_session(
            app_name=app_name, user_id=user_id, session_id=session_id
        )

    friendly_tool_names = {
        "trace_anchor_closure_cascade": "Tracing 3-hop BigQuery supply-chain cascade (GQL)…",
        "run_equity_and_budget_audit": "Auditing neighborhood equity, BEA industry bias & budget splits…",
        "get_early_warning_and_closure_forecast": "Checking TimesFM 2.0 closure forecast & early-warning radar…",
        "log_grant_recommendation": "Saving immutable Tracking ID to BigQuery audit ledger…",
        "execute_sql_readonly": "Querying BigQuery live via Google Managed MCP…",
        "get_table_info": "Reading BigQuery semantic table metadata via Managed MCP…",
        "list_table_ids": "Listing isolated a4i_anchor_v1 tables via Managed MCP…",
    }

    async def event_generator():
        role_label = policy["label"]
        init_payload = {
            "type": "status",
            "session_id": session_id,
            "text": f"Connected as {role_label} · Starting analysis…",
        }
        yield f"data: {json.dumps(init_payload)}\n\n"
        tools_called: list[str] = []
        text_chunks: list[str] = []
        queue: asyncio.Queue[str | None] = asyncio.Queue()

        async def _run_agent():
            try:
                async for event in runner.run_async(
                    user_id=user_id,
                    session_id=session_id,
                    new_message=types.Content(
                        role="user", parts=[types.Part.from_text(text=payload.message)]
                    ),
                ):
                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            fc = getattr(part, "function_call", None)
                            if fc and getattr(fc, "name", None):
                                tools_called.append(fc.name)
                                label = friendly_tool_names.get(fc.name, f"Running {fc.name}…")
                                await queue.put(
                                    f"data: {json.dumps({'type': 'tool', 'name': fc.name, 'text': label})}\n\n"
                                )
                            txt = getattr(part, "text", None)
                            if txt:
                                text_chunks.append(txt)
                await queue.put(
                    f"data: {json.dumps({'type': 'final', 'session_id': session_id, 'tools_called': tools_called, 'response': ''.join(text_chunks).strip()})}\n\n"
                )
            except Exception as exc:
                await queue.put(
                    f"data: {json.dumps({'type': 'error', 'detail': str(exc)})}\n\n"
                )
            finally:
                await queue.put(None)

        task = asyncio.create_task(_run_agent())
        try:
            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=6.0)
                except asyncio.TimeoutError:
                    # Periodic heartbeat keeps Safari & Cloud Run proxies alive
                    yield ": keepalive\n\n"
                    continue
                if item is None:
                    break
                yield item
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/api/workbench/rbac")
def get_rbac_policies() -> dict[str, Any]:
    """Return server-authoritative RBAC role matrix, allowed actions, and dollar thresholds."""
    return {
        "policies": [
            {
                "role_key": k,
                "label": v["label"],
                "can_approve": v["can_approve"],
                "max_approval_usd": v["max_approval_usd"],
                "summary": v["summary"],
                "allowed_actions": (
                    ["View SF Map & Control Tower", "Run GQL Cascades", "Query SBA via MCP", "Draft Proposed Grant Memos"]
                    if not v["can_approve"]
                    else (
                        ["All Analyst actions", "Approve or Override awards ≤ $25,000", "Flag >$25k awards for Director escalation"]
                        if v["max_approval_usd"] <= 25000
                        else ["All Grant Officer actions", "Approve or Override awards up to $250,000", "Adjust final award amounts & record audit rationale"]
                    )
                ),
            }
            for k, v in RBAC_POLICIES.items()
        ]
    }


@router.post("/api/workbench/rbac/simulate")
def simulate_rbac_check(
    amount_usd: float = Query(..., ge=1.0, le=500000.0),
    action: str = Query(default="APPROVED"),
    x_officer_role: str = Header(default="ANALYST", alias="X-Officer-Role"),
) -> dict[str, Any]:
    """Live policy simulator so judges can test server-side RBAC without modifying real audit rows."""
    role_key = (x_officer_role or "ANALYST").upper().strip()
    policy = RBAC_POLICIES.get(role_key)
    if not policy:
        raise HTTPException(status_code=403, detail=f"Unknown role '{x_officer_role}'.")
    if not policy["can_approve"]:
        raise HTTPException(
            status_code=403,
            detail=f"RBAC Denied ({policy['label']}): Read-only role cannot {action.lower()} grants.",
        )
    if amount_usd > 250000.0:
        raise HTTPException(status_code=400, detail=f"Exceeds hard municipal emergency cap ($250,000).")
    if amount_usd > float(policy["max_approval_usd"]):
        raise HTTPException(
            status_code=403,
            detail=f"RBAC Limit Exceeded ({policy['label']}): Max approval is ${policy['max_approval_usd']:,.0f}. Requested ${amount_usd:,.0f} requires OEWD Director sign-off.",
        )
    return {
        "allowed": True,
        "role": role_key,
        "label": policy["label"],
        "amount_usd": amount_usd,
        "message": f"Authorized: {policy['label']} may {action.lower()} ${amount_usd:,.0f} (limit ${policy['max_approval_usd']:,.0f}).",
    }


@router.get("/api/workbench/dashboard")
def get_dashboard(corridor: str = Query(default="Central Market")) -> dict[str, Any]:
    client = _bq()
    ew = get_early_warning_and_closure_forecast(corridor=corridor, top_n=12)

    # Enrich early-warning watchlist with nearest-landmark hub label
    label_map_sql = f"""
    SELECT block_id, location_label
    FROM `{PROJECT_ID}.{DATASET}.v_anchor_blast_radius_watchlist`
    WHERE corridor = @corridor
    """
    label_map = {
        r["block_id"]: r["location_label"]
        for r in client.query(
            label_map_sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    }
    for w in ew["structural_early_warning_watchlist"]:
        w["worst_anchor_label"] = label_map.get(w.get("worst_anchor_block_id"), w.get("worst_anchor_block_id") or "Nearby Hub")

    chart_sql = f"""
    SELECT
      CAST(month_date AS STRING) AS month_date,
      time_series_type,
      closures_value,
      lower_bound,
      upper_bound
    FROM `{PROJECT_ID}.{DATASET}.v_corridor_closure_forecast`
    WHERE corridor = @corridor
      AND month_date >= DATE '2025-01-01'
    ORDER BY month_date ASC
    """
    chart_rows = [
        dict(r)
        for r in client.query(
            chart_sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    ]

    backtest_sql = f"""
    SELECT corridor, mae, rmse, smape_pct, mase, forecast_reliability_grade
    FROM `{PROJECT_ID}.{DATASET}.v_corridor_forecast_backtest`
    WHERE corridor = @corridor
    """
    bt_rows = list(
        client.query(
            backtest_sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    )
    backtest = dict(bt_rows[0]) if bt_rows else {}
    if backtest:
        backtest["confidence_label"] = _confidence_label(
            backtest.get("forecast_reliability_grade"), backtest.get("mase")
        )

    purge_sql = f"""
    SELECT
      SUM(closures_raw) AS total_raw,
      SUM(ttx_purge_day_closures) AS ttx_purged,
      ROUND(SAFE_DIVIDE(SUM(ttx_purge_day_closures), NULLIF(SUM(closures_raw), 0)) * 100, 1) AS purged_pct
    FROM `{PROJECT_ID}.{DATASET}.sf_corridor_closures_monthly`
    WHERE corridor = @corridor
    """
    purge_rows = list(
        client.query(
            purge_sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    )
    purge_stats = dict(purge_rows[0]) if purge_rows else {}

    tier_sql = f"""
    SELECT early_warning_tier, COUNT(*) AS cnt
    FROM `{PROJECT_ID}.{DATASET}.v_corridor_early_warning_signals`
    WHERE corridor = @corridor
    GROUP BY 1
    """
    tier_counts = {
        r["early_warning_tier"]: int(r["cnt"])
        for r in client.query(
            tier_sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    }

    anchors_sql = f"""
    SELECT
      corridor_block_id,
      block_id,
      tract,
      jobs,
      direct_storefronts_at_risk,
      hop1_upstream_suppliers_at_risk,
      tract_poverty_pct,
      location_label,
      nearest_landmark_name,
      nearest_street_address
    FROM `{PROJECT_ID}.{DATASET}.v_anchor_blast_radius_watchlist`
    WHERE corridor = @corridor
    ORDER BY (CASE WHEN direct_storefronts_at_risk >= 5 THEN 1 ELSE 0 END) DESC, jobs DESC
    LIMIT 6
    """
    top_anchors = [
        dict(r)
        for r in client.query(
            anchors_sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("corridor", "STRING", corridor)]),
        ).result()
    ]

    audit_sql = f"""
    SELECT
      recommendation_id,
      FORMAT_TIMESTAMP('%Y-%m-%d %H:%M UTC', created_at) AS created_at_utc,
      corridor,
      anchor_block_id,
      budget_usd,
      split_strategy,
      recommended_businesses_json,
      runner_up_name,
      filtered_out_corps_json,
      bea_bias_summary,
      avg_tract_poverty_pct,
      officer_status,
      officer_notes,
      approved_by_role,
      approved_amount_usd
    FROM `{PROJECT_ID}.{DATASET}.grant_recommendation_audit`
    ORDER BY created_at DESC
    LIMIT 15
    """
    audit_rows = [dict(r) for r in client.query(audit_sql, job_config=_cfg()).result()]

    telemetry: dict[str, Any] = {
        "dataset": f"{PROJECT_ID}.{ANALYTICS_DATASET}",
        "total_events": 0,
        "event_breakdown": [],
    }
    try:
        tel_sql = f"""
        SELECT event_type, COUNT(*) AS cnt
        FROM `{PROJECT_ID}.{ANALYTICS_DATASET}.agent_events`
        GROUP BY 1
        ORDER BY cnt DESC
        LIMIT 12
        """
        tel_rows = [dict(r) for r in client.query(tel_sql, job_config=_cfg()).result()]
        telemetry["total_events"] = sum(int(r["cnt"]) for r in tel_rows)
        telemetry["event_breakdown"] = tel_rows
    except Exception as exc:
        telemetry["note"] = f"Analytics stream initializing ({exc})"

    return {
        "corridor": corridor,
        "dataset": f"{PROJECT_ID}.{DATASET}",
        "forecast_series": chart_rows,
        "forecast_backtest": backtest,
        "ttx_purge_stats": purge_stats,
        "tier_counts": tier_counts,
        "early_warning_watchlist": ew["structural_early_warning_watchlist"],
        "accelerating_naics_churn": ew["accelerating_naics_churn"],
        "top_anchors": top_anchors,
        "audit_ledger": audit_rows,
        "agent_telemetry": telemetry,
    }


@router.post("/api/workbench/audit/{recommendation_id}/status")
def update_audit_status(
    recommendation_id: str,
    payload: AuditStatusRequest,
    x_officer_role: str = Header(default="ANALYST", alias="X-Officer-Role"),
) -> dict[str, Any]:
    """Server-enforced RBAC + Grant Approval Amount Limit check persisted to BigQuery."""
    role_key = (x_officer_role or "ANALYST").upper().strip()
    policy = RBAC_POLICIES.get(role_key)
    if policy is None:
        raise HTTPException(
            status_code=403,
            detail=f"RBAC Denied: Unknown role '{x_officer_role}'. Valid roles: ANALYST, GRANT_OFFICER, DIRECTOR.",
        )

    allowed = {"PROPOSED", "APPROVED", "OVERRIDDEN"}
    status_upper = payload.officer_status.upper().strip()
    if status_upper not in allowed:
        raise HTTPException(status_code=400, detail=f"officer_status must be one of {sorted(allowed)}")

    if not policy["can_approve"]:
        raise HTTPException(
            status_code=403,
            detail=(
                f"RBAC Denied ({policy['label']}): Read-only governance role cannot {status_upper.lower()} grants. "
                "Switch to Grant Officer (<= $25,000) or OEWD Director (<= $250,000)."
            ),
        )

    client = _bq()
    # Authoritative server-side lookup of the logged proposal's budget_usd
    lookup_sql = f"""
    SELECT recommendation_id, budget_usd, corridor
    FROM `{PROJECT_ID}.{DATASET}.grant_recommendation_audit`
    WHERE recommendation_id = @rec_id
    LIMIT 1
    """
    existing_rows = list(
        client.query(
            lookup_sql,
            job_config=_cfg([bigquery.ScalarQueryParameter("rec_id", "STRING", recommendation_id)]),
        ).result()
    )
    if not existing_rows:
        raise HTTPException(status_code=404, detail=f"Audit record '{recommendation_id}' not found.")

    proposed_budget = float(existing_rows[0]["budget_usd"] or 0.0)
    final_amount = (
        float(payload.approved_amount_usd)
        if payload.approved_amount_usd is not None
        else proposed_budget
    )

    if final_amount <= 0 or final_amount > 250000.0:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid grant amount (${final_amount:,.2f}). Must be between $1 and $250,000.",
        )

    max_allowed = float(policy["max_approval_usd"])
    if final_amount > max_allowed:
        raise HTTPException(
            status_code=403,
            detail=(
                f"RBAC Limit Exceeded ({policy['label']}): Maximum delegated approval is ${max_allowed:,.0f}. "
                f"Requested ${final_amount:,.0f} requires OEWD Director sign-off (or cap approved amount <= ${max_allowed:,.0f})."
            ),
        )

    notes_clean = (payload.officer_notes or "").strip()
    if status_upper == "OVERRIDDEN" and len(notes_clean) < 5:
        raise HTTPException(
            status_code=400,
            detail="Governance Rule: Overriding an AI recommendation requires a brief written rationale.",
        )

    update_sql = f"""
    UPDATE `{PROJECT_ID}.{DATASET}.grant_recommendation_audit`
    SET officer_status = @status,
        officer_notes = @notes,
        approved_by_role = @role,
        approved_amount_usd = @amount
    WHERE recommendation_id = @rec_id
    """
    client.query(
        update_sql,
        job_config=_cfg(
            [
                bigquery.ScalarQueryParameter("status", "STRING", status_upper),
                bigquery.ScalarQueryParameter("notes", "STRING", notes_clean[:500]),
                bigquery.ScalarQueryParameter("role", "STRING", role_key),
                bigquery.ScalarQueryParameter("amount", "FLOAT64", final_amount),
                bigquery.ScalarQueryParameter("rec_id", "STRING", recommendation_id),
            ]
        ),
    ).result()
    return {
        "status": "updated",
        "recommendation_id": recommendation_id,
        "officer_status": status_upper,
        "approved_by_role": role_key,
        "approved_amount_usd": final_amount,
        "policy_limit_usd": max_allowed,
    }
