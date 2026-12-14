import json
from pathlib import Path
from typing import Any

import streamlit as st


BASE_DIR = Path(__file__).resolve().parents[1]

# Fallback catalogue is merged with the user's existing data/products.json.
# Existing custom products are retained and take precedence on duplicate names.
BUILT_IN_PRODUCTS = [
    {
        "product_name": "Cloud Infrastructure Management Solution",
        "category": "Cloud & Infrastructure",
        "description": "Centralised monitoring, optimisation and management of hybrid and multi-cloud infrastructure.",
    },
    {
        "product_name": "Cloud Migration & Modernisation",
        "category": "Cloud & Infrastructure",
        "description": "Assessment, migration planning and modernisation services for enterprise workloads.",
    },
    {
        "product_name": "Managed Cloud Operations",
        "category": "Cloud & Infrastructure",
        "description": "Managed operations, availability monitoring, incident response and cloud cost optimisation.",
    },
    {
        "product_name": "DevOps & Platform Engineering",
        "category": "Cloud & Infrastructure",
        "description": "CI/CD automation, infrastructure as code and internal developer platform capabilities.",
    },
    {
        "product_name": "Network Monitoring & Management",
        "category": "Network & Security",
        "description": "Network discovery, device inventory, performance monitoring and proactive alerting.",
    },
    {
        "product_name": "Cybersecurity & Vulnerability Management",
        "category": "Network & Security",
        "description": "Security posture assessment, vulnerability management and remediation planning.",
    },
    {
        "product_name": "Enterprise Collaboration Solutions",
        "category": "Digital Workplace",
        "description": "Enterprise collaboration strategy and deployment across meetings, messaging and productivity platforms.",
    },
    {
        "product_name": "Unified Communications & Video Conferencing",
        "category": "Digital Workplace",
        "description": "Enterprise voice, video conferencing, room systems and unified communications services.",
    },
    {
        "product_name": "Microsoft 365 & Teams Services",
        "category": "Digital Workplace",
        "description": "Microsoft 365 adoption, Teams governance, migration and workplace productivity solutions.",
    },
    {
        "product_name": "AI Automation & Agentic AI Solutions",
        "category": "AI & Automation",
        "description": "AI assistants, multi-agent workflows and business-process automation for enterprise teams.",
    },
    {
        "product_name": "Business Process Automation",
        "category": "AI & Automation",
        "description": "Workflow automation, approvals, integrations and operational process improvement.",
    },
    {
        "product_name": "Data Analytics & Business Intelligence",
        "category": "Data & Applications",
        "description": "Data integration, dashboards, reporting and decision-support analytics.",
    },
    {
        "product_name": "Application Development & Modernisation",
        "category": "Data & Applications",
        "description": "Enterprise application engineering, API integration and legacy application modernisation.",
    },
    {
        "product_name": "IT Service Management (ITSM)",
        "category": "Enterprise IT",
        "description": "IT service workflows, incident, problem, change and service-request management.",
    },
    {
        "product_name": "End User Computing & Digital Workplace",
        "category": "Enterprise IT",
        "description": "Endpoint management, virtual desktops, device lifecycle and employee experience solutions.",
    },
    {
        "product_name": "IT Infrastructure Support Services",
        "category": "Enterprise IT",
        "description": "Infrastructure support, server administration, data-centre operations and service desk capabilities.",
    },
    {
        "product_name": "Backup, Disaster Recovery & Business Continuity",
        "category": "Enterprise IT",
        "description": "Data protection, backup modernisation, disaster recovery and business continuity planning.",
    },
    {
        "product_name": "ERP & Enterprise Systems Integration",
        "category": "Data & Applications",
        "description": "Enterprise platform integration, process alignment and ERP modernisation services.",
    },
    {
        "product_name": "IT Consulting & Digital Transformation",
        "category": "Consulting",
        "description": "Technology strategy, architecture advisory, operating-model design and transformation roadmaps.",
    },
    {
        "product_name": "Custom Enterprise Software Solution",
        "category": "Data & Applications",
        "description": "Tailored software solutions designed around specific enterprise business requirements.",
    },
]

INDUSTRIES = [
    "Information Technology",
    "Banking & Financial Services",
    "Insurance",
    "Healthcare & Life Sciences",
    "Pharmaceuticals",
    "Manufacturing",
    "Automotive",
    "Telecommunications",
    "Retail & E-commerce",
    "Education",
    "Government & Public Sector",
    "Energy & Utilities",
    "Oil & Gas",
    "Logistics & Supply Chain",
    "Transportation",
    "Hospitality & Travel",
    "Real Estate & Construction",
    "Media & Entertainment",
    "Professional Services",
    "Agriculture",
    "Consumer Goods",
    "Aerospace & Defence",
    "Mining & Metals",
    "Chemicals",
    "Non-profit",
]

COMPANY_SIZES = [
    "All Sizes",
    "1–50 employees",
    "51–200 employees",
    "201–500 employees",
    "501–1,000 employees",
    "1,001–5,000 employees",
    "5,001–10,000 employees",
    "10,000+ employees",
]

OBJECTIVES = [
    "Generate and qualify leads",
    "Promote a product or service",
    "Generate sales opportunities",
    "Create an outbound sales campaign",
    "Build brand awareness",
    "Identify strategic accounts",
    "Prepare customer presentations",
    "Complete end-to-end sales execution",
]


def _load_products() -> list[dict[str, Any]]:
    path = BASE_DIR / "data" / "products.json"
    existing: list[dict[str, Any]] = []

    try:
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                raw = [raw]
            if isinstance(raw, list):
                existing = [
                    item for item in raw
                    if isinstance(item, dict) and item.get("product_name")
                ]
    except (OSError, json.JSONDecodeError):
        st.warning("The existing product catalogue could not be read. Built-in products are available.")

    merged = {p["product_name"].strip(): p for p in BUILT_IN_PRODUCTS}
    # Existing business-specific products win over same-name built-in entries.
    for product in existing:
        merged[product["product_name"].strip()] = product

    return sorted(
        merged.values(),
        key=lambda item: (
            str(item.get("category", "Other")).casefold(),
            str(item.get("product_name", "")).casefold(),
        ),
    )


@st.cache_resource(show_spinner=False)
def _load_geography_module():
    try:
        from countrystatecity_countries import (
            get_countries,
            get_states_of_country,
            get_cities_of_state,
        )
        return get_countries, get_states_of_country, get_cities_of_state, None
    except ImportError:
        return None, None, None, (
            "Install the offline country/state/city dataset using the command "
            "`pip install countrystatecity-countries`."
        )


def _field(item: Any, name: str, default: str = "") -> str:
    if isinstance(item, dict):
        value = item.get(name, default)
    else:
        value = getattr(item, name, default)
    return str(value or default)


@st.cache_data(show_spinner=False)
def _get_countries() -> list[dict[str, str]]:
    get_countries, _, _, error = _load_geography_module()
    if error:
        return []
    items = get_countries()
    result = []
    for item in items:
        name = _field(item, "name")
        iso2 = _field(item, "iso2")
        if name and iso2:
            result.append({"name": name, "iso2": iso2})
    return sorted(result, key=lambda x: x["name"].casefold())


@st.cache_data(show_spinner=False)
def _get_states(country_code: str) -> list[dict[str, str]]:
    _, get_states_of_country, _, error = _load_geography_module()
    if error:
        return []
    result = []
    for item in get_states_of_country(country_code):
        name = _field(item, "name")
        # This dataset exposes state abbreviations as state_code (e.g. MH, KA, DL),
        # not iso2. Keep iso2 as a fallback for alternate dataset versions.
        code = _field(item, "state_code") or _field(item, "iso2")
        if name:
            result.append({"name": name, "code": code})
    return sorted(result, key=lambda x: x["name"].casefold())


@st.cache_data(show_spinner=False)
def _get_cities(country_code: str, state_code: str, state_name: str) -> list[str]:
    _, _, get_cities_of_state, error = _load_geography_module()
    if error:
        return []
    cities = get_cities_of_state(country_code, state_code) if state_code else []
    names = []
    for city in cities:
        name = _field(city, "name")
        if name:
            names.append(name)
    return sorted(set(names), key=str.casefold)


def _render_builder_styles():
    st.markdown(
        """
        <style>
        .cb-hero {
            position:relative; overflow:hidden; padding:25px 28px; margin:4px 0 20px;
            border:1px solid rgba(35,215,245,.32); border-radius:20px;
            background:
              radial-gradient(circle at 86% 22%,rgba(35,215,245,.18),transparent 25%),
              linear-gradient(115deg,rgba(8,28,54,.98),rgba(18,44,82,.96) 58%,rgba(47,29,91,.94));
            box-shadow:0 18px 42px rgba(0,0,0,.22);
        }
        .cb-kicker { color:#23d7f5; font-size:.72rem; font-weight:800; letter-spacing:.18em; text-transform:uppercase; }
        .cb-hero h2 { color:#fff; margin:7px 0 5px; font-size:1.85rem; }
        .cb-hero p { color:#b8cce6; margin:0; }
        .cb-step {
            border:1px solid rgba(75,145,205,.27); border-radius:15px;
            background:linear-gradient(145deg,rgba(13,34,62,.82),rgba(8,24,46,.75));
            padding:17px 19px; margin:10px 0 14px;
        }
        .cb-step-title { color:#eff7ff; font-size:1.05rem; font-weight:750; margin-bottom:3px; }
        .cb-step-sub { color:#94abc9; font-size:.8rem; margin-bottom:10px; }
        .cb-icon {
            display:inline-flex; width:34px; height:34px; align-items:center; justify-content:center;
            border-radius:10px; margin-right:9px; font-size:1.05rem;
            background:linear-gradient(135deg,rgba(35,215,245,.20),rgba(168,85,247,.20));
            border:1px solid rgba(35,215,245,.25);
        }
        .cb-product {
            border:1px solid rgba(35,215,245,.30); border-radius:13px;
            background:rgba(35,215,245,.055); padding:12px 14px; margin:8px 0 12px;
        }
        .cb-product-name { color:#f4f8ff; font-weight:750; }
        .cb-product-meta { color:#8faaca; font-size:.77rem; margin-top:3px; }
        .cb-summary {
            border:1px solid rgba(35,215,245,.30); border-radius:14px;
            padding:14px 16px; background:linear-gradient(110deg,rgba(20,75,112,.28),rgba(72,42,130,.20));
        }
        .cb-summary-label { color:#9bb2d1; font-size:.75rem; text-transform:uppercase; letter-spacing:.1em; }
        .cb-summary-value { color:#fff; font-size:1.35rem; font-weight:800; }
        div[data-testid="stFormSubmitButton"] button {
            min-height:3rem; font-weight:800; letter-spacing:.02em;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_campaign_builder():
    """Render the campaign brief UI and return the legacy app.py-compatible request.

    Return contract:
        {
            "campaign": {...},
            "business_instruction": "..."
        }
    """
    _render_builder_styles()

    st.markdown(
        """
        <div class="cb-hero">
            <div class="cb-kicker">✦ RevenuePilot AI · Campaign Intelligence</div>
            <h2>Design your next sales mission</h2>
            <p>Configure the offer, define your target market and brief the AI sales workforce.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    products = _load_products()
    product_names = [p["product_name"] for p in products]
    product_lookup = {p["product_name"]: p for p in products}

    # 01 — Product selection
    st.markdown(
        '<div class="cb-step-title"><span class="cb-icon">✧</span>01 · Product intelligence</div>'
        '<div class="cb-step-sub">Choose the solution you want the AI workforce to take to market.</div>',
        unsafe_allow_html=True,
    )
    categories = ["All categories"] + sorted({
        str(p.get("category", "Other")) for p in products
    })
    category = st.selectbox(
        "Filter product category",
        categories,
        key="cb_product_category",
    )
    filtered_names = [
        name for name in product_names
        if category == "All categories"
        or str(product_lookup[name].get("category", "Other")) == category
    ]
    default_product = "Cloud Infrastructure Management Solution"
    default_index = filtered_names.index(default_product) if default_product in filtered_names else 0
    product_name = st.selectbox(
        "Select product or service",
        filtered_names,
        index=default_index,
        key="cb_product_name",
    )
    product = product_lookup[product_name]
    st.markdown(
        f"""
        <div class="cb-product">
            <div class="cb-product-name">◈ {product_name}</div>
            <div class="cb-product-meta">{product.get("category", "Enterprise solution")}</div>
            <div style="color:#bfd0e5;font-size:.86rem;margin-top:7px;">
                {product.get("description", "No product description supplied.")}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 02 — Geography: complete offline country/state/city snapshot.
    st.markdown(
        '<div class="cb-step-title"><span class="cb-icon">◎</span>02 · Global target market</div>'
        '<div class="cb-step-sub">Select a country, one or more states/regions, then specific cities — or include every listed city in the selected states.</div>',
        unsafe_allow_html=True,
    )

    countries = _get_countries()
    if not countries:
        _, _, _, geo_error = _load_geography_module()
        st.error(
            "Global location data is not installed. " +
            (geo_error or "Please install countrystatecity-countries.")
        )
        return None

    country_options = {f'{c["name"]} ({c["iso2"]})': c for c in countries}
    india_label = next(
        (label for label, item in country_options.items() if item["iso2"] == "IN"),
        next(iter(country_options)),
    )
    country_label = st.selectbox(
        "Target country",
        list(country_options.keys()),
        index=list(country_options.keys()).index(india_label),
        key="cb_country",
    )
    country = country_options[country_label]
    states = _get_states(country["iso2"])

    if not states:
        st.warning("No states/regions are available for this country in the installed dataset.")
        selected_states = []
        selected_cities = []
        all_cities = False
    else:
        state_options = {s["name"]: s for s in states}
        default_states = []
        if country["iso2"] == "IN":
            default_states = [
                name for name in ("Maharashtra", "Karnataka", "Delhi")
                if name in state_options
            ]
        selected_states = st.multiselect(
            "Target states / provinces / regions",
            list(state_options.keys()),
            default=default_states,
            key=f'cb_states_{country["iso2"]}',
            placeholder="Search and select one or more states",
        )

        city_options: list[str] = []
        for state_name in selected_states:
            state = state_options[state_name]
            city_options.extend(
                _get_cities(country["iso2"], state["code"], state_name)
            )
        city_options = sorted(set(city_options), key=str.casefold)

        st.caption(
            f"Location database: {len(countries):,} countries · "
            f"{len(states):,} states/regions in {country['name']} · "
            f"{len(city_options):,} cities loaded for your selected regions."
        )
        all_cities = st.checkbox(
            "Include all listed cities in the selected states / regions",
            value=False,
            key=f'cb_all_cities_{country["iso2"]}',
            disabled=not city_options,
        )
        if all_cities:
            selected_cities = city_options
            st.success(f"All {len(selected_cities):,} listed cities in the selected regions will be included.")
        else:
            selected_cities = st.multiselect(
                "Target cities",
                city_options,
                key=f'cb_cities_{country["iso2"]}',
                placeholder="Search cities (select multiple)",
                help="City choices are filtered by the selected country and states.",
            )

    # 03 — Firmographic / industry targeting
    st.markdown(
        '<div class="cb-step-title"><span class="cb-icon">⌘</span>03 · Audience intelligence</div>'
        '<div class="cb-step-sub">Narrow the campaign by industry, organisation size and prospect volume.</div>',
        unsafe_allow_html=True,
    )
    col_a, col_b = st.columns(2)
    with col_a:
        industries = st.multiselect(
            "Target industries",
            INDUSTRIES,
            default=["Information Technology", "Banking & Financial Services"],
            key="cb_industries",
            placeholder="Search and select industries",
        )
    with col_b:
        company_size = st.selectbox(
            "Company size",
            COMPANY_SIZES,
            key="cb_company_size",
        )
    col_c, col_d = st.columns(2)
    with col_c:
        lead_target = st.number_input(
            "Target lead records",
            min_value=1,
            max_value=10000,
            value=20,
            step=10,
            key="cb_lead_target",
        )
    with col_d:
        priority = st.selectbox(
            "Account priority",
            ["All accounts", "Enterprise first", "Mid-market first", "SMB first"],
            key="cb_priority",
        )

    # 04 — Campaign intent
    st.markdown(
        '<div class="cb-step-title"><span class="cb-icon">⚡</span>04 · Mission objective</div>'
        '<div class="cb-step-sub">Tell the workforce what outcome this campaign should achieve.</div>',
        unsafe_allow_html=True,
    )
    objective = st.selectbox(
        "Primary campaign objective",
        OBJECTIVES,
        key="cb_objective",
    )
    instructions = st.text_area(
        "Additional campaign intelligence / instructions",
        placeholder=(
            "Example: Prioritise organisations modernising hybrid-cloud operations. "
            "Focus on decision-makers in IT infrastructure, cloud and procurement."
        ),
        height=110,
        key="cb_instructions",
    )

    # Summary strip
    location_count = len(selected_cities)
    summary_cols = st.columns(4)
    summary_cols[0].markdown(
        f'<div class="cb-summary"><div class="cb-summary-label">Product</div>'
        f'<div class="cb-summary-value">01</div></div>',
        unsafe_allow_html=True,
    )
    summary_cols[1].markdown(
        f'<div class="cb-summary"><div class="cb-summary-label">Regions</div>'
        f'<div class="cb-summary-value">{len(selected_states)}</div></div>',
        unsafe_allow_html=True,
    )
    summary_cols[2].markdown(
        f'<div class="cb-summary"><div class="cb-summary-label">Cities</div>'
        f'<div class="cb-summary-value">{location_count:,}</div></div>',
        unsafe_allow_html=True,
    )
    summary_cols[3].markdown(
        f'<div class="cb-summary"><div class="cb-summary-label">Lead target</div>'
        f'<div class="cb-summary-value">{int(lead_target):,}</div></div>',
        unsafe_allow_html=True,
    )

    st.write("")
    submitted = st.button(
        "✦  PREPARE CAMPAIGN BRIEF",
        type="primary",
        width="stretch",
        key="cb_prepare_campaign",
    )

    if not submitted:
        st.caption("Complete the targeting details, then prepare the brief for the AI workforce.")
        return None

    if not selected_states:
        st.error("Select at least one state / region.")
        return None
    if not selected_cities:
        st.error("Select at least one city, or enable the all-cities option.")
        return None
    if not industries:
        st.error("Select at least one target industry.")
        return None

    # Preserve the legacy keys consumed by app.py and the orchestrator.
    locations = [
        f'{city}, {", ".join(selected_states)}, {country["name"]}'
        for city in selected_cities
    ]
    campaign = {
        "product_name": product_name,
        "product_description": product.get("description", ""),
        "product_category": product.get("category", ""),
        "country": country["name"],
        "country_code": country["iso2"],
        "states": selected_states,
        "cities": selected_cities,
        "locations": locations,
        "industries": industries,
        "company_size": company_size,
        "lead_target": int(lead_target),
        "objective": objective,
        "priority": priority,
        "instructions": instructions.strip(),
    }

    business_instruction = (
        f"Create a sales campaign for the product/service: {product_name}. "
        f"Product description: {product.get('description', '')}. "
        f"Campaign objective: {objective}. "
        f"Target country: {country['name']}. "
        f"Target states/regions: {', '.join(selected_states)}. "
        f"Target cities: {', '.join(selected_cities)}. "
        f"Target industries: {', '.join(industries)}. "
        f"Company size: {company_size}. "
        f"Account priority: {priority}. "
        f"Target lead records: {int(lead_target)}. "
        f"Additional instructions: {instructions.strip() or 'Use the campaign objective and product context.'}"
    )

    st.success("Campaign brief prepared. Review the configuration below before launching the AI workforce.")
    with st.expander("Review campaign targeting", expanded=True):
        st.write(f"**Product:** {product_name}")
        st.write(f"**Country:** {country['name']}")
        st.write(f"**States / regions:** {', '.join(selected_states)}")
        st.write(f"**Cities selected:** {len(selected_cities):,}")
        st.write(f"**Industries:** {', '.join(industries)}")
        st.write(f"**Objective:** {objective}")
        st.write(f"**Lead target:** {int(lead_target):,}")

    return {
        "campaign": campaign,
        "business_instruction": business_instruction,
    }
