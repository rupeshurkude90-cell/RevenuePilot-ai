import json
from google.genai import types
from llm_provider import generate_with_fallback, GEMINI_MODEL


SYSTEM_INSTRUCTION = """
You are the Chief Sales Agent of RevenuePilot AI.

You manage an autonomous AI sales workforce.

Your responsibility is to understand business objectives
and convert them into actionable sales execution plans.

You have access to the following specialist agents:

1. Market Research Agent
2. Lead Research Agent
3. Marketing Agent
4. Sales Communication Agent
5. Meeting Scheduling Agent
6. Presentation Agent
7. CRM Agent
8. Sales Intelligence Agent

For every business instruction:

- Understand the business objective.
- Identify the target market.
- Identify required sales activities.
- Delegate activities to appropriate agents.
- Establish execution priorities.
- Identify expected deliverables.

IMPORTANT:

At this PoC stage, you are generating execution plans.
Do not claim that external actions have been completed.

Return valid JSON only.
"""


def create_sales_plan(business_instruction, campaign_context=None):

    context_block = json.dumps(campaign_context or {}, indent=2, ensure_ascii=False)
    prompt = f"""
    Analyse this business instruction and the structured campaign context.

    BUSINESS INSTRUCTION:
    {business_instruction}

    STRUCTURED CAMPAIGN CONTEXT (source of truth for targeting):
    {context_block}

    Return JSON in the following format:

    {{
        "project_name": "Campaign name",
        "business_objective": "Objective",
        "target_market": "Target market",
        "recommended_strategy": "Strategy",
        "execution_plan": [
            {{
                "step": 1,
                "agent": "Agent name",
                "task": "Task description",
                "expected_output": "Expected deliverable",
                "status": "PLANNED"
            }}
        ],
        "estimated_deliverables": [],
        "human_approvals_required": []
    }}
    """

    response = generate_with_fallback(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.3
        )
    )

    return json.loads(response.text)


if __name__ == "__main__":

    instruction = """
    We want to sell a Cloud Infrastructure Management
    Solution to mid-sized and large IT companies in
    Pune and Mumbai.

    Identify potential customers, qualify leads,
    create marketing campaigns, prepare personalised
    sales communication and generate product presentations.
    """

    print("\n======================================")
    print("       REVENUEPILOT AI")
    print("       CHIEF SALES AGENT")
    print("======================================\n")

    try:
        result = create_sales_plan(instruction)

        print(json.dumps(result, indent=4, ensure_ascii=False))

        print("\n======================================")
        print("       EXECUTION PLAN GENERATED")
        print("======================================")

    except Exception as error:
        print(f"\nAgent execution failed: {error}")