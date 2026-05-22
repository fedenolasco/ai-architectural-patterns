"""Task decomposition pattern example.

This script routes production change requests by splitting a complex approval
decision into smaller steps with explicit intermediate outputs.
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

POLICY_FILE = Path(__file__).with_name("data") / "change_policy.json"
REQUEST_FILE = Path(__file__).with_name("data") / "change_requests.json"
DEFAULT_CHANGE_ID = "change-erp-batch"
DEFAULT_QUERY = "What is the correct routed outcome for this production change request?"
console = Console()


@dataclass(frozen=True)
class ChangePolicy:
    required_artifacts: list[str]
    max_standard_dependency_count: int
    max_standard_duration_minutes: int
    peak_hours_utc: list[int]
    cab_owner: str
    standard_owner: str
    reject_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_route: str
    assigned_owner: str


@dataclass(frozen=True)
class ChangeRequest:
    change_id: str
    title: str
    system_tier: str
    customer_facing: bool
    regulated_data: bool
    dependency_count: int
    planned_duration_minutes: int
    scheduled_hour_utc: int
    implementation_plan: bool
    test_evidence: bool
    rollback_plan: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class ArtifactCheck:
    passed: bool
    missing_items: list[str]


@dataclass(frozen=True)
class RiskAssessment:
    level: str
    reasons: list[str]


@dataclass(frozen=True)
class ScheduleAssessment:
    safe_for_standard: bool
    reasons: list[str]


@dataclass(frozen=True)
class RouteDecision:
    change_id: str
    final_route: str
    assigned_owner: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    plan_steps: list[str]
    artifact_check: ArtifactCheck
    risk_assessment: RiskAssessment
    schedule_assessment: ScheduleAssessment
    route_decision: RouteDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--change-id", default=DEFAULT_CHANGE_ID)
    return parser.parse_args()


def load_change_policy() -> ChangePolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return ChangePolicy(**json.load(handle))


def load_change_requests() -> dict[str, ChangeRequest]:
    with REQUEST_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    requests: dict[str, ChangeRequest] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        request = ChangeRequest(expected=expected, **item)
        requests[request.change_id] = request
    return requests


def build_task_plan() -> list[str]:
    return [
        "validate_required_artifacts",
        "assess_blast_radius",
        "assess_schedule_safety",
        "determine_final_route",
    ]


def build_decomposition_contract(request: ChangeRequest, policy: ChangePolicy) -> str:
    return "\n".join(
        [
            "Goal: route the production change using independently verifiable steps.",
            f"Change id: {request.change_id}",
            f"Title: {request.title}",
            f"System tier: {request.system_tier}",
            f"Customer facing: {request.customer_facing}",
            f"Regulated data: {request.regulated_data}",
            f"Dependency count: {request.dependency_count}",
            f"Planned duration minutes: {request.planned_duration_minutes}",
            f"Scheduled hour utc: {request.scheduled_hour_utc}",
            "",
            f"Required artifacts: {', '.join(policy.required_artifacts)}.",
            f"Standard dependency threshold: {policy.max_standard_dependency_count}.",
            f"Standard duration threshold minutes: {policy.max_standard_duration_minutes}.",
            f"Peak hours utc: {', '.join(str(hour) for hour in policy.peak_hours_utc)}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: each step must be independently inspectable before the final route is chosen.",
        ]
    )


# The pattern-critical step is to make the workflow explicit before execution so
# each slice can be tested independently.
def validate_required_artifacts(request: ChangeRequest, policy: ChangePolicy) -> ArtifactCheck:
    artifact_presence = {
        "implementation_plan": request.implementation_plan,
        "test_evidence": request.test_evidence,
        "rollback_plan": request.rollback_plan,
    }
    missing_items = [artifact for artifact in policy.required_artifacts if not artifact_presence.get(artifact, False)]
    return ArtifactCheck(not missing_items, missing_items)


def assess_blast_radius(request: ChangeRequest, policy: ChangePolicy) -> RiskAssessment:
    reasons: list[str] = []
    if request.system_tier == "tier1":
        reasons.append("tier1 production system")
    if request.customer_facing:
        reasons.append("customer-facing service")
    if request.regulated_data:
        reasons.append("regulated data in scope")
    if request.dependency_count > policy.max_standard_dependency_count:
        reasons.append("dependency count exceeds standard threshold")

    if reasons:
        return RiskAssessment("elevated", reasons)
    return RiskAssessment("standard", ["blast radius fits the standard-change envelope"])


def assess_schedule_safety(request: ChangeRequest, policy: ChangePolicy) -> ScheduleAssessment:
    reasons: list[str] = []
    if request.scheduled_hour_utc in policy.peak_hours_utc:
        reasons.append("scheduled during peak operating hours")
    if request.planned_duration_minutes > policy.max_standard_duration_minutes:
        reasons.append("planned duration exceeds standard threshold")

    if reasons:
        return ScheduleAssessment(False, reasons)
    return ScheduleAssessment(True, ["schedule is inside the standard execution window"])


def determine_final_route(
    request: ChangeRequest,
    policy: ChangePolicy,
    artifact_check: ArtifactCheck,
    risk_assessment: RiskAssessment,
    schedule_assessment: ScheduleAssessment,
) -> RouteDecision:
    rationale: list[str] = []

    if not artifact_check.passed:
        rationale.append(f"missing required artifacts: {', '.join(artifact_check.missing_items)}")
        return RouteDecision(request.change_id, "reject", policy.reject_owner, rationale)

    if risk_assessment.level == "elevated":
        rationale.extend(risk_assessment.reasons)
    if not schedule_assessment.safe_for_standard:
        rationale.extend(schedule_assessment.reasons)

    if rationale:
        return RouteDecision(request.change_id, "cab_review", policy.cab_owner, rationale)

    return RouteDecision(
        request.change_id,
        "standard_approve",
        policy.standard_owner,
        ["all decomposed checks stayed inside the standard-change envelope"],
    )


def execute_decomposed_plan(request: ChangeRequest, policy: ChangePolicy) -> WorkflowResult:
    plan_steps = build_task_plan()
    artifact_check = validate_required_artifacts(request, policy)
    risk_assessment = assess_blast_radius(request, policy)
    schedule_assessment = assess_schedule_safety(request, policy)
    route_decision = determine_final_route(request, policy, artifact_check, risk_assessment, schedule_assessment)
    return WorkflowResult(plan_steps, artifact_check, risk_assessment, schedule_assessment, route_decision)


# This shortcut intentionally skips the blast-radius step to show how a large
# task can look safe when one critical sub-problem is never evaluated.
def build_shortcut_route(request: ChangeRequest, policy: ChangePolicy) -> RouteDecision:
    artifact_check = validate_required_artifacts(request, policy)
    schedule_assessment = assess_schedule_safety(request, policy)

    if not artifact_check.passed:
        return RouteDecision(
            request.change_id,
            "reject",
            policy.reject_owner,
            [f"missing required artifacts: {', '.join(artifact_check.missing_items)}"],
        )
    if not schedule_assessment.safe_for_standard:
        return RouteDecision(request.change_id, "cab_review", policy.cab_owner, schedule_assessment.reasons)
    return RouteDecision(
        request.change_id,
        "standard_approve",
        policy.standard_owner,
        ["shortcut path checked artifacts and schedule only"],
    )


def validate_workflow_result(request: ChangeRequest, result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    if result.route_decision.change_id != request.change_id:
        mismatches.append(f"change_id expected {request.change_id} but got {result.route_decision.change_id}")
    if result.route_decision.final_route != request.expected.final_route:
        mismatches.append(
            f"final_route expected {request.expected.final_route} but got {result.route_decision.final_route}"
        )
    if result.route_decision.assigned_owner != request.expected.assigned_owner:
        mismatches.append(
            f"assigned_owner expected {request.expected.assigned_owner} but got {result.route_decision.assigned_owner}"
        )
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    requests: dict[str, ChangeRequest],
    policy: ChangePolicy,
) -> list[tuple[ChangeRequest, WorkflowResult, ValidationReport]]:
    results: list[tuple[ChangeRequest, WorkflowResult, ValidationReport]] = []
    for request in requests.values():
        workflow = execute_decomposed_plan(request, policy)
        report = validate_workflow_result(request, workflow)
        results.append((request, workflow, report))
    return results


def render_route(decision: RouteDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"change_id: {decision.change_id}\n"
        f"final_route: {decision.final_route}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - decomposed execution matched the expected routed outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(request: ChangeRequest, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.route_decision
    return (
        f"Change {request.change_id} routed to {decision.final_route} under {decision.assigned_owner}, and the "
        f"decomposed workflow {validation_text} the expected route for this scenario."
    )


def render_learning_summary(shortcut_route: RouteDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Task decomposition improves reliability when each sub-problem is checked before the final decision. "
        f"Here the shortcut path chose {shortcut_route.final_route}, but the full workflow chose "
        f"{workflow_result.route_decision.final_route} after evaluating blast radius explicitly, which shows how one "
        "missing step can hide a real escalation condition."
    )


def print_change_snapshot(request: ChangeRequest, policy: ChangePolicy) -> None:
    table = Table(title="Production Change Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("change_id", request.change_id)
    table.add_row("title", request.title)
    table.add_row("system_tier", request.system_tier)
    table.add_row("customer_facing", str(request.customer_facing))
    table.add_row("regulated_data", str(request.regulated_data))
    table.add_row("dependency_count", str(request.dependency_count))
    table.add_row("planned_duration_minutes", str(request.planned_duration_minutes))
    table.add_row("scheduled_hour_utc", str(request.scheduled_hour_utc))
    console.print(table)
    console.print(
        f"[dim]Standard dependency threshold: {policy.max_standard_dependency_count}. "
        "The decomposed workflow below evaluates artifacts, blast radius, schedule, and route separately.[/dim]"
    )


def print_suite_summary(suite_results: list[tuple[ChangeRequest, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Task Decomposition Reference Suite")
    table.add_column("Change")
    table.add_column("Expected route")
    table.add_column("Validation")
    for request, _, report in suite_results:
        table.add_row(request.change_id, request.expected.final_route, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    request: ChangeRequest,
    contract_text: str,
    shortcut_route: RouteDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[ChangeRequest, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.change_id, entry.expected.final_route, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    plan_text = "\n".join(f"- {step}" for step in workflow_result.plan_steps)
    return PatternArtifact(
        pattern_id="task-decomposition",
        pattern_title="Task Decomposition",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/03-task-decomposition/",
        example_entrypoint="example.py",
        summary="A production change-routing decision is decomposed into atomic checks so each step can be validated before the final route is chosen.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Task decomposition makes a complex operational decision auditable by splitting it into bounded steps with inspectable outputs.",
            },
            {
                "type": "key_value",
                "title": "Selected Change",
                "items": [
                    {"key": "Change id", "value": request.change_id},
                    {"key": "Dependency count", "value": request.dependency_count},
                    {"key": "Scheduled hour utc", "value": request.scheduled_hour_utc},
                    {"key": "Expected route", "value": request.expected.final_route},
                ],
            },
            {
                "type": "text",
                "title": "Decomposition Contract",
                "content": contract_text,
            },
            {
                "type": "text",
                "title": "Task Plan",
                "content": plan_text,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Change", "Expected route", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Shortcut Route",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_route", shortcut_route.final_route],
                    ["assigned_owner", shortcut_route.assigned_owner],
                    ["rationale", " | ".join(shortcut_route.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Decomposed Route",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_route", workflow_result.route_decision.final_route],
                    ["assigned_owner", workflow_result.route_decision.assigned_owner],
                    ["rationale", " | ".join(workflow_result.route_decision.rationale)],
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
    policy = load_change_policy()
    requests = load_change_requests()
    request = requests[args.change_id]

    contract_text = build_decomposition_contract(request, policy)
    workflow_result = execute_decomposed_plan(request, policy)
    shortcut_route = build_shortcut_route(request, policy)
    validation_report = validate_workflow_result(request, workflow_result)
    suite_results = run_reference_suite(requests, policy)

    print_change_snapshot(request, policy)
    print_suite_summary(suite_results)
    console.print("\n[bold]Decomposition contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Shortcut route:[/bold]")
    console.print(render_route(shortcut_route))
    console.print("\n[bold]Decomposed route:[/bold]")
    console.print(render_route(workflow_result.route_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(request, workflow_result, validation_report)
    learning_summary = render_learning_summary(shortcut_route, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        request,
        contract_text,
        shortcut_route,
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