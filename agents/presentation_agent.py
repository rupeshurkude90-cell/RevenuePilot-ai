"""Create a campaign-specific PowerPoint sales deck and structured source content."""
import json
import re
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.util import Inches, Pt
from google.genai import types
from llm_provider import generate_with_fallback, GEMINI_MODEL

BASE_DIR = Path(__file__).resolve().parent.parent
PRODUCT_FILE = BASE_DIR / "data" / "products.json"
OUTPUT_DIR = BASE_DIR / "outputs" / "presentations"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SYSTEM_INSTRUCTION = """
You are the Enterprise Sales Presentation Specialist of RevenuePilot AI.
Create an executive-quality, customer-ready B2B sales presentation.
Use only supplied product and prospect facts. Never invent features, prices,
certifications, customer references, ROI numbers, or proof points. Label any
suggested metric or assumption clearly as a proposed measure, not a result.
The deck must be tailored to the supplied geography, industries and campaign.
Return valid JSON only.
"""

REQUIRED_SLIDES = [
    "Campaign & Solution Overview",
    "Target Market & Buyer Context",
    "Business Challenges",
    "Proposed Solution",
    "Capabilities & Operating Model",
    "Business Value & Success Measures",
    "Suggested Engagement Roadmap",
    "Recommended Next Steps",
]


def load_product() -> dict[str, Any]:
    return json.loads(PRODUCT_FILE.read_text(encoding="utf-8"))


def _json_from_text(text: str) -> dict[str, Any]:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Presentation model response did not contain a JSON object.")
    data = json.loads(raw[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("Presentation content must be a JSON object.")
    return data


def generate_presentation_content(
    customer_name: str,
    industry: str,
    campaign_context: dict[str, Any] | None = None,
    lead_context: dict[str, Any] | None = None,
    marketing_context: dict[str, Any] | None = None,
    communication_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    campaign_context = campaign_context or {}
    lead_context = lead_context or {}
    marketing_context = marketing_context or {}
    communication_context = communication_context or {}
    product = load_product()
    if campaign_context.get("product_name"):
        product = {
            **product,
            "product_name": campaign_context.get("product_name"),
            "description": campaign_context.get("product_description", product.get("description", "")),
            "category": campaign_context.get("product_category", product.get("category", "")),
        }

    prompt = f"""
Create an eight-slide B2B sales deck for the selected campaign.

PRODUCT FACTS:
{json.dumps(product, indent=2, ensure_ascii=False)}

CAMPAIGN BRIEF:
{json.dumps(campaign_context, indent=2, ensure_ascii=False)}

TARGET INDUSTRY SEGMENT: {industry}
CAMPAIGN / DEMO ACCOUNT LABEL: {customer_name}

QUALIFIED PROSPECT SUMMARY:
{json.dumps(lead_context, indent=2, ensure_ascii=False)[:12000]}

MARKETING STRATEGY:
{json.dumps(marketing_context, indent=2, ensure_ascii=False)[:10000]}

COMMUNICATION POSITIONING:
{json.dumps(communication_context, indent=2, ensure_ascii=False)[:8000]}

Use exactly these eight slide themes, in this order:
{json.dumps(REQUIRED_SLIDES, ensure_ascii=False)}

Return JSON:
{{
  "presentation_title": "",
  "customer_name": "",
  "campaign_name": "",
  "executive_summary": "",
  "slides": [
    {{
      "title": "",
      "subtitle": "",
      "bullet_points": ["", "", ""],
      "speaker_notes": ""
    }}
  ]
}}
Each slide should have a concise title, a short subtitle, three to five useful bullet points,
and speaker notes. Do not say that these prospects have been contacted or converted.
"""
    response = generate_with_fallback(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.35,
        ),
    )
    content = _json_from_text(response.text)
    slides = content.get("slides")
    if not isinstance(slides, list) or len(slides) < 8:
        raise ValueError(
            f"Presentation agent returned {len(slides) if isinstance(slides, list) else 0} slides; eight are required."
        )
    content["slides"] = slides[:8]
    content.setdefault("presentation_title", f"{product.get('product_name', 'Sales')} | Campaign Proposal")
    content.setdefault("customer_name", customer_name)
    content.setdefault("campaign_name", campaign_context.get("objective", "Sales Campaign"))
    content.setdefault("executive_summary", "")
    for index, slide in enumerate(content["slides"]):
        if not isinstance(slide, dict):
            raise ValueError(f"Slide {index + 1} has an invalid structure.")
        slide.setdefault("title", REQUIRED_SLIDES[index])
        slide.setdefault("subtitle", "")
        slide.setdefault("bullet_points", [])
        slide.setdefault("speaker_notes", "")
        if not isinstance(slide["bullet_points"], list):
            slide["bullet_points"] = [str(slide["bullet_points"])]
    return content


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "_", str(value or "RevenuePilot")).strip("_")
    return (slug or "RevenuePilot")[:64]


def save_presentation_content(content: dict[str, Any], run_id: str | None = None) -> Path:
    campaign = content.get("campaign_name") or content.get("presentation_title") or "Sales_Campaign"
    suffix = f"_{run_id}" if run_id else ""
    path = OUTPUT_DIR / f"{_safe_slug(campaign)}{suffix}_content.json"
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def create_powerpoint(content: dict[str, Any], run_id: str | None = None) -> Path:
    slides = content.get("slides")
    if not isinstance(slides, list) or not slides:
        raise ValueError("No slide content was supplied to the PowerPoint generator.")

    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    blank = deck.slide_layouts[6]
    navy = RGBColor(9, 26, 51)
    blue = RGBColor(23, 87, 145)
    cyan = RGBColor(34, 190, 220)
    ink = RGBColor(32, 48, 68)
    muted = RGBColor(91, 108, 128)
    pale = RGBColor(242, 247, 252)
    white = RGBColor(255, 255, 255)

    campaign_title = content.get("presentation_title") or "RevenuePilot AI Sales Proposal"
    customer = content.get("customer_name") or "Target Market Campaign"

    for index, slide_data in enumerate(slides):
        slide = deck.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = pale

        # Header band
        header = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, 0, 0, deck.slide_width, Inches(1.28)
        )
        header.fill.solid()
        header.fill.fore_color.rgb = navy
        header.line.fill.background()

        # Small brand line
        brand = slide.shapes.add_textbox(Inches(0.65), Inches(0.2), Inches(5.7), Inches(0.25))
        tf = brand.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        p.text = "REVENUEPILOT AI  /  SALES INTELLIGENCE"
        p.font.name = "Aptos"
        p.font.size = Pt(9)
        p.font.bold = True
        p.font.color.rgb = cyan

        title_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.52), Inches(12.0), Inches(0.62))
        title_frame = title_box.text_frame
        title_frame.clear()
        title_frame.word_wrap = True
        p = title_frame.paragraphs[0]
        p.text = str(slide_data.get("title", REQUIRED_SLIDES[min(index, 7)]))
        p.font.name = "Aptos Display"
        p.font.size = Pt(25)
        p.font.bold = True
        p.font.color.rgb = white

        subtitle = slide.shapes.add_textbox(Inches(0.72), Inches(1.58), Inches(11.9), Inches(0.6))
        stf = subtitle.text_frame
        stf.clear()
        stf.word_wrap = True
        sp = stf.paragraphs[0]
        sp.text = str(slide_data.get("subtitle", ""))
        sp.font.name = "Aptos"
        sp.font.size = Pt(15)
        sp.font.color.rgb = muted

        # Accent rule
        rule = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0.72), Inches(2.25), Inches(0.9), Inches(0.06)
        )
        rule.fill.solid()
        rule.fill.fore_color.rgb = cyan
        rule.line.fill.background()

        bullets_box = slide.shapes.add_textbox(
            Inches(0.9), Inches(2.62), Inches(11.4), Inches(3.85)
        )
        frame = bullets_box.text_frame
        frame.clear()
        frame.word_wrap = True
        frame.margin_left = Inches(0.12)
        frame.margin_right = Inches(0.12)
        frame.vertical_anchor = MSO_ANCHOR.TOP
        points = slide_data.get("bullet_points", [])
        if not points:
            points = ["Details to be confirmed during discovery."]
        for point_index, point in enumerate(points[:5]):
            paragraph = frame.paragraphs[0] if point_index == 0 else frame.add_paragraph()
            paragraph.text = f"•  {point}"
            paragraph.font.name = "Aptos"
            paragraph.font.size = Pt(19)
            paragraph.font.color.rgb = ink
            paragraph.space_after = Pt(16)

        # Footer
        footer = slide.shapes.add_textbox(Inches(0.65), Inches(7.05), Inches(12.0), Inches(0.22))
        ft = footer.text_frame
        ft.clear()
        fp = ft.paragraphs[0]
        fp.text = f"{customer}  ·  {campaign_title}  ·  Confidential  ·  {index + 1:02d}/{len(slides):02d}"
        fp.font.name = "Aptos"
        fp.font.size = Pt(8)
        fp.font.color.rgb = muted

    campaign_name = content.get("campaign_name") or campaign_title
    suffix = f"_{run_id}" if run_id else ""
    output_file = OUTPUT_DIR / f"RevenuePilot_{_safe_slug(campaign_name)}{suffix}.pptx"
    deck.save(output_file)
    return output_file
