"""RevenuePilot AI full campaign orchestrator.

The AI Chief Sales Agent produces the plan, while the standard campaign
pipeline always executes all four available specialist agents in dependency
order. This prevents a model-generated plan from silently omitting a required
customer deliverable such as the sales presentation.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from agents.chief_sales_agent import create_sales_plan
from agents.lead_research_agent import qualify_leads, export_results
from agents.marketing_agent import generate_campaign, save_campaign
from agents.sales_communication_agent import generate_sales_communication, save_communication
from agents.presentation_agent import (
    generate_presentation_content,
    create_powerpoint,
    save_presentation_content,
)

BASE_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = BASE_DIR / "outputs" / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

SPECIALIST_ORDER = ["lead", "marketing", "communication", "presentation"]
AGENT_LABELS = {
    "lead": "Lead Research Agent",
    "marketing": "Marketing Agent",
    "communication": "Sales Communication Agent",
    "presentation": "Presentation Agent",
}
DEFAULT_TASKS = {
    "lead": "Filter the local prospect records using campaign targeting and qualify each matching prospect.",
    "marketing": "Create the campaign strategy and channel-specific marketing assets using the approved campaign brief.",
    "communication": "Prepare prospect-specific email, follow-up, meeting and social-message drafts for review; do not send them.",
    "presentation": "Generate an eight-slide customer-ready PowerPoint using the campaign, lead and marketing context.",
}


def identify_agents(execution_plan: list[dict[str, Any]] | None) -> list[str]:
    """Map Chief Sales Agent plan tasks to supported specialist agents."""
    selected: list[str] = []
    for task in execution_plan or []:
        if not isinstance(task, dict):
            continue
        agent_name = str(task.get("agent", "")).casefold()
        description = str(task.get("task", "")).casefold()
        combined = f"{agent_name} {description}"
        if any(word in combined for word in ("lead", "prospect", "market research")):
            selected.append("lead")
        if any(word in combined for word in ("marketing", "campaign strategy", "advertising")):
            selected.append("marketing")
        if any(word in combined for word in ("communication", "outreach", "email", "meeting request")):
            selected.append("communication")
        if any(word in combined for word in ("presentation", "proposal", "powerpoint", "sales deck")):
            selected.append("presentation")
    return [name for name in SPECIALIST_ORDER if name in set(selected)]


def _ensure_complete_plan(plan_result: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Keep the model's plan but append any mandatory missing campaign stages."""
    plan = plan_result.get("execution_plan", [])
    if not isinstance(plan, list):
        plan = []
    plan = [item for item in plan if isinstance(item, dict)]
    identified = identify_agents(plan)

    present = set(identified)
    for key in SPECIALIST_ORDER:
        if key not in present:
            plan.append({
                "step": len(plan) + 1,
                "agent": AGENT_LABELS[key],
                "task": DEFAULT_TASKS[key],
                "expected_output": f"Completed {AGENT_LABELS[key]} deliverable",
                "status": "PLANNED",
                "added_by_workflow_policy": True,
            })
    plan_result["execution_plan"] = plan
    return plan, identified


def execute_sales_workflow(
    business_instruction: str,
    customer_name: str = "Demo Campaign",
    industry: str = "Information Technology",
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
    campaign_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run Chief Sales planning followed by all four specialist stages."""
    started = datetime.now()
    run_id = started.strftime("%Y%m%d_%H%M%S_%f")[:-3]
    campaign_context = campaign_context or {}

    workflow: dict[str, Any] = {
        "run_id": run_id,
        "business_instruction": business_instruction,
        "customer": customer_name,
        "industry": industry,
        "started_at": started.isoformat(),
        "campaign_context": campaign_context,
        "execution_plan": {},
        "plan_selected_agents": [],
        "required_pipeline": SPECIALIST_ORDER.copy(),
        "agents": [],
        "agent_results": {},
        "deliverables": [],
        "events": [],
        "execution_policy": (
            "A complete campaign always runs Lead Research, Marketing, Sales Communication, "
            "and Presentation in dependency order. The Chief Sales Agent plan informs their tasks "
            "but cannot silently omit a required deliverable."
        ),
    }

    def emit_event(message: str, status: str, progress: float, agent: str | None = None) -> None:
        event = {
            "timestamp": datetime.now().isoformat(),
            "message": message,
            "status": status,
            "progress": round(float(progress), 4),
            "agent": agent,
        }
        workflow["events"].append(event)
        print(f"[{status}] {message}")
        if progress_callback:
            progress_callback(event)

    emit_event("Chief Sales Agent is analysing the campaign brief.", "RUNNING", 0.03, "Chief Sales Agent")
    plan_result = create_sales_plan(business_instruction, campaign_context=campaign_context)
    plan, plan_selected = _ensure_complete_plan(plan_result)
    workflow["execution_plan"] = plan_result
    workflow["plan_selected_agents"] = plan_selected
    selected_agents = SPECIALIST_ORDER.copy()

    emit_event(
        f"Execution plan approved. All {len(selected_agents)} required specialist agents are selected.",
        "COMPLETED", 0.12, "Chief Sales Agent"
    )

    shared: dict[str, Any] = {
        "campaign": campaign_context,
        "leads": {},
        "marketing": {},
        "communication": {},
    }

    functions = {
        "lead": lambda: execute_lead_agent(shared["campaign"]),
        "marketing": lambda: execute_marketing_agent(shared["campaign"], shared["leads"]),
        "communication": lambda: execute_communication_agent(
            customer_name, industry, shared["campaign"], shared["leads"], shared["marketing"]
        ),
        "presentation": lambda: execute_presentation_agent(
            customer_name, industry, shared["campaign"], shared["leads"],
            shared["marketing"], shared["communication"], run_id
        ),
    }

    # Dependency order is intentional: communication sees qualified leads;
    # presentation sees lead, marketing and communication context.
    for index, agent_key in enumerate(selected_agents):
        label = AGENT_LABELS[agent_key]
        progress_start = 0.12 + (index / len(selected_agents)) * 0.82
        progress_end = 0.12 + ((index + 1) / len(selected_agents)) * 0.82
        emit_event(f"{label} started execution.", "RUNNING", progress_start, label)
        try:
            output = functions[agent_key]()
            output["agent"] = agent_key
            workflow["agent_results"][agent_key] = output.get("data", {})
            if agent_key == "lead":
                shared["leads"] = output.get("data", {})
            elif agent_key == "marketing":
                shared["marketing"] = output.get("data", {})
            elif agent_key == "communication":
                shared["communication"] = output.get("data", {})

            workflow["agents"].append({
                "agent": agent_key,
                "agent_name": label,
                "status": "COMPLETED",
                "output": output,
            })
            workflow["deliverables"].append({
                "agent": agent_key,
                "description": output.get("description", f"{label} completed"),
                "file": output.get("file"),
                "metrics": {
                    key: value for key, value in output.items()
                    if key not in {"data", "file", "agent", "description"}
                },
            })
            emit_event(f"{label} completed successfully.", "COMPLETED", progress_end, label)
        except Exception as exc:
            error_text = f"{type(exc).__name__}: {exc}"
            workflow["agents"].append({
                "agent": agent_key,
                "agent_name": label,
                "status": "FAILED",
                "error": error_text,
            })
            emit_event(f"{label} failed: {error_text}", "FAILED", progress_end, label)

    successful = sum(item["status"] == "COMPLETED" for item in workflow["agents"])
    failed = sum(item["status"] == "FAILED" for item in workflow["agents"])
    warning_count = sum(
        1 for item in workflow["agents"]
        if isinstance(item.get("output"), dict) and item["output"].get("warning")
    )
    overall_status = (
        "PARTIAL" if failed else
        "COMPLETED_WITH_WARNINGS" if warning_count else
        "COMPLETED"
    )
    workflow["completed_at"] = datetime.now().isoformat()
    workflow["summary"] = {
        "agents_selected": len(selected_agents),
        "agents_completed": successful,
        "agents_failed": failed,
        "agents_with_warnings": warning_count,
        "overall_status": overall_status,
    }
    workflow["report_file"] = str(REPORT_DIR / f"workflow_{run_id}.json")
    emit_event(
        "All specialist stages have finished. Interactive campaign report is ready.",
        "COMPLETED" if failed == 0 and warning_count == 0 else "WARNING",
        1.0,
        "RevenuePilot AI",
    )
    workflow["completed_at"] = datetime.now().isoformat()
    Path(workflow["report_file"]).write_text(
        json.dumps(workflow, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\nREVENUEPILOT AI WORKFLOW SUMMARY")
    print("Selected:", len(selected_agents), "Completed:", successful, "Failed:", failed)
    print("Outcome:", workflow["summary"]["overall_status"])
    print("Report:", workflow["report_file"])
    return workflow


def execute_lead_agent(campaign_context: dict[str, Any] | None = None) -> dict[str, Any]:
    result = qualify_leads(campaign_context=campaign_context)
    output = export_results(result)
    warning = result.get("warning")
    return {
        "description": (
            "No local demonstration prospects matched the campaign filters"
            if warning else "Lead qualification completed"
        ),
        "warning": warning,
        "file": str(output),
        "total_leads": result.get("total_leads", len(result.get("leads", []))),
        "qualified_leads": result.get("qualified_leads", 0),
        "data": result,
    }


def execute_marketing_agent(
    campaign_context: dict[str, Any] | None = None,
    lead_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    result = generate_campaign(campaign_context=campaign_context, lead_context=lead_context)
    output = save_campaign(result)
    return {
        "description": "Marketing campaign generated",
        "file": str(output),
        "campaign_name": result.get("campaign_name"),
        "data": result,
    }


def execute_communication_agent(
    customer: str,
    industry: str,
    campaign_context: dict[str, Any] | None = None,
    lead_context: dict[str, Any] | None = None,
    marketing_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    result = generate_sales_communication(
        customer_name=customer,
        industry=industry,
        campaign_context=campaign_context,
        lead_context=lead_context,
        marketing_context=marketing_context,
    )
    output = save_communication(result)
    return {
        "description": "Prospect-specific sales communication drafts generated",
        "file": str(output),
        "prospect_drafts": len(result.get("prospect_drafts", [])),
        "warning": result.get("warning"),
        "data": result,
    }


def execute_presentation_agent(
    customer: str,
    industry: str,
    campaign_context: dict[str, Any] | None = None,
    lead_context: dict[str, Any] | None = None,
    marketing_context: dict[str, Any] | None = None,
    communication_context: dict[str, Any] | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    result = generate_presentation_content(
        customer,
        industry,
        campaign_context=campaign_context,
        lead_context=lead_context,
        marketing_context=marketing_context,
        communication_context=communication_context,
    )
    output = create_powerpoint(result, run_id=run_id)
    content_file = save_presentation_content(result, run_id=run_id)
    return {
        "description": "Eight-slide sales presentation generated",
        "file": str(output),
        "content_file": str(content_file),
        "customer": customer,
        "slides": len(result.get("slides", [])),
        "data": result,
    }
