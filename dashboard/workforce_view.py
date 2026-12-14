from pathlib import Path
import html
import streamlit as st


AGENT_DEFINITIONS = [
    {
        "key": "chief_sales",
        "match": ("chief sales", "chief_sales", "orchestrator"),
        "name": "Chief Sales Agent",
        "role": "Mission control · planning and coordination",
        "icon": "✦",
        "accent": "#23d7f5",
        "description": "Coordinates the sales workflow, interprets the campaign brief and directs specialist work.",
    },
    {
        "key": "lead_research",
        "match": ("lead research", "lead_research", "research"),
        "name": "Lead Research Agent",
        "role": "Prospect discovery · qualification",
        "icon": "◎",
        "accent": "#38bdf8",
        "description": "Researches target accounts and prepares lead intelligence for the sales workflow.",
    },
    {
        "key": "marketing",
        "match": ("marketing",),
        "name": "Marketing Agent",
        "role": "Campaign strategy · content",
        "icon": "◈",
        "accent": "#a78bfa",
        "description": "Develops campaign strategy and marketing assets for the selected offer and audience.",
    },
    {
        "key": "sales_communication",
        "match": ("sales communication", "communication", "outreach"),
        "name": "Sales Communication Agent",
        "role": "Personalised outreach · messaging",
        "icon": "⌁",
        "accent": "#f0abfc",
        "description": "Prepares customer-facing sales communication and outreach drafts.",
    },
    {
        "key": "presentation",
        "match": ("presentation",),
        "name": "Presentation Agent",
        "role": "Customer presentations · deliverables",
        "icon": "▤",
        "accent": "#fbbf24",
        "description": "Creates presentation material and customer-ready deliverables.",
    },
]


def _normalise(value):
    return str(value or "").strip().casefold().replace("_", " ").replace("-", " ")


def _status_colour(status):
    status = _normalise(status)
    if status in {"completed", "complete", "success", "succeeded"}:
        return "#34d399"
    if status in {"failed", "error"}:
        return "#fb7185"
    if status in {"running", "in progress", "started", "processing"}:
        return "#38bdf8"
    if status in {"skipped", "cancelled", "canceled"}:
        return "#fbbf24"
    return "#8ba5c7"


def _status_label(status):
    return str(status or "Standby").replace("_", " ").title()


def _agent_records(result):
    records = result.get("agents", []) if isinstance(result, dict) else []
    if not isinstance(records, list):
        return []
    return [item for item in records if isinstance(item, dict)]


def _find_agent_record(definition, records):
    aliases = tuple(_normalise(x) for x in definition["match"])
    for record in records:
        name = _normalise(record.get("agent") or record.get("name") or record.get("agent_name"))
        if name and any(alias in name or name in alias for alias in aliases):
            return record
    return None


def _agent_card(definition, record, has_run):
    status = record.get("status", "Unknown") if record else ("Awaiting execution" if has_run else "Standby")
    colour = _status_colour(status)
    status_text = _status_label(status)
    safe_name = html.escape(definition["name"])
    safe_role = html.escape(definition["role"])
    st.markdown(
        f"""
        <div class="wf-agent-card" style="--agent-accent:{definition['accent']};">
          <div class="wf-agent-top">
            <div class="wf-agent-icon">{definition['icon']}</div>
            <div class="wf-agent-state"><span style="background:{colour};"></span>{html.escape(status_text)}</div>
          </div>
          <div class="wf-agent-name">{safe_name}</div>
          <div class="wf-agent-role">{safe_role}</div>
          <div class="wf-agent-footer"><span>Specialist unit</span><span>● Connected to command core</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_styles():
    st.markdown(
        """
        <style>
        .wf-hero {
          position:relative; overflow:hidden; padding:23px 26px; margin:0 0 18px;
          border:1px solid rgba(35,215,245,.32); border-radius:18px;
          background:radial-gradient(circle at 85% 18%,rgba(35,215,245,.16),transparent 25%),
                     linear-gradient(110deg,rgba(8,29,55,.98),rgba(17,42,80,.96) 58%,rgba(47,29,91,.92));
        }
        .wf-kicker { color:#23d7f5; font-size:.7rem; font-weight:800; letter-spacing:.18em; text-transform:uppercase; }
        .wf-hero-title { color:#f4f9ff; font-size:1.85rem; font-weight:850; margin:6px 0 4px; }
        .wf-hero-sub { color:#a9bfdc; font-size:.9rem; }
        .wf-agent-card {
          min-height:154px; border:1px solid color-mix(in srgb,var(--agent-accent) 35%,#23415f);
          border-radius:15px; padding:14px 15px; margin-bottom:12px;
          background:linear-gradient(145deg,rgba(15,38,70,.96),rgba(7,23,44,.97));
          box-shadow:0 10px 24px rgba(0,0,0,.16); position:relative; overflow:hidden;
        }
        .wf-agent-card:before {
          content:""; position:absolute; left:0; top:0; bottom:0; width:3px;
          background:var(--agent-accent); box-shadow:0 0 14px var(--agent-accent);
        }
        .wf-agent-top { display:flex; justify-content:space-between; align-items:center; margin-bottom:12px; }
        .wf-agent-icon {
          width:36px;height:36px;display:flex;align-items:center;justify-content:center;
          border-radius:11px;color:var(--agent-accent);font-size:1.35rem;
          background:color-mix(in srgb,var(--agent-accent) 13%,transparent);
          border:1px solid color-mix(in srgb,var(--agent-accent) 35%,transparent);
        }
        .wf-agent-state { font-size:.69rem;color:#b7cbe3;display:flex;align-items:center;gap:6px; }
        .wf-agent-state span { width:7px;height:7px;border-radius:50%;display:inline-block;box-shadow:0 0 9px currentColor; }
        .wf-agent-name { color:#f1f7ff;font-size:.96rem;font-weight:800; }
        .wf-agent-role { color:#91aaca;font-size:.74rem;margin-top:4px;min-height:32px; }
        .wf-agent-footer { border-top:1px solid rgba(120,160,205,.13);margin-top:10px;padding-top:8px;
                           display:flex;justify-content:space-between;gap:8px;color:#7894b8;font-size:.62rem; }
        .wf-core-panel {
          border:1px solid rgba(35,215,245,.25);border-radius:17px;padding:19px 15px;
          text-align:center;min-height:220px;
          background:radial-gradient(circle at 50% 38%,rgba(35,215,245,.14),transparent 52%),
                     linear-gradient(145deg,rgba(10,29,54,.95),rgba(12,24,50,.94));
        }
        .wf-core-orb {
          width:88px;height:88px;margin:8px auto 12px;border-radius:50%;
          display:flex;align-items:center;justify-content:center;font-size:2.55rem;color:#fff;
          background:radial-gradient(circle at 32% 25%,#b9f7ff,#258bdc 48%,#623ab4 82%);
          border:1px solid rgba(180,235,255,.7);
          box-shadow:0 0 23px rgba(35,215,245,.45),0 0 58px rgba(105,78,255,.24);
        }
        .wf-core-label { color:#eff8ff;font-weight:850;font-size:1rem; }
        .wf-core-caption { color:#8faaca;font-size:.72rem;margin-top:4px; }
        .wf-connection { color:#23d7f5;font-size:.72rem;letter-spacing:.12em;margin:10px 0; }
        .wf-panel {
          border:1px solid rgba(90,140,195,.22);border-radius:14px;
          background:rgba(10,28,53,.72);padding:15px 17px;margin:8px 0;
        }
        .wf-panel-title { color:#23d7f5;font-size:.72rem;font-weight:800;letter-spacing:.14em;text-transform:uppercase;margin-bottom:9px; }
        .wf-event { border-left:2px solid rgba(35,215,245,.55);padding:2px 0 9px 12px;margin:0 0 8px 4px; }
        .wf-event-time { color:#6f8db3;font-size:.68rem; }
        .wf-event-message { color:#d9e8fa;font-size:.82rem;margin-top:2px; }
        .wf-muted { color:#91aaca;font-size:.8rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_workforce_dashboard(latest_result=None):
    """Render an enhanced workforce UI using only saved workflow result data."""
    _render_styles()
    result = latest_result if isinstance(latest_result, dict) else {}
    has_run = bool(result)
    records = _agent_records(result)
    summary = result.get("summary", {}) if has_run else {}
    events = result.get("events", []) if has_run else []
    deliverables = result.get("deliverables", []) if has_run else []

    st.markdown(
        """
        <div class="wf-hero">
          <div class="wf-kicker">✦ Autonomous sales workforce · operations view</div>
          <div class="wf-hero-title">AI Workforce Command Centre</div>
          <div class="wf-hero-sub">Monitor specialist agents, inspect execution outcomes and review generated deliverables.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    selected = summary.get("agents_selected", len(records)) if has_run else 0
    completed = summary.get("agents_completed", sum(
        1 for x in records if _normalise(x.get("status")) == "completed"
    )) if has_run else 0
    failed = summary.get("agents_failed", sum(
        1 for x in records if _normalise(x.get("status")) == "failed"
    )) if has_run else 0
    overall = summary.get("overall_status", "No execution yet") if has_run else "Standby"

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Agents selected", selected)
    k2.metric("Completed", completed)
    k3.metric("Failed", failed)
    k4.metric("Workflow status", str(overall).replace("_", " ").title())

    st.markdown('<div class="wf-panel-title">WORKFORCE NETWORK</div>', unsafe_allow_html=True)

    # Central command core and specialist units. Statuses are derived from the last saved run.
    top_left, core, top_right = st.columns([1, 1.15, 1], gap="medium")
    definitions = AGENT_DEFINITIONS
    with top_left:
        for definition in definitions[:2]:
            _agent_card(definition, _find_agent_record(definition, records), has_run)
    with core:
        st.markdown(
            """
            <div class="wf-core-panel">
              <div class="wf-panel-title">ORCHESTRATION CORE</div>
              <div class="wf-core-orb">✦</div>
              <div class="wf-core-label">Chief Sales Agent</div>
              <div class="wf-core-caption">Plan · Delegate · Coordinate · Report</div>
              <div class="wf-connection">↙ &nbsp; SPECIALIST NETWORK &nbsp; ↘</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with top_right:
        for definition in definitions[2:4]:
            _agent_card(definition, _find_agent_record(definition, records), has_run)

    lower_left, lower_right = st.columns([1, 1], gap="medium")
    with lower_left:
        _agent_card(definitions[4], _find_agent_record(definitions[4], records), has_run)
    with lower_right:
        st.markdown(
            """
            <div class="wf-core-panel" style="min-height:154px;">
              <div class="wf-panel-title">WORKFLOW OUTPUT</div>
              <div class="wf-core-orb" style="width:65px;height:65px;font-size:1.8rem;">⇢</div>
              <div class="wf-core-label">Deliverables & intelligence</div>
              <div class="wf-core-caption">Generated outputs are available below when recorded by the workflow.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()
    tab_overview, tab_agents, tab_activity, tab_outputs = st.tabs(
        ["◈ Overview", "◎ Agent details", "⌁ Activity timeline", "▤ Deliverables"]
    )

    with tab_overview:
        a, b = st.columns([1.2, 1], gap="large")
        with a:
            st.markdown("#### Latest mission")
            if has_run:
                st.write(f"**Run ID:** {result.get('run_id', 'Not recorded')}")
                st.write(f"**Started:** {result.get('started_at', 'Not recorded')}")
                st.write(f"**Overall status:** {_status_label(overall)}")
                if result.get("campaign"):
                    st.json(result["campaign"])
            else:
                st.info("No workflow execution has been recorded yet. The workforce is in standby.")
        with b:
            st.markdown("#### Execution health")
            denominator = max(int(selected or 0), 1)
            completion_pct = round((int(completed or 0) / denominator) * 100)
            failure_pct = round((int(failed or 0) / denominator) * 100)
            st.progress(min(completion_pct, 100), text=f"Completion · {completion_pct}%")
            st.progress(min(failure_pct, 100), text=f"Failure · {failure_pct}%")
            st.caption("Percentages are calculated from the latest saved execution summary.")

    with tab_agents:
        options = [d["name"] for d in definitions]
        chosen = st.selectbox("Select a specialist agent", options, key="wf_agent_detail")
        definition = next(d for d in definitions if d["name"] == chosen)
        record = _find_agent_record(definition, records)
        st.markdown(f"### {definition['icon']} {definition['name']}")
        st.write(definition["description"])
        if record:
            st.write(f"**Status:** {_status_label(record.get('status'))}")
            for key in ("task", "message", "output", "result", "error"):
                value = record.get(key)
                if value not in (None, "", [], {}):
                    st.markdown(f"**{key.replace('_', ' ').title()}**")
                    if isinstance(value, (dict, list)):
                        st.json(value)
                    else:
                        st.write(value)
            with st.expander("Agent record · raw data"):
                st.json(record)
        else:
            st.info("No individual execution record for this agent is present in the latest workflow result.")

    with tab_activity:
        st.markdown("#### Execution event stream")
        if events:
            for event in events[-30:]:
                if not isinstance(event, dict):
                    continue
                timestamp = str(event.get("timestamp", ""))
                time_label = timestamp[11:19] if len(timestamp) >= 19 else timestamp or "Time unavailable"
                status = _status_label(event.get("status", "Event"))
                message = html.escape(str(event.get("message", "Workflow event")))
                st.markdown(
                    f"""
                    <div class="wf-event">
                      <div class="wf-event-time">{html.escape(time_label)} · {html.escape(status)}</div>
                      <div class="wf-event-message">{message}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("The latest saved report does not contain an event timeline.")

    with tab_outputs:
        st.markdown("#### Generated deliverables")
        if deliverables:
            for index, item in enumerate(deliverables):
                if not isinstance(item, dict):
                    continue
                st.markdown(f"**{index + 1}. {item.get('description', 'Deliverable')}**")
                file_value = item.get("file")
                if file_value:
                    path = Path(file_value)
                    if not path.is_absolute():
                        path = Path.cwd() / path
                    if path.exists() and path.is_file():
                        st.download_button(
                            f"Download {path.name}",
                            path.read_bytes(),
                            file_name=path.name,
                            key=f"wf_output_{index}_{result.get('run_id', 'latest')}",
                        )
                    else:
                        st.caption(f"Output path recorded but file is not present: {file_value}")
        else:
            st.info("No deliverables are recorded in the latest workflow result.")

    if has_run:
        with st.expander("Technical view · complete workflow result"):
            st.json(result)
