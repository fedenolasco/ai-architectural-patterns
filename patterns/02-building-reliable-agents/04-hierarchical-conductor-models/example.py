"""Hierarchical conductor models pattern example.

This script shows how a supervising conductor can hold a campaign-governance
plan, delegate bounded checks to specialist workers, and synthesize the final
launch decision from those worker outputs.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console
from rich.table import Table

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_architectural_patterns.artifact_export import PatternArtifact, export_pattern_artifact

POLICY_FILE = Path(__file__).with_name("data") / "campaign_policy.json"
REQUEST_FILE = Path(__file__).with_name("data") / "campaign_requests.json"
DEFAULT_CAMPAIGN_ID = "campaign-eu-lead-share"
DEFAULT_QUERY = "What is the correct governance decision for this campaign launch request?"
console = Console()


@dataclass(frozen=True)
class CampaignPolicy:
    self_serve_budget_limit_usd: int
    required_workers: list[str]
    campaign_ops_owner: str
    privacy_owner: str
    brand_owner: str
    finance_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str


@dataclass(frozen=True)
class CampaignRequest:
    campaign_id: str
    title: str
    channel: str
    audience_region: str
    uses_personal_data: bool
    shares_with_new_vendor: bool
    has_dpia: bool
    contains_regulated_claims: bool
    creative_approved: bool
    budget_usd: int
    expected: ExpectedOutcome


@dataclass(frozen=True)
class WorkerTask:
    worker_name: str
    purpose: str


@dataclass(frozen=True)
class WorkerAssessment:
    worker_name: str
    status: str
    owner: str
    findings: list[str]


@dataclass(frozen=True)
class ConductorDecision:
    campaign_id: str
    final_decision: str
    assigned_owner: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    worker_plan: list[WorkerTask]
    worker_assessments: list[WorkerAssessment]
    conductor_decision: ConductorDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-id", default=DEFAULT_CAMPAIGN_ID)
    return parser.parse_args()


def load_campaign_policy() -> CampaignPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return CampaignPolicy(**json.load(handle))


def load_campaign_requests() -> dict[str, CampaignRequest]:
    with REQUEST_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    requests: dict[str, CampaignRequest] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        request = CampaignRequest(expected=expected, **item)
        requests[request.campaign_id] = request
    return requests


# The conductor owns the plan and assigns bounded tasks to specialists before
# any worker can influence the final launch decision.
def build_conductor_plan(request: CampaignRequest, policy: CampaignPolicy) -> list[WorkerTask]:
    tasks = [
        WorkerTask("brand_safety_worker", "Verify creative readiness and marketing claims"),
        WorkerTask("privacy_worker", "Check personal-data handling and vendor sharing controls"),
        WorkerTask("finance_worker", "Check whether budget stays inside self-serve authority"),
    ]
    return [task for task in tasks if task.worker_name in policy.required_workers]


def build_conductor_contract(request: CampaignRequest, policy: CampaignPolicy) -> str:
    worker_names = ", ".join(policy.required_workers)
    return "\n".join(
        [
            "Goal: let the conductor hold the launch-governance plan and synthesize bounded worker outputs.",
            f"Campaign id: {request.campaign_id}",
            f"Title: {request.title}",
            f"Channel: {request.channel}",
            f"Audience region: {request.audience_region}",
            f"Uses personal data: {request.uses_personal_data}",
            f"Shares with new vendor: {request.shares_with_new_vendor}",
            f"Has DPIA: {request.has_dpia}",
            f"Contains regulated claims: {request.contains_regulated_claims}",
            f"Creative approved: {request.creative_approved}",
            f"Budget usd: {request.budget_usd}",
            "",
            f"Required workers: {worker_names}.",
            f"Self-serve budget limit usd: {policy.self_serve_budget_limit_usd}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: workers provide bounded findings, but only the conductor assigns the final decision and owner.",
        ]
    )


def run_brand_safety_worker(request: CampaignRequest, policy: CampaignPolicy) -> WorkerAssessment:
    findings: list[str] = []
    if request.contains_regulated_claims:
        findings.append("campaign contains regulated claims that need specialist sign-off")
    if not request.creative_approved:
        findings.append("creative has not been approved by brand governance")

    if findings:
        return WorkerAssessment("brand_safety_worker", "block", policy.brand_owner, findings)
    return WorkerAssessment("brand_safety_worker", "pass", policy.brand_owner, ["brand review is clear"])


def run_privacy_worker(request: CampaignRequest, policy: CampaignPolicy) -> WorkerAssessment:
    findings: list[str] = []
    if request.uses_personal_data and request.shares_with_new_vendor and not request.has_dpia:
        findings.append("personal data would be shared with a new vendor without a completed DPIA")
        return WorkerAssessment("privacy_worker", "block", policy.privacy_owner, findings)
    if request.uses_personal_data and request.shares_with_new_vendor and request.has_dpia:
        findings.append("new vendor sharing requires launch controls and privacy monitoring")
        return WorkerAssessment("privacy_worker", "control", policy.privacy_owner, findings)
    return WorkerAssessment("privacy_worker", "pass", policy.privacy_owner, ["privacy review is clear"])


def run_finance_worker(request: CampaignRequest, policy: CampaignPolicy) -> WorkerAssessment:
    if request.budget_usd > policy.self_serve_budget_limit_usd:
        return WorkerAssessment(
            "finance_worker",
            "escalate",
            policy.finance_owner,
            ["budget exceeds conductor self-serve approval authority"],
        )
    return WorkerAssessment("finance_worker", "pass", policy.finance_owner, ["budget is inside delegated authority"])


def run_worker(task: WorkerTask, request: CampaignRequest, policy: CampaignPolicy) -> WorkerAssessment:
    if task.worker_name == "brand_safety_worker":
        return run_brand_safety_worker(request, policy)
    if task.worker_name == "privacy_worker":
        return run_privacy_worker(request, policy)
    if task.worker_name == "finance_worker":
        return run_finance_worker(request, policy)
    raise ValueError(f"Unknown worker: {task.worker_name}")


# The conductor preserves directional control by synthesizing specialist outputs
# after delegation instead of letting workers determine the final route directly.
def synthesize_conductor_decision(
    request: CampaignRequest,
    policy: CampaignPolicy,
    assessments: list[WorkerAssessment],
) -> ConductorDecision:
    blockers = [assessment for assessment in assessments if assessment.status == "block"]
    escalations = [assessment for assessment in assessments if assessment.status == "escalate"]
    controls = [assessment for assessment in assessments if assessment.status == "control"]

    if blockers:
        blocker = blockers[0]
        return ConductorDecision(request.campaign_id, "reject", blocker.owner, blocker.findings)

    if escalations:
        rationale = [finding for assessment in escalations for finding in assessment.findings]
        return ConductorDecision(request.campaign_id, "executive_review", policy.finance_owner, rationale)

    if controls:
        rationale = [finding for assessment in controls for finding in assessment.findings]
        return ConductorDecision(request.campaign_id, "approve_with_controls", policy.campaign_ops_owner, rationale)

    return ConductorDecision(
        request.campaign_id,
        "approve_launch",
        policy.campaign_ops_owner,
        ["all required specialist workers cleared the launch request"],
    )


def execute_conductor_workflow(request: CampaignRequest, policy: CampaignPolicy) -> WorkflowResult:
    worker_plan = build_conductor_plan(request, policy)
    worker_assessments = [run_worker(task, request, policy) for task in worker_plan]
    conductor_decision = synthesize_conductor_decision(request, policy, worker_assessments)
    return WorkflowResult(worker_plan, worker_assessments, conductor_decision)


# This shortcut skips the privacy specialist to show why hierarchical control
# matters when one worker has blocking authority over a narrow domain.
def build_flat_route(request: CampaignRequest, policy: CampaignPolicy) -> ConductorDecision:
    if request.contains_regulated_claims or not request.creative_approved:
        return ConductorDecision(request.campaign_id, "reject", policy.brand_owner, ["brand review failed"]) 
    if request.budget_usd > policy.self_serve_budget_limit_usd:
        return ConductorDecision(
            request.campaign_id,
            "executive_review",
            policy.finance_owner,
            ["budget exceeds flat self-serve authority"],
        )
    return ConductorDecision(
        request.campaign_id,
        "approve_launch",
        policy.campaign_ops_owner,
        ["flat route checked only brand readiness and budget"],
    )


def validate_workflow_result(request: CampaignRequest, workflow_result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    decision = workflow_result.conductor_decision
    if decision.campaign_id != request.campaign_id:
        mismatches.append(f"campaign_id expected {request.campaign_id} but got {decision.campaign_id}")
    if decision.final_decision != request.expected.final_decision:
        mismatches.append(
            f"final_decision expected {request.expected.final_decision} but got {decision.final_decision}"
        )
    if decision.assigned_owner != request.expected.assigned_owner:
        mismatches.append(
            f"assigned_owner expected {request.expected.assigned_owner} but got {decision.assigned_owner}"
        )
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    requests: dict[str, CampaignRequest],
    policy: CampaignPolicy,
) -> list[tuple[CampaignRequest, WorkflowResult, ValidationReport]]:
    results: list[tuple[CampaignRequest, WorkflowResult, ValidationReport]] = []
    for request in requests.values():
        workflow_result = execute_conductor_workflow(request, policy)
        report = validate_workflow_result(request, workflow_result)
        results.append((request, workflow_result, report))
    return results


def render_conductor_decision(decision: ConductorDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"campaign_id: {decision.campaign_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - conductor synthesis matched the expected routed outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(request: CampaignRequest, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.conductor_decision
    return (
        f"Campaign {request.campaign_id} routed to {decision.final_decision} under {decision.assigned_owner}, and the "
        f"conductor workflow {validation_text} the expected governance outcome for this scenario."
    )


def render_learning_summary(flat_route: ConductorDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Hierarchical conductor models keep control with the supervising layer while specialists contribute bounded findings. "
        f"Here the flat route chose {flat_route.final_decision}, but the conductor chose "
        f"{workflow_result.conductor_decision.final_decision} after including the privacy specialist, which shows why "
        "delegation and synthesis should be explicit rather than implicit."
    )


def print_campaign_snapshot(request: CampaignRequest, policy: CampaignPolicy) -> None:
    table = Table(title="Campaign Launch Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("campaign_id", request.campaign_id)
    table.add_row("title", request.title)
    table.add_row("channel", request.channel)
    table.add_row("audience_region", request.audience_region)
    table.add_row("uses_personal_data", str(request.uses_personal_data))
    table.add_row("shares_with_new_vendor", str(request.shares_with_new_vendor))
    table.add_row("has_dpia", str(request.has_dpia))
    table.add_row("contains_regulated_claims", str(request.contains_regulated_claims))
    table.add_row("creative_approved", str(request.creative_approved))
    table.add_row("budget_usd", str(request.budget_usd))
    console.print(table)
    console.print(
        f"[dim]Self-serve budget limit: ${policy.self_serve_budget_limit_usd}. "
        "The conductor below owns the plan and delegates bounded reviews to specialist workers.[/dim]"
    )


def print_worker_plan(worker_plan: list[WorkerTask]) -> None:
    table = Table(title="Conductor Worker Plan")
    table.add_column("Worker")
    table.add_column("Purpose")
    for task in worker_plan:
        table.add_row(task.worker_name, task.purpose)
    console.print(table)


def print_worker_assessments(assessments: list[WorkerAssessment]) -> None:
    table = Table(title="Worker Assessments")
    table.add_column("Worker")
    table.add_column("Status")
    table.add_column("Owner")
    table.add_column("Findings")
    for assessment in assessments:
        table.add_row(assessment.worker_name, assessment.status, assessment.owner, " | ".join(assessment.findings))
    console.print(table)


def print_suite_summary(suite_results: list[tuple[CampaignRequest, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Hierarchical Conductor Reference Suite")
    table.add_column("Campaign")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for request, _, report in suite_results:
        table.add_row(request.campaign_id, request.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    request: CampaignRequest,
    contract_text: str,
    flat_route: ConductorDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[CampaignRequest, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.campaign_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    worker_rows = [
        [assessment.worker_name, assessment.status, assessment.owner, " | ".join(assessment.findings)]
        for assessment in workflow_result.worker_assessments
    ]
    plan_text = "\n".join(f"- {task.worker_name}: {task.purpose}" for task in workflow_result.worker_plan)
    return PatternArtifact(
        pattern_id="hierarchical-conductor-models",
        pattern_title="Hierarchical Conductor Models",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/04-hierarchical-conductor-models/",
        example_entrypoint="example.py",
        summary="A supervising conductor routes campaign governance by delegating bounded specialist reviews and synthesizing the final decision.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "The conductor owns the plan and final synthesis, while specialist workers provide bounded findings that do not bypass supervisory control.",
            },
            {
                "type": "key_value",
                "title": "Selected Campaign",
                "items": [
                    {"key": "Campaign id", "value": request.campaign_id},
                    {"key": "Audience region", "value": request.audience_region},
                    {"key": "Budget usd", "value": request.budget_usd},
                    {"key": "Expected decision", "value": request.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Conductor Contract",
                "content": contract_text,
            },
            {
                "type": "text",
                "title": "Worker Plan",
                "content": plan_text,
            },
            {
                "type": "table",
                "title": "Worker Assessments",
                "columns": ["Worker", "Status", "Owner", "Findings"],
                "rows": worker_rows,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Campaign", "Expected decision", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Route",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", flat_route.final_decision],
                    ["assigned_owner", flat_route.assigned_owner],
                    ["rationale", " | ".join(flat_route.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Conductor Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.conductor_decision.final_decision],
                    ["assigned_owner", workflow_result.conductor_decision.assigned_owner],
                    ["rationale", " | ".join(workflow_result.conductor_decision.rationale)],
                    ["validation", render_validation(validation_report)],
                ],
            },
            {
                "type": "text",
                "title": "Outcome",
                "content": outcome_summary,
            },
            {
                "type": "text",
                "title": "Learning",
                "content": learning_summary,
            },
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_campaign_policy()
    requests = load_campaign_requests()
    request = requests[args.campaign_id]

    contract_text = build_conductor_contract(request, policy)
    workflow_result = execute_conductor_workflow(request, policy)
    flat_route = build_flat_route(request, policy)
    validation_report = validate_workflow_result(request, workflow_result)
    suite_results = run_reference_suite(requests, policy)

    print_campaign_snapshot(request, policy)
    print_worker_plan(workflow_result.worker_plan)
    print_worker_assessments(workflow_result.worker_assessments)
    print_suite_summary(suite_results)
    console.print("\n[bold]Conductor contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat route:[/bold]")
    console.print(render_conductor_decision(flat_route))
    console.print("\n[bold]Conductor decision:[/bold]")
    console.print(render_conductor_decision(workflow_result.conductor_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(request, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_route, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        request,
        contract_text,
        flat_route,
        workflow_result,
        validation_report,
        suite_results,
        outcome_summary,
        learning_summary,
    )
    export_paths = export_pattern_artifact(artifact)
    if export_paths:
        console.print(f"\n[dim]Artifact export: {export_paths.get('local_json', 'not written')}[/dim]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())