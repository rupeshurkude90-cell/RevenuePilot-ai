import json
import pandas as pd

from pathlib import Path
from google.genai import types

from llm_provider import generate_with_fallback, GEMINI_MODEL


BASE_DIR = Path(__file__).resolve().parent.parent

PRODUCT_FILE = BASE_DIR / "data" / "products.json"
LEADS_FILE = BASE_DIR / "data" / "sample_leads.csv"

OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


SYSTEM_INSTRUCTION = """
You are the Lead Research Specialist of RevenuePilot AI.

Your responsibility is to evaluate potential business
customers for a selected product.

Analyse each prospect based on:

1. Industry relevance
2. Company size
3. Cloud infrastructure suitability
4. Business pain points
5. Product relevance

Assign a lead score between 0 and 100.

Classify leads as:

80-100: HOT
60-79: WARM
0-59: COLD

For each lead provide:

- Company name
- Lead score
- Lead category
- Qualification reason
- Potential business opportunity
- Recommended next action

IMPORTANT:

Only use the supplied prospect information.

Do not invent company facts or claim that the
companies have expressed buying interest.

These are demonstration records.

Return valid JSON only.
"""


def load_product():

    with open(PRODUCT_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def load_leads():

    return pd.read_csv(LEADS_FILE)




def _local_qualification(prospect, selected_industries=None):
    """Transparent rules fallback for local demonstration records when the LLM is unavailable."""
    industry = str(prospect.get("industry", ""))
    pain = str(prospect.get("pain_points", ""))
    cloud = str(prospect.get("cloud_environment", ""))
    size = str(prospect.get("employee_range", ""))
    score = 55
    if selected_industries and any(industry.casefold() in str(item).casefold() or str(item).casefold() in industry.casefold() for item in selected_industries):
        score += 10
    if any(token in cloud.casefold() for token in ("hybrid", "multi", "private")):
        score += 10
    if any(token in pain.casefold() for token in ("monitor", "visibility", "optimisation", "optimization", "cost", "operations", "incident")):
        score += 10
    if any(token in size for token in ("500", "1000", "5000", "+")):
        score += 8
    score = min(95, score)
    category = "HOT" if score >= 80 else "WARM" if score >= 60 else "COLD"
    return {
        "company_name": str(prospect.get("company_name", "Demo Prospect")),
        "industry": industry,
        "city": str(prospect.get("city", "")),
        "employee_range": size,
        "cloud_environment": cloud,
        "pain_points": pain,
        "lead_score": score,
        "lead_category": category,
        "qualification_reason": f"Rule-based demonstration score: target-sector relevance, cloud environment, company scale and supplied pain point were considered. {pain}",
        "business_opportunity": f"Explore whether {pain.lower()} is a current priority and assess fit for the selected product.",
        "recommended_action": "Verify the organisation and identify the relevant decision-maker before outreach.",
        "qualification_method": "Transparent local rules fallback; not independently verified",
    }


def qualify_leads(campaign_context=None):

    campaign_context = campaign_context or {}
    product = load_product()
    # Campaign-selected product details override the catalogue defaults for this run.
    if campaign_context.get("product_name"):
        product = {
            **product,
            "product_name": campaign_context.get("product_name"),
            "description": campaign_context.get("product_description", product.get("description", "")),
            "category": campaign_context.get("product_category", product.get("category", "")),
        }

    leads = load_leads()
    selected_industries = campaign_context.get("industries") or []
    selected_cities = campaign_context.get("cities") or []
    if selected_industries and "industry" in leads.columns:
        industry_aliases = {
            "banking & financial services": {"banking", "financial services", "banking & financial services"},
            "healthcare & life sciences": {"healthcare", "life sciences", "healthcare & life sciences"},
            "retail & e-commerce": {"retail", "e-commerce", "retail & e-commerce"},
            "telecommunications": {"telecommunications", "telecom"},
            "information technology": {"information technology", "it"},
        }
        industry_set = set()
        for value in selected_industries:
            label = str(value).casefold()
            industry_set.update(industry_aliases.get(label, {label}))
        leads = leads[leads["industry"].astype(str).str.casefold().isin(industry_set)]
    if selected_cities and "city" in leads.columns:
        def normalise_location(value):
            return " ".join(str(value or "").casefold().replace(",", " ").split())
        city_set = {normalise_location(value) for value in selected_cities}
        city_aliases = {"new mumbai": "navi mumbai", "navimumbai": "navi mumbai"}
        city_set = {city_aliases.get(value, value) for value in city_set}
        leads = leads[leads["city"].apply(lambda value: city_aliases.get(normalise_location(value), normalise_location(value))).isin(city_set)]

    selected_size = str(campaign_context.get("company_size", "All Sizes"))
    size_bands = {
        "1–50 employees": (1, 50),
        "51–200 employees": (51, 200),
        "201–500 employees": (201, 500),
        "501–1,000 employees": (501, 1000),
        "1,001–5,000 employees": (1001, 5000),
        "5,001–10,000 employees": (5001, 10000),
        "10,000+ employees": (10001, float("inf")),
    }
    if selected_size in size_bands and "employee_range" in leads.columns:
        low, high = size_bands[selected_size]
        def matches_size(value):
            raw = str(value).replace(",", "").strip()
            try:
                if "+" in raw:
                    representative = int("".join(ch for ch in raw if ch.isdigit())) + 1
                else:
                    parts = raw.split("-")
                    lower_bound = int("".join(ch for ch in parts[0] if ch.isdigit()))
                    upper_bound = int("".join(ch for ch in parts[1] if ch.isdigit()))
                    representative = (lower_bound + upper_bound) / 2
                return low <= representative <= high
            except (ValueError, IndexError):
                return False
        leads = leads[leads["employee_range"].apply(matches_size)]

    lead_target = campaign_context.get("lead_target")
    if lead_target:
        leads = leads.head(int(lead_target))
    if leads.empty:
        # A zero-match campaign is a valid research outcome, not an agent crash.
        # Do not send an empty dataset to an LLM or invent prospects.
        return {
            "product_name": product.get("product_name", "Selected product"),
            "total_leads": 0,
            "qualified_leads": 0,
            "leads": [],
            "warning": (
                "No local demonstration prospects matched the selected industry, city and company-size filters. "
                "The other campaign agents can still prepare campaign-level assets. Add matching records to "
                "data/sample_leads.csv or broaden the targeting to qualify prospects."
            ),
            "filters_applied": {
                "industries": selected_industries,
                "cities": selected_cities,
                "company_size": selected_size,
            },
            "data_source": "Local demonstration dataset; no live prospect discovery was performed.",
        }

    prompt = f"""
    PRODUCT INFORMATION:

    {json.dumps(product, indent=2)}

    CAMPAIGN TARGETING:

    {json.dumps(campaign_context, indent=2, ensure_ascii=False)}

    PROSPECT DATABASE (filtered from the local demonstration dataset):

    {leads.to_json(orient="records", indent=2)}

    Evaluate all prospects.

    Return JSON in this format:

    {{
        "product_name": "Product name",
        "total_leads": 0,
        "qualified_leads": 0,
        "leads": [
            {{
                "company_name": "Company",
                "lead_score": 85,
                "lead_category": "HOT",
                "qualification_reason": "Reason",
                "business_opportunity": "Opportunity",
                "recommended_action": "Next action"
            }}
        ]
    }}

    Ensure every supplied prospect is evaluated.
    Do not create additional prospects beyond the supplied records.
    Set total_leads to the number of supplied records evaluated.
    """

    provider_warning = None
    try:
        response = generate_with_fallback(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                temperature=0.2
            )
        )
        result = json.loads(response.text)
        if not isinstance(result, dict):
            raise ValueError("Lead Research response was not a JSON object")
    except Exception as exc:
        provider_warning = f"LLM qualification was unavailable; transparent local rules were used ({type(exc).__name__})."
        result = {}

    # Only accept model results for records actually present in the local dataset.
    source_records = leads.to_dict(orient="records")
    source_by_name = {str(row.get("company_name", "")).strip().casefold(): row for row in source_records}
    model_records = result.get("leads", []) if isinstance(result.get("leads", []), list) else []
    accepted = {}
    for item in model_records:
        if not isinstance(item, dict):
            continue
        key = str(item.get("company_name", "")).strip().casefold()
        if key in source_by_name:
            accepted[key] = {**source_by_name[key], **item, "qualification_method": "LLM-assisted evaluation of local demonstration data"}

    qualified = []
    local_fallback_count = 0
    for row in source_records:
        key = str(row.get("company_name", "")).strip().casefold()
        if key in accepted:
            item = accepted[key]
            if not item.get("lead_score") or not item.get("lead_category"):
                item = _local_qualification(row, selected_industries)
                local_fallback_count += 1
        else:
            item = _local_qualification(row, selected_industries)
            local_fallback_count += 1
        qualified.append(item)

    # Keep the lead report useful even if the provider returns an incomplete list.
    if local_fallback_count:
        provider_warning = provider_warning or (
            f"The LLM returned incomplete lead evaluations; transparent local rules were used for "
            f"{local_fallback_count} of {len(source_records)} demonstration records."
        )
    qualified.sort(key=lambda item: int(item.get("lead_score", 0) or 0), reverse=True)
    result.update({
        "product_name": product.get("product_name", "Selected product"),
        "total_leads": len(source_records),
        "qualified_leads": sum(1 for item in qualified if str(item.get("lead_category", "")).upper() in {"HOT", "WARM"}),
        "leads": qualified,
        "data_source": "Local demonstration prospect dataset. These records are illustrative and are not verified customer accounts.",
        "qualification_mode": "LLM-assisted with transparent local rules fallback" if not provider_warning else "Local rules fallback",
    })
    if provider_warning:
        result["warning"] = provider_warning
    return result


def export_results(result):

    leads = result["leads"]

    columns = [
        "company_name", "industry", "city", "lead_score", "lead_category",
        "qualification_reason", "business_opportunity", "recommended_action",
        "employee_range", "cloud_environment", "pain_points",
    ]
    df = pd.DataFrame(leads)
    if df.empty:
        df = pd.DataFrame(columns=columns)
    elif "lead_score" in df.columns:
        df = df.sort_values(by="lead_score", ascending=False)

    output_file = OUTPUT_DIR / "qualified_leads.xlsx"

    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:

        df.to_excel(
            writer,
            sheet_name="Qualified Leads",
            index=False
        )

    return output_file


if __name__ == "__main__":

    print("\n===================================")
    print("      REVENUEPILOT AI")
    print("      LEAD RESEARCH AGENT")
    print("===================================\n")

    try:

        result = qualify_leads()

        output_file = export_results(result)

        print("PRODUCT:", result["product_name"])

        print("\nTOTAL LEADS:", result["total_leads"])

        print("QUALIFIED LEADS:", result["qualified_leads"])

        print("\nLEAD ANALYSIS\n")

        for lead in result["leads"]:

            print("-----------------------------------")
            print("Company:", lead["company_name"])
            print("Score:", lead["lead_score"])
            print("Category:", lead["lead_category"])
            print("Reason:", lead["qualification_reason"])
            print("Next Action:", lead["recommended_action"])

        print("\n===================================")
        print("LEAD RESEARCH COMPLETED")
        print("===================================")

        print("\nExcel Report:", output_file)

    except Exception as error:

        print("\nLEAD AGENT FAILED:", error)