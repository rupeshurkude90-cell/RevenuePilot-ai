import streamlit as st


def apply_theme():
    """Apply the RevenuePilot AI futuristic operations-platform theme."""
    st.markdown(
        """
        <style>
        :root {
            --rp-bg: #061226;
            --rp-panel: #0c1d38;
            --rp-panel-2: #10264a;
            --rp-line: rgba(74, 132, 190, .25);
            --rp-text: #eff6ff;
            --rp-muted: #9bb2d1;
            --rp-cyan: #23d7f5;
            --rp-blue: #398bff;
            --rp-purple: #a855f7;
            --rp-green: #34d399;
            --rp-red: #fb7185;
            --rp-amber: #fbbf24;
        }

        html, body, [class*="css"] { font-family: Inter, ui-sans-serif, system-ui, sans-serif; }
        .stApp {
            color: var(--rp-text);
            background:
                radial-gradient(ellipse at 78% 0%, rgba(35, 215, 245, .12), transparent 34%),
                radial-gradient(ellipse at 10% 24%, rgba(168, 85, 247, .10), transparent 32%),
                linear-gradient(145deg, #050d1b 0%, var(--rp-bg) 52%, #08172d 100%);
        }
        [data-testid="stHeader"] { background: rgba(5, 13, 27, .72); }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #071326 0%, #0a1b33 100%);
            border-right: 1px solid var(--rp-line);
        }
        [data-testid="stSidebar"] * { color: var(--rp-text); }
        .block-container { max-width: 1680px; padding-top: 1.25rem; padding-bottom: 2.8rem; }
        h1, h2, h3, h4 { color: var(--rp-text); letter-spacing: -.025em; }
        p, label, [data-testid="stCaptionContainer"] { color: var(--rp-muted); }

        /* Sidebar navigation */
        [data-testid="stSidebar"] [role="radiogroup"] { gap: .35rem; }
        [data-testid="stSidebar"] [role="radiogroup"] label {
            background: rgba(14, 35, 63, .52);
            border: 1px solid transparent;
            border-radius: 10px;
            padding: .58rem .72rem;
            transition: all .18s ease;
        }
        [data-testid="stSidebar"] [role="radiogroup"] label:hover {
            background: rgba(35, 215, 245, .08);
            border-color: rgba(35, 215, 245, .25);
        }
        [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
            background: linear-gradient(100deg, rgba(35, 215, 245, .16), rgba(56, 139, 255, .13));
            border-color: rgba(35, 215, 245, .45);
            box-shadow: inset 3px 0 0 var(--rp-cyan), 0 5px 18px rgba(0,0,0,.14);
        }

        /* Hero and brand */
        .rp-hero {
            position: relative; overflow: hidden;
            padding: 27px 31px; margin-bottom: 25px;
            border: 1px solid rgba(35, 215, 245, .30);
            border-radius: 20px;
            background:
                radial-gradient(circle at 84% 30%, rgba(35,215,245,.17), transparent 27%),
                linear-gradient(112deg, rgba(9, 29, 55, .98), rgba(13, 48, 83, .96) 56%, rgba(33, 31, 83, .94));
            box-shadow: 0 18px 48px rgba(0,0,0,.24);
        }
        .rp-hero:after {
            content: ""; position: absolute; width: 260px; height: 260px;
            right: 7%; top: -145px; border-radius: 50%;
            border: 1px solid rgba(35,215,245,.28);
            box-shadow: 0 0 0 22px rgba(35,215,245,.035), 0 0 0 48px rgba(35,215,245,.025);
            pointer-events: none;
        }
        .rp-eyebrow {
            color: var(--rp-cyan); font-size: .72rem; font-weight: 800;
            letter-spacing: .19em; text-transform: uppercase;
        }
        .rp-hero h1 { margin: 8px 0 5px; color: #fff; font-size: 2.35rem; font-weight: 800; }
        .rp-hero p { margin: 0; color: #c1d7f1; font-size: .98rem; }
        .rp-section-label {
            color: var(--rp-cyan); font-size: .72rem; font-weight: 800;
            letter-spacing: .15em; text-transform: uppercase; margin-bottom: .55rem;
        }
        .rp-muted { color: var(--rp-muted) !important; }

        /* Metric cards */
        [data-testid="stMetric"] {
            background: linear-gradient(145deg, rgba(16, 38, 70, .96), rgba(9, 25, 48, .96));
            border: 1px solid var(--rp-line); border-radius: 15px;
            padding: 15px 17px; box-shadow: 0 10px 28px rgba(0,0,0,.16);
        }
        [data-testid="stMetricLabel"] { color: var(--rp-muted) !important; }
        [data-testid="stMetricValue"] { color: #f4f8ff !important; font-weight: 750; }
        [data-testid="stMetricDelta"] { color: var(--rp-green) !important; }

        /* Panels and workforce cards */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(12, 29, 56, .72);
            border: 1px solid var(--rp-line); border-radius: 16px;
        }
        .rp-card {
            background: linear-gradient(145deg, rgba(16,38,70,.96), rgba(9,25,48,.96));
            border: 1px solid var(--rp-line); border-radius: 16px;
            padding: 17px 18px; min-height: 112px;
        }
        .rp-card-label { color: var(--rp-muted); font-size: .82rem; }
        .rp-card-value { color: #f4f8ff; font-size: 1.85rem; font-weight: 800; margin: 5px 0; }
        .rp-card-note { color: #829bbd; font-size: .76rem; }
        .rp-agent {
            background: linear-gradient(110deg, rgba(15,36,65,.92), rgba(10,27,51,.92));
            border: 1px solid var(--rp-line); border-radius: 12px;
            padding: 13px 14px; margin-bottom: 9px;
        }
        .rp-agent-name { color: #edf6ff; font-weight: 650; }
        .rp-status { float: right; color: var(--rp-muted); font-size: .75rem; }
        .rp-dot {
            display: inline-block; width: 8px; height: 8px; border-radius: 50%;
            margin-right: 8px; background: var(--rp-green);
            box-shadow: 0 0 11px rgba(52,211,153,.65);
        }

        /* Orchestration core */
        .rp-command {
            text-align: center; min-height: 300px; padding: 25px 15px;
            border: 1px solid rgba(35,215,245,.24); border-radius: 18px;
            background: radial-gradient(circle at 50% 38%, rgba(35,117,202,.20), rgba(10,27,49,.44) 61%, transparent 78%);
        }
        .rp-core {
            width: 126px; height: 126px; margin: 18px auto 16px; border-radius: 50%;
            display: flex; align-items: center; justify-content: center; font-size: 3.6rem;
            color: white;
            background: radial-gradient(circle at 34% 28%, #9af2ff, #258bdc 46%, #5634a6 79%);
            box-shadow: 0 0 26px rgba(35,215,245,.48), 0 0 76px rgba(105,78,255,.27);
            border: 1px solid rgba(180,235,255,.65);
        }

        /* Inputs, buttons, tabs, data */
        .stButton > button, .stDownloadButton > button {
            border-radius: 10px; border: 1px solid rgba(35,215,245,.42);
            background: linear-gradient(100deg, #1265a8, #5142a5);
            color: white; font-weight: 700; transition: all .18s ease;
        }
        .stButton > button:hover, .stDownloadButton > button:hover {
            border-color: var(--rp-cyan); color: white;
            box-shadow: 0 0 18px rgba(35,215,245,.16);
        }
        [data-baseweb="tab-list"] { gap: 8px; }
        [data-baseweb="tab"] {
            background: rgba(16,38,70,.78);
            border: 1px solid transparent; border-radius: 9px 9px 0 0;
        }
        [data-baseweb="tab"][aria-selected="true"] {
            border-color: rgba(35,215,245,.35);
            background: rgba(35,215,245,.10);
        }
        [data-testid="stDataFrame"], [data-testid="stTable"] {
            border: 1px solid var(--rp-line); border-radius: 12px; overflow: hidden;
        }
        [data-testid="stAlert"] { border-radius: 12px; }
        hr { border-color: var(--rp-line); }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header():
    st.markdown(
        """
        <div class="rp-hero">
            <div class="rp-eyebrow">Futuristic AI Operations Platform</div>
            <h1>RevenuePilot AI</h1>
            <p>Autonomous Sales Workforce &nbsp;·&nbsp; Intelligence &nbsp;·&nbsp; Orchestration &nbsp;·&nbsp; Execution</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric(label, value, description=""):
    st.metric(label=label, value=value, help=description)


def render_agent_status(status_map=None):
    status_map = status_map or {}
    agents = [
        ("Chief Sales Agent", "chief"),
        ("Lead Research Agent", "lead"),
        ("Marketing Agent", "marketing"),
        ("Sales Communication Agent", "communication"),
        ("Presentation Agent", "presentation"),
    ]
    st.markdown("### AI Workforce")
    for name, key in agents:
        status = status_map.get(key, "Ready")
        if status == "COMPLETED":
            dot = "#34d399"
        elif status == "FAILED":
            dot = "#fb7185"
        elif status == "RUNNING":
            dot = "#398bff"
        else:
            dot = "#34d399"
        st.markdown(
            f"""<div class="rp-agent">
                <span class="rp-dot" style="background:{dot};box-shadow:0 0 10px {dot};"></span>
                <span class="rp-agent-name">{name}</span>
                <span class="rp-status">{status}</span>
            </div>""",
            unsafe_allow_html=True,
        )
