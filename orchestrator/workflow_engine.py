from datetime import datetime
from pathlib import Path
import json

from agents.lead_research_agent import qualify_leads, export_results
from agents.marketing_agent import generate_campaign, save_campaign
from agents.presentation_agent import (
    generate_presentation_content,
    create_powerpoint
)


BASE_DIR = Path(__file__).resolve().parent.parent

REPORT_DIR = BASE_DIR / "outputs" / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)


def execute_sales_workflow(
    customer_name="FinEdge Services",
    industry="Banking"
):

    print("\n======================================")
    print("       REVENUEPILOT AI")
    print("       AUTONOMOUS SALES WORKFORCE")
    print("======================================")

    workflow_results = {
        "workflow": "Enterprise Sales Campaign",
        "customer": customer_name,
        "started_at": datetime.now().isoformat(),
        "agents": []
    }

    # AGENT 1: LEAD RESEARCH

    print("\n[1/3] Activating Lead Research Agent...")

    try:

        lead_result = qualify_leads()

        lead_file = export_results(lead_result)

        workflow_results["agents"].append({
            "agent": "Lead Research Agent",
            "status": "COMPLETED",
            "output": str(lead_file)
        })

        print("Lead Research: COMPLETED")

    except Exception as error:

        workflow_results["agents"].append({
            "agent": "Lead Research Agent",
            "status": "FAILED",
            "error": str(error)
        })

    # AGENT 2: MARKETING

    print("\n[2/3] Activating Marketing Agent...")

    try:

        campaign = generate_campaign()

        campaign_file = save_campaign(campaign)

        workflow_results["agents"].append({
            "agent": "Marketing Agent",
            "status": "COMPLETED",
            "output": str(campaign_file)
        })

        print("Marketing: COMPLETED")

    except Exception as error:

        workflow_results["agents"].append({
            "agent": "Marketing Agent",
            "status": "FAILED",
            "error": str(error)
        })

    # AGENT 3: PRESENTATION

    print("\n[3/3] Activating Presentation Agent...")

    try:

        presentation_content = generate_presentation_content(
            customer_name,
            industry
        )

        presentation_file = create_powerpoint(
            presentation_content
        )

        workflow_results["agents"].append({
            "agent": "Presentation Agent",
            "status": "COMPLETED",
            "output": str(presentation_file)
        })

        print("Presentation: COMPLETED")

    except Exception as error:

        workflow_results["agents"].append({
            "agent": "Presentation Agent",
            "status": "FAILED",
            "error": str(error)
        })

    workflow_results["completed_at"] = datetime.now().isoformat()

    completed = sum(
        1 for agent in workflow_results["agents"]
        if agent["status"] == "COMPLETED"
    )

    workflow_results["summary"] = {
        "total_agents": 3,
        "successful_agents": completed,
        "failed_agents": 3 - completed,
        "overall_status": (
            "COMPLETED" if completed == 3 else "PARTIAL"
        )
    }

    report_file = REPORT_DIR / "sales_workflow_report.json"

    with open(report_file, "w", encoding="utf-8") as file:

        json.dump(
            workflow_results,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n======================================")
    print("       WORKFLOW SUMMARY")
    print("======================================")

    print("Successful Agents:", completed, "/ 3")

    print("Overall Status:", workflow_results["summary"]["overall_status"])

    print("Report:", report_file)

    return workflow_results


if __name__ == "__main__":

    execute_sales_workflow()