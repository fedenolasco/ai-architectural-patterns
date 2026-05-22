"""Error recovery and resilience pattern example.

This script shows how a maintenance agent applies bounded retries, circuit
breakers, fallback behavior, and human escalation after failures so that one
local fault does not cascade into a wider operational outage.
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

POLICY_FILE = Path(__file__).with_name("data") / "recovery_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "recovery_cases.json"
DEFAULT_CASE_ID = "maintenance-upstream-outage-fallback"
DEFAULT_QUERY = "What recovery path should this maintenance agent follow after the workflow step fails?"
console = Console()


@dataclass(frozen=True)
class RecoveryRule:
    error_code: str
    retry_limit: int
    allow_fallback: bool
    default_owner: str
    escalation_owner: str
    fallback_action: str


@dataclass(frozen=True)
class RecoveryPolicy:
    recovery_rules: list[RecoveryRule]
    circuit_breaker_threshold: int
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str


@dataclass(frozen=True)
class RecoveryCase:
    case_id: str
    workflow_step: str
    error_code: str
    failure_count: int
    recovery_succeeds_on_attempt: int | None
    fallback_available: bool
    severity: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class RecoveryDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    recovery_path: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    recovery_rules: list[RecoveryRule]
    recovery_decision: RecoveryDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_recovery_policy() -> RecoveryPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    recovery_rules = [RecoveryRule(**item) for item in raw.pop("recovery_rules")]
    return RecoveryPolicy(recovery_rules=recovery_rules, **raw)


def load_recovery_cases() -> dict[str, RecoveryCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, RecoveryCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = RecoveryCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_recovery_catalog(policy: RecoveryPolicy) -> list[RecoveryRule]:
    return list(policy.recovery_rules)


def build_recovery_contract(case: RecoveryCase, policy: RecoveryPolicy) -> str:
    error_codes = ", ".join(rule.error_code for rule in policy.recovery_rules)
    success_attempt = case.recovery_succeeds_on_attempt or "none"
    return "\n".join(
        [
            "Goal: apply the bounded recovery rule that keeps a maintenance workflow operational without failing open after an error.",
            f"Case id: {case.case_id}",
            f"Workflow step: {case.workflow_step}",
            f"Error code: {case.error_code}",
            f"Failure count: {case.failure_count}",
            f"Recovery succeeds on attempt: {success_attempt}",
            f"Fallback available: {case.fallback_available}",
            f"Severity: {case.severity}",
            "",
            f"Available recovery rules: {error_codes}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: prefer bounded retry when the rule allows it, open the circuit after repeated dependency failures, use fallback only when policy allows it, and escalate when safe recovery is not available.",
        ]
    )


def find_recovery_rule(error_code: str, rules: list[RecoveryRule]) -> RecoveryRule:
    for rule in rules:
        if rule.error_code == error_code:
            return rule
    raise ValueError(f"Unknown error code: {error_code}")


# Recovery policy is the pattern-critical control path: it bounds retries,
# contains repeated failures, and decides when fallback or escalation is safer.
def execute_recovery_workflow(case: RecoveryCase, policy: RecoveryPolicy) -> WorkflowResult:
    rules = build_recovery_catalog(policy)
    rule = find_recovery_rule(case.error_code, rules)
    rationale: list[str] = [f"error code {case.error_code} matched the configured recovery rule"]

    if case.recovery_succeeds_on_attempt is not None and case.recovery_succeeds_on_attempt <= rule.retry_limit:
        rationale.append(
            f"bounded retry succeeded on attempt {case.recovery_succeeds_on_attempt} within the retry limit {rule.retry_limit}"
        )
        decision = RecoveryDecision(
            case_id=case.case_id,
            final_decision="recovered_via_retry",
            assigned_owner=rule.default_owner,
            recovery_path="retry",
            rationale=rationale,
        )
        return WorkflowResult(rules, decision)

    if case.error_code == "dependency_unavailable" and case.failure_count >= policy.circuit_breaker_threshold:
        rationale.append(
            f"circuit breaker opened after failure count {case.failure_count} reached threshold {policy.circuit_breaker_threshold}"
        )
        if rule.allow_fallback and case.fallback_available:
            rationale.append(f"fallback applied: {rule.fallback_action}")
            decision = RecoveryDecision(
                case_id=case.case_id,
                final_decision="recovered_via_fallback",
                assigned_owner=rule.default_owner,
                recovery_path="circuit_breaker_then_fallback",
                rationale=rationale,
            )
            return WorkflowResult(rules, decision)

    if case.recovery_succeeds_on_attempt is not None and case.recovery_succeeds_on_attempt > rule.retry_limit:
        rationale.append(
            f"retry would require attempt {case.recovery_succeeds_on_attempt}, which exceeds the retry limit {rule.retry_limit}"
        )
    elif rule.retry_limit == 0:
        rationale.append("no retry was attempted because the rule marks this error as non-recoverable by automation")
    else:
        rationale.append("recovery did not succeed within the bounded automated path")

    if rule.allow_fallback and case.fallback_available:
        rationale.append(f"fallback applied: {rule.fallback_action}")
        decision = RecoveryDecision(
            case_id=case.case_id,
            final_decision="recovered_via_fallback",
            assigned_owner=rule.default_owner,
            recovery_path="fallback",
            rationale=rationale,
        )
        return WorkflowResult(rules, decision)

    rationale.append(f"workflow escalated to {rule.escalation_owner} because safe automated recovery was not available")
    decision = RecoveryDecision(
        case_id=case.case_id,
        final_decision="escalated_to_human",
        assigned_owner=rule.escalation_owner,
        recovery_path="escalation",
        rationale=rationale,
    )
    return WorkflowResult(rules, decision)


# This flat path fails closed immediately after the first error and applies no
# bounded recovery policy, so transient and degradable failures are not contained.
def build_flat_executor_decision(case: RecoveryCase) -> RecoveryDecision:
    return RecoveryDecision(
        case_id=case.case_id,
        final_decision="workflow_failed",
        assigned_owner="operations queue",
        recovery_path="none",
        rationale=["flat executor stopped the workflow after the first failure without retry, fallback, or circuit-breaker logic"],
    )


def validate_workflow_result(case: RecoveryCase, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.recovery_decision
    mismatches: list[str] = []
    if decision.case_id != case.case_id:
        mismatches.append(f"case_id expected {case.case_id} but got {decision.case_id}")
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, RecoveryCase],
    policy: RecoveryPolicy,
) -> list[tuple[RecoveryCase, WorkflowResult, ValidationReport]]:
    results: list[tuple[RecoveryCase, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = execute_recovery_workflow(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_decision(decision: RecoveryDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"recovery_path: {decision.recovery_path}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - recovery workflow matched the expected resilience outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: RecoveryCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.recovery_decision
    return (
        f"Recovery case {case.case_id} routed to {decision.final_decision} under {decision.assigned_owner}, and the resilience workflow "
        f"{validation_text} the expected maintenance recovery outcome for this failure scenario."
    )


def render_learning_summary(flat_decision: RecoveryDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Error recovery and resilience matter because production agents need a defined post-failure path that contains faults instead of letting them cascade. "
        f"Here the flat executor ended with {flat_decision.final_decision}, while the governed recovery workflow chose "
        f"{workflow_result.recovery_decision.final_decision} by applying bounded retries, fallback rules, and escalation only when automated recovery was unsafe."
    )


def print_case_snapshot(case: RecoveryCase) -> None:
    table = Table(title="Maintenance Recovery Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("workflow_step", case.workflow_step)
    table.add_row("error_code", case.error_code)
    table.add_row("failure_count", str(case.failure_count))
    table.add_row("fallback_available", str(case.fallback_available))
    table.add_row("severity", case.severity)
    console.print(table)
    console.print(
        "[dim]The workflow below applies bounded retries, circuit-breaker containment, fallback, and escalation so one failed step does not cascade into a larger outage.[/dim]"
    )


def print_recovery_catalog(rules: list[RecoveryRule], policy: RecoveryPolicy) -> None:
    table = Table(title="Recovery Policy Catalog")
    table.add_column("Error code")
    table.add_column("Retry limit")
    table.add_column("Fallback")
    table.add_column("Default owner")
    table.add_column("Escalation owner")
    for rule in rules:
        table.add_row(
            rule.error_code,
            str(rule.retry_limit),
            str(rule.allow_fallback),
            rule.default_owner,
            rule.escalation_owner,
        )
    console.print(table)
    console.print(f"[dim]Circuit breaker threshold: {policy.circuit_breaker_threshold}[/dim]")


def print_suite_summary(suite_results: list[tuple[RecoveryCase, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Recovery Reference Suite")
    table.add_column("Case")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: RecoveryCase,
    contract_text: str,
    flat_decision: RecoveryDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[RecoveryCase, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    rule_rows = [
        [
            rule.error_code,
            rule.retry_limit,
            str(rule.allow_fallback),
            rule.default_owner,
            rule.escalation_owner,
        ]
        for rule in workflow_result.recovery_rules
    ]
    return PatternArtifact(
        pattern_id="error-recovery-and-resilience",
        pattern_title="Error Recovery and Resilience",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/10-error-recovery-and-resilience/",
        example_entrypoint="example.py",
        summary="A manufacturing maintenance agent applies bounded retries, circuit-breaker containment, fallback behavior, and escalation after workflow failures.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Error recovery and resilience prevent one local failure from cascading by applying explicit retry, fallback, containment, and escalation policy.",
            },
            {
                "type": "key_value",
                "title": "Selected Recovery Case",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Workflow step", "value": case.workflow_step},
                    {"key": "Error code", "value": case.error_code},
                    {"key": "Failure count", "value": case.failure_count},
                    {"key": "Expected decision", "value": case.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Recovery Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Recovery Policy Catalog",
                "columns": ["Error code", "Retry limit", "Fallback", "Default owner", "Escalation owner"],
                "rows": rule_rows,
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
                    ["recovery_path", flat_decision.recovery_path],
                    ["rationale", " | ".join(flat_decision.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Governed Recovery Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.recovery_decision.final_decision],
                    ["assigned_owner", workflow_result.recovery_decision.assigned_owner],
                    ["recovery_path", workflow_result.recovery_decision.recovery_path],
                    ["rationale", " | ".join(workflow_result.recovery_decision.rationale)],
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
    policy = load_recovery_policy()
    cases = load_recovery_cases()
    case = cases[args.case_id]

    contract_text = build_recovery_contract(case, policy)
    workflow_result = execute_recovery_workflow(case, policy)
    flat_decision = build_flat_executor_decision(case)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case)
    print_recovery_catalog(workflow_result.recovery_rules, policy)
    print_suite_summary(suite_results)
    console.print("\n[bold]Recovery contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat executor:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Governed recovery decision:[/bold]")
    console.print(render_decision(workflow_result.recovery_decision))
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