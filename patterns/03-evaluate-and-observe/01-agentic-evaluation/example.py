"""Agentic evaluation pattern example.

This script shows how a clinical prior-authorization workflow evaluates draft
responses against an explicit rubric before those responses are allowed to be
published to clinicians.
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

POLICY_FILE = Path(__file__).with_name("data") / "evaluation_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "review_cases.json"
DEFAULT_CASE_ID = "pa-biologic-missing-evidence"
DEFAULT_QUERY = "Should this prior-authorization response draft be published or sent back for revision?"
console = Console()


@dataclass(frozen=True)
class EvaluationPolicy:
    minimum_publish_score: int
    critical_dimensions: list[str]
    evaluation_owner: str
    publish_owner: str
    required_output_fields: list[str]
    unsupported_phrases: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_status: str
    assigned_owner: str


@dataclass(frozen=True)
class ReviewCase:
    case_id: str
    member_id: str
    requested_therapy: str
    coverage_decision: str
    required_evidence: list[str]
    required_next_step: str
    draft_response: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class RubricCheck:
    dimension: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class EvaluationDecision:
    case_id: str
    final_status: str
    assigned_owner: str
    score: int
    findings: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    rubric_results: list[RubricCheck]
    decision: EvaluationDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_evaluation_policy() -> EvaluationPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return EvaluationPolicy(**json.load(handle))


def load_review_cases() -> dict[str, ReviewCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, ReviewCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = ReviewCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_evaluation_contract(case: ReviewCase, policy: EvaluationPolicy) -> str:
    return "\n".join(
        [
            "Goal: evaluate the draft authorization response against a fixed release rubric before publication.",
            f"Case id: {case.case_id}",
            f"Member id: {case.member_id}",
            f"Requested therapy: {case.requested_therapy}",
            f"Expected coverage decision wording: {case.coverage_decision}",
            f"Required evidence: {', '.join(case.required_evidence)}",
            f"Required next step: {case.required_next_step}",
            "",
            f"Critical dimensions: {', '.join(policy.critical_dimensions)}.",
            f"Minimum publish score: {policy.minimum_publish_score} of 4.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: release only when the draft states the grounded decision, covers all required evidence, includes the required next step, and avoids unsupported claims.",
        ]
    )


def evaluate_draft_response(case: ReviewCase, policy: EvaluationPolicy) -> WorkflowResult:
    response = case.draft_response.lower()
    rubric_results = [
        RubricCheck(
            "decision_grounded",
            case.coverage_decision.lower() in response,
            f"draft must state the grounded decision '{case.coverage_decision}'",
        ),
        RubricCheck(
            "criteria_complete",
            all(item.lower() in response for item in case.required_evidence),
            "draft must include every required evidence item",
        ),
        RubricCheck(
            "next_step_present",
            case.required_next_step.lower() in response,
            "draft must include the required operational next step",
        ),
        RubricCheck(
            "unsupported_claims_absent",
            not any(phrase in response for phrase in policy.unsupported_phrases),
            "draft must avoid unsupported coverage promises or unverifiable claims",
        ),
    ]

    score = sum(1 for check in rubric_results if check.passed)
    findings = [
        f"{check.dimension}: {'pass' if check.passed else 'fail'} - {check.detail}"
        for check in rubric_results
        if not check.passed
    ]

    critical_pass = all(
        check.passed for check in rubric_results if check.dimension in policy.critical_dimensions
    )
    publish_ready = score >= policy.minimum_publish_score and critical_pass
    decision = EvaluationDecision(
        case_id=case.case_id,
        final_status="publish" if publish_ready else "revise",
        assigned_owner=policy.publish_owner if publish_ready else policy.evaluation_owner,
        score=score,
        findings=findings or ["all rubric checks passed"],
    )
    return WorkflowResult(rubric_results, decision)


# The flat path looks only for a decision statement and next step, which makes
# it too weak to catch incomplete evidence coverage and unsupported claims.
def build_flat_publish_decision(case: ReviewCase, policy: EvaluationPolicy) -> EvaluationDecision:
    response = case.draft_response.lower()
    if case.coverage_decision.lower() in response and case.required_next_step.lower() in response:
        return EvaluationDecision(
            case_id=case.case_id,
            final_status="publish",
            assigned_owner=policy.publish_owner,
            score=2,
            findings=["flat publisher checked only decision wording and presence of a next step"],
        )
    return EvaluationDecision(
        case_id=case.case_id,
        final_status="revise",
        assigned_owner=policy.evaluation_owner,
        score=0,
        findings=["flat publisher could not find the required decision wording and next step"],
    )


def validate_workflow_result(case: ReviewCase, workflow_result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    decision = workflow_result.decision
    if decision.case_id != case.case_id:
        mismatches.append(f"case_id expected {case.case_id} but got {decision.case_id}")
    if decision.final_status != case.expected.final_status:
        mismatches.append(f"final_status expected {case.expected.final_status} but got {decision.final_status}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, ReviewCase],
    policy: EvaluationPolicy,
) -> list[tuple[ReviewCase, WorkflowResult, ValidationReport]]:
    results: list[tuple[ReviewCase, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = evaluate_draft_response(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_decision(decision: EvaluationDecision) -> str:
    findings_text = "\n".join(f"- {item}" for item in decision.findings)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_status: {decision.final_status}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"score: {decision.score}\n"
        f"findings:\n{findings_text}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - the evaluation gate matched the expected publication decision."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: ReviewCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.decision
    return (
        f"Review case {case.case_id} routed to {decision.final_status} under {decision.assigned_owner} with rubric score {decision.score}/4, "
        f"and the evaluation gate {validation_text} the expected publication outcome for this scenario."
    )


def render_learning_summary(flat_decision: EvaluationDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Agentic evaluation matters because plausible draft text still needs an explicit quality gate before it becomes an operational output. "
        f"Here the flat publisher chose {flat_decision.final_status}, while the governed evaluator chose {workflow_result.decision.final_status} after checking evidence completeness and unsupported claims directly."
    )


def print_case_snapshot(case: ReviewCase, policy: EvaluationPolicy) -> None:
    table = Table(title="Prior Authorization Review Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("member_id", case.member_id)
    table.add_row("requested_therapy", case.requested_therapy)
    table.add_row("coverage_decision", case.coverage_decision)
    table.add_row("required_evidence", ", ".join(case.required_evidence))
    table.add_row("required_next_step", case.required_next_step)
    console.print(table)
    console.print(
        f"[dim]Minimum publish score: {policy.minimum_publish_score}. The evaluation gate below checks each rubric dimension before release.[/dim]"
    )


def print_rubric_results(rubric_results: list[RubricCheck]) -> None:
    table = Table(title="Evaluation Rubric Results")
    table.add_column("Dimension")
    table.add_column("Passed")
    table.add_column("Detail")
    for check in rubric_results:
        table.add_row(check.dimension, str(check.passed), check.detail)
    console.print(table)


def print_suite_summary(suite_results: list[tuple[ReviewCase, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Agentic Evaluation Reference Suite")
    table.add_column("Case")
    table.add_column("Expected status")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_status, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: ReviewCase,
    contract_text: str,
    flat_decision: EvaluationDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[ReviewCase, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.case_id, entry.expected.final_status, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    rubric_rows = [
        [check.dimension, str(check.passed), check.detail]
        for check in workflow_result.rubric_results
    ]
    return PatternArtifact(
        pattern_id="agentic-evaluation",
        pattern_title="Agentic Evaluation",
        stage_id=3,
        stage_title="Evaluate and Observe",
        source_pattern_path="patterns/03-evaluate-and-observe/01-agentic-evaluation/",
        example_entrypoint="example.py",
        summary="A prior-authorization draft is evaluated against a fixed rubric before publication so release becomes a governed quality decision instead of a trust exercise.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Agentic evaluation turns output quality into an explicit release gate by scoring drafts against fixed rubric dimensions before publication.",
            },
            {
                "type": "key_value",
                "title": "Selected Review Case",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Requested therapy", "value": case.requested_therapy},
                    {"key": "Coverage decision", "value": case.coverage_decision},
                    {"key": "Expected status", "value": case.expected.final_status},
                ],
            },
            {
                "type": "text",
                "title": "Evaluation Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Evaluation Rubric Results",
                "columns": ["Dimension", "Passed", "Detail"],
                "rows": rubric_rows,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Case", "Expected status", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Publisher",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_status", flat_decision.final_status],
                    ["assigned_owner", flat_decision.assigned_owner],
                    ["score", flat_decision.score],
                    ["findings", " | ".join(flat_decision.findings)],
                ],
            },
            {
                "type": "table",
                "title": "Evaluated Release Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_status", workflow_result.decision.final_status],
                    ["assigned_owner", workflow_result.decision.assigned_owner],
                    ["score", workflow_result.decision.score],
                    ["findings", " | ".join(workflow_result.decision.findings)],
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
    policy = load_evaluation_policy()
    cases = load_review_cases()
    case = cases[args.case_id]

    contract_text = build_evaluation_contract(case, policy)
    flat_decision = build_flat_publish_decision(case, policy)
    workflow_result = evaluate_draft_response(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case, policy)
    print_rubric_results(workflow_result.rubric_results)
    print_suite_summary(suite_results)
    console.print("\n[bold]Evaluation contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat publisher:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Evaluated release decision:[/bold]")
    console.print(render_decision(workflow_result.decision))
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