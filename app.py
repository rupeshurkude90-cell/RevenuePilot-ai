import json
import os
import re
from html import escape
from html.parser import HTMLParser
from email.message import EmailMessage
from email.utils import parseaddr
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from dashboard.components import (
    apply_theme,
    render_header,
    render_metric,
    render_agent_status,
)
from dashboard.campaign_builder import render_campaign_builder
from orchestrator.dynamic_orchestrator import execute_sales_workflow
from dashboard.workforce_view import render_workforce_dashboard
from llm_control_page import render_llm_control_page

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
REPORT_DIR = OUTPUT_DIR / "reports"
CAMPAIGN_DIR = OUTPUT_DIR / "campaigns"
PRESENTATION_DIR = OUTPUT_DIR / "presentations"
class _SafeRichHTMLParser(HTMLParser):
    """Small allow-list sanitizer for HTML created by the local rich-text editor."""
    ALLOWED_TAGS = {"p", "div", "br", "strong", "b", "em", "i", "u", "span", "ul", "ol", "li", "font"}
    VOID_TAGS = {"br"}
    ALLOWED_STYLE = {"color", "font-weight", "font-style", "text-decoration", "font-size", "font-family"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag not in self.ALLOWED_TAGS:
            return
        safe_attrs = []
        for name, value in attrs:
            name = (name or "").lower()
            value = str(value or "").strip()
            if name == "style":
                declarations = []
                for declaration in value.split(";"):
                    if ":" not in declaration:
                        continue
                    prop, val = [part.strip() for part in declaration.split(":", 1)]
                    if prop not in self.ALLOWED_STYLE:
                        continue
                    if prop == "color" and not re.fullmatch(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20}|rgba?\([0-9.,% ]+\)", val):
                        continue
                    if prop == "font-size" and not re.fullmatch(r"\d{1,2}(px|pt|em|%)", val):
                        continue
                    if prop in {"font-weight", "font-style", "text-decoration"} and not re.fullmatch(r"[a-zA-Z -]{1,20}", val):
                        continue
                    if prop == "font-family":
                        family = val.strip("\"'").casefold()
                        allowed_families = {"arial", "georgia", "verdana", "tahoma", "trebuchet ms", "times new roman", "courier new"}
                        if family not in allowed_families:
                            continue
                        val = family
                    declarations.append(f"{prop}:{val}")
                if declarations:
                    safe_attrs.append(("style", ";".join(declarations)))
            elif tag == "font" and name == "color" and re.fullmatch(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20}", value):
                safe_attrs.append(("color", value))
            elif tag == "font" and name == "size" and value in {"1", "2", "3", "4", "5", "6", "7"}:
                safe_attrs.append(("size", value))
            elif tag == "font" and name == "face" and value.casefold() in {"arial", "georgia", "verdana", "tahoma", "trebuchet ms", "times new roman", "courier new"}:
                safe_attrs.append(("face", value))
        attr_text = "".join(f' {name}="{escape(value, quote=True)}"' for name, value in safe_attrs)
        self.parts.append(f"<{tag}{attr_text}>")
        if tag not in self.VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in self.VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag not in self.ALLOWED_TAGS or tag in self.VOID_TAGS or tag not in self.stack:
            return
        while self.stack:
            current = self.stack.pop()
            self.parts.append(f"</{current}>")
            if current == tag:
                break

    def handle_data(self, data):
        self.parts.append(escape(data))

    def close(self):
        super().close()
        while self.stack:
            self.parts.append(f"</{self.stack.pop()}>")


def sanitize_rich_html(value):
    raw = str(value or "")
    parser = _SafeRichHTMLParser()
    try:
        parser.feed(raw)
        parser.close()
        return "".join(parser.parts) or f"<p>{escape(raw)}</p>"
    except Exception:
        return f"<p>{escape(raw)}</p>"


class _PlainTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"p", "div", "br", "li"}:
            self.parts.append("\n")


def rich_html_to_text(value):
    parser = _PlainTextParser()
    parser.feed(str(value or ""))
    parser.close()
    return "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())


def to_editor_html(value):
    raw = str(value or "")
    if re.search(r"</?(p|div|span|strong|b|em|i|u|ul|ol|li|font)\b", raw, flags=re.I):
        return sanitize_rich_html(raw)
    paragraphs = [f"<p>{escape(line) or '<br>'}</p>" for line in raw.splitlines()]
    return "".join(paragraphs) or "<p></p>"


def render_rich_text_editor(label, value, key, height=190):
    st.markdown(f"**{label}**")
    state_key = f"_rp_rich_text_{key}"
    initial = st.session_state.get(state_key, to_editor_html(value))
    result = RICH_TEXT_COMPONENT(value=initial, height=height, key=f"rp_component_{key}")
    if isinstance(result, dict) and result.get("html") is not None:
        safe_html = sanitize_rich_html(result.get("html", ""))
        text_value = str(result.get("text") or rich_html_to_text(safe_html)).strip()
        st.session_state[state_key] = safe_html
        return {"html": safe_html, "text": text_value}
    return {"html": initial, "text": rich_html_to_text(initial)}


def render_rich_text_preview(label, html_value, plain_value=""):
    if label:
        st.markdown(f"**{label}**")
    if html_value:
        st.markdown(sanitize_rich_html(html_value), unsafe_allow_html=True)
    elif plain_value:
        st.write(plain_value)
    else:
        st.caption("No content provided.")

st.set_page_config(
    page_title="RevenuePilot AI | Command Centre",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()

RICH_TEXT_COMPONENT = components.declare_component(
    "revenuepilot_rich_text_editor",
    path=str(BASE_DIR / "dashboard" / "rich_text_editor"),
)


def read_json(path):
    try:
        if path.exists():
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


def get_reports():
    if not REPORT_DIR.exists():
        return []
    reports = []
    for path in sorted(
        REPORT_DIR.glob("workflow_*.json"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    ):
        data = read_json(path)
        if data:
            data["_path"] = str(path)
            reports.append(data)
    return reports


def get_latest_result():
    session_result = st.session_state.get("workflow_result")
    if session_result:
        return session_result
    reports = get_reports()
    return reports[0] if reports else {}


def get_agent_output(result, agent_key):
    """Return the structured output for one specialist from a workflow report."""
    if not isinstance(result, dict):
        return {}
    direct = result.get("agent_results", {}).get(agent_key)
    if isinstance(direct, dict) and direct:
        return direct
    for item in result.get("agents", []):
        if item.get("agent") == agent_key and item.get("status") == "COMPLETED":
            output = item.get("output", {})
            data = output.get("data", {}) if isinstance(output, dict) else {}
            if isinstance(data, dict) and data:
                return data
    return {}


def resolve_output_path(value):
    """Resolve a saved artifact path against this project without assuming its old OS path."""
    if not value:
        return None
    try:
        raw = Path(str(value))
        if raw.exists() and raw.is_file():
            return raw
        local = OUTPUT_DIR / raw.name
        if local.exists() and local.is_file():
            return local
        for folder in (CAMPAIGN_DIR, PRESENTATION_DIR, REPORT_DIR):
            candidate = folder / raw.name
            if candidate.exists() and candidate.is_file():
                return candidate
    except (OSError, ValueError):
        return None
    return None


def get_campaign_context(result=None):
    result = result or get_latest_result()
    if isinstance(result, dict) and isinstance(result.get("campaign_context"), dict):
        return result.get("campaign_context", {})
    saved = st.session_state.get("campaign_request", {})
    return saved.get("campaign", {}) if isinstance(saved, dict) else {}


def _runtime_setting(name, default=""):
    """Read local environment/.env first, then optional Streamlit Cloud secrets."""
    value = os.getenv(name)
    if value is not None and str(value).strip() != "":
        return value
    try:
        value = st.secrets.get(name, default)
        if value is not None and str(value).strip() != "":
            return value
    except Exception:
        pass
    return default


def load_demo_email_settings():
    path = BASE_DIR / "config" / "demo_email_settings.json"
    saved = read_json(path)
    return {
        "sender_email": saved.get("sender_email") or _runtime_setting("DEMO_SENDER_EMAIL", ""),
        "participant_email": saved.get("participant_email") or _runtime_setting("DEMO_PARTICIPANT_EMAIL", ""),
        "sender_name": saved.get("sender_name", "RevenuePilot AI Demo"),
        "participant_name": saved.get("participant_name", "Demo Participant"),
    }


def valid_email(value):
    value = str(value or "").strip()
    if not value:
        return False
    parsed_name, parsed_address = parseaddr(value)
    return bool(parsed_address and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", parsed_address))


def load_latest_marketing(result=None):
    data = get_agent_output(result or get_latest_result(), "marketing")
    return data or read_json(CAMPAIGN_DIR / "marketing_campaign.json")


def load_latest_communication(result=None):
    data = get_agent_output(result or get_latest_result(), "communication")
    return data or read_json(CAMPAIGN_DIR / "sales_communication.json")


def count_qualified_leads():
    path = OUTPUT_DIR / "qualified_leads.xlsx"
    if not path.exists():
        return None
    try:
        frame = pd.read_excel(path)
        return len(frame)
    except Exception:
        return None


def count_campaigns():
    if not CAMPAIGN_DIR.exists():
        return 0
    return len(list(CAMPAIGN_DIR.glob("*.json")))


def aggregate_metrics(reports):
    selected = completed = failed = 0
    for report in reports:
        summary = report.get("summary", {})
        selected += int(summary.get("agents_selected", 0) or 0)
        completed += int(summary.get("agents_completed", 0) or 0)
        failed += int(summary.get("agents_failed", 0) or 0)
    return selected, completed, failed


def render_page_title(title, subtitle=None):
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def render_dashboard():
    render_page_title(
        "AI Command Centre",
        "A data-driven overview of RevenuePilot AI operations and generated sales assets.",
    )

    reports = get_reports()
    latest = get_latest_result()
    selected, completed, failed = aggregate_metrics(reports)
    leads = count_qualified_leads()
    campaigns = count_campaigns()
    presentations = len(list(PRESENTATION_DIR.glob("*.pptx"))) if PRESENTATION_DIR.exists() else 0

    # Executive KPI cards: only values backed by local files/reports.
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_metric("Qualified lead records", leads if leads is not None else "—",
                      "Rows in outputs/qualified_leads.xlsx")
    with k2:
        render_metric("Campaign assets", campaigns,
                      "JSON campaign files saved in outputs/campaigns")
    with k3:
        render_metric("Presentations", presentations,
                      "PowerPoint files saved in outputs/presentations")
    with k4:
        render_metric("Agent tasks completed", completed,
                      "Completed specialist tasks across saved workflow reports")

    st.write("")
    st.markdown('<div class="rp-section-label">Operational intelligence</div>',
                unsafe_allow_html=True)

    # Main command centre: workforce, orchestration visual, latest run.
    left, centre, right = st.columns([1.05, 1.35, 1.05], gap="medium")

    with left:
        st.markdown("### AI Workforce")
        status_map = {}
        if latest:
            for item in latest.get("agents", []):
                status_map[item.get("agent", "")] = item.get("status", "Ready")
        render_agent_status(status_map)
        st.caption("Statuses reflect the latest saved execution; otherwise agents are shown as Ready.")

    with centre:
        st.markdown(
            """
            <div class="rp-command">
                <div class="rp-section-label">RevenuePilot orchestration core</div>
                <div class="rp-core">✧</div>
                <h3 style="margin-bottom:4px;">AI Sales Command</h3>
                <p class="rp-muted">PLAN &nbsp; · &nbsp; COORDINATE &nbsp; · &nbsp; EXECUTE &nbsp; · &nbsp; REPORT</p>
                <p class="rp-muted" style="font-size:.8rem;">
                    The Chief Sales Agent interprets the campaign brief and selects
                    specialist capabilities for execution.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("＋ Configure a new campaign", width="stretch"):
            st.session_state["navigation_choice"] = "Campaign Builder"
            st.rerun()

    with right:
        st.markdown("### Latest workflow")
        if latest:
            summary = latest.get("summary", {})
            st.metric("Agents selected", summary.get("agents_selected", 0))
            st.metric("Completed", summary.get("agents_completed", 0))
            st.metric("Failed", summary.get("agents_failed", 0))
            st.caption(f"Run ID: {latest.get('run_id', 'Unavailable')}")
            st.caption(f"Outcome: {summary.get('overall_status', 'Unknown')}")
        else:
            st.info("No saved workflow execution yet.")

    st.divider()
    st.markdown('<div class="rp-section-label">Performance analytics</div>',
                unsafe_allow_html=True)
    chart_left, chart_right = st.columns(2, gap="large")

    with chart_left:
        st.markdown("### Agent execution outcomes")
        agent_totals = {}
        for report in reports:
            for item in report.get("agents", []):
                name = item.get("agent", "unknown").replace("_", " ").title()
                bucket = agent_totals.setdefault(name, {"Completed": 0, "Failed": 0})
                if item.get("status") == "COMPLETED":
                    bucket["Completed"] += 1
                elif item.get("status") == "FAILED":
                    bucket["Failed"] += 1
        if agent_totals:
            agent_frame = pd.DataFrame(agent_totals).T
            st.bar_chart(agent_frame, height=280)
        else:
            st.info("Agent outcome charts will populate after workflow reports are saved.")

    with chart_right:
        st.markdown("### Workflow run history")
        if reports:
            trend_rows = []
            for report in reversed(reports[:10]):
                summary = report.get("summary", {})
                trend_rows.append({
                    "Run": str(report.get("run_id", "Run"))[-6:],
                    "Completed": int(summary.get("agents_completed", 0) or 0),
                    "Failed": int(summary.get("agents_failed", 0) or 0),
                })
            trend_frame = pd.DataFrame(trend_rows).set_index("Run")
            st.bar_chart(trend_frame, height=280)
        else:
            st.info("Workflow history will appear here after the first execution.")

    st.divider()
    lower_left, lower_right = st.columns([1.2, 1], gap="large")

    with lower_left:
        st.markdown("### Recent activity")
        if reports:
            for report in reports[:5]:
                run_id = report.get("run_id", "Unknown run")
                summary = report.get("summary", {})
                status = summary.get("overall_status", "Unknown")
                started = report.get("started_at", "Timestamp unavailable")
                st.markdown(
                    f"""<div class="rp-agent">
                    <strong>{run_id}</strong>
                    <span class="rp-status">{status}</span><br>
                    <span class="rp-muted" style="font-size:.78rem;">
                    {started} · {summary.get('agents_completed', 0)} completed /
                    {summary.get('agents_failed', 0)} failed
                    </span></div>""",
                    unsafe_allow_html=True,
                )
        else:
            st.info("Workflow reports will appear here after execution.")

    with lower_right:
        st.markdown("### Output portfolio")
        output_data = pd.DataFrame(
            {"Files": [campaigns, presentations]},
            index=["Campaign JSON", "PowerPoint"],
        )
        st.bar_chart(output_data, height=190)
        if leads is None:
            st.caption("Lead workbook has not been generated.")
        else:
            st.caption(f"{leads} rows currently present in the qualified-leads workbook.")
        st.caption(
            "Sample lead records are demonstration data. No revenue, conversion "
            "or contacted-prospect figures are inferred."
        )


def render_campaign_brief(campaign):
    """Render the campaign setup as a readable business brief."""
    st.markdown("### Campaign brief")
    st.markdown(f"#### {campaign.get('product_name', 'Selected product')}")
    st.caption(campaign.get("product_description", "Product description not provided."))
    left, right = st.columns(2)
    with left:
        st.markdown("**Target geography**")
        st.write(f"Country: {campaign.get('country', '—')}")
        st.write("States / regions: " + (", ".join(campaign.get("states", [])) or "—"))
        st.write("Cities: " + (", ".join(campaign.get("cities", [])) or "—"))
        st.markdown("**Target industries**")
        for industry_name in campaign.get("industries", []):
            st.markdown(f"- {industry_name}")
    with right:
        st.markdown("**Campaign settings**")
        st.write(f"Objective: {campaign.get('objective', '—')}")
        st.write(f"Company size: {campaign.get('company_size', '—')}")
        st.write(f"Account priority: {campaign.get('priority', '—')}")
        st.write(f"Target lead records: {campaign.get('lead_target', '—')}")
        if campaign.get("instructions"):
            st.markdown("**Additional instructions**")
            st.write(campaign["instructions"])


def render_campaign_page():
    render_page_title(
        "Campaign Builder",
        "Configure a target market and prepare the AI workforce execution brief.",
    )
    campaign_request = render_campaign_builder()
    if campaign_request:
        st.session_state["campaign_request"] = campaign_request

    saved = st.session_state.get("campaign_request")
    if not saved:
        st.info("Complete the campaign form above to prepare a launch.")
        return

    render_campaign_brief(saved.get("campaign", {}))

    if st.button("🚀 Launch AI Sales Workforce", width="stretch", type="primary", key="launch_full_sales_workforce"):
        st.toast("Full four-agent campaign execution queued.", icon="🚀")
        st.markdown("### Live execution")
        progress = st.progress(0)
        current_status = st.empty()
        event_area = st.empty()
        agent_area = st.empty()
        event_log = []
        status_map = {"Chief Sales Agent": "RUNNING"}

        def on_event(event):
            event_log.append(event)
            progress.progress(min(100, max(0, int(event.get("progress", 0) * 100))))
            current_status.info(event.get("message", "Agent activity"))
            agent = event.get("agent")
            if agent:
                status_map[agent] = event.get("status", "RUNNING")
            with event_area.container():
                st.markdown("#### Activity timeline")
                for row in event_log[-12:]:
                    stamp = row.get("timestamp", "")
                    time_label = stamp[11:19] if len(stamp) >= 19 else stamp
                    st.write(f"{time_label} · {row.get('status', '')} · {row.get('message', '')}")
            with agent_area:
                st.markdown("#### Agent states")
                render_agent_status(status_map)

        industries = saved.get("campaign", {}).get("industries", [])
        try:
            with st.spinner("Chief Sales Agent is planning; four specialist agents will execute in sequence..."):
                result = execute_sales_workflow(
                    business_instruction=saved["business_instruction"],
                    customer_name="Target Market Campaign",
                    industry=", ".join(industries),
                    progress_callback=on_event,
                    campaign_context=saved.get("campaign", {}),
                )
            st.session_state["workflow_result"] = result
            overall_status = result.get("summary", {}).get("overall_status", "UNKNOWN")
            if overall_status == "COMPLETED":
                st.toast("All specialist agents completed. Interactive report is ready.", icon="✅")
                st.success("Campaign workflow completed. Review the interactive report below.")
            elif overall_status == "COMPLETED_WITH_WARNINGS":
                st.toast("Workflow completed with an informational warning.", icon="⚠️")
                st.warning("All agent stages ran, but one stage returned a non-blocking data warning. Review the report below.")
            else:
                st.toast("Workflow completed with issues. Review the failed stages.", icon="⚠️")
                st.warning("Workflow finished partially. Completed outputs remain available for review.")
            render_execution_summary(result)
        except Exception as exc:
            st.toast("Workflow could not start or complete. Review the error.", icon="❌")
            st.error("Workflow execution failed before a complete report was produced.")
            st.exception(exc)


def _render_lead_report(lead_data, run_id="latest"):
    leads = lead_data.get("leads", []) if isinstance(lead_data, dict) else []
    if not leads:
        warning = lead_data.get("warning") if isinstance(lead_data, dict) else None
        if warning:
            st.warning(warning)
            filters = lead_data.get("filters_applied", {})
            if filters:
                st.caption("Filters used: " + " · ".join(f"{key.replace('_', ' ').title()}: {', '.join(map(str, value)) if isinstance(value, list) else value}" for key, value in filters.items()))
        else:
            st.info("This run did not produce qualified lead records.")
        return
    frame = pd.DataFrame(leads)
    score_col = "lead_score" if "lead_score" in frame.columns else None
    hot = int((frame.get("lead_category", pd.Series(dtype=str)).astype(str).str.upper() == "HOT").sum()) if "lead_category" in frame.columns else 0
    warm = int((frame.get("lead_category", pd.Series(dtype=str)).astype(str).str.upper() == "WARM").sum()) if "lead_category" in frame.columns else 0
    c1, c2, c3 = st.columns(3)
    c1.metric("Prospects evaluated", len(frame))
    c2.metric("Hot leads", hot)
    c3.metric("Warm leads", warm)
    if score_col:
        frame = frame.sort_values(score_col, ascending=False)
    st.dataframe(frame, width="stretch", hide_index=True)
    st.caption(lead_data.get("data_source", "Lead records are sourced from the local demonstration dataset. Verify details before external use."))
    csv_bytes = frame.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Download qualified prospects (CSV)", csv_bytes,
        file_name=f"RevenuePilot_Qualified_Leads_{run_id}.csv",
        mime="text/csv", key=f"report_leads_csv_{run_id}",
    )


def _render_marketing_report(campaign, run_id="latest", allow_edit=False):
    if not campaign:
        st.info("No marketing content is available for this run yet.")
        return
    st.markdown(f"### {campaign.get('campaign_name', 'Marketing campaign')}")
    k1, k2, k3 = st.columns(3)
    k1.metric("Channels prepared", sum(bool(campaign.get(k)) for k in ("linkedin_campaign", "google_ads", "email_campaign", "social_media_post")))
    k2.metric("Google Ads headlines", len((campaign.get("google_ads") or {}).get("headlines", [])))
    k3.metric("Success measures", len(campaign.get("success_metrics", [])))
    render_rich_text_preview("Campaign objective", campaign.get("campaign_objective_html"), campaign.get("campaign_objective", "Campaign objective not specified."))
    a, b = st.columns(2)
    with a:
        render_rich_text_preview("Target audience", campaign.get("target_audience_html"), campaign.get("target_audience", "Not specified"))
    with b:
        render_rich_text_preview("Campaign strategy", campaign.get("campaign_strategy_html"), campaign.get("campaign_strategy", "Not specified"))
    linkedin = campaign.get("linkedin_campaign") or {}
    google = campaign.get("google_ads") or {}
    email = campaign.get("email_campaign") or {}
    channel = st.selectbox(
        "Preview channel",
        ["LinkedIn", "Google Ads", "Email campaign", "Social content", "Success measures"],
        key=f"marketing_channel_{run_id}_{'edit' if allow_edit else 'view'}",
    )
    if channel == "LinkedIn":
        st.markdown("#### LinkedIn campaign preview")
        st.markdown(f"**{linkedin.get('headline', 'Headline not supplied')}**")
        render_rich_text_preview(None, linkedin.get("description_html"), linkedin.get("description", "Description not supplied."))
        st.caption(f"Call to action: {linkedin.get('call_to_action', 'Not specified')}")
        if linkedin:
            st.download_button("Download LinkedIn copy", f"{linkedin.get('headline','')}\n\n{linkedin.get('description','')}\n\nCTA: {linkedin.get('call_to_action','')}", file_name=f"LinkedIn_Campaign_{run_id}.txt", key=f"mkt_li_{run_id}")
    elif channel == "Google Ads":
        left, right = st.columns(2)
        with left:
            st.markdown("**Headlines**")
            for item in google.get("headlines", []):
                st.write(f"• {item}")
        with right:
            st.markdown("**Descriptions**")
            for item in google.get("descriptions", []):
                st.write(f"• {item}")
        if google:
            st.download_button("Download Google Ads copy", "HEADLINES\n" + "\n".join(google.get("headlines", [])) + "\n\nDESCRIPTIONS\n" + "\n".join(google.get("descriptions", [])), file_name=f"Google_Ads_{run_id}.txt", key=f"mkt_google_{run_id}")
    elif channel == "Email campaign":
        st.markdown(f"**Subject:** {email.get('subject', 'Not supplied')}")
        render_rich_text_preview(None, email.get("body_html"), email.get("body", "Email copy not supplied."))
        if email:
            st.download_button("Download marketing email copy", f"Subject: {email.get('subject','')}\n\n{email.get('body','')}", file_name=f"Marketing_Email_{run_id}.txt", key=f"mkt_email_{run_id}")
    elif channel == "Social content":
        social = campaign.get("social_media_post", "")
        if isinstance(social, dict):
            st.markdown(f"**{social.get('headline', '')}**")
            render_rich_text_preview(None, campaign.get("social_media_post_html"), social.get("content") or social.get("post", ""))
            st.caption(" ".join(social.get("hashtags", [])))
        else:
            render_rich_text_preview(None, campaign.get("social_media_post_html"), social or "No social content supplied.")
        if social:
            social_text = json.dumps(social, ensure_ascii=False, indent=2) if isinstance(social, dict) else str(social)
            st.download_button("Download social content", social_text, file_name=f"Social_Content_{run_id}.txt", key=f"mkt_social_{run_id}")
    else:
        for metric in campaign.get("success_metrics", []):
            st.markdown(f"- {metric}")


def render_execution_summary(result):
    """Render an interactive campaign report; keep raw JSON in the developer-only section."""
    summary = result.get("summary", {})
    run_id = str(result.get("run_id", "latest"))
    a, b, c, d = st.columns(4)
    a.metric("Specialists selected", summary.get("agents_selected", 0))
    b.metric("Completed", summary.get("agents_completed", 0))
    c.metric("Failed", summary.get("agents_failed", 0))
    d.metric("Workflow outcome", summary.get("overall_status", "Unknown"))

    campaign = result.get("campaign_context", {})
    if campaign:
        with st.expander("Campaign targeting and brief", expanded=False):
            render_campaign_brief(campaign)

    agent_rows = []
    for item in result.get("agents", []):
        agent_output = item.get("output") or {}
        agent_status = item.get("status", "Unknown")
        if agent_status == "COMPLETED" and agent_output.get("warning"):
            agent_status = "COMPLETED · WARNING"
        agent_rows.append({
            "Agent": item.get("agent_name") or item.get("agent", "Agent").replace("_", " ").title(),
            "Status": agent_status,
            "Deliverable": agent_output.get("description", item.get("error", "—")),
        })
    if agent_rows:
        st.markdown("### Agent execution scorecard")
        st.dataframe(pd.DataFrame(agent_rows), width="stretch", hide_index=True)

    lead_data = get_agent_output(result, "lead")
    marketing_data = get_agent_output(result, "marketing")
    communication_data = get_agent_output(result, "communication")
    presentation_output = next((
        item.get("output", {}) for item in result.get("agents", [])
        if item.get("agent") == "presentation" and item.get("status") == "COMPLETED"
    ), {})
    presentation_path = resolve_output_path(presentation_output.get("file"))

    tab_overview, tab_leads, tab_marketing, tab_communication, tab_presentation, tab_activity, tab_technical = st.tabs([
        "Overview", "Lead intelligence", "Marketing report", "Sales communication", "Presentation", "Activity", "Technical details"
    ])
    with tab_overview:
        st.markdown("### Campaign execution overview")
        if result.get("execution_plan", {}).get("recommended_strategy"):
            st.markdown("**Chief Sales Agent strategy**")
            st.write(result["execution_plan"]["recommended_strategy"])
        cols = st.columns(3)
        cols[0].metric("Campaign lead target", campaign.get("lead_target", "—"))
        cols[1].metric("Target cities", len(campaign.get("cities", [])))
        cols[2].metric("Target industries", len(campaign.get("industries", [])))
        st.markdown("**Expected output portfolio**")
        expected = [
            ("Qualified leads", bool(lead_data.get("leads")) if isinstance(lead_data, dict) else False),
            ("Marketing campaign", bool(marketing_data)),
            ("Sales communication drafts", bool(communication_data)),
            ("PowerPoint presentation", bool(presentation_path)),
        ]
        for label, ready in expected:
            st.write(("✅ " if ready else "⚠️ ") + label + (" ready" if ready else " not produced"))
    with tab_leads:
        _render_lead_report(lead_data, run_id)
    with tab_marketing:
        _render_marketing_report(marketing_data, run_id)
    with tab_communication:
        if communication_data:
            drafts = communication_data.get("prospect_drafts", [])
            st.metric("Prospect-specific drafts", len(drafts))
            if drafts:
                options = [d.get("company_name", f"Prospect {i+1}") for i, d in enumerate(drafts)]
                chosen = st.selectbox("Select prospect", options, key=f"report_comm_prospect_{run_id}")
                draft = drafts[options.index(chosen)]
                st.markdown(f"### {draft.get('company_name', chosen)}")
                st.caption(f"{draft.get('industry', '')} · {draft.get('city', '')} · Lead score: {draft.get('lead_score', '—')}")
                st.markdown("**Email subject**")
                st.write(draft.get("email_subject", ""))
                render_rich_text_preview("Email draft", draft.get("email_body_html"), draft.get("email_body", ""))
                render_rich_text_preview("LinkedIn message", draft.get("linkedin_message_html"), draft.get("linkedin_message", ""))
            else:
                intro = communication_data.get("introduction_email", {})
                st.markdown(f"**{intro.get('subject', 'Introduction email')}**")
                render_rich_text_preview("Email draft", intro.get("body_html"), intro.get("body", "No email body generated."))
                render_rich_text_preview("LinkedIn message", communication_data.get("linkedin_message_html"), communication_data.get("linkedin_message", ""))
        else:
            st.info("Sales Communication Agent did not produce an output in this run.")
    with tab_presentation:
        if presentation_path and presentation_path.exists():
            st.success(f"Presentation generated: {presentation_path.name}")
            st.download_button(
                "Download PowerPoint presentation", presentation_path.read_bytes(),
                file_name=presentation_path.name,
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                key=f"report_pptx_{run_id}",
            )
            try:
                from pptx import Presentation
                deck = Presentation(str(presentation_path))
                st.metric("Slides generated", len(deck.slides))
                for slide_no, slide in enumerate(deck.slides, 1):
                    text = [shape.text.strip() for shape in slide.shapes if hasattr(shape, "text") and shape.text.strip()]
                    title = text[1] if len(text) > 1 else (text[0] if text else f"Slide {slide_no}")
                    with st.expander(f"Slide {slide_no}: {title}"):
                        for item in text:
                            st.write(item)
            except Exception as exc:
                st.warning(f"PowerPoint preview could not be loaded: {exc}")
        else:
            st.warning("No PowerPoint was generated for this execution. The Presentation Agent may have failed; see the agent scorecard.")
    with tab_activity:
        events = result.get("events", [])
        if events:
            for event in events:
                stamp = str(event.get("timestamp", ""))
                st.write(f"**{stamp.replace('T', ' ')}** · {event.get('status', '')} · {event.get('message', '')}")
        else:
            st.info("No activity timeline was saved for this report.")
    with tab_technical:
        st.caption("Operational diagnostics are shown below. The machine-readable report is available as a download for administrators; raw JSON is not displayed in the business report.")
        diag_left, diag_right = st.columns(2)
        with diag_left:
            st.markdown("**Execution identifiers**")
            st.write(f"Run ID: {run_id}")
            st.write(f"Started: {result.get('started_at', '—')}")
            st.write(f"Completed: {result.get('completed_at', '—')}")
            st.write(f"Outcome: {summary.get('overall_status', '—')}")
        with diag_right:
            st.markdown("**Agent diagnostics**")
            for item in result.get("agents", []):
                label = item.get("agent_name") or item.get("agent", "Agent")
                err = item.get("error") or (item.get("output") or {}).get("warning")
                st.write(f"{label}: {item.get('status', 'Unknown')}")
                if err:
                    st.caption(str(err))
        report_path = resolve_output_path(result.get("_path") or result.get("report_file"))
        if report_path:
            st.download_button("Download technical workflow report (JSON)", report_path.read_bytes(), file_name=report_path.name, key=f"technical_report_{run_id}")


def render_workforce_page():
    render_page_title(
        "AI Workforce Control Centre",
        "Five specialist capabilities coordinated by the Chief Sales Agent."
    )

    latest = get_latest_result()

    # ---------------------------------------------------------
    # WORKFORCE CONFIGURATION
    # ---------------------------------------------------------
    # Four specialist agents are displayed around the Chief Sales Agent.
    # The Chief Sales Agent is the orchestration core and is also included
    # in the execution details below, so all five roles are represented.
    chief_agent = {
        "name": "Chief Sales Agent",
        "key": "chief",
        "icon": "✦",
        "description": "Planning and coordination.",
        "aliases": ["chief sales", "chief", "orchestrator"]
    }

    workforce = [
        {
            "name": "Lead Research Agent",
            "key": "lead",
            "icon": "◎",
            "description": "Prospect discovery.",
            "aliases": ["lead research", "lead", "research"]
        },
        {
            "name": "Marketing Agent",
            "key": "marketing",
            "icon": "◈",
            "description": "Campaign strategy.",
            "aliases": ["marketing"]
        },
        {
            "name": "Sales Communication Agent",
            "key": "communication",
            "icon": "⌁",
            "description": "Personalised outreach.",
            "aliases": ["sales communication", "communication", "outreach"]
        },
        {
            "name": "Presentation Agent",
            "key": "presentation",
            "icon": "▤",
            "description": "Presentation creation and customer-ready deliverables.",
            "aliases": ["presentation"]
        },
    ]

    # ---------------------------------------------------------
    # STATUS HELPERS
    # ---------------------------------------------------------
    def normalize_name(value):
        return str(value or "").lower().replace("_", " ").strip()

    def normalize_status(value):
        value = str(value or "").upper().strip()

        if value in ["SUCCESS", "COMPLETED", "DONE"]:
            return "COMPLETED"

        if value in ["FAILED", "ERROR"]:
            return "FAILED"

        if value in ["RUNNING", "IN_PROGRESS", "IN PROGRESS"]:
            return "RUNNING"

        if value in ["PENDING", "QUEUED"]:
            return "PENDING"

        return value or "UNKNOWN"

    def status_color(status):
        return {
            "COMPLETED": "#34d399",
            "FAILED": "#fb7185",
            "RUNNING": "#23d7f5",
            "PENDING": "#fbbf24",
            "NOT SELECTED": "#94a3b8",
            "NOT RECORDED": "#fbbf24",
            "STANDBY": "#94a3b8",
            "PARTIAL": "#fbbf24",
            "COMPLETED_WITH_WARNINGS": "#fbbf24",
            "COMPLETED · WARNING": "#fbbf24",
        }.get(status, "#94a3b8")

    agent_records = latest.get("agents", []) if latest else []

    def find_agent_record(config):
        for item in agent_records:
            record_name = normalize_name(
                item.get("agent", item.get("name", ""))
            )

            if any(alias in record_name for alias in config["aliases"]):
                return item

        return None

    selected_count = (
        latest.get("summary", {}).get("agents_selected", 0)
        if latest else 0
    )

    def get_agent_status(config):
        if not latest:
            return "STANDBY", None

        record = find_agent_record(config)

        if record:
            status = normalize_status(record.get("status"))
            if status == "COMPLETED" and (record.get("output") or {}).get("warning"):
                status = "COMPLETED · WARNING"
            return status, record

        # Only infer NOT SELECTED when the saved report contains
        # all selected agent records.
        if selected_count and len(agent_records) >= selected_count:
            return "NOT SELECTED", None

        return "NOT RECORDED", None

    # ---------------------------------------------------------
    # CHIEF SALES AGENT STATUS
    # ---------------------------------------------------------
    chief_status = "STANDBY"

    if latest:
        summary = latest.get("summary", {})
        overall = normalize_status(
            summary.get("overall_status", "UNKNOWN")
        )

        if overall in ["COMPLETED", "SUCCESS"]:
            chief_status = "COMPLETED"
        elif overall in ["FAILED", "ERROR"]:
            chief_status = "FAILED"
        elif overall in ["RUNNING", "PENDING"]:
            chief_status = overall
        elif overall in ["PARTIAL", "PARTIALLY_COMPLETED"]:
            chief_status = "PARTIAL"
        elif overall == "COMPLETED_WITH_WARNINGS":
            chief_status = "COMPLETED · WARNING"
        else:
            chief_status = overall

    # ---------------------------------------------------------
    # FUTURISTIC WORKFORCE STYLING
    # ---------------------------------------------------------
    st.markdown("""
    <style>
    .wf-section-label {
        color: #23d7f5;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 2px;
        text-transform: uppercase;
        margin: 18px 0 12px 0;
    }

    .wf-agent-card {
        background: linear-gradient(135deg, #102747, #0b1a31);
        border: 1px solid rgba(74, 160, 220, 0.30);
        border-radius: 13px;
        padding: 16px;
        min-height: 104px;
        margin-bottom: 10px;
    }

    .wf-agent-title {
        color: #eff6ff;
        font-size: 13px;
        font-weight: 750;
        margin-bottom: 8px;
    }

    .wf-agent-description {
        color: #9bb2d1;
        font-size: 11px;
        line-height: 1.5;
    }

    .wf-status {
        font-size: 9px;
        font-weight: 850;
        letter-spacing: 0.7px;
        text-align: right;
        margin-bottom: 10px;
    }

    .wf-core {
        background: radial-gradient(
            circle at center,
            #163d68 0%,
            #102744 48%,
            #0b1a30 100%
        );
        border: 1px solid rgba(35, 215, 245, 0.42);
        border-radius: 16px;
        padding: 22px 12px;
        text-align: center;
        min-height: 250px;
    }

    .wf-core-orb {
        width: 68px;
        height: 68px;
        margin: 12px auto;
        border-radius: 50%;
        background: linear-gradient(135deg, #23d7f5, #398bff, #a855f7);
        box-shadow: 0 0 30px rgba(35, 215, 245, 0.45);
        color: white;
        font-size: 35px;
        line-height: 68px;
    }

    .wf-core-title {
        color: #eff6ff;
        font-size: 14px;
        font-weight: 800;
    }

    .wf-core-subtitle {
        color: #9bb2d1;
        font-size: 9px;
        margin-top: 7px;
    }

    .wf-execution-card {
        background: #10213b;
        border: 1px solid rgba(74, 132, 190, 0.25);
        border-radius: 10px;
        padding: 13px 15px;
        margin: 8px 0;
    }

    .wf-execution-title {
        color: #eff6ff;
        font-size: 12px;
        font-weight: 750;
    }

    .wf-execution-message {
        color: #9bb2d1;
        font-size: 11px;
        margin-top: 5px;
        line-height: 1.5;
    }
    </style>
    """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # TOP KPI SECTION - SINGLE INSTANCE
    # ---------------------------------------------------------
    st.markdown(
        '<div class="wf-section-label">Workforce performance</div>',
        unsafe_allow_html=True
    )

    summary = latest.get("summary", {}) if latest else {}

    k1, k2, k3, k4 = st.columns(4)

    k1.metric(
        "Agents Selected",
        summary.get("agents_selected", 0) if latest else 0
    )
    k2.metric(
        "Completed",
        summary.get("agents_completed", 0) if latest else 0
    )
    k3.metric(
        "Failed",
        summary.get("agents_failed", 0) if latest else 0
    )
    k4.metric(
        "Workflow Outcome",
        summary.get("overall_status", "Standby") if latest else "Standby"
    )

    # ---------------------------------------------------------
    # WORKFORCE NETWORK
    # ---------------------------------------------------------
    st.markdown(
        '<div class="wf-section-label">Specialist workforce network</div>',
        unsafe_allow_html=True
    )

    left, centre, right = st.columns([1, 1.15, 1], gap="medium")

    with left:
        for config in workforce[:2]:
            status, record = get_agent_status(config)
            color = status_color(status)

            st.markdown(f"""
            <div class="wf-agent-card">
                <div class="wf-status" style="color:{color}">
                    ● {status}
                </div>
                <div class="wf-agent-title">
                    {config["icon"]} &nbsp; {config["name"]}
                </div>
                <div class="wf-agent-description">
                    {config["description"]}
                </div>
            </div>
            """, unsafe_allow_html=True)

    with centre:
        chief_color = status_color(chief_status)

        st.markdown(f"""
        <div class="wf-core">
            <div class="wf-section-label">Orchestration core</div>
            <div class="wf-core-orb">✦</div>
            <div class="wf-core-title">✦ Chief Sales Agent</div>
            <div class="wf-agent-description" style="margin-top:8px;">
                Planning and coordination
            </div>
            <div style="color:{chief_color};
                        font-size:10px;
                        font-weight:800;
                        margin-top:9px;">
                ● {chief_status}
            </div>
            <div class="wf-core-subtitle">
                PLAN · DELEGATE · COORDINATE · REPORT
            </div>
        </div>
        """, unsafe_allow_html=True)

    with right:
        for config in workforce[2:]:
            status, record = get_agent_status(config)
            color = status_color(status)

            st.markdown(f"""
            <div class="wf-agent-card">
                <div class="wf-status" style="color:{color}">
                    ● {status}
                </div>
                <div class="wf-agent-title">
                    {config["icon"]} &nbsp; {config["name"]}
                </div>
                <div class="wf-agent-description">
                    {config["description"]}
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.divider()

    # ---------------------------------------------------------
    # EXECUTION DETAILS
    # ---------------------------------------------------------
    st.markdown("### Latest Workforce Execution")

    if not latest:
        st.info(
            "No saved workflow report is available. "
            "Live API validation is intentionally deferred until final project testing."
        )
        return

    st.markdown("#### Agent Execution Details")

    if not agent_records:
        st.info("No individual agent execution records were found.")
    else:
        for config in [chief_agent] + workforce:
            if config is chief_agent:
                record = find_agent_record(chief_agent)
                status = (
                    normalize_status(record.get("status"))
                    if record
                    else chief_status
                )
            else:
                status, record = get_agent_status(config)

            if status == "NOT SELECTED":
                message = "This specialist was not selected for this workflow."
            elif status == "NOT RECORDED":
                message = "No execution status was recorded for this specialist."
            elif status == "COMPLETED":
                message = "Successfully completed its assigned task."
            elif status == "FAILED":
                error = str(
                    record.get("error", "Execution failed.")
                    if record else "Execution failed."
                )

                if (
                    "429" in error
                    or "RESOURCE_EXHAUSTED" in error
                    or "quota" in error.lower()
                ):
                    message = (
                        "Execution blocked by Gemini API quota. "
                        "Detailed API validation is deferred until final project testing."
                    )
                else:
                    message = error[:400]

            elif status == "RUNNING":
                message = "Currently processing its assigned task."
            elif status == "PENDING":
                message = "Waiting for execution."
            else:
                message = f"Execution status: {status}"

            color = status_color(status)

            st.markdown(f"""
            <div class="wf-execution-card">
                <div class="wf-execution-title">
                    {config["name"]}
                    <span style="float:right;color:{color};">
                        {status}
                    </span>
                </div>
                <div class="wf-execution-message">
                    {message}
                </div>
            </div>
            """, unsafe_allow_html=True)

    # ---------------------------------------------------------
    # EXECUTION ACTIVITY TIMELINE
    # ---------------------------------------------------------
    events = latest.get("events", [])

    with st.expander("Execution Activity Timeline"):
        if events:
            for event in events:
                if isinstance(event, dict):
                    event_time = event.get(
                        "timestamp",
                        event.get("time", "")
                    )
                    event_message = event.get(
                        "message",
                        event.get("event", str(event))
                    )

                    st.markdown(
                        f"**{event_time}** — {event_message}"
                    )
                else:
                    st.write(event)
        else:
            st.caption(
                "No separate execution event timeline was saved in this report."
            )

    # ---------------------------------------------------------
    # DEVELOPER REPORT
    # ---------------------------------------------------------
    with st.expander("Advanced diagnostics · download report", expanded=False):
        st.write(f"Run ID: {latest.get('run_id', '—')}")
        st.write(f"Outcome: {latest.get('summary', {}).get('overall_status', '—')}")
        st.write(f"Agent stages: {len(latest.get('agents', []))}")
        report_path = resolve_output_path(latest.get("_path") or latest.get("report_file"))
        if report_path:
            st.download_button("Download workflow report (JSON)", report_path.read_bytes(), file_name=report_path.name, key=f"workforce_report_{latest.get('run_id', 'latest')}")



def render_lead_page():
    """Display qualified prospect records from the existing lead workbook."""
    render_page_title(
        "Lead Intelligence",
        "Explore qualified prospect records generated by the RevenuePilot AI workforce.",
    )
    st.caption("Demonstration dataset only: company names tagged (Demo) are synthetic examples, not verified accounts or contacts. No email addresses are inferred.")

    lead_path = OUTPUT_DIR / "qualified_leads.xlsx"
    if not lead_path.exists():
        st.info(
            "No qualified-leads workbook is available yet. "
            "Run a campaign workflow to generate lead records."
        )
        st.caption(f"Expected file: {lead_path}")
        return

    try:
        leads = pd.read_excel(lead_path)
    except Exception as exc:
        st.error(f"Unable to read the qualified-leads workbook: {exc}")
        return

    if leads.empty:
        st.info("The qualified-leads workbook exists, but it contains no records.")
        return

    total_rows = len(leads)
    columns = leads.columns.tolist()
    search_col, filter_col = st.columns([2, 1])

    with search_col:
        search_text = st.text_input(
            "Search prospects",
            placeholder="Search across available lead fields...",
            key="lead_search",
        )

    with filter_col:
        selected_column = st.selectbox(
            "Filter by field",
            ["All fields"] + columns,
            key="lead_filter_column",
        )

    filtered = leads.copy()
    if search_text:
        if selected_column == "All fields":
            mask = filtered.astype(str).apply(
                lambda column: column.str.contains(
                    search_text, case=False, na=False, regex=False
                )
            ).any(axis=1)
        else:
            mask = filtered[selected_column].astype(str).str.contains(
                search_text, case=False, na=False, regex=False
            )
        filtered = filtered[mask]

    metric_a, metric_b, metric_c = st.columns(3)
    metric_a.metric("Total lead records", total_rows)
    metric_b.metric("Visible records", len(filtered))
    metric_c.metric("Available fields", len(columns))

    st.markdown("### Qualified prospect database")
    st.dataframe(filtered, width="stretch", hide_index=True)

    csv_data = filtered.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "Download visible leads (CSV)",
        data=csv_data,
        file_name="RevenuePilot_Qualified_Leads.csv",
        mime="text/csv",
        width="content",
    )

    with st.expander("Workbook details"):
        st.write("**Source:** outputs/qualified_leads.xlsx")
        st.write("**Columns:** " + ", ".join(columns))
        st.caption(
            "This view reports records present in the workbook. "
            "It does not infer contact status, conversion, or revenue."
        )




def _persist_marketing_update(latest, updated):
    output_path = CAMPAIGN_DIR / "marketing_campaign.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(updated, indent=2, ensure_ascii=False), encoding="utf-8")
    report_path = resolve_output_path((latest or {}).get("_path") or (latest or {}).get("report_file"))
    if report_path and report_path.exists():
        saved_report = read_json(report_path)
        for agent in saved_report.get("agents", []):
            if agent.get("agent") == "marketing" or agent.get("agent_name") == "Marketing Agent":
                agent.setdefault("output", {})["data"] = updated
                agent["output"]["file"] = str(output_path)
                agent["output"]["description"] = "Marketing assets edited and saved by the user"
        saved_report.setdefault("agent_results", {})["marketing"] = updated
        report_path.write_text(json.dumps(saved_report, indent=2, ensure_ascii=False), encoding="utf-8")
        saved_report["_path"] = str(report_path)
        st.session_state["workflow_result"] = saved_report


def render_marketing_page():
    render_page_title(
        "Marketing Studio",
        "Review, refine and export the channel assets created for the latest campaign.",
    )
    latest = get_latest_result()
    campaign = load_latest_marketing(latest)
    if not campaign:
        st.info("No marketing campaign is available yet. Complete a campaign workflow first.")
        return

    run_id = str(latest.get("run_id", "latest"))
    st.markdown(f"## {campaign.get('campaign_name', 'Marketing campaign')}")
    st.caption("Draft content only. Publishing and social-platform connections are intentionally deferred.")

    # Human-readable channel preview.
    _render_marketing_report(campaign, run_id, allow_edit=True)

    with st.expander("Edit campaign assets", expanded=False):
        linkedin = campaign.get("linkedin_campaign") or {}
        google = campaign.get("google_ads") or {}
        email = campaign.get("email_campaign") or {}
        social = campaign.get("social_media_post", "")
        social_text = social if isinstance(social, str) else (social.get("content") or social.get("post") or json.dumps(social, ensure_ascii=False))
        edit_key = f"marketing_edit_{run_id}"
        campaign_name = st.text_input("Campaign name", value=campaign.get("campaign_name", ""), key=f"{edit_key}_name")
        objective_editor = render_rich_text_editor("Campaign objective", campaign.get("campaign_objective_html") or campaign.get("campaign_objective", ""), key=f"{edit_key}_objective", height=105)
        strategy_editor = render_rich_text_editor("Campaign strategy", campaign.get("campaign_strategy_html") or campaign.get("campaign_strategy", ""), key=f"{edit_key}_strategy", height=155)
        audience_editor = render_rich_text_editor("Target audience", campaign.get("target_audience_html") or campaign.get("target_audience", ""), key=f"{edit_key}_audience", height=115)
        li_head = st.text_input("LinkedIn headline", value=linkedin.get("headline", ""), key=f"{edit_key}_li_head")
        li_desc_editor = render_rich_text_editor("LinkedIn description", linkedin.get("description_html") or linkedin.get("description", ""), key=f"{edit_key}_li_desc", height=145)
        li_cta = st.text_input("LinkedIn call to action", value=linkedin.get("call_to_action", ""), key=f"{edit_key}_li_cta")
        google_heads = st.text_area("Google Ads headlines (one per line)", value="\n".join(google.get("headlines", [])), key=f"{edit_key}_google_heads", height=90)
        google_desc = st.text_area("Google Ads descriptions (one per line)", value="\n".join(google.get("descriptions", [])), key=f"{edit_key}_google_desc", height=90)
        email_subject = st.text_input("Marketing email subject", value=email.get("subject", ""), key=f"{edit_key}_email_subject")
        email_body_editor = render_rich_text_editor("Marketing email body", email.get("body_html") or email.get("body", ""), key=f"{edit_key}_email_body", height=190)
        social_content_editor = render_rich_text_editor("Social content draft", campaign.get("social_media_post_html") or social_text, key=f"{edit_key}_social", height=160)
        if st.button("💾 Save marketing changes", type="primary", key=f"{edit_key}_save"):
            updated = dict(campaign)
            updated.update({
                "campaign_name": campaign_name,
                "campaign_objective": objective_editor["text"],
                "campaign_objective_html": objective_editor["html"],
                "campaign_strategy": strategy_editor["text"],
                "campaign_strategy_html": strategy_editor["html"],
                "target_audience": audience_editor["text"],
                "target_audience_html": audience_editor["html"],
                "linkedin_campaign": {**linkedin, "headline": li_head, "description": li_desc_editor["text"], "description_html": li_desc_editor["html"], "call_to_action": li_cta},
                "google_ads": {
                    **google,
                    "headlines": [line.strip() for line in google_heads.splitlines() if line.strip()],
                    "descriptions": [line.strip() for line in google_desc.splitlines() if line.strip()],
                },
                "email_campaign": {**email, "subject": email_subject, "body": email_body_editor["text"], "body_html": email_body_editor["html"]},
                "social_media_post": social_content_editor["text"],
                "social_media_post_html": social_content_editor["html"],
            })
            with st.spinner("Saving marketing campaign changes and updating the campaign report..."):
                _persist_marketing_update(latest, updated)
            st.toast("Marketing campaign changes saved.", icon="✅")
            st.success("Campaign assets updated locally. Nothing has been published to a social platform.")
            st.rerun()

    with st.expander("Export and diagnostics", expanded=False):
        st.caption("Download the structured campaign asset for integrations or archival. The editable content is shown above in business-readable form.")
        st.download_button("Download campaign asset (JSON)", json.dumps(campaign, ensure_ascii=False, indent=2), file_name=f"RevenuePilot_Campaign_{run_id}.json", mime="application/json", key=f"mkt_json_export_{run_id}")


def _campaign_message_fallback(target_company, campaign, subject_role="IT Infrastructure Leader"):
    campaign = campaign or {}
    product_name = campaign.get("product_name", "the selected solution")
    description = campaign.get("product_description", "")
    objective = campaign.get("objective", "explore potential improvement opportunities")
    industries = ", ".join(campaign.get("industries", []) or []) or "the selected industries"
    cities = ", ".join(campaign.get("cities", []) or []) or campaign.get("country", "the target market")
    subject = f"Exploring {product_name} with {target_company}"
    body = (
        f"Hello {subject_role},\n\n"
        f"I’m reaching out to introduce {product_name}. {description} "
        f"This campaign is focused on {industries} organisations across {cities}.\n\n"
        f"The objective is to {str(objective).lower()}. We would welcome a short conversation to understand "
        f"your current priorities and assess whether the solution may be relevant to your team.\n\n"
        f"Would you be open to a brief 20-minute introductory discussion? If another colleague is responsible "
        f"for this area, I would appreciate your guidance on the right contact.\n\n"
        f"Regards,\nRevenuePilot AI Demo Team"
    )
    return subject, body


def _persist_communication_update(latest, updated):
    output_path = CAMPAIGN_DIR / "sales_communication.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(updated, indent=2, ensure_ascii=False), encoding="utf-8")

    report_path = resolve_output_path((latest or {}).get("_path") or (latest or {}).get("report_file"))
    if report_path and report_path.exists():
        saved_report = read_json(report_path)
        for agent in saved_report.get("agents", []):
            if agent.get("agent") == "communication" or agent.get("agent_name") == "Sales Communication Agent":
                agent.setdefault("output", {})["data"] = updated
                agent["output"]["file"] = str(output_path)
                agent["output"]["description"] = "Sales communication drafts edited and saved by the user"
        saved_report.setdefault("agent_results", {})["communication"] = updated
        report_path.write_text(json.dumps(saved_report, indent=2, ensure_ascii=False), encoding="utf-8")
        saved_report["_path"] = str(report_path)
        st.session_state["workflow_result"] = saved_report


def render_communication_page():
    render_page_title(
        "Sales Communication Studio",
        "Create, format, review and export prospect-specific outreach. Messages are drafts only; nothing is sent automatically.",
    )
    latest = get_latest_result()
    communication = load_latest_communication(latest)
    if not communication:
        st.info("No sales communication package exists yet. Complete a campaign workflow first.")
        return

    drafts = communication.get("prospect_drafts", []) or []
    selected_index = 0
    if drafts:
        prospect_labels = [
            f"{d.get('company_name', f'Prospect {i + 1}')} · {d.get('industry', 'Industry not specified')} · {d.get('city', 'Location not specified')}"
            for i, d in enumerate(drafts)
        ]
        selected_label = st.selectbox("Choose prospect draft", prospect_labels, key=f"comm_prospect_{latest.get('run_id', 'latest')}")
        selected_index = prospect_labels.index(selected_label)
        selected_draft = drafts[selected_index]
    else:
        selected_draft = {}
        st.info(communication.get("lead_context_warning", "No qualified sample prospects were supplied. You can still edit a campaign-level introduction and create a self-addressed demo email."))

    target_company = selected_draft.get("company_name") or communication.get("customer", "Target Market Campaign")
    intro_obj = communication.get("introduction_email", {}) or {}
    intro_subject = selected_draft.get("email_subject") or intro_obj.get("subject", "")
    intro_body = selected_draft.get("email_body") or intro_obj.get("body", "")
    follow_obj = communication.get("follow_up_email", {}) or {}
    follow_subject = selected_draft.get("follow_up_subject") or follow_obj.get("subject", "")
    follow_body = selected_draft.get("follow_up_body") or follow_obj.get("body", "")
    linkedin_text = selected_draft.get("linkedin_message") or communication.get("linkedin_message", "")
    meeting_text = selected_draft.get("meeting_request") or communication.get("meeting_request", "")
    campaign = get_campaign_context(latest)
    if not intro_body or len(str(intro_body).strip()) < 90:
        intro_subject, intro_body = _campaign_message_fallback(target_company, campaign)
    if not follow_body or len(str(follow_body).strip()) < 70:
        _, follow_body = _campaign_message_fallback(target_company, campaign)
        follow_subject = follow_subject or f"Following up: {intro_subject}"
    if not linkedin_text or len(str(linkedin_text).strip()) < 40:
        linkedin_text = f"Hello, I’m reaching out about {campaign.get('product_name', 'our solution')} and would welcome a brief exchange about priorities in {', '.join(campaign.get('industries', []) or ['your sector'])}. Would you be open to connecting?"
    if not meeting_text or len(str(meeting_text).strip()) < 40:
        meeting_text = f"A suggested 20-minute discovery meeting with {target_company} to understand current priorities, share an overview of {campaign.get('product_name', 'the solution')}, and agree whether a deeper discussion would be useful."

    st.markdown(f"### Outreach for {target_company}")
    if selected_draft:
        st.caption(f"{selected_draft.get('industry', '')} · {selected_draft.get('city', '')} · Lead score: {selected_draft.get('lead_score', '—')} · Local demonstration prospect")
    st.caption("Review and personalise all text before use. Prospect email addresses are never invented.")

    settings = load_demo_email_settings()
    tab_email, tab_follow, tab_meeting, tab_demo = st.tabs([
        "Introduction email", "Follow-up & LinkedIn", "Meeting request", "Demo identity & exports"
    ])
    run_key = str(latest.get("run_id", "latest"))
    prospect_key = str(selected_index if drafts else "campaign")
    editor_prefix = f"{run_key}_{prospect_key}"

    with tab_email:
        st.markdown("#### Introduction email")
        subject = st.text_input("Email subject", value=intro_subject, key=f"comm_subject_{editor_prefix}")
        email_editor = render_rich_text_editor("Email body", selected_draft.get("email_body_html") or intro_obj.get("body_html") or intro_body, key=f"comm_intro_{editor_prefix}", height=245)
        render_rich_text_preview("Formatted preview", email_editor["html"], email_editor["text"])
        st.download_button(
            "Download email draft (TXT)",
            f"Subject: {subject}\n\n{email_editor['text']}",
            file_name=f"{target_company.replace(' ', '_')}_Introduction.txt",
            key=f"comm_txt_{editor_prefix}",
        )

    with tab_follow:
        st.markdown("#### Follow-up email")
        follow_subject_edit = st.text_input("Follow-up subject", value=follow_subject, key=f"comm_follow_subject_{editor_prefix}")
        follow_editor = render_rich_text_editor("Follow-up body", selected_draft.get("follow_up_body_html") or follow_body, key=f"comm_follow_{editor_prefix}", height=190)
        st.divider()
        st.markdown("#### LinkedIn connection message (draft only)")
        linkedin_editor = render_rich_text_editor("LinkedIn message", selected_draft.get("linkedin_message_html") or linkedin_text, key=f"comm_linkedin_{editor_prefix}", height=160)
        st.download_button(
            "Download LinkedIn draft", linkedin_editor["text"],
            file_name=f"{target_company.replace(' ', '_')}_LinkedIn.txt",
            key=f"comm_linkedin_download_{editor_prefix}",
        )

    with tab_meeting:
        st.markdown("#### Suggested meeting request")
        meeting_editor = render_rich_text_editor("Meeting request copy", selected_draft.get("meeting_request_html") or meeting_text, key=f"comm_meeting_{editor_prefix}", height=160)
        st.caption("This is suggested meeting copy only. No calendar invitation is created or sent.")

    with tab_demo:
        st.markdown("#### Demo email identity")
        st.info("Use your own email address as sender and participant for a self-addressed demonstration. Identity settings stay in the local project and are not sent to an LLM provider.")
        with st.form("demo_email_identity_form"):
            sender_name = st.text_input("Sender display name", value=settings.get("sender_name", "RevenuePilot AI Demo"))
            sender_email = st.text_input("Sender email", value=settings.get("sender_email", ""), placeholder="you@company.com")
            participant_name = st.text_input("Participant display name", value=settings.get("participant_name", "Demo Participant"))
            participant_email = st.text_input("Participant / recipient email", value=settings.get("participant_email", ""), placeholder="Use your own email for a demo")
            same_address = st.checkbox(
                "Use the sender email as the participant email",
                value=bool(settings.get("sender_email") and settings.get("sender_email") == settings.get("participant_email")),
                help="For a self-addressed demo, the same mailbox is used in From and To.",
            )
            save_identity = st.form_submit_button("Save demo email identity", type="primary", width="stretch")
        if save_identity:
            if not valid_email(sender_email):
                st.error("Enter a valid sender email address.")
            else:
                if same_address:
                    participant_email = sender_email
                if not valid_email(participant_email):
                    st.error("Enter a valid participant email address or select the same-address option.")
                else:
                    saved_identity = {
                        "sender_name": sender_name.strip() or "RevenuePilot AI Demo",
                        "sender_email": sender_email.strip(),
                        "participant_name": participant_name.strip() or "Demo Participant",
                        "participant_email": participant_email.strip(),
                    }
                    settings_path = BASE_DIR / "config" / "demo_email_settings.json"
                    settings_path.parent.mkdir(parents=True, exist_ok=True)
                    with st.spinner("Saving demo email identity..."):
                        settings_path.write_text(json.dumps(saved_identity, indent=2), encoding="utf-8")
                    st.toast("Demo sender and participant saved.", icon="✅")
                    st.success("Demo identity saved locally.")
                    st.rerun()

        st.markdown("#### Email draft preview")
        st.write(f"**From:** {settings.get('sender_name')} <{settings.get('sender_email') or 'not configured'}>")
        st.write(f"**To:** {settings.get('participant_name')} <{settings.get('participant_email') or 'not configured'}>")
        st.write(f"**Subject:** {subject}")
        render_rich_text_preview("Message", email_editor["html"], email_editor["text"])
        if valid_email(settings.get("sender_email")) and valid_email(settings.get("participant_email")):
            message = EmailMessage()
            sender_label = str(settings.get("sender_name") or "RevenuePilot AI Demo").replace("\r", " ").replace("\n", " ")
            participant_label = str(settings.get("participant_name") or "Demo Participant").replace("\r", " ").replace("\n", " ")
            message["From"] = f"{sender_label} <{settings.get('sender_email')}>"
            message["To"] = f"{participant_label} <{settings.get('participant_email')}>"
            message["Subject"] = str(subject or "RevenuePilot AI Demo Outreach").replace("\r", " ").replace("\n", " ")
            message["X-Unsent"] = "1"
            message.set_content(email_editor["text"] + "\n\n---\nGenerated by RevenuePilot AI. Draft only; not sent.")
            message.add_alternative(sanitize_rich_html(email_editor["html"]), subtype="html")
            st.download_button(
                "Download self-addressed email draft (.eml)", message.as_bytes(),
                file_name=f"RevenuePilot_Demo_{target_company.replace(' ', '_')}.eml",
                mime="message/rfc822", key=f"comm_eml_{editor_prefix}",
            )
        else:
            st.warning("Save valid sender and participant email addresses to enable the .eml demo export.")
        st.caption("The .eml file opens as a draft in a compatible desktop mail client. RevenuePilot AI does not send the email.")

    if st.button("💾 Save communication drafts", type="primary", width="stretch", key=f"save_communication_{editor_prefix}"):
        updated = json.loads(json.dumps(communication))
        if drafts:
            updated_draft = updated.get("prospect_drafts", [])[selected_index]
            updated_draft.update({
                "email_subject": subject,
                "email_body": email_editor["text"],
                "email_body_html": email_editor["html"],
                "follow_up_subject": follow_subject_edit,
                "follow_up_body": follow_editor["text"],
                "follow_up_body_html": follow_editor["html"],
                "linkedin_message": linkedin_editor["text"],
                "linkedin_message_html": linkedin_editor["html"],
                "meeting_request": meeting_editor["text"],
                "meeting_request_html": meeting_editor["html"],
            })
        else:
            updated.setdefault("introduction_email", {}).update({"subject": subject, "body": email_editor["text"], "body_html": email_editor["html"]})
            updated.setdefault("follow_up_email", {}).update({"subject": follow_subject_edit, "body": follow_editor["text"], "body_html": follow_editor["html"]})
            updated.update({
                "linkedin_message": linkedin_editor["text"],
                "linkedin_message_html": linkedin_editor["html"],
                "meeting_request": meeting_editor["text"],
                "meeting_request_html": meeting_editor["html"],
            })
        with st.spinner("Saving formatted communication drafts and updating the campaign report..."):
            _persist_communication_update(latest, updated)
        st.toast("Communication drafts saved successfully.", icon="✅")
        st.success("Your formatted drafts have been saved locally. No messages were sent.")
        st.rerun()

    with st.expander("Export and diagnostics", expanded=False):
        st.caption("Download the machine-readable communication file only when needed for integration or archival.")
        st.download_button(
            "Download communication data (JSON)",
            json.dumps(communication, ensure_ascii=False, indent=2),
            file_name=f"RevenuePilot_Communication_{run_key}.json",
            mime="application/json", key=f"comm_json_{editor_prefix}",
        )

def _preview_powerpoint(path, preview_key):
    try:
        from pptx import Presentation
        deck = Presentation(str(path))
        st.metric("Slides", len(deck.slides))
        for slide_no, slide in enumerate(deck.slides, start=1):
            text_items = [shape.text.strip() for shape in slide.shapes if hasattr(shape, "text") and shape.text.strip()]
            title = text_items[1] if len(text_items) > 1 else (text_items[0] if text_items else f"Slide {slide_no}")
            with st.expander(f"Slide {slide_no}: {title}", expanded=False):
                for item in text_items:
                    st.write(item)
    except Exception as exc:
        st.warning(f"Slide preview unavailable: {exc}")


def render_presentation_page():
    render_page_title(
        "Presentation Studio",
        "Generate, inspect and download customer-ready PowerPoint sales decks.",
    )
    latest = get_latest_result()
    latest_presentation = next((
        item.get("output", {}) for item in latest.get("agents", [])
        if item.get("agent") == "presentation" and item.get("status") == "COMPLETED"
    ), {}) if isinstance(latest, dict) else {}
    latest_file = resolve_output_path(latest_presentation.get("file"))

    if latest_presentation:
        st.success("Presentation Agent completed in the latest workflow.")
        if latest_file:
            st.markdown(f"### Latest campaign deck · {latest_file.name}")
            st.download_button(
                "Download latest PowerPoint", latest_file.read_bytes(), file_name=latest_file.name,
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                key=f"latest_presentation_{latest.get('run_id', 'latest')}",
            )
            _preview_powerpoint(latest_file, f"latest_{latest.get('run_id', 'latest')}")
    else:
        st.warning("The selected workflow did not record a completed Presentation Agent. You can generate a deck from the latest campaign context below.")

    campaign_context = get_campaign_context(latest)
    if st.button("✨ Generate presentation from latest campaign", type="primary", width="stretch", key="manual_generate_presentation"):
        if not campaign_context:
            st.error("Prepare a campaign brief first, or select a workflow with a saved campaign context.")
        else:
            try:
                from agents.presentation_agent import generate_presentation_content, create_powerpoint, save_presentation_content
                lead_context = get_agent_output(latest, "lead")
                marketing_context = get_agent_output(latest, "marketing") or read_json(CAMPAIGN_DIR / "marketing_campaign.json")
                communication_context = get_agent_output(latest, "communication") or read_json(CAMPAIGN_DIR / "sales_communication.json")
                run_key = datetime.now().strftime("manual_%Y%m%d_%H%M%S")
                with st.spinner("Presentation Agent is preparing the slide narrative and PowerPoint deck..."):
                    content = generate_presentation_content(
                        "Target Market Campaign",
                        ", ".join(campaign_context.get("industries", [])),
                        campaign_context=campaign_context,
                        lead_context=lead_context,
                        marketing_context=marketing_context,
                        communication_context=communication_context,
                    )
                    deck_path = create_powerpoint(content, run_id=run_key)
                    save_presentation_content(content, run_id=run_key)
                st.toast("PowerPoint presentation generated successfully.", icon="✅")
                st.success(f"Presentation created: {deck_path.name}")
                st.download_button(
                    "Download generated PowerPoint", deck_path.read_bytes(), file_name=deck_path.name,
                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    key=f"manual_pptx_download_{run_key}",
                )
                _preview_powerpoint(deck_path, run_key)
            except Exception as exc:
                st.toast("Presentation generation failed.", icon="❌")
                st.error(f"Unable to generate the PowerPoint: {exc}")

    st.divider()
    st.markdown("### Presentation library")
    files = sorted(PRESENTATION_DIR.glob("*.pptx"), key=lambda item: item.stat().st_mtime, reverse=True) if PRESENTATION_DIR.exists() else []
    if not files:
        st.info("No PowerPoint files are available yet. Run the full campaign or generate from the latest campaign above.")
        return
    st.caption(f"{len(files)} PowerPoint file(s) in the local library.")
    for index, path in enumerate(files):
        with st.container(border=True):
            left, right = st.columns([3, 1])
            with left:
                st.markdown(f"#### 📑 {path.stem.replace('_', ' ')}")
                st.caption(f"{path.stat().st_size / 1024:.1f} KB · {datetime.fromtimestamp(path.stat().st_mtime).strftime('%d %b %Y, %I:%M %p')}")
            with right:
                st.download_button(
                    "Download PPTX", path.read_bytes(), file_name=path.name,
                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    key=f"presentation_library_{index}", width="stretch",
                )
            _preview_powerpoint(path, f"library_{index}")


def render_workflow_page():
    render_page_title(
        "Workflow Monitor",
        "Interactive campaign reports, specialist outcomes and downloadable deliverables.",
    )
    reports = get_reports()
    if not reports:
        st.info("No workflow execution has been recorded yet.")
        return

    rows = []
    report_map = {}
    for report in reports:
        run_id = str(report.get("run_id", "Unknown"))
        report_map[run_id] = report
        summary = report.get("summary", {})
        rows.append({
            "Run ID": run_id,
            "Started": report.get("started_at", ""),
            "Specialists selected": summary.get("agents_selected", 0),
            "Completed": summary.get("agents_completed", 0),
            "Failed": summary.get("agents_failed", 0),
            "Outcome": summary.get("overall_status", "Unknown"),
        })
    frame = pd.DataFrame(rows)
    f1, f2 = st.columns([1, 2])
    with f1:
        states = sorted(frame["Outcome"].dropna().unique().tolist())
        chosen_states = st.multiselect("Filter outcome", states, default=states)
    with f2:
        query = st.text_input("Search run ID", placeholder="Enter part of a run ID", key="workflow_run_search")
    filtered = frame[frame["Outcome"].isin(chosen_states)]
    if query:
        filtered = filtered[filtered["Run ID"].astype(str).str.contains(query, case=False, regex=False)]
    m1, m2, m3 = st.columns(3)
    m1.metric("Total runs", len(frame))
    m2.metric("Visible runs", len(filtered))
    m3.metric("Completed specialist tasks", int(filtered["Completed"].sum()) if not filtered.empty else 0)
    st.dataframe(filtered, width="stretch", hide_index=True)

    if filtered.empty:
        st.info("No runs match the current filters.")
        return
    run_ids = filtered["Run ID"].tolist()
    selected_run = st.selectbox("Open interactive campaign report", run_ids, index=0, key="workflow_selected_run")
    selected_report = report_map[selected_run]
    st.markdown(f"### Campaign report · {selected_run}")
    render_execution_summary(selected_report)



# -------------------- NAVIGATION --------------------

st.sidebar.markdown(
    """
    <div style="padding:7px 4px 13px;">
      <div style="font-size:1.02rem;font-weight:800;letter-spacing:.04em;color:#f3f8ff;">◈ REVENUEPILOT AI</div>
      <div style="font-size:.66rem;letter-spacing:.15em;color:#80bde9;margin-top:5px;">AUTONOMOUS SALES PLATFORM</div>
      <div style="height:1px;background:linear-gradient(90deg,#3b8ed8,transparent);margin-top:15px;"></div>
    </div>
    """,
    unsafe_allow_html=True,
)
pages = [
    "◈  Executive Dashboard",
    "＋  Campaign Builder",
    "✧  AI Workforce",
    "◎  Lead Intelligence",
    "▣  Marketing Studio",
    "✉  Sales Communication",
    "▤  Presentation Studio",
    "◷  Workflow Monitor",
    "⚙  LLM Provider Control",
]
page_routes = {
    "◈  Executive Dashboard": "Executive Dashboard",
    "＋  Campaign Builder": "Campaign Builder",
    "✧  AI Workforce": "AI Workforce",
    "◎  Lead Intelligence": "Lead Intelligence",
    "▣  Marketing Studio": "Marketing Studio",
    "✉  Sales Communication": "Sales Communication",
    "▤  Presentation Studio": "Presentation Studio",
    "◷  Workflow Monitor": "Workflow Monitor",
    "⚙  LLM Provider Control": "LLM Provider Control",
}
default_route = st.session_state.get("navigation_choice", "Executive Dashboard")
default_page = next((label for label, route in page_routes.items() if route == default_route), pages[0])
default_index = pages.index(default_page) if default_page in pages else 0
selected_page = st.sidebar.radio(
    "Workspace",
    pages,
    index=default_index,
    label_visibility="collapsed",
)
selected_route = page_routes[selected_page]
st.session_state["navigation_choice"] = selected_route

st.sidebar.divider()
st.sidebar.markdown("**Platform status**")
st.sidebar.markdown("🟢 Application online")
st.sidebar.caption("AI execution uses the configured multi-LLM failover chain.")

render_header()

if selected_route == "Executive Dashboard":
    render_dashboard()
elif selected_route == "Campaign Builder":
    render_campaign_page()
elif selected_route == "AI Workforce":
    render_workforce_page()
elif selected_route == "Lead Intelligence":
    render_lead_page()
elif selected_route == "Marketing Studio":
    render_marketing_page()
elif selected_route == "Sales Communication":
    render_communication_page()
elif selected_route == "Presentation Studio":
    render_presentation_page()
elif selected_route == "Workflow Monitor":
    render_workflow_page()
elif selected_route == "LLM Provider Control":
    render_llm_control_page()
