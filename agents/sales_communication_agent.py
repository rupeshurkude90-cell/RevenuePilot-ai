"""Generate prospect-aware B2B sales communication drafts (never send messages)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from google.genai import types
from llm_provider import generate_with_fallback, GEMINI_MODEL

BASE_DIR = Path(__file__).resolve().parent.parent
PRODUCT_FILE = BASE_DIR / "data" / "products.json"
OUTPUT_DIR = BASE_DIR / "outputs" / "campaigns"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SYSTEM_INSTRUCTION = """
You are the Sales Communication Specialist of RevenuePilot AI.
Create complete, polished and concise B2B outreach drafts using only the supplied
campaign and prospect information. Every email body must contain a greeting,
2-3 substantive paragraphs, a clear call to action and a professional sign-off.
Do not output fragments, stray characters, placeholder gibberish or truncated text.
Do not invent names, email addresses, phone numbers, relationships, customer
interest, or product capabilities. Messages are drafts only; never send anything
or claim that a message was sent. Return valid JSON only.
"""


def load_product() -> dict[str, Any]:
    return json.loads(PRODUCT_FILE.read_text(encoding="utf-8"))


def _text(value: Any) -> str:
    return " ".join(str(value or "").replace("\x00", " ").split()).strip()


def _usable_copy(value: Any, minimum: int = 90) -> bool:
    candidate = _text(value)
    words = candidate.split()
    return len(candidate) >= minimum and len(words) >= 16 and not candidate.lower().endswith(("ffi", "\ufffd"))


def _campaign_fallback(campaign: dict[str, Any], product: dict[str, Any], industry: str, role: str) -> dict[str, str]:
    product_name = _text(product.get("product_name")) or "our solution"
    description = _text(product.get("description"))
    objective = _text(campaign.get("objective")) or "explore potential improvement opportunities"
    cities = campaign.get("cities") or []
    industries = campaign.get("industries") or [industry]
    geography = ", ".join(_text(x) for x in cities if _text(x)) or _text(campaign.get("country")) or "your market"
    sector = ", ".join(_text(x) for x in industries if _text(x))
    subject = f"Exploring {product_name} for {sector or 'your team'}"
    body = (
        f"Hello {role},\n\n"
        f"I’m reaching out to introduce {product_name}. {description} "
        f"RevenuePilot AI has prepared this demonstration campaign for organisations in "
        f"{sector or 'the selected sectors'} across {geography}.\n\n"
        f"The proposed objective is to {objective.lower()}. A short discovery conversation could help "
        f"establish whether the solution is relevant to your current priorities and operating environment.\n\n"
        f"Would you be available for a brief introductory discussion? If another colleague owns this area, "
        f"I would appreciate being pointed in the right direction.\n\n"
        f"Regards,\nRevenuePilot AI Demo Team"
    )
    follow = (
        f"Hello {role},\n\n"
        f"I wanted to follow up on my note about {product_name}. The idea is to understand your current "
        f"priorities around {description.lower() if description else 'the relevant business process'} and "
        f"see whether a short product discussion would be useful.\n\n"
        f"Would a 15–20 minute conversation next week suit you?\n\n"
        f"Regards,\nRevenuePilot AI Demo Team"
    )
    linkedin = (
        f"Hello {role} — I’m reaching out as part of a B2B research campaign focused on {sector or industry} "
        f"organisations in {geography}. We’re introducing {product_name} and would welcome a brief exchange "
        f"to understand current priorities. Would you be open to connecting?"
    )
    meeting = (
        f"Thank you for considering a discussion about {product_name}. The proposed meeting is a short "
        f"discovery session to understand your current environment, priorities and potential fit. "
        f"Please suggest a convenient 20-minute slot."
    )
    return {"subject": subject, "body": body, "follow_subject": f"Following up: {subject}", "follow_body": follow, "linkedin": linkedin, "meeting": meeting}


def _prospect_fallback(prospect: dict[str, Any], campaign: dict[str, Any], product: dict[str, Any], industry: str) -> dict[str, Any]:
    company = _text(prospect.get("company_name")) or "the organisation"
    sector = _text(prospect.get("industry")) or industry
    city = _text(prospect.get("city"))
    pain = _text(prospect.get("pain_points")) or _text(prospect.get("pain_point")) or "infrastructure visibility and operational efficiency"
    cloud = _text(prospect.get("cloud_environment"))
    product_name = _text(product.get("product_name")) or "our solution"
    description = _text(product.get("description"))
    score = prospect.get("lead_score", "")
    category = prospect.get("lead_category", "")
    where = f" in {city}" if city else ""
    cloud_sentence = f" The supplied demonstration record lists a {cloud} environment." if cloud else ""
    subject = f"{product_name} and {pain[:55]}"
    body = (
        f"Hello {sector} Leader,\n\n"
        f"I’m reaching out regarding {product_name}. {description} We are reviewing how organisations "
        f"in {sector}{where} are approaching {pain.lower()}.\n\n"
        f"For {company}, the supplied campaign record notes {pain.lower()}.{cloud_sentence} "
        f"A discussion could help determine whether the solution aligns with your priorities; this note "
        f"is an initial introduction, not an assumption about your current plans.\n\n"
        f"Would you be open to a brief 20-minute conversation? If this topic sits with another colleague, "
        f"I would be grateful if you could direct me to the right person.\n\n"
        f"Regards,\nRevenuePilot AI Demo Team"
    )
    follow = (
        f"Hello {sector} Leader,\n\n"
        f"I wanted to follow up on my introduction to {product_name}. I thought the points around "
        f"{pain.lower()} might be relevant to a conversation about infrastructure operations.\n\n"
        f"Would you be available for a short discussion? I would be happy to work around your schedule.\n\n"
        f"Regards,\nRevenuePilot AI Demo Team"
    )
    linkedin = (
        f"Hello {sector} Leader — I’m reaching out to connect with teams at {company} about "
        f"{product_name}. The campaign is exploring themes such as {pain.lower()}. Would you be open "
        f"to connecting for a brief exchange?"
    )
    return {
        "company_name": company,
        "industry": sector,
        "city": city,
        "lead_score": score,
        "lead_category": category,
        "pain_point": pain,
        "email_subject": subject,
        "email_body": body,
        "follow_up_subject": f"Following up: {subject}",
        "follow_up_body": follow,
        "linkedin_message": linkedin,
        "meeting_request": f"Proposed discussion with {company}: a 20-minute discovery conversation about {product_name}, current priorities around {pain.lower()}, and possible next steps.",
        "recommended_next_action": "Review the organisation and identify the appropriate decision-maker before sending any outreach.",
        "draft_source": "Local template fallback based on the supplied demonstration record",
    }


def generate_sales_communication(
    customer_name: str,
    industry: str,
    contact_role: str = "IT Decision Maker",
    campaign_context: dict[str, Any] | None = None,
    lead_context: dict[str, Any] | None = None,
    marketing_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    campaign_context = campaign_context or {}
    lead_context = lead_context or {}
    marketing_context = marketing_context or {}
    product = load_product()
    if campaign_context.get("product_name"):
        product = {
            **product,
            "product_name": campaign_context.get("product_name"),
            "description": campaign_context.get("product_description", product.get("description", "")),
            "category": campaign_context.get("product_category", product.get("category", "")),
        }

    prospects = lead_context.get("leads", []) if isinstance(lead_context, dict) else []
    prospects = [p for p in prospects if isinstance(p, dict)][:12]
    prompt = f"""
Create a communication pack for this B2B campaign. Every email body must be complete,
well-written and at least 100 characters. Avoid broken fragments or stray suffixes.

PRODUCT:\n{json.dumps(product, indent=2, ensure_ascii=False)}
CAMPAIGN BRIEF:\n{json.dumps(campaign_context, indent=2, ensure_ascii=False)}
QUALIFIED PROSPECT RECORDS (use only these facts):\n{json.dumps(prospects, indent=2, ensure_ascii=False)}
MARKETING POSITIONING:\n{json.dumps(marketing_context, indent=2, ensure_ascii=False)[:8000]}
INDUSTRY SEGMENT: {industry}
DEFAULT CONTACT ROLE: {contact_role}
CAMPAIGN LABEL: {customer_name}

For each prospect, create an individual introduction email, follow-up email,
LinkedIn message and meeting request. Never invent a contact name or email address.
If no prospects are supplied, create campaign-level drafts using a role-based greeting.
Return valid JSON with keys campaign_name, product, recommended_strategy,
introduction_email {{"subject":"","body":""}}, follow_up_email {{"subject":"","body":""}},
sales_pitch, linkedin_message, meeting_request, prospect_drafts. Each prospect draft
must include company_name, industry, city, lead_score, lead_category, pain_point,
email_subject, email_body, follow_up_subject, follow_up_body, linkedin_message,
meeting_request and recommended_next_action.
"""

    provider_warning = None
    result: dict[str, Any] = {}
    try:
        response = generate_with_fallback(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                temperature=0.35,
            ),
        )
        parsed = json.loads(response.text)
        if isinstance(parsed, dict):
            result = parsed
            required_campaign_fields = ("introduction_email", "follow_up_email", "linkedin_message", "meeting_request")
            if not any(result.get(field) for field in required_campaign_fields):
                provider_warning = "The LLM returned an empty or incomplete communication pack; local templates were used."
        else:
            provider_warning = "The LLM returned an unexpected structure; local templates were used where needed."
    except Exception as exc:
        provider_warning = f"LLM draft generation was unavailable; local templates were used. ({type(exc).__name__})"

    fallback = _campaign_fallback(campaign_context, product, industry, contact_role)
    intro = result.get("introduction_email") if isinstance(result.get("introduction_email"), dict) else {}
    follow = result.get("follow_up_email") if isinstance(result.get("follow_up_email"), dict) else {}
    intro_subject = _text(intro.get("subject")) or fallback["subject"]
    intro_body = intro.get("body") if _usable_copy(intro.get("body")) else fallback["body"]
    follow_subject = _text(follow.get("subject")) or fallback["follow_subject"]
    follow_body = follow.get("body") if _usable_copy(follow.get("body")) else fallback["follow_body"]
    linkedin_message = result.get("linkedin_message")
    if not _usable_copy(linkedin_message, minimum=55):
        linkedin_message = fallback["linkedin"]
    meeting_request = result.get("meeting_request")
    if not _usable_copy(meeting_request, minimum=55):
        meeting_request = fallback["meeting"]

    generated_drafts = result.get("prospect_drafts", [])
    generated_by_company = {
        _text(item.get("company_name")).casefold(): item
        for item in generated_drafts if isinstance(item, dict) and _text(item.get("company_name"))
    } if isinstance(generated_drafts, list) else {}

    prospect_drafts = []
    local_prospect_fallbacks = 0
    for prospect in prospects:
        fallback_draft = _prospect_fallback(prospect, campaign_context, product, industry)
        draft = generated_by_company.get(_text(prospect.get("company_name")).casefold(), {})
        merged = {**fallback_draft, **draft}
        used_local_fallback = not bool(draft)
        for field, fallback_field in (
            ("email_body", "email_body"),
            ("follow_up_body", "follow_up_body"),
            ("linkedin_message", "linkedin_message"),
            ("meeting_request", "meeting_request"),
        ):
            if not _usable_copy(merged.get(field), minimum=55 if field in {"linkedin_message", "meeting_request"} else 90):
                merged[field] = fallback_draft[fallback_field]
                used_local_fallback = True
        if not _text(merged.get("email_subject")):
            merged["email_subject"] = fallback_draft["email_subject"]
            used_local_fallback = True
        if not _text(merged.get("follow_up_subject")):
            merged["follow_up_subject"] = fallback_draft["follow_up_subject"]
            used_local_fallback = True
        if used_local_fallback:
            local_prospect_fallbacks += 1
        prospect_drafts.append(merged)

    if local_prospect_fallbacks and prospects:
        provider_warning = provider_warning or (
            f"Complete local outreach templates were used for {local_prospect_fallbacks} prospect records "
            "because the provider did not return complete prospect-specific drafts."
        )

    result.update({
        "customer": customer_name,
        "product": product.get("product_name", ""),
        "introduction_email": {"subject": intro_subject, "body": intro_body},
        "follow_up_email": {"subject": follow_subject, "body": follow_body},
        "linkedin_message": linkedin_message,
        "meeting_request": meeting_request,
        "prospect_drafts": prospect_drafts,
        "draft_mode": "LLM-assisted with deterministic quality fallback" if not provider_warning else "Local template fallback / quality recovery",
        "local_prospect_fallbacks": local_prospect_fallbacks,
        "data_disclaimer": "Drafts only. Prospect details are local demonstration records; verify all details before external use.",
    })
    if provider_warning:
        result["warning"] = provider_warning
    if not prospects:
        result["lead_context_warning"] = lead_context.get("warning", "No qualified prospect records were available; campaign-level drafts were created.") if isinstance(lead_context, dict) else "No qualified prospect records were available; campaign-level drafts were created."
    return result


def save_communication(result: dict[str, Any]) -> Path:
    output_file = OUTPUT_DIR / "sales_communication.json"
    output_file.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_file
