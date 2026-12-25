"""CloudEagle AI-Generated Integration Builder — 6-Screen Enterprise Streamlit UI."""

from __future__ import annotations

import io
import os
import zipfile
from typing import Optional

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.code_generator import generate_integration_bundle, regenerate_failed_component
from src.code_validator import validate_integration_bundle
from src.deployment_manager import DeploymentManager
from src.doc_processor import (
    ingest_documentation,
    sanitize_documentation_text,
    validate_doc_url,
)
from src.sandbox_runner import build_reference_calendly_bundle, run_sandbox_tests
from src.schemas import (
    APISpecification,
    GeneratedIntegrationBundle,
    SandboxReport,
    ValidationReport,
)
from src.spec_extractor import extract_api_spec, spec_from_verified_calendly

load_dotenv()

OFFICIAL_CALENDLY_DOCS_URL = (
    "https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer"
)
CORE_ENDPOINT_IDS = (
    "get_current_user",
    "list_organization_memberships",
    "list_scheduled_events",
    "list_event_types",
)
ACTOR_NAME = "Shlok Gupta"
ACTOR_ROLE = "IT / SaaS Admin"

SCREEN_TITLES = {
    1: "1. Integration Dashboard",
    2: "2. Connect Application",
    3: "3. AI Doc Analysis",
    4: "4. Generated Code",
    5: "5. Sandbox & Security",
    6: "6. Approve & Deploy",
}

WIZARD_STEPS = [
    (2, "Connect Docs"),
    (3, "AI Analysis"),
    (4, "Generated Code"),
    (5, "Sandbox & Security"),
    (6, "Approve & Deploy"),
]

st.set_page_config(
    page_title="CloudEagle AI Integration Builder",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
div[data-testid="stMainBlockContainer"],
.block-container {
    padding-top: 4.5rem !important;
    padding-bottom: 2.5rem;
    max-width: 1320px;
}
div[data-testid="stMainBlockContainer"] h1 {
    margin-top: 0;
    padding-top: 0;
}
.ce-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 1.15rem 1.25rem;
    margin-bottom: 1rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.ce-kpi-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 1rem 1.15rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.ce-kpi-label {
    font-size: 0.78rem;
    font-weight: 600;
    color: #64748B;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    margin-bottom: 0.25rem;
}
.ce-kpi-value {
    font-size: 1.55rem;
    font-weight: 700;
    color: #0F172A;
    line-height: 1.2;
}
.ce-kpi-sub {
    font-size: 0.78rem;
    color: #64748B;
    margin-top: 0.2rem;
}
.ce-pill {
    display: inline-block;
    padding: 0.2rem 0.62rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    line-height: 1.3;
    margin-right: 0.35rem;
    margin-bottom: 0.2rem;
}
.ce-pill-pass {
    background: #DCFCE7;
    color: #15803D;
}
.ce-pill-warn {
    background: #FEF3C7;
    color: #B45309;
}
.ce-pill-fail {
    background: #FEE2E2;
    color: #B91C1C;
}
.ce-pill-info {
    background: #DBEAFE;
    color: #1D4ED8;
}
.ce-pill-neutral {
    background: #F1F5F9;
    color: #475569;
}
.ce-trust-banner {
    background: #EFF6FF;
    border: 1px solid #BFDBFE;
    border-radius: 10px;
    padding: 0.85rem 1.1rem;
    color: #1E3A8A;
    font-size: 0.88rem;
    font-weight: 500;
    margin-top: 0.75rem;
}
.ce-amber-box {
    background: #FFFBEB;
    border: 1px solid #FDE68A;
    border-radius: 10px;
    padding: 0.9rem 1rem;
    color: #92400E;
    font-size: 0.88rem;
    margin-bottom: 0.75rem;
}
.ce-stepper {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 0.7rem 1rem;
    margin-top: 0.5rem;
    margin-bottom: 1.25rem;
    overflow: visible;
    flex-wrap: wrap;
}
.ce-step {
    font-size: 0.82rem;
    font-weight: 600;
    padding: 0.3rem 0.72rem;
    border-radius: 999px;
}
.ce-step-current {
    background: #2563EB;
    color: #FFFFFF;
}
.ce-step-done {
    background: #DCFCE7;
    color: #15803D;
}
.ce-step-locked {
    background: #F1F5F9;
    color: #64748B;
}
.ce-step-arrow {
    color: #94A3B8;
    font-weight: 700;
    font-size: 0.85rem;
}
.ce-brand {
    font-size: 1.25rem;
    font-weight: 800;
    color: #0F172A;
    margin-bottom: 0.05rem;
}
.ce-brand-sub {
    font-size: 0.82rem;
    color: #2563EB;
    font-weight: 600;
    margin-bottom: 0.9rem;
}
.ce-user-card {
    background: #F1F5F9;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.65rem 0.8rem;
    margin-top: 1rem;
    font-size: 0.82rem;
}
.ce-module-summary {
    background: #F8FAFC;
    border-left: 4px solid #2563EB;
    border-radius: 6px;
    padding: 0.7rem 0.95rem;
    margin-bottom: 0.8rem;
    font-size: 0.92rem;
    color: #1E293B;
}
.ce-summary-tile {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.7rem 0.9rem;
    height: 100%;
}
.ce-summary-label {
    font-size: 0.72rem;
    font-weight: 700;
    color: #64748B;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}
.ce-summary-value {
    font-size: 0.9rem;
    font-weight: 600;
    color: #0F172A;
    margin-top: 0.2rem;
    word-break: break-word;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _active_model_names() -> tuple[str, str]:
    extraction = os.getenv("GEMINI_EXTRACTION_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    codegen = os.getenv("GEMINI_CODEGEN_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    return extraction, codegen


def _init_session_state() -> None:
    defaults = {
        "active_screen": 1,
        "ingested_doc": None,
        "api_spec": None,
        "selected_endpoint_ids": [],
        "generated_bundle": None,
        "clean_bundle_backup": None,
        "validation_report": None,
        "sandbox_report": None,
        "deployment_manager": DeploymentManager(),
        "use_live_gemini": True,
        "doc_url_input": OFFICIAL_CALENDLY_DOCS_URL,
        "pasted_doc_input": "",
        "app_name_input": "Calendly",
        "search_query": "",
        "status_filter": "All",
        "last_deploy_snapshot": None,
        "simulated_tamper_active": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _reset_session() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    _init_session_state()


def _is_screen_unlocked(screen_num: int) -> bool:
    api_spec: Optional[APISpecification] = st.session_state.api_spec
    bundle: Optional[GeneratedIntegrationBundle] = st.session_state.generated_bundle
    val_report: Optional[ValidationReport] = st.session_state.validation_report
    sbx_report: Optional[SandboxReport] = st.session_state.sandbox_report

    if screen_num in (1, 2):
        return True
    if screen_num == 3:
        return api_spec is not None
    if screen_num in (4, 5):
        return bundle is not None
    if screen_num == 6:
        return bool(val_report and val_report.passed and sbx_report and sbx_report.passed)
    return False


def _is_step_completed(screen_num: int) -> bool:
    dm: DeploymentManager = st.session_state.deployment_manager
    if screen_num == 2:
        return st.session_state.api_spec is not None
    if screen_num == 3:
        return st.session_state.generated_bundle is not None
    if screen_num == 4:
        return st.session_state.validation_report is not None and st.session_state.active_screen >= 5
    if screen_num == 5:
        return bool(
            st.session_state.validation_report
            and st.session_state.validation_report.passed
            and st.session_state.sandbox_report
            and st.session_state.sandbox_report.passed
        )
    if screen_num == 6:
        return dm.status == "Deployed [SIMULATED]"
    return False


def _go_to(screen_num: int) -> None:
    st.session_state.active_screen = screen_num
    st.rerun()


def _build_bundle_zip_bytes(
    bundle: GeneratedIntegrationBundle,
    spec: Optional[APISpecification],
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for mod in bundle.as_ordered_modules():
            zf.writestr(f"{mod.key}.py", mod.code)
        deps = bundle.dependencies or ["requests"]
        zf.writestr("requirements.txt", "\n".join(deps) + "\n")
        if spec is not None:
            zf.writestr("api_spec.json", spec.model_dump_json(indent=2))
    return buf.getvalue()


def _status_pill(text: str, kind: str = "neutral") -> str:
    return f'<span class="ce-pill ce-pill-{kind}">{text}</span>'


def _render_sidebar() -> None:
    dm: DeploymentManager = st.session_state.deployment_manager
    extraction_model, codegen_model = _active_model_names()

    with st.sidebar:
        st.markdown('<div class="ce-brand">CloudEagle</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="ce-brand-sub">AI Integration Builder</div>',
            unsafe_allow_html=True,
        )
        st.divider()

        for num, label in SCREEN_TITLES.items():
            unlocked = _is_screen_unlocked(num)
            is_active = st.session_state.active_screen == num
            prefix = "" if unlocked else "🔒 "
            btn_type = "primary" if is_active else "secondary"
            if st.button(
                f"{prefix}{label}",
                key=f"nav_btn_{num}",
                type=btn_type,
                width="stretch",
                disabled=not unlocked and not is_active,
            ):
                _go_to(num)

        st.divider()
        st.session_state.use_live_gemini = st.toggle(
            "Live Gemini API Mode",
            value=st.session_state.use_live_gemini,
            help=(
                "When enabled, uses configured Gemini models for spec extraction and code generation. "
                "Toggle off to use offline verified Calendly preset and reference connector."
            ),
        )
        mode_badge = (
            _status_pill("Live AI Enabled", "info")
            if st.session_state.use_live_gemini
            else _status_pill("Offline Demo Mode", "warn")
        )
        st.markdown(mode_badge, unsafe_allow_html=True)
        st.caption(f"Extraction: `{extraction_model}`\n\nCodegen: `{codegen_model}`")

        st.metric("Audit Events", len(dm.audit_log))
        if st.button("Reset Demo Session", key="reset_demo_btn", width="stretch"):
            _reset_session()
            st.rerun()

        st.markdown(
            f"""
            <div class="ce-user-card">
                <strong>{ACTOR_NAME}</strong><br/>
                <span style="color:#64748B;">{ACTOR_ROLE}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_wizard_stepper() -> None:
    active = st.session_state.active_screen
    if active == 1:
        return

    parts: list[str] = []
    for idx, (num, title) in enumerate(WIZARD_STEPS):
        if num == active:
            cls = "ce-step ce-step-current"
            prefix = f"{idx + 1}. "
        elif _is_step_completed(num):
            cls = "ce-step ce-step-done"
            prefix = "✓ "
        elif _is_screen_unlocked(num):
            cls = "ce-step ce-step-locked"
            prefix = f"{idx + 1}. "
        else:
            cls = "ce-step ce-step-locked"
            prefix = "🔒 "
        parts.append(f'<span class="{cls}">{prefix}{title}</span>')
        if idx < len(WIZARD_STEPS) - 1:
            parts.append('<span class="ce-step-arrow">→</span>')

    st.markdown(f'<div class="ce-stepper">{"".join(parts)}</div>', unsafe_allow_html=True)


def _render_screen_1_dashboard() -> None:
    dm: DeploymentManager = st.session_state.deployment_manager
    sbx_report: Optional[SandboxReport] = st.session_state.sandbox_report
    val_report: Optional[ValidationReport] = st.session_state.validation_report

    head_left, head_right = st.columns([3.2, 1.3], vertical_alignment="center")
    with head_left:
        st.title("AI Integration Builder")
        st.caption(
            "Generate, security-scan, sandbox-test, and govern read-only SaaS connectors in minutes."
        )
    with head_right:
        if st.button("+ Build New Integration", type="primary", width="stretch"):
            _go_to(2)

    connected_count = 1 + (1 if dm.status == "Deployed [SIMULATED]" else 0)
    if sbx_report is not None and sbx_report.results:
        passed_n = sum(1 for r in sbx_report.results if r.passed)
        pass_rate_val = f"{round((passed_n / len(sbx_report.results)) * 100)}%"
        pass_rate_sub = f"{passed_n}/{len(sbx_report.results)} sandbox checks"
    else:
        pass_rate_val = "100%"
        pass_rate_sub = "Baseline target (not yet run)"

    security_alerts = (
        0
        if (val_report is None or val_report.passed)
        else sum(1 for c in val_report.checks if not c.passed and c.severity == "critical")
    )

    k1, k2, k3, k4 = st.columns(4)
    kpi_items = [
        (k1, "Connected SaaS Apps", str(connected_count), "Active read-only connectors"),
        (k2, "Avg. Time to Integrate", "11 mins", "Down from 2–4 weeks manual"),
        (k3, "Sandbox Pass Rate", pass_rate_val, pass_rate_sub),
        (k4, "Active Security Alerts", str(security_alerts), "AST + read-only gate"),
    ]
    for col, label, val, sub in kpi_items:
        with col:
            st.markdown(
                f"""
                <div class="ce-kpi-card">
                    <div class="ce-kpi-label">{label}</div>
                    <div class="ce-kpi-value">{val}</div>
                    <div class="ce-kpi-sub">{sub}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)

    f1, f2 = st.columns([2, 2], vertical_alignment="center")
    with f1:
        st.session_state.search_query = st.text_input(
            "Search integrations",
            value=st.session_state.search_query,
            placeholder="Search by app name or scope...",
            label_visibility="collapsed",
        )
    with f2:
        st.session_state.status_filter = st.radio(
            "Status filter",
            options=["All", "Active", "Draft / In Progress", "Rolled Back"],
            horizontal=True,
            index=["All", "Active", "Draft / In Progress", "Rolled Back"].index(
                st.session_state.status_filter
            ),
            label_visibility="collapsed",
        )

    def _matches_filter(row_status: str, active_filter: str) -> bool:
        if active_filter == "All":
            return True
        lowered = row_status.lower()
        if active_filter == "Active":
            return "deployed" in lowered or "active" in lowered
        if active_filter == "Draft / In Progress":
            return "draft" in lowered or "sandbox verified" in lowered
        if active_filter == "Rolled Back":
            return "rolled back" in lowered
        return True

    if dm.status == "Deployed [SIMULATED]":
        calendly_target = 6
        calendly_action_label = "Inspect / Rollback"
    elif st.session_state.generated_bundle is not None:
        calendly_target = 5
        calendly_action_label = "Resume Sandbox"
    elif st.session_state.api_spec is not None:
        calendly_target = 3
        calendly_action_label = "Resume Analysis"
    else:
        calendly_target = 2
        calendly_action_label = "Start Build"

    rows = [
        {
            "app": "Calendly",
            "version": dm.version,
            "mode": "Read-Only (GET)",
            "status": dm.status,
            "last_sync": dm.deployed_at[:19].replace("T", " ") + " UTC"
            if dm.deployed_at
            else "Not deployed yet",
            "is_live_row": True,
        },
        {
            "app": "Linear — Active [Sample]",
            "version": "v1.2.0",
            "mode": "Read-Only (GET)",
            "status": "Active [Sample]",
            "last_sync": "2026-12-25 08:00 UTC",
            "is_live_row": False,
        },
        {
            "app": "Notion — Rolled Back [Sample]",
            "version": "v0.9.1",
            "mode": "Read-Only (GET)",
            "status": "Rolled Back [Sample]",
            "last_sync": "2026-12-20 16:15 UTC",
            "is_live_row": False,
        },
    ]

    query = st.session_state.search_query.strip().lower()
    filtered_rows = [
        r
        for r in rows
        if _matches_filter(r["status"], st.session_state.status_filter)
        and (not query or query in r["app"].lower() or query in r["status"].lower())
    ]

    st.subheader("Integrations Portfolio")
    if not filtered_rows:
        st.info("No integrations match the selected search and status filter.")
    else:
        header_cols = st.columns([2.5, 0.9, 1.4, 1.8, 1.7, 1.4])
        for col, h in zip(header_cols, ["Application", "Version", "Access", "Status", "Last Sync", "Action"]):
            col.markdown(f"**{h}**")
        st.markdown(
            '<hr style="margin: 0.35rem 0 0.6rem 0; border: 0; border-top: 1px solid #E2E8F0;">',
            unsafe_allow_html=True,
        )
        for row in filtered_rows:
            c1, c2, c3, c4, c5, c6 = st.columns([2.5, 0.9, 1.4, 1.8, 1.7, 1.4], vertical_alignment="center")
            c1.write(f"**{row['app']}**")
            c2.write(row["version"])
            c3.write(row["mode"])
            st_lower = row["status"].lower()
            pill_kind = (
                "pass"
                if "deployed" in st_lower or "active" in st_lower
                else ("fail" if "rolled back" in st_lower else "warn")
            )
            c4.markdown(_status_pill(row["status"], pill_kind), unsafe_allow_html=True)
            c5.write(row["last_sync"])
            if row["is_live_row"]:
                if c6.button(calendly_action_label, key="dash_calendly_action", width="stretch"):
                    _go_to(calendly_target)
            else:
                c6.caption("Sample row")

    st.markdown(
        """
        <div class="ce-trust-banner">
            🛡️ <strong>3-Layer Security Safeguard:</strong>
            Zero-Code Execution on Host &nbsp;•&nbsp; Mandatory Mock Sandbox &nbsp;•&nbsp; Human Approval Gate
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_screen_2_connect() -> None:
    dm: DeploymentManager = st.session_state.deployment_manager
    st.header("Connect Application & Ingest API Docs")
    st.caption(
        "Provide official API documentation so CloudEagle can extract a grounded, read-only specification."
    )

    left, right = st.columns([1.85, 1.0], gap="large")

    with left:
        with st.container(border=True):
            app_name = st.text_input(
                "Application Name",
                value=st.session_state.app_name_input,
                placeholder="e.g. Calendly",
            )
            st.session_state.app_name_input = app_name

            input_mode_label = st.radio(
                "Documentation Input Mode",
                options=[
                    "Documentation URL",
                    "Paste OpenAPI / Doc Text",
                    "Verified Calendly v2 Preset",
                ],
                horizontal=True,
            )

            mode_map = {
                "Documentation URL": "url",
                "Paste OpenAPI / Doc Text": "pasted_text",
                "Verified Calendly v2 Preset": "verified_preset",
            }
            mode = mode_map[input_mode_label]

            url_error: Optional[str] = None
            injection_warnings: list[str] = []

            if mode == "url":
                u_col, btn_col = st.columns([3.0, 1.6], vertical_alignment="bottom")
                with btn_col:
                    if st.button("Load Official Calendly API Docs", width="stretch"):
                        st.session_state.doc_url_input = OFFICIAL_CALENDLY_DOCS_URL
                        st.session_state.app_name_input = "Calendly"
                        st.rerun()
                with u_col:
                    url_val = st.text_input(
                        "HTTPS Documentation URL",
                        value=st.session_state.doc_url_input,
                        placeholder="https://developer.example.com/api-docs",
                    )
                    st.session_state.doc_url_input = url_val

                if url_val.strip():
                    ok, reason = validate_doc_url(url_val)
                    if not ok:
                        url_error = reason
                        st.error(f"URL validation failed: {reason}")
                    else:
                        st.success("Valid public HTTPS URL.")

            elif mode == "pasted_text":
                pasted = st.text_area(
                    "Paste API / OpenAPI Documentation Text",
                    value=st.session_state.pasted_doc_input,
                    height=180,
                    placeholder="Paste OpenAPI YAML/JSON or endpoint documentation...",
                )
                st.session_state.pasted_doc_input = pasted
                if pasted.strip():
                    _, injection_warnings = sanitize_documentation_text(pasted)
                    if injection_warnings:
                        st.markdown(
                            "<div class='ce-amber-box'><strong>⚠️ Prompt-Injection Protection Triggered:</strong><br/>"
                            + "<br/>".join(f"• {w}" for w in injection_warnings)
                            + "<br/><em>Those lines will be redacted before AI analysis.</em></div>",
                            unsafe_allow_html=True,
                        )
            else:
                st.info(
                    "Uses the verified offline specification in `specs/calendly_v2_spec.json` "
                    "(5 documented GET endpoints, 6 forbidden endpoints explicitly blocked)."
                )

            st.markdown("**Read-Only MVP Objectives**")
            st.markdown(
                _status_pill("User Roster Sync ✓", "pass")
                + _status_pill("Usage & Activity Insights ✓", "pass")
                + _status_pill("Write / Delete Actions: Disabled in MVP", "neutral"),
                unsafe_allow_html=True,
            )

            st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
            b1, b2 = st.columns([1, 2.2])
            with b1:
                if st.button("← Back to Dashboard", width="stretch"):
                    _go_to(1)
            with b2:
                if st.button(
                    "Analyse Documentation with AI →",
                    type="primary",
                    width="stretch",
                    disabled=bool(url_error),
                ):
                    with st.spinner("Ingesting documentation and extracting structured API specification..."):
                        try:
                            ingested = ingest_documentation(
                                app_name=st.session_state.app_name_input or "Calendly",
                                mode=mode,
                                url=st.session_state.doc_url_input if mode == "url" else None,
                                pasted_text=st.session_state.pasted_doc_input if mode == "pasted_text" else None,
                            )
                            st.session_state.ingested_doc = ingested

                            if st.session_state.use_live_gemini:
                                spec = extract_api_spec(ingested, use_cache=True)
                                extraction_source = "live_gemini"
                            else:
                                spec = spec_from_verified_calendly()
                                extraction_source = "verified_preset_offline"

                            st.session_state.api_spec = spec
                            available_ids = {ep.id for ep in spec.endpoints}
                            preselected = [eid for eid in CORE_ENDPOINT_IDS if eid in available_ids]
                            st.session_state.selected_endpoint_ids = (
                                preselected or [ep.id for ep in spec.endpoints]
                            )
                            # Reset downstream artifacts when spec changes.
                            st.session_state.generated_bundle = None
                            st.session_state.clean_bundle_backup = None
                            st.session_state.validation_report = None
                            st.session_state.sandbox_report = None
                            st.session_state.simulated_tamper_active = False

                            dm.record_event(
                                actor=ACTOR_NAME,
                                action="doc_analysed",
                                status="ok",
                                details=(
                                    f"Ingested {ingested.app_name} ({ingested.source_mode}), "
                                    f"extracted {len(spec.endpoints)} read-only GET endpoints via {extraction_source}."
                                ),
                            )
                            _go_to(3)
                        except Exception as exc:
                            st.error(
                                f"Documentation analysis failed: {exc}\n\n"
                                "Tip: You can switch off **Live Gemini API Mode** in the sidebar to run the verified offline demo."
                            )

    with right:
        st.markdown(
            """
            <div class="ce-card">
                <h4 style="margin-top:0;">What Happens Next</h4>
                <p style="font-size:0.9rem;color:#475569;">
                    1. <strong>URL &amp; Input Guardrails:</strong> Rejects non-HTTPS, localhost, and private IP targets; redacts prompt-injection lines.<br/><br/>
                    2. <strong>Structured AI Extraction:</strong> Produces a strict JSON blueprint containing verified <code>GET</code> endpoints only.<br/><br/>
                    3. <strong>6-Module Codegen:</strong> Generates clean, modular Python with secret redaction and bounded retries.<br/><br/>
                    4. <strong>AST Gate &amp; Mock Sandbox:</strong> Blocks unsafe code and tests everything against zero-network mock data.<br/><br/>
                    5. <strong>Human Approval:</strong> Requires explicit sign-off before simulated deployment.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_screen_3_analysis() -> None:
    spec: Optional[APISpecification] = st.session_state.api_spec
    dm: DeploymentManager = st.session_state.deployment_manager
    if spec is None:
        st.warning("Complete **2. Connect Application** first to extract an API specification.")
        if st.button("Go to Connect Application"):
            _go_to(2)
        return

    ingested = st.session_state.ingested_doc
    st.header(f"AI Documentation Analysis — {spec.app_name} ({spec.api_version})")
    if not st.session_state.use_live_gemini:
        st.markdown(
            _status_pill("Offline Demo Mode — Verified Calendly Spec", "warn"),
            unsafe_allow_html=True,
        )
    elif ingested and ingested.is_verified_fallback:
        st.markdown(
            _status_pill("Live Fetch Unavailable — Verified Fallback Context Used", "warn"),
            unsafe_allow_html=True,
        )
    if ingested and ingested.injection_warnings:
        st.markdown(
            "<div class='ce-amber-box'><strong>⚠️ Neutralized Input Warnings:</strong> "
            + " | ".join(ingested.injection_warnings)
            + "</div>",
            unsafe_allow_html=True,
        )

    s1, s2, s3, s4 = st.columns(4)
    summary_items = [
        (s1, "Base URL", spec.base_url),
        (s2, "Auth Methods", ", ".join(spec.auth_methods) or "Bearer Token"),
        (s3, "Pagination", spec.pagination_type),
        (s4, "Rate Limits", spec.rate_limit_summary),
    ]
    for col, label, val in summary_items:
        with col:
            st.markdown(
                f"""
                <div class="ce-summary-tile">
                    <div class="ce-summary-label">{label}</div>
                    <div class="ce-summary-value">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)
    left, right = st.columns([1.5, 1.0], gap="large")

    selected_set = set(st.session_state.selected_endpoint_ids)
    updated_selection: list[str] = []

    with left:
        st.subheader("Selectable Read-Only Datasets")
        for ep in spec.endpoints:
            with st.container(border=True):
                checked = st.checkbox(
                    f"**{ep.name}**",
                    value=ep.id in selected_set,
                    key=f"ep_chk_{ep.id}",
                )
                if checked:
                    updated_selection.append(ep.id)
                badges = (
                    _status_pill(f"{ep.method} {ep.path}", "info")
                    + "".join(_status_pill(sc, "neutral") for sc in ep.required_scopes)
                )
                if ep.is_proxy_usage:
                    badges += _status_pill("Derived Usage Proxy", "warn")
                if ep.plan_requirement == "enterprise" or ep.path == "/activity_log_entries":
                    badges += _status_pill("Enterprise Plan Only", "warn")
                st.markdown(badges, unsafe_allow_html=True)
                st.caption(ep.purpose)

    st.session_state.selected_endpoint_ids = updated_selection

    with right:
        st.subheader("Transparency & API Gaps")
        with st.container(border=True):
            st.markdown("**Least-Privilege Read Scopes**")
            st.markdown(
                "".join(_status_pill(s, "pass") for s in spec.required_read_scopes)
                or "<span style='color:#64748B;'>None specified</span>",
                unsafe_allow_html=True,
            )
            if spec.optional_enterprise_scopes:
                st.markdown("**Optional Enterprise Scopes**")
                st.markdown(
                    "".join(_status_pill(s, "warn") for s in spec.optional_enterprise_scopes),
                    unsafe_allow_html=True,
                )

        proxy_html = "".join(f"<li>{item}</li>" for item in spec.usage_proxy_notes)
        unsupported_html = "".join(f"<li>{item}</li>" for item in spec.unsupported_capabilities)
        st.markdown(
            f"""
            <div class="ce-amber-box">
                <strong>Explicit API Limitations &amp; Proxy Strategy</strong>
                <p style="margin:0.4rem 0 0.2rem 0;"><em>Derived Usage Proxy Metrics:</em></p>
                <ul style="margin:0 0 0.5rem 1.2rem;padding:0;">{proxy_html or '<li>None noted</li>'}</ul>
                <p style="margin:0.4rem 0 0.2rem 0;"><em>Unsupported / Excluded Endpoints &amp; Metrics:</em></p>
                <ul style="margin:0 0 0 1.2rem;padding:0;">{unsupported_html or '<li>None noted</li>'}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("View Raw Structured API Specification (JSON)"):
        st.json(spec.model_dump())

    b1, b2 = st.columns([1, 2.2])
    with b1:
        if st.button("← Back", width="stretch"):
            _go_to(2)
    with b2:
        if st.button(
            "Generate 6-Module Integration Code →",
            type="primary",
            width="stretch",
            disabled=len(st.session_state.selected_endpoint_ids) == 0,
        ):
            with st.spinner("Generating 6-module connector and running AST static security scan..."):
                try:
                    if st.session_state.use_live_gemini:
                        bundle = generate_integration_bundle(
                            spec=spec,
                            selected_endpoint_ids=st.session_state.selected_endpoint_ids,
                            use_cache=True,
                        )
                        gen_source = bundle.model_used
                    else:
                        bundle = build_reference_calendly_bundle().model_copy(
                            update={"selected_endpoint_ids": list(st.session_state.selected_endpoint_ids)}
                        )
                        gen_source = "reference-verified (offline demo)"

                    val_report = validate_integration_bundle(bundle, spec)
                    st.session_state.generated_bundle = bundle
                    st.session_state.clean_bundle_backup = bundle
                    st.session_state.validation_report = val_report
                    st.session_state.sandbox_report = None
                    st.session_state.simulated_tamper_active = False

                    dm.record_event(
                        actor=ACTOR_NAME,
                        action="code_generated",
                        status="ok",
                        details=(
                            f"Generated 6 modules via {gen_source} for endpoints: "
                            f"{', '.join(st.session_state.selected_endpoint_ids)}."
                        ),
                    )
                    dm.record_event(
                        actor="ast_validator",
                        action="static_validation",
                        status="passed" if val_report.passed else "failed",
                        details=(
                            f"{sum(1 for c in val_report.checks if c.passed)}/"
                            f"{len(val_report.checks)} AST checks passed."
                        ),
                    )
                    _go_to(4)
                except Exception as exc:
                    st.error(
                        f"Code generation failed: {exc}\n\n"
                        "Tip: Toggle off **Live Gemini API Mode** in the sidebar to load the verified reference bundle."
                    )


def _render_screen_4_code() -> None:
    bundle: Optional[GeneratedIntegrationBundle] = st.session_state.generated_bundle
    spec: Optional[APISpecification] = st.session_state.api_spec
    dm: DeploymentManager = st.session_state.deployment_manager

    if bundle is None:
        st.warning("Complete **3. AI Doc Analysis** and generate integration code first.")
        if st.button("Go to AI Doc Analysis"):
            _go_to(3)
        return

    st.header("Generated Integration Code")
    top1, top2, top3 = st.columns([2.2, 1.3, 1.0], vertical_alignment="center")
    with top1:
        deps = ", ".join(bundle.dependencies or ["requests"])
        st.markdown(
            _status_pill(f"Model: {bundle.model_used}", "info")
            + _status_pill(f"Dependencies: {deps}", "neutral"),
            unsafe_allow_html=True,
        )
    with top2:
        zip_bytes = _build_bundle_zip_bytes(bundle, spec)
        st.download_button(
            "Download All 6 Modules (.zip)",
            data=zip_bytes,
            file_name=f"{bundle.app_name.lower()}_integration_bundle.zip",
            mime="application/zip",
            width="stretch",
        )
    with top3:
        if st.button("Regenerate All", width="stretch"):
            if spec is not None:
                with st.spinner("Regenerating all 6 modules..."):
                    try:
                        if st.session_state.use_live_gemini:
                            new_bundle = generate_integration_bundle(
                                spec=spec,
                                selected_endpoint_ids=st.session_state.selected_endpoint_ids,
                                use_cache=False,
                            )
                        else:
                            new_bundle = build_reference_calendly_bundle().model_copy(
                                update={"selected_endpoint_ids": list(st.session_state.selected_endpoint_ids)}
                            )
                        val_report = validate_integration_bundle(new_bundle, spec)
                        st.session_state.generated_bundle = new_bundle
                        st.session_state.clean_bundle_backup = new_bundle
                        st.session_state.validation_report = val_report
                        st.session_state.sandbox_report = None
                        st.session_state.simulated_tamper_active = False
                        dm.record_event(
                            actor=ACTOR_NAME,
                            action="code_regenerated",
                            status="ok",
                            details=f"Regenerated all 6 modules via {new_bundle.model_used}.",
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Regeneration failed: {exc}")

    tab_labels = [
        "1. API Client",
        "2. Auth Setup",
        "3. User & Usage",
        "4. Error Handling",
        "5. Pagination",
        "6. Logging",
    ]
    tabs = st.tabs(tab_labels)
    for tab, mod in zip(tabs, bundle.as_ordered_modules()):
        with tab:
            st.markdown(
                f'<div class="ce-module-summary"><strong>What this module does:</strong> {mod.plain_english_summary}</div>',
                unsafe_allow_html=True,
            )
            st.code(mod.code, language="python", line_numbers=True)
            st.download_button(
                f"Download {mod.key}.py",
                data=mod.code,
                file_name=f"{mod.key}.py",
                mime="text/x-python",
                key=f"dl_mod_{mod.key}",
            )

    b1, b2 = st.columns([1.2, 2.2])
    with b1:
        if st.button("← Adjust Data Selection", width="stretch"):
            _go_to(3)
    with b2:
        if st.button("Continue to Security Validation & Sandbox →", type="primary", width="stretch"):
            _go_to(5)


def _render_screen_5_sandbox() -> None:
    bundle: Optional[GeneratedIntegrationBundle] = st.session_state.generated_bundle
    spec: Optional[APISpecification] = st.session_state.api_spec
    dm: DeploymentManager = st.session_state.deployment_manager

    if bundle is None or spec is None:
        st.warning("Generate integration code on **Screen 4** first.")
        if st.button("Go to Generated Code"):
            _go_to(4)
        return

    if st.session_state.validation_report is None:
        st.session_state.validation_report = validate_integration_bundle(bundle, spec)
    val_report: ValidationReport = st.session_state.validation_report

    st.header("Security Validation & Mock Sandbox")

    # Card A: Automated Static Security Scan (7 AST Checks)
    with st.container(border=True):
        passed_checks = sum(1 for c in val_report.checks if c.passed)
        total_checks = len(val_report.checks)
        st.subheader("Card A — Automated Static Security Scan (7 AST Checks)")
        if val_report.passed:
            st.success(f"Static Security Gate PASSED — {passed_checks}/{total_checks} Checks Passed")
        else:
            st.error(
                f"Static Security Gate BLOCKED — {passed_checks}/{total_checks} Checks Passed. "
                "Sandbox execution is locked until all critical checks pass."
            )

        table_rows = [
            {
                "Check": c.name,
                "Severity": c.severity.upper(),
                "Status": "PASS" if c.passed else "FAIL",
                "Module": c.module_key or "all",
                "Details": c.details,
            }
            for c in val_report.checks
        ]
        st.dataframe(pd.DataFrame(table_rows), width="stretch", hide_index=True)

        if not val_report.passed:
            failed_mod = next(
                (c.module_key for c in val_report.checks if not c.passed and c.module_key),
                "api_client",
            )
            err_summary = "; ".join(val_report.blocked_reasons)
            if st.button(
                f"Auto-Fix Failed Module ({failed_mod}) with AI",
                type="primary",
                key="autofix_ast_btn",
            ):
                with st.spinner(f"Repairing {failed_mod}..."):
                    try:
                        if st.session_state.use_live_gemini:
                            fixed = regenerate_failed_component(
                                spec=spec,
                                current_bundle=bundle,
                                failed_module_key=failed_mod,
                                error_details=err_summary,
                            )
                        else:
                            fixed = st.session_state.clean_bundle_backup or build_reference_calendly_bundle()
                        new_val = validate_integration_bundle(fixed, spec)
                        st.session_state.generated_bundle = fixed
                        st.session_state.validation_report = new_val
                        st.session_state.sandbox_report = None
                        st.session_state.simulated_tamper_active = False
                        dm.record_event(
                            actor=ACTOR_NAME,
                            action="auto_fix_module",
                            status="passed" if new_val.passed else "failed",
                            details=f"Attempted fix on '{failed_mod}'; AST passed={new_val.passed}.",
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Auto-fix failed: {exc}")

        with st.expander("Test Security Gate (Demo Tools)"):
            dt1, dt2 = st.columns(2)
            with dt1:
                if st.button("Simulate Unsafe Code Injection", width="stretch"):
                    if st.session_state.clean_bundle_backup is None:
                        st.session_state.clean_bundle_backup = bundle
                    tampered_mod = bundle.user_usage_retrieval.model_copy(
                        update={
                            "code": (
                                "import subprocess\n"
                                + bundle.user_usage_retrieval.code
                                + "\n_bad_path = '/usage'\n"
                            )
                        }
                    )
                    tampered_bundle = bundle.model_copy(update={"user_usage_retrieval": tampered_mod})
                    tampered_val = validate_integration_bundle(tampered_bundle, spec)
                    st.session_state.generated_bundle = tampered_bundle
                    st.session_state.validation_report = tampered_val
                    st.session_state.sandbox_report = None
                    st.session_state.simulated_tamper_active = True
                    dm.record_event(
                        actor=ACTOR_NAME,
                        action="demo_unsafe_injection",
                        status="blocked",
                        details="Injected subprocess + /usage endpoint; AST gate blocked execution.",
                    )
                    st.rerun()
            with dt2:
                if st.button("Restore Clean Bundle / Auto-Fix", width="stretch"):
                    restored = st.session_state.clean_bundle_backup or build_reference_calendly_bundle()
                    new_val = validate_integration_bundle(restored, spec)
                    st.session_state.generated_bundle = restored
                    st.session_state.validation_report = new_val
                    st.session_state.sandbox_report = None
                    st.session_state.simulated_tamper_active = False
                    dm.record_event(
                        actor=ACTOR_NAME,
                        action="restore_clean_bundle",
                        status="ok",
                        details="Restored verified clean bundle and re-ran static validation.",
                    )
                    st.rerun()

    # Card B: Isolated Mock Sandbox Runner
    with st.container(border=True):
        st.subheader("Card B — Isolated Mock Sandbox Runner")
        st.markdown(
            _status_pill("[SIMULATED SANDBOX — ZERO LIVE API CALLS]", "warn"),
            unsafe_allow_html=True,
        )

        if st.button(
            "Run Sandbox Tests",
            type="primary",
            disabled=not val_report.passed,
            width="content",
        ):
            with st.spinner("Running 5 isolated zero-network sandbox scenarios..."):
                sbx_report = run_sandbox_tests(bundle, spec, val_report)
                st.session_state.sandbox_report = sbx_report
                if sbx_report.passed and dm.status == "Draft":
                    dm.status = "Sandbox Verified"
                dm.record_event(
                    actor="mock_sandbox",
                    action="sandbox_tests_run",
                    status="passed" if sbx_report.passed else "failed",
                    details=(
                        f"{sum(1 for r in sbx_report.results if r.passed)}/"
                        f"{len(sbx_report.results)} simulated scenarios passed."
                    ),
                )
                st.rerun()

        sbx_report: Optional[SandboxReport] = st.session_state.sandbox_report
        if sbx_report is not None:
            if sbx_report.blocked_reason:
                st.error(sbx_report.blocked_reason)
            elif sbx_report.passed:
                st.success(
                    f"[SIMULATED] All {len(sbx_report.results)}/{len(sbx_report.results)} Sandbox Scenarios Passed"
                )
            else:
                failed_cnt = sum(1 for r in sbx_report.results if not r.passed)
                st.error(f"[SIMULATED] {failed_cnt} Sandbox Scenario(s) Failed")

            for res in sbx_report.results:
                pill = _status_pill("PASS", "pass") if res.passed else _status_pill("FAIL", "fail")
                st.markdown(
                    f"{pill} **{res.name}** &nbsp;<span style='color:#64748B;font-size:0.82rem;'>({res.duration_ms:.2f} ms)</span><br/>"
                    f"<span style='font-size:0.9rem;color:#334155;'>{res.plain_english_result}</span>",
                    unsafe_allow_html=True,
                )
                if not res.passed:
                    st.caption(f"Error: {res.error_details or res.error}")
                    hint_mod = res.failed_module_hint or "api_client"
                    if st.button(
                        f"Regenerate Failed Component ({hint_mod}) with AI",
                        key=f"regen_sbx_{res.test_id}",
                    ):
                        with st.spinner(f"Regenerating {hint_mod}..."):
                            try:
                                if st.session_state.use_live_gemini:
                                    patched = regenerate_failed_component(
                                        spec=spec,
                                        current_bundle=bundle,
                                        failed_module_key=hint_mod,
                                        error_details=str(res.error_details or res.plain_english_result),
                                    )
                                else:
                                    patched = build_reference_calendly_bundle()
                                new_val = validate_integration_bundle(patched, spec)
                                st.session_state.generated_bundle = patched
                                st.session_state.validation_report = new_val
                                st.session_state.sandbox_report = None
                                dm.record_event(
                                    actor=ACTOR_NAME,
                                    action="sandbox_component_regenerated",
                                    status="ok",
                                    details=f"Regenerated '{hint_mod}' after failure in {res.test_id}.",
                                )
                                st.info(f"Updated `{hint_mod}`. Re-run sandbox tests to verify.")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Regeneration failed: {exc}")
                st.divider()

            with st.expander("Preview Sample Masked Output (JSON)"):
                st.json(sbx_report.sample_output_preview)
            with st.expander("Redacted Sandbox Execution Logs"):
                if sbx_report.redacted_logs:
                    st.code("\n".join(sbx_report.redacted_logs), language="text")
                else:
                    st.caption("No logs captured.")

    gates_passed = bool(val_report.passed and sbx_report and sbx_report.passed)
    b1, b2 = st.columns([1, 2.2])
    with b1:
        if st.button("← Back to Code", width="stretch"):
            _go_to(4)
    with b2:
        if st.button(
            "Proceed to Production Approval →",
            type="primary",
            width="stretch",
            disabled=not gates_passed,
        ):
            _go_to(6)


def _render_screen_6_deploy() -> None:
    dm: DeploymentManager = st.session_state.deployment_manager
    val_report: Optional[ValidationReport] = st.session_state.validation_report
    sbx_report: Optional[SandboxReport] = st.session_state.sandbox_report

    can_deploy, reason = dm.can_deploy(val_report, sbx_report)
    if not can_deploy and dm.status not in ("Deployed [SIMULATED]", "Rolled Back [SIMULATED]"):
        st.error(f"🔒 Production Approval Locked: {reason}")
        if st.button("← Return to Sandbox & Security"):
            _go_to(5)
        return

    st.header("Production Approval & Deployment")
    left, right = st.columns([1.2, 1.0], gap="large")

    with left:
        with st.container(border=True):
            st.subheader("Human Approval Gate")
            val_ok_count = sum(1 for c in (val_report.checks if val_report else []) if c.passed)
            sbx_ok_count = sum(1 for r in (sbx_report.results if sbx_report else []) if r.passed)
            st.success(
                f"✓ Static Security Scan Passed ({val_ok_count}/7)  •  "
                f"✓ Mock Sandbox Passed ({sbx_ok_count}/5)"
            )

            auth_choice = st.radio(
                "Authentication Mode",
                options=["Personal Access Token (PAT)", "OAuth 2.0 PKCE (Enterprise)"],
                horizontal=True,
            )
            auth_mode = "bearer_pat" if "PAT" in auth_choice else "oauth2_pkce"

            cred_input = st.text_input(
                "Credential / Test Reference",
                type="password",
                placeholder="Paste read-only token or test reference",
            )
            st.caption(
                "Converted immediately to a vault reference. Raw token is never stored in code or logs."
            )

            sync_schedule = st.selectbox(
                "Sync Schedule",
                options=[
                    "Every 24 Hours (Recommended)",
                    "Every 6 Hours",
                    "Manual Only",
                ],
            )

            confirm_readonly = st.checkbox(
                "I confirm this integration requests read-only Calendly permissions and passed all automated security and sandbox checks."
            )
            confirm_simulated = st.checkbox(
                "I acknowledge this prototype performs a [SIMULATED] deployment and does not modify live Calendly production accounts."
            )

            if st.button(
                "Approve & Deploy Integration",
                type="primary",
                width="stretch",
                disabled=not (can_deploy and confirm_readonly and confirm_simulated and bool(cred_input.strip())),
            ):
                try:
                    snapshot = dm.approve_and_deploy(
                        validation_report=val_report,
                        sandbox_report=sbx_report,
                        actor=ACTOR_NAME,
                        raw_credential_input=cred_input,
                        auth_mode=auth_mode,
                        sync_schedule=sync_schedule,
                        human_confirmed=bool(confirm_readonly and confirm_simulated),
                    )
                    st.session_state.last_deploy_snapshot = snapshot
                    st.success("Integration deployed as Deployed [SIMULATED]!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with right:
        with st.container(border=True):
            st.subheader("Monitoring, Rollback & Audit Trail")
            if dm.status == "Deployed [SIMULATED]":
                st.markdown(_status_pill(dm.status, "pass"), unsafe_allow_html=True)
                m1, m2, m3 = st.columns(3)
                m1.metric("Rate-Limit Headroom", "500 req/min")
                m2.metric("Sync Error Rate", "0.0%")
                m3.metric("Scope", "Read-Only")
                st.code(f"Vault Reference: {dm.vault_reference}\nMasked Credential: {dm.masked_credential}", language="text")

                st.divider()
                st.markdown("**Emergency Rollback Zone**")
                rollback_reason = st.text_input(
                    "Rollback Reason",
                    placeholder="e.g. Suspected anomaly or scope review",
                )
                if st.button("Rollback & Disable Integration", width="stretch"):
                    try:
                        dm.rollback_deployment(
                            actor=ACTOR_NAME,
                            reason=rollback_reason or "Operator-initiated rollback",
                        )
                        st.warning("Integration moved to Rolled Back [SIMULATED].")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            elif dm.status == "Rolled Back [SIMULATED]":
                st.markdown(_status_pill(dm.status, "fail"), unsafe_allow_html=True)
                st.caption("Integration is currently disabled following rollback.")
            else:
                st.markdown(_status_pill(dm.status, "warn"), unsafe_allow_html=True)
                st.caption("Awaiting explicit human approval to perform [SIMULATED] deployment.")

        st.subheader("Immutable Timestamped Audit Log")
        if dm.audit_log:
            audit_rows = [
                {
                    "Timestamp": entry.timestamp[:19].replace("T", " ") + " UTC",
                    "Actor": entry.actor,
                    "Action": entry.action,
                    "Status": entry.status,
                    "Details": entry.details,
                }
                for entry in reversed(dm.audit_log)
            ]
            st.dataframe(pd.DataFrame(audit_rows), width="stretch", hide_index=True)
        else:
            st.caption("No audit events recorded yet.")


def main() -> None:
    _init_session_state()
    _render_sidebar()
    _render_wizard_stepper()

    screen = st.session_state.active_screen
    if screen == 1:
        _render_screen_1_dashboard()
    elif screen == 2:
        _render_screen_2_connect()
    elif screen == 3:
        _render_screen_3_analysis()
    elif screen == 4:
        _render_screen_4_code()
    elif screen == 5:
        _render_screen_5_sandbox()
    elif screen == 6:
        _render_screen_6_deploy()


if __name__ == "__main__":
    main()
