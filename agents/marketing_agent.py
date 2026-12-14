import json
from pathlib import Path
from google.genai import types

from llm_provider import generate_with_fallback, GEMINI_MODEL


BASE_DIR = Path(__file__).resolve().parent.parent

PRODUCT_FILE = BASE_DIR / "data" / "products.json"

OUTPUT_DIR = BASE_DIR / "outputs" / "campaigns"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


SYSTEM_INSTRUCTION = """
You are the Marketing Specialist of RevenuePilot AI.

Your responsibility is to create B2B marketing campaigns.

You must generate:

1. Campaign strategy
2. Target audience
3. LinkedIn advertising copy
4. Google Ads headlines and descriptions
5. Email marketing campaign
6. Social media content
7. Call to action
8. Campaign success metrics

Rules:

- Use only verified product information supplied.
- Do not invent product capabilities.
- Use professional enterprise marketing language.
- Focus on business value.
- Avoid exaggerated claims.

Return valid JSON only.
"""


def load_product():

    with open(PRODUCT_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def generate_campaign(campaign_context=None, lead_context=None):

    campaign_context = campaign_context or {}
    lead_context = lead_context or {}
    product = load_product()
    if campaign_context.get("product_name"):
        product = {
            **product,
            "product_name": campaign_context.get("product_name"),
            "description": campaign_context.get("product_description", product.get("description", "")),
            "category": campaign_context.get("product_category", product.get("category", "")),
        }
    industries = campaign_context.get("industries") or ["IT decision makers"]
    locations = campaign_context.get("locations") or campaign_context.get("cities") or ["Not specified"]
    audience = campaign_context.get("company_size", "All Sizes")
    objective = campaign_context.get("objective", "Generate sales opportunities")

    prompt = f"""
    Create a complete B2B marketing campaign.

    PRODUCT:
    {json.dumps(product, indent=2)}

    CAMPAIGN BRIEF (follow these selections):
    {json.dumps(campaign_context, indent=2, ensure_ascii=False)}

    UPSTREAM LEAD RESEARCH (use only the supplied sample-prospect facts):
    {json.dumps(lead_context, indent=2, ensure_ascii=False)[:10000]}

    TARGET INDUSTRIES:
    {", ".join(industries)}

    TARGET LOCATIONS:
    {", ".join(locations)}

    COMPANY SIZE:
    {audience}

    CAMPAIGN OBJECTIVE:
    {objective}

    Return JSON:

    {{
        "campaign_name": "",
        "campaign_objective": "",
        "target_audience": "",
        "campaign_strategy": "",
        "linkedin_campaign": {{
            "headline": "",
            "description": "",
            "call_to_action": ""
        }},
        "google_ads": {{
            "headlines": [],
            "descriptions": []
        }},
        "email_campaign": {{
            "subject": "",
            "body": ""
        }},
        "social_media_post": "",
        "success_metrics": []
    }}
    """

    response = generate_with_fallback(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.5
        )
    )

    return json.loads(response.text)


def save_campaign(campaign):

    output_file = OUTPUT_DIR / "marketing_campaign.json"

    with open(output_file, "w", encoding="utf-8") as file:

        json.dump(
            campaign,
            file,
            indent=4,
            ensure_ascii=False
        )

    return output_file


if __name__ == "__main__":

    print("\n===================================")
    print("       REVENUEPILOT AI")
    print("       MARKETING AGENT")
    print("===================================\n")

    try:

        campaign = generate_campaign()

        output_file = save_campaign(campaign)

        print("CAMPAIGN:", campaign["campaign_name"])

        print("\nOBJECTIVE:")
        print(campaign["campaign_objective"])

        print("\nSTRATEGY:")
        print(campaign["campaign_strategy"])

        print("\nLINKEDIN HEADLINE:")
        print(campaign["linkedin_campaign"]["headline"])

        print("\nGOOGLE ADS HEADLINES:")

        for headline in campaign["google_ads"]["headlines"]:
            print("-", headline)

        print("\nEMAIL SUBJECT:")
        print(campaign["email_campaign"]["subject"])

        print("\nSOCIAL MEDIA:")
        print(campaign["social_media_post"])

        print("\n===================================")
        print("MARKETING CAMPAIGN GENERATED")
        print("===================================")

        print("\nOutput:", output_file)

    except Exception as error:

        print("\nMARKETING AGENT FAILED:", error)