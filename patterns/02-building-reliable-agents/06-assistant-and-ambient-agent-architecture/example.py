"""Assistant and ambient agent architecture pattern example.

This script separates a foreground travel assistant from a background ambient
monitor so the deployment mode is explicit: one agent helps users interactively
while the other watches for overdue approvals and policy-trigger events.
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

POLICY_FILE = Path(__file__).with_name("data") / "travel_policy.json"
REQUEST_FILE = Path(__file__).with_name("data") / "travel_requests.json"
DEFAULT_REQUEST_ID = "trip-berlin-approval"
DEFAULT_QUERY = "What is the correct operating mode and next action for this travel request?"
console = Console()


@dataclass(frozen=True)
class TravelPolicy:
    ambient_escalation_hours: int
    high_risk_regions: list[str]
    travel_owner: str
    security_owner: str
    assistant_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_mode: str
    assigned_owner: str


@dataclass(frozen=True)
class TravelRequest:
    request_id: str
    employee_name: str
    destination_region: str
    estimated_cost_usd: int
    manager_approved: bool
    security_briefing_complete: bool
    hours_pending: int
    event_flag_open: bool
    assistant_requested: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class AssistantOutput:
    engaged: bool
    summary: str
    recommended_next_step: str


@dataclass(frozen=True)
class AmbientAction:
    triggered: bool
    action_type: str
    owner: str
    details: list[str]


@dataclass(frozen=True)
class ArchitectureDecision:
    request_id: str
    final_mode: str
    assigned_owner: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    assistant_output: AssistantOutput
    ambient_action: AmbientAction
    architecture_decision: ArchitectureDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-id", default=DEFAULT_REQUEST_ID)
    return parser.parse_args()


def load_travel_policy() -> TravelPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return TravelPolicy(**json.load(handle))


def load_travel_requests() -> dict[str, TravelRequest]:
    with REQUEST_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    requests: dict[str, TravelRequest] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        request = TravelRequest(expected=expected, **item)
        requests[request.request_id] = request
    return requests


def build_mode_contract(request: TravelRequest, policy: TravelPolicy) -> str:
    return "\n".join(
        [
            "Goal: separate interactive assistant behavior from background ambient monitoring so each mode acts in the right context.",
            f"Request id: {request.request_id}",
            f"Employee name: {request.employee_name}",
            f"Destination region: {request.destination_region}",
            f"Estimated cost usd: {request.estimated_cost_usd}",
            f"Manager approved: {request.manager_approved}",
            f"Security briefing complete: {request.security_briefing_complete}",
            f"Hours pending: {request.hours_pending}",
            f"Event flag open: {request.event_flag_open}",
            f"Assistant requested: {request.assistant_requested}",
            "",
            f"Ambient escalation hours: {policy.ambient_escalation_hours}.",
            f"High-risk regions: {', '.join(policy.high_risk_regions)}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: the assistant responds only in foreground user flows, while the ambient agent acts only from background conditions and events.",
        ]
    )


# The assistant is foreground-facing: it should engage only when the human asks
# for help and then return guidance instead of acting autonomously.
def run_assistant_mode(request: TravelRequest, policy: TravelPolicy) -> AssistantOutput:
    if not request.assistant_requested:
        return AssistantOutput(False, "assistant not engaged for this request", "wait for background monitoring")

    if request.destination_region in policy.high_risk_regions:
        return AssistantOutput(
            True,
            "assistant prepared a high-risk travel summary for review",
            "collect security briefing confirmation before ticketing",
        )

    if not request.manager_approved:
        return AssistantOutput(
            True,
            "assistant prepared the travel exception submission package",
            "send request for manager approval",
        )

    return AssistantOutput(True, "assistant confirmed the request is ready for standard travel processing", "proceed with booking")


# The ambient agent is background-facing: it reacts to elapsed time or policy
# events without waiting for another user prompt.
def run_ambient_mode(request: TravelRequest, policy: TravelPolicy) -> AmbientAction:
    if request.event_flag_open and request.hours_pending >= policy.ambient_escalation_hours and not request.manager_approved:
        return AmbientAction(
            True,
            "approval_escalation",
            policy.travel_owner,
            ["ambient monitor escalated the overdue manager approval"],
        )

    if request.event_flag_open and request.destination_region in policy.high_risk_regions and not request.security_briefing_complete:
        return AmbientAction(
            True,
            "security_followup",
            policy.security_owner,
            ["ambient monitor opened a security follow-up for high-risk travel without briefing"],
        )

    return AmbientAction(False, "no_action", policy.travel_owner, ["ambient monitor kept the request under observation only"])


def determine_architecture_decision(
    request: TravelRequest,
    policy: TravelPolicy,
    assistant_output: AssistantOutput,
    ambient_action: AmbientAction,
) -> ArchitectureDecision:
    rationale: list[str] = []

    if assistant_output.engaged:
        rationale.append(assistant_output.summary)
    if ambient_action.triggered:
        rationale.extend(ambient_action.details)

    if assistant_output.engaged and ambient_action.triggered:
        return ArchitectureDecision(request.request_id, "hybrid_followup", ambient_action.owner, rationale)
    if ambient_action.triggered:
        return ArchitectureDecision(request.request_id, "ambient_escalation", ambient_action.owner, rationale)
    if assistant_output.engaged:
        return ArchitectureDecision(request.request_id, "assistant_guided_submission", policy.assistant_owner, rationale)
    return ArchitectureDecision(request.request_id, "monitor_only", policy.travel_owner, rationale)


def execute_architecture_workflow(request: TravelRequest, policy: TravelPolicy) -> WorkflowResult:
    assistant_output = run_assistant_mode(request, policy)
    ambient_action = run_ambient_mode(request, policy)
    architecture_decision = determine_architecture_decision(request, policy, assistant_output, ambient_action)
    return WorkflowResult(assistant_output, ambient_action, architecture_decision)


# This flat path treats the architecture as assistant-only, so it misses
# background escalation conditions that should fire without user intervention.
def build_assistant_only_route(request: TravelRequest, policy: TravelPolicy) -> ArchitectureDecision:
    assistant_output = run_assistant_mode(request, policy)
    if assistant_output.engaged:
        return ArchitectureDecision(request.request_id, "assistant_guided_submission", policy.assistant_owner, [assistant_output.summary])
    return ArchitectureDecision(request.request_id, "idle_without_assistant", policy.assistant_owner, ["no foreground prompt arrived"]) 


def validate_workflow_result(request: TravelRequest, workflow_result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    decision = workflow_result.architecture_decision
    if decision.request_id != request.request_id:
        mismatches.append(f"request_id expected {request.request_id} but got {decision.request_id}")
    if decision.final_mode != request.expected.final_mode:
        mismatches.append(f"final_mode expected {request.expected.final_mode} but got {decision.final_mode}")
    if decision.assigned_owner != request.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {request.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    requests: dict[str, TravelRequest],
    policy: TravelPolicy,
) -> list[tuple[TravelRequest, WorkflowResult, ValidationReport]]:
    results: list[tuple[TravelRequest, WorkflowResult, ValidationReport]] = []
    for request in requests.values():
        workflow_result = execute_architecture_workflow(request, policy)
        report = validate_workflow_result(request, workflow_result)
        results.append((request, workflow_result, report))
    return results


def render_decision(decision: ArchitectureDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"request_id: {decision.request_id}\n"
        f"final_mode: {decision.final_mode}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - assistant and ambient routing matched the expected operating mode."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(request: TravelRequest, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.architecture_decision
    return (
        f"Travel request {request.request_id} routed to {decision.final_mode} under {decision.assigned_owner}, and the combined architecture "
        f"{validation_text} the expected operating mode for this scenario."
    )


def render_learning_summary(assistant_only_route: ArchitectureDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Assistant and ambient agent architecture works when foreground help and background automation are separated on purpose. "
        f"Here the assistant-only path chose {assistant_only_route.final_mode}, but the combined architecture chose "
        f"{workflow_result.architecture_decision.final_mode} after evaluating event-driven background conditions, which shows why ambient behavior should not depend on another user prompt."
    )


def print_request_snapshot(request: TravelRequest, policy: TravelPolicy) -> None:
    table = Table(title="Travel Request Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("request_id", request.request_id)
    table.add_row("employee_name", request.employee_name)
    table.add_row("destination_region", request.destination_region)
    table.add_row("estimated_cost_usd", str(request.estimated_cost_usd))
    table.add_row("manager_approved", str(request.manager_approved))
    table.add_row("security_briefing_complete", str(request.security_briefing_complete))
    table.add_row("hours_pending", str(request.hours_pending))
    table.add_row("event_flag_open", str(request.event_flag_open))
    table.add_row("assistant_requested", str(request.assistant_requested))
    console.print(table)
    console.print(
        f"[dim]Ambient escalation threshold: {policy.ambient_escalation_hours} hours. "
        "The assistant below works only in the foreground while the ambient monitor reacts in the background.[/dim]"
    )


def print_mode_outputs(workflow_result: WorkflowResult) -> None:
    table = Table(title="Assistant And Ambient Outputs")
    table.add_column("Mode")
    table.add_column("Engaged")
    table.add_column("Owner")
    table.add_column("Details")
    table.add_row(
        "assistant",
        str(workflow_result.assistant_output.engaged),
        "travel assistant desk",
        f"{workflow_result.assistant_output.summary} | next step: {workflow_result.assistant_output.recommended_next_step}",
    )
    table.add_row(
        "ambient",
        str(workflow_result.ambient_action.triggered),
        workflow_result.ambient_action.owner,
        " | ".join(workflow_result.ambient_action.details),
    )
    console.print(table)


def print_suite_summary(suite_results: list[tuple[TravelRequest, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Assistant And Ambient Reference Suite")
    table.add_column("Request")
    table.add_column("Expected mode")
    table.add_column("Validation")
    for request, _, report in suite_results:
        table.add_row(request.request_id, request.expected.final_mode, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    request: TravelRequest,
    contract_text: str,
    assistant_only_route: ArchitectureDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[TravelRequest, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.request_id, entry.expected.final_mode, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    return PatternArtifact(
        pattern_id="assistant-and-ambient-agent-architecture",
        pattern_title="Assistant and Ambient Agent Architecture",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/06-assistant-and-ambient-agent-architecture/",
        example_entrypoint="example.py",
        summary="A travel workflow separates foreground assistant help from background ambient monitoring so each mode acts in the right context.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Foreground assistant behavior and background ambient behavior should be separated so interactive help and autonomous monitoring do not blur into one uncontrolled mode.",
            },
            {
                "type": "key_value",
                "title": "Selected Request",
                "items": [
                    {"key": "Request id", "value": request.request_id},
                    {"key": "Destination region", "value": request.destination_region},
                    {"key": "Hours pending", "value": request.hours_pending},
                    {"key": "Assistant requested", "value": request.assistant_requested},
                    {"key": "Expected mode", "value": request.expected.final_mode},
                ],
            },
            {
                "type": "text",
                "title": "Architecture Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Request", "Expected mode", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Assistant-Only Route",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_mode", assistant_only_route.final_mode],
                    ["assigned_owner", assistant_only_route.assigned_owner],
                    ["rationale", " | ".join(assistant_only_route.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Combined Architecture Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["assistant_engaged", workflow_result.assistant_output.engaged],
                    ["ambient_triggered", workflow_result.ambient_action.triggered],
                    ["final_mode", workflow_result.architecture_decision.final_mode],
                    ["assigned_owner", workflow_result.architecture_decision.assigned_owner],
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
    policy = load_travel_policy()
    requests = load_travel_requests()
    request = requests[args.request_id]

    contract_text = build_mode_contract(request, policy)
    workflow_result = execute_architecture_workflow(request, policy)
    assistant_only_route = build_assistant_only_route(request, policy)
    validation_report = validate_workflow_result(request, workflow_result)
    suite_results = run_reference_suite(requests, policy)

    print_request_snapshot(request, policy)
    print_mode_outputs(workflow_result)
    print_suite_summary(suite_results)
    console.print("\n[bold]Architecture contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Assistant-only route:[/bold]")
    console.print(render_decision(assistant_only_route))
    console.print("\n[bold]Combined architecture decision:[/bold]")
    console.print(render_decision(workflow_result.architecture_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(request, workflow_result, validation_report)
    learning_summary = render_learning_summary(assistant_only_route, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        request,
        contract_text,
        assistant_only_route,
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