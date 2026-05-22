"""Context drift pattern example.

This script shows how a contract-review workflow detects degraded context as the
chain grows longer, checks whether critical anchors are still present, and
chooses refresh or review before stale context can drive a bad decision.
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

POLICY_FILE = Path(__file__).with_name("data") / "drift_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "drift_cases.json"
DEFAULT_CASE_ID = "contract-renewal-anchor-loss"
DEFAULT_QUERY = "Has this contract-review workflow drifted far enough that the chain should refresh or stop for review?"
console = Console()


@dataclass(frozen=True)
class DriftPolicy:
    max_chain_steps_before_refresh: int
    max_context_items_before_refresh: int
    required_anchor_fields: list[str]
    operations_owner: str
    review_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str


@dataclass(frozen=True)
class DriftCase:
    case_id: str
    chain_steps: int
    context_items: int
    present_anchors: list[str]
    summary: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class DriftDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    mitigation: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    drift_policy: DriftPolicy
    missing_anchors: list[str]
    drift_decision: DriftDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_drift_policy() -> DriftPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    return DriftPolicy(**raw)


def load_drift_cases() -> dict[str, DriftCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, DriftCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = DriftCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_drift_contract(case: DriftCase, policy: DriftPolicy) -> str:
    return "\n".join(
        [
            "Goal: detect whether a long-running contract-review chain has degraded enough that it should refresh context or stop for review.",
            f"Case id: {case.case_id}",
            f"Chain steps: {case.chain_steps}",
            f"Context items: {case.context_items}",
            f"Present anchors: {', '.join(case.present_anchors)}",
            f"Summary: {case.summary}",
            "",
            f"Required anchors: {', '.join(policy.required_anchor_fields)}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: missing anchors mean drift has already become unsafe; oversized but intact context should refresh before the chain continues.",
        ]
    )


# Drift control is the pattern-critical step: the workflow checks anchor facts
# and chain growth before deciding whether it is still safe to continue.
def evaluate_context_drift(case: DriftCase, policy: DriftPolicy) -> WorkflowResult:
    present_anchors = set(case.present_anchors)
    missing_anchors = [anchor for anchor in policy.required_anchor_fields if anchor not in present_anchors]
    rationale: list[str] = []

    if missing_anchors:
        rationale.append(f"missing required anchors: {', '.join(missing_anchors)}")
        rationale.append("critical negotiation facts were lost, so the workflow should stop for legal review")
        decision = DriftDecision(
            case_id=case.case_id,
            final_decision="drift_detected",
            assigned_owner=policy.review_owner,
            mitigation="reconstruct the chain from verified anchors before any approval or redline decision continues",
            rationale=rationale,
        )
        return WorkflowResult(policy, missing_anchors, decision)

    chain_overflow = case.chain_steps > policy.max_chain_steps_before_refresh
    context_overflow = case.context_items > policy.max_context_items_before_refresh
    if chain_overflow or context_overflow:
        rationale.append(
            f"chain growth exceeded policy bounds: steps {case.chain_steps}/{policy.max_chain_steps_before_refresh}, context items {case.context_items}/{policy.max_context_items_before_refresh}"
        )
        rationale.append("anchors are intact, so the workflow can refresh context instead of escalating")
        decision = DriftDecision(
            case_id=case.case_id,
            final_decision="refresh_required",
            assigned_owner=policy.operations_owner,
            mitigation="compress the chain into a fresh, anchor-checked context pack before the next reasoning step",
            rationale=rationale,
        )
        return WorkflowResult(policy, missing_anchors, decision)

    rationale.append("required anchors are intact and the chain remains within the configured context bounds")
    decision = DriftDecision(
        case_id=case.case_id,
        final_decision="context_stable",
        assigned_owner=policy.operations_owner,
        mitigation="continue with the current context pack and keep monitoring drift thresholds",
        rationale=rationale,
    )
    return WorkflowResult(policy, missing_anchors, decision)


# This flat path keeps the chain moving even when context gets stale or anchors
# disappear, which is exactly how silent drift becomes a production risk.
def build_flat_executor_decision(case: DriftCase, policy: DriftPolicy) -> DriftDecision:
    return DriftDecision(
        case_id=case.case_id,
        final_decision="continue_without_refresh",
        assigned_owner=policy.operations_owner,
        mitigation="proceed with the latest summary only",
        rationale=["flat executor continued the chain without checking context size or anchor preservation"],
    )


def validate_workflow_result(case: DriftCase, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.drift_decision
    mismatches: list[str] = []
    if decision.case_id != case.case_id:
        mismatches.append(f"case_id expected {case.case_id} but got {decision.case_id}")
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, DriftCase],
    policy: DriftPolicy,
) -> list[tuple[DriftCase, WorkflowResult, ValidationReport]]:
    results: list[tuple[DriftCase, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = evaluate_context_drift(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_decision(decision: DriftDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"mitigation: {decision.mitigation}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - drift workflow matched the expected context-quality outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: DriftCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.drift_decision
    return (
        f"Context case {case.case_id} routed to {decision.final_decision} under {decision.assigned_owner}, and the drift-aware workflow "
        f"{validation_text} the expected contract-review outcome for this chain state."
    )


def render_learning_summary(flat_decision: DriftDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Context drift matters because long-running chains can look coherent while silently dropping the facts that should still constrain the workflow. "
        f"Here the flat path would {flat_decision.final_decision}, while the governed workflow chose "
        f"{workflow_result.drift_decision.final_decision} by checking both chain growth and anchor preservation before continuing."
    )


def print_case_snapshot(case: DriftCase, policy: DriftPolicy) -> None:
    table = Table(title="Contract Review Chain Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("chain_steps", str(case.chain_steps))
    table.add_row("context_items", str(case.context_items))
    table.add_row("present_anchors", ", ".join(case.present_anchors))
    table.add_row("required_anchors", ", ".join(policy.required_anchor_fields))
    console.print(table)
    console.print(
        "[dim]The workflow below checks whether a long chain has grown stale or lost critical anchors before it is allowed to continue.[/dim]"
    )


def print_suite_summary(suite_results: list[tuple[DriftCase, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Context Drift Reference Suite")
    table.add_column("Case")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: DriftCase,
    contract_text: str,
    flat_decision: DriftDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[DriftCase, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    return PatternArtifact(
        pattern_id="context-drift",
        pattern_title="Context Drift",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/11-context-drift/",
        example_entrypoint="example.py",
        summary="A contract-review workflow detects anchor loss and oversized context before stale summaries can drive the next legal decision.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Context drift controls stop long chains from silently continuing after critical facts are lost or context grows beyond safe operating bounds.",
            },
            {
                "type": "key_value",
                "title": "Selected Context Case",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Chain steps", "value": case.chain_steps},
                    {"key": "Context items", "value": case.context_items},
                    {"key": "Present anchors", "value": ", ".join(case.present_anchors)},
                    {"key": "Expected decision", "value": case.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Drift Contract",
                "content": contract_text,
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
                    ["mitigation", flat_decision.mitigation],
                    ["rationale", " | ".join(flat_decision.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Governed Drift Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.drift_decision.final_decision],
                    ["assigned_owner", workflow_result.drift_decision.assigned_owner],
                    ["mitigation", workflow_result.drift_decision.mitigation],
                    ["missing_anchors", ", ".join(workflow_result.missing_anchors) or "none"],
                    ["rationale", " | ".join(workflow_result.drift_decision.rationale)],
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
    policy = load_drift_policy()
    cases = load_drift_cases()
    case = cases[args.case_id]

    contract_text = build_drift_contract(case, policy)
    workflow_result = evaluate_context_drift(case, policy)
    flat_decision = build_flat_executor_decision(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case, policy)
    print_suite_summary(suite_results)
    console.print("\n[bold]Drift contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat executor:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Governed drift decision:[/bold]")
    console.print(render_decision(workflow_result.drift_decision))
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