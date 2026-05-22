"""Memory and state management pattern example.

This script shows how a field-service agent combines working, episodic,
semantic, and shared state before deciding the next dispatch action so the
workflow stays coherent across visits, handoffs, and policy constraints.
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

POLICY_FILE = Path(__file__).with_name("data") / "state_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "service_cases.json"
DEFAULT_CASE_ID = "service-active-handoff"
DEFAULT_QUERY = "What is the correct dispatch action when the agent combines current request state with prior visits, policy rules, and shared ownership state?"
console = Console()


@dataclass(frozen=True)
class StatePolicy:
    specialist_threshold_failed_visits: int
    dispatch_owner: str
    specialist_owner: str
    required_output_fields: list[str]
    state_layers: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str


@dataclass(frozen=True)
class ServiceCase:
    case_id: str
    asset_type: str
    site_tier: str
    current_issue: str
    prior_failed_visits: int
    requires_certified_technician: bool
    assigned_technician_certified: bool
    active_owner: str
    needs_handoff_continuity: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class DispatchDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    state_path: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    state_bundle: dict[str, object]
    dispatch_decision: DispatchDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_state_policy() -> StatePolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    return StatePolicy(**raw)


def load_service_cases() -> dict[str, ServiceCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, ServiceCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = ServiceCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_state_contract(case: ServiceCase, policy: StatePolicy) -> str:
    return "\n".join(
        [
            "Goal: combine multiple state layers so the field-service workflow can make a coherent next-step decision across sessions and handoffs.",
            f"Case id: {case.case_id}",
            f"Asset type: {case.asset_type}",
            f"Site tier: {case.site_tier}",
            f"Current issue: {case.current_issue}",
            f"Prior failed visits: {case.prior_failed_visits}",
            f"Requires certified technician: {case.requires_certified_technician}",
            f"Active owner: {case.active_owner or '[none]'}",
            f"Needs handoff continuity: {case.needs_handoff_continuity}",
            "",
            f"State layers: {', '.join(policy.state_layers)}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: preserve shared ownership first, use episodic state to recognize repeated failures, use semantic policy to enforce durable rules, and use working state for the current dispatch context.",
        ]
    )


# State composition is the pattern-critical step: the workflow joins working,
# episodic, semantic, and shared state before selecting the next action.
def build_state_bundle(case: ServiceCase) -> dict[str, object]:
    return {
        "working": {
            "asset_type": case.asset_type,
            "site_tier": case.site_tier,
            "current_issue": case.current_issue,
        },
        "episodic": {
            "prior_failed_visits": case.prior_failed_visits,
        },
        "semantic": {
            "requires_certified_technician": case.requires_certified_technician,
        },
        "shared": {
            "active_owner": case.active_owner,
            "needs_handoff_continuity": case.needs_handoff_continuity,
        },
    }


def execute_stateful_workflow(case: ServiceCase, policy: StatePolicy) -> WorkflowResult:
    state_bundle = build_state_bundle(case)
    rationale: list[str] = []
    shared_state = state_bundle["shared"]
    episodic_state = state_bundle["episodic"]
    semantic_state = state_bundle["semantic"]

    if shared_state["needs_handoff_continuity"] and shared_state["active_owner"]:
        rationale.append(f"shared state preserved the active owner {shared_state['active_owner']} across the handoff")
        decision = DispatchDecision(
            case_id=case.case_id,
            final_decision="continue_with_current_owner",
            assigned_owner=str(shared_state["active_owner"]),
            state_path="shared",
            rationale=rationale,
        )
        return WorkflowResult(state_bundle, decision)

    if int(episodic_state["prior_failed_visits"]) >= policy.specialist_threshold_failed_visits:
        rationale.append(
            f"episodic state showed {episodic_state['prior_failed_visits']} prior failed visits, which crosses the specialist threshold {policy.specialist_threshold_failed_visits}"
        )
        decision = DispatchDecision(
            case_id=case.case_id,
            final_decision="dispatch_specialist",
            assigned_owner=policy.specialist_owner,
            state_path="episodic",
            rationale=rationale,
        )
        return WorkflowResult(state_bundle, decision)

    if bool(semantic_state["requires_certified_technician"]) and not case.assigned_technician_certified:
        rationale.append("semantic policy requires a certified technician for this asset and site combination")
        decision = DispatchDecision(
            case_id=case.case_id,
            final_decision="dispatch_certified_technician",
            assigned_owner=policy.dispatch_owner,
            state_path="semantic",
            rationale=rationale,
        )
        return WorkflowResult(state_bundle, decision)

    rationale.append("working state was sufficient because no prior-failure, policy, or shared-handoff override applied")
    decision = DispatchDecision(
        case_id=case.case_id,
        final_decision="dispatch_standard_technician",
        assigned_owner=policy.dispatch_owner,
        state_path="working",
        rationale=rationale,
    )
    return WorkflowResult(state_bundle, decision)


# This flat path uses only the current service request, so it loses prior visit
# history, durable policy rules, and active ownership continuity.
def build_flat_executor_decision(case: ServiceCase, policy: StatePolicy) -> DispatchDecision:
    return DispatchDecision(
        case_id=case.case_id,
        final_decision="dispatch_standard_technician",
        assigned_owner=policy.dispatch_owner,
        state_path="working_only",
        rationale=["flat executor used only the current request and ignored episodic, semantic, and shared state"],
    )


def validate_workflow_result(case: ServiceCase, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.dispatch_decision
    mismatches: list[str] = []
    if decision.case_id != case.case_id:
        mismatches.append(f"case_id expected {case.case_id} but got {decision.case_id}")
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, ServiceCase],
    policy: StatePolicy,
) -> list[tuple[ServiceCase, WorkflowResult, ValidationReport]]:
    results: list[tuple[ServiceCase, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = execute_stateful_workflow(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_decision(decision: DispatchDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"state_path: {decision.state_path}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - stateful workflow matched the expected dispatch outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: ServiceCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.dispatch_decision
    return (
        f"Service case {case.case_id} routed to {decision.final_decision} under {decision.assigned_owner}, and the stateful workflow "
        f"{validation_text} the expected field-service dispatch outcome for this scenario."
    )


def render_learning_summary(flat_decision: DispatchDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Memory and state management matter because a correct next action often depends on more than the current request. "
        f"Here the flat path chose {flat_decision.final_decision}, while the governed workflow chose "
        f"{workflow_result.dispatch_decision.final_decision} after combining working, episodic, semantic, and shared state into one decision boundary."
    )


def print_case_snapshot(case: ServiceCase, policy: StatePolicy) -> None:
    table = Table(title="Field Service Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("asset_type", case.asset_type)
    table.add_row("site_tier", case.site_tier)
    table.add_row("prior_failed_visits", str(case.prior_failed_visits))
    table.add_row("requires_certified_technician", str(case.requires_certified_technician))
    table.add_row("active_owner", case.active_owner or "[none]")
    table.add_row("state_layers", ", ".join(policy.state_layers))
    console.print(table)
    console.print(
        "[dim]The workflow below composes working, episodic, semantic, and shared state before selecting the next dispatch action.[/dim]"
    )


def print_state_bundle(state_bundle: dict[str, object]) -> None:
    table = Table(title="State Bundle")
    table.add_column("Layer")
    table.add_column("Content")
    for layer, content in state_bundle.items():
        table.add_row(layer, json.dumps(content, ensure_ascii=True, sort_keys=True))
    console.print(table)


def print_suite_summary(suite_results: list[tuple[ServiceCase, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Memory and State Reference Suite")
    table.add_column("Case")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: ServiceCase,
    contract_text: str,
    flat_decision: DispatchDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[ServiceCase, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    state_rows = [
        [layer, json.dumps(content, ensure_ascii=True, sort_keys=True)]
        for layer, content in workflow_result.state_bundle.items()
    ]
    return PatternArtifact(
        pattern_id="memory-and-state-management",
        pattern_title="Memory and State Management",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/12-memory-and-state-management/",
        example_entrypoint="example.py",
        summary="A field-service dispatch workflow combines working, episodic, semantic, and shared state so the next action remains coherent across visits and handoffs.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Memory and state management determine how an agent preserves continuity across current work, prior events, durable rules, and team handoffs.",
            },
            {
                "type": "key_value",
                "title": "Selected Service Case",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Asset type", "value": case.asset_type},
                    {"key": "Prior failed visits", "value": case.prior_failed_visits},
                    {"key": "Active owner", "value": case.active_owner or "[none]"},
                    {"key": "Expected decision", "value": case.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "State Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "State Bundle",
                "columns": ["Layer", "Content"],
                "rows": state_rows,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Case", "Expected decision", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Executor",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", flat_decision.final_decision],
                    ["assigned_owner", flat_decision.assigned_owner],
                    ["state_path", flat_decision.state_path],
                    ["rationale", " | ".join(flat_decision.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Governed Stateful Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.dispatch_decision.final_decision],
                    ["assigned_owner", workflow_result.dispatch_decision.assigned_owner],
                    ["state_path", workflow_result.dispatch_decision.state_path],
                    ["rationale", " | ".join(workflow_result.dispatch_decision.rationale)],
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
    policy = load_state_policy()
    cases = load_service_cases()
    case = cases[args.case_id]

    contract_text = build_state_contract(case, policy)
    workflow_result = execute_stateful_workflow(case, policy)
    flat_decision = build_flat_executor_decision(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case, policy)
    print_state_bundle(workflow_result.state_bundle)
    print_suite_summary(suite_results)
    console.print("\n[bold]State contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat executor:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Governed stateful decision:[/bold]")
    console.print(render_decision(workflow_result.dispatch_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(case, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_decision, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        case,
        contract_text,
        flat_decision,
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