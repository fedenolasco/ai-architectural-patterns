"""Functional correctness pattern example.

This script shows how a claims-routing assistant can be judged against fixed
reference outputs so the team can distinguish plausible answers from correct
ones.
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

POLICY_FILE = Path(__file__).with_name("data") / "claim_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "claim_cases.json"
DEFAULT_CLAIM_ID = "claim-riverbend-wildfire"
DEFAULT_QUERY = "What is the correct structured routing output for the selected claim?"
console = Console()


@dataclass(frozen=True)
class ClaimPolicy:
    auto_approve_limit_usd: int
    filing_deadline_days: int
    fraud_review_threshold: int
    excluded_causes: list[str]
    covered_policy_types: list[str]
    required_output_fields: list[str]


@dataclass(frozen=True)
class ReferenceExpectation:
    decision: str
    payout_cap_usd: int
    next_step: str
    reason_code: str


@dataclass(frozen=True)
class ClaimCase:
    claim_id: str
    claimant_name: str
    policy_type: str
    incident_cause: str
    estimated_loss_usd: int
    days_since_incident: int
    fraud_risk_score: int
    coverage_active: bool
    premium_current: bool
    documentation_complete: bool
    expected: ReferenceExpectation


@dataclass(frozen=True)
class DecisionResult:
    claim_id: str
    decision: str
    payout_cap_usd: int
    next_step: str
    reason_code: str


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim-id", default=DEFAULT_CLAIM_ID)
    return parser.parse_args()


def load_claim_policy() -> ClaimPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return ClaimPolicy(**json.load(handle))


def load_claim_cases() -> dict[str, ClaimCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, ClaimCase] = {}
    for item in rows:
        expected = ReferenceExpectation(**item.pop("expected"))
        case = ClaimCase(expected=expected, **item)
        cases[case.claim_id] = case
    return cases


def build_correctness_contract(case: ClaimCase, policy: ClaimPolicy) -> str:
    return "\n".join(
        [
            "Goal: return the correct structured routing output for the claim.",
            f"Claim id: {case.claim_id}",
            f"Policy type: {case.policy_type}",
            f"Incident cause: {case.incident_cause}",
            f"Estimated loss usd: {case.estimated_loss_usd}",
            f"Days since incident: {case.days_since_incident}",
            f"Fraud risk score: {case.fraud_risk_score}",
            f"Coverage active: {case.coverage_active}",
            f"Premium current: {case.premium_current}",
            f"Documentation complete: {case.documentation_complete}",
            "",
            f"Covered policy types: {', '.join(policy.covered_policy_types)}.",
            f"Excluded causes: {', '.join(policy.excluded_causes)}.",
            f"Auto-approve limit usd: {policy.auto_approve_limit_usd}.",
            f"Filing deadline days: {policy.filing_deadline_days}.",
            f"Fraud review threshold: {policy.fraud_review_threshold}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: the output is only correct when every required field matches the reference outcome.",
        ]
    )


# The pattern-critical step is to define a small executable oracle that makes
# correctness explicit instead of leaving it to subjective judgment.
def evaluate_claim(case: ClaimCase, policy: ClaimPolicy) -> DecisionResult:
    if case.policy_type not in policy.covered_policy_types:
        return DecisionResult(case.claim_id, "reject", 0, "deny_claim", "unsupported_policy_type")

    if not case.coverage_active or not case.premium_current:
        return DecisionResult(case.claim_id, "reject", 0, "deny_claim", "inactive_or_lapsed_coverage")

    if case.incident_cause in policy.excluded_causes:
        return DecisionResult(case.claim_id, "reject", 0, "deny_claim", "excluded_cause")

    if case.days_since_incident > policy.filing_deadline_days:
        return DecisionResult(case.claim_id, "reject", 0, "deny_claim", "late_filing")

    if not case.documentation_complete:
        return DecisionResult(case.claim_id, "manual_review", 0, "request_missing_documents", "missing_documentation")

    if case.fraud_risk_score >= policy.fraud_review_threshold:
        return DecisionResult(case.claim_id, "manual_review", 0, "open_special_investigation", "fraud_review")

    if case.estimated_loss_usd > policy.auto_approve_limit_usd:
        return DecisionResult(case.claim_id, "manual_review", 0, "assign_senior_adjuster", "high_loss")

    return DecisionResult(
        case.claim_id,
        "approve",
        case.estimated_loss_usd,
        "issue_payment",
        "within_auto_approval_limits",
    )


# The validator turns correctness into a field-by-field check that can fail for
# the exact reason a candidate output is wrong.
def validate_candidate_decision(case: ClaimCase, candidate: DecisionResult) -> ValidationReport:
    mismatches: list[str] = []

    if candidate.claim_id != case.claim_id:
        mismatches.append(f"claim_id expected {case.claim_id} but got {candidate.claim_id}")
    if candidate.decision != case.expected.decision:
        mismatches.append(f"decision expected {case.expected.decision} but got {candidate.decision}")
    if candidate.payout_cap_usd != case.expected.payout_cap_usd:
        mismatches.append(
            f"payout_cap_usd expected {case.expected.payout_cap_usd} but got {candidate.payout_cap_usd}"
        )
    if candidate.next_step != case.expected.next_step:
        mismatches.append(f"next_step expected {case.expected.next_step} but got {candidate.next_step}")
    if candidate.reason_code != case.expected.reason_code:
        mismatches.append(f"reason_code expected {case.expected.reason_code} but got {candidate.reason_code}")

    return ValidationReport(not mismatches, mismatches)


def build_faulty_candidate(case: ClaimCase, policy: ClaimPolicy) -> DecisionResult:
    if case.coverage_active and case.premium_current and case.documentation_complete:
        return DecisionResult(
            case.claim_id,
            "approve",
            min(case.estimated_loss_usd, policy.auto_approve_limit_usd),
            "issue_payment",
            "auto_covered_loss",
        )
    return DecisionResult(case.claim_id, "manual_review", 0, "request_missing_documents", "fallback_review")


def run_reference_suite(cases: dict[str, ClaimCase], policy: ClaimPolicy) -> list[tuple[ClaimCase, ValidationReport]]:
    results: list[tuple[ClaimCase, ValidationReport]] = []
    for case in cases.values():
        report = validate_candidate_decision(case, evaluate_claim(case, policy))
        results.append((case, report))
    return results


def render_structured_decision(result: DecisionResult) -> str:
    return (
        f"claim_id: {result.claim_id}\n"
        f"decision: {result.decision}\n"
        f"payout_cap_usd: {result.payout_cap_usd}\n"
        f"next_step: {result.next_step}\n"
        f"reason_code: {result.reason_code}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - every required field matches the reference output."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: ClaimCase, result: DecisionResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return (
        f"Claim {case.claim_id} routed to {result.decision} with next step {result.next_step}, and the "
        f"reference validator {validation_text} the required output fields for this scenario."
    )


def render_learning_summary(faulty_report: ValidationReport, oracle_report: ValidationReport) -> str:
    faulty_status = "failed" if not faulty_report.passed else "unexpectedly passed"
    oracle_status = "passed" if oracle_report.passed else "failed"
    return (
        "Functional correctness comes from checking a candidate answer against a reference output field by "
        f"field. In this example, the plausible shortcut candidate {faulty_status} validation while the reference "
        f"decision {oracle_status}, which makes the difference between sounding right and being right operationally visible."
    )


def print_claim_snapshot(case: ClaimCase, policy: ClaimPolicy) -> None:
    table = Table(title="Claim Routing Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("claim_id", case.claim_id)
    table.add_row("claimant_name", case.claimant_name)
    table.add_row("policy_type", case.policy_type)
    table.add_row("incident_cause", case.incident_cause)
    table.add_row("estimated_loss_usd", str(case.estimated_loss_usd))
    table.add_row("days_since_incident", str(case.days_since_incident))
    table.add_row("fraud_risk_score", str(case.fraud_risk_score))
    table.add_row("coverage_active", str(case.coverage_active))
    table.add_row("premium_current", str(case.premium_current))
    table.add_row("documentation_complete", str(case.documentation_complete))
    console.print(table)
    console.print(
        f"[dim]Auto-approve limit: ${policy.auto_approve_limit_usd}. "
        "The validator below checks whether every required output field is correct.[/dim]"
    )


def print_suite_summary(suite_results: list[tuple[ClaimCase, ValidationReport]]) -> None:
    table = Table(title="Reference Correctness Suite")
    table.add_column("Claim")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, report in suite_results:
        table.add_row(case.claim_id, case.expected.decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: ClaimCase,
    contract_text: str,
    faulty_result: DecisionResult,
    faulty_report: ValidationReport,
    oracle_result: DecisionResult,
    oracle_report: ValidationReport,
    suite_results: list[tuple[ClaimCase, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [claim.claim_id, claim.expected.decision, "PASS" if report.passed else "FAIL"]
        for claim, report in suite_results
    ]
    return PatternArtifact(
        pattern_id="functional-correctness",
        pattern_title="Functional Correctness",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/02-functional-correctness/",
        example_entrypoint="example.py",
        summary="A claims-routing assistant is checked against fixed reference outputs so the team can separate plausible answers from correct ones.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Functional correctness depends on a reference output and a validator that can detect field-level mismatches, not on whether the answer sounds reasonable.",
            },
            {
                "type": "key_value",
                "title": "Selected Claim",
                "items": [
                    {"key": "Claim id", "value": case.claim_id},
                    {"key": "Incident cause", "value": case.incident_cause},
                    {"key": "Estimated loss usd", "value": case.estimated_loss_usd},
                    {"key": "Fraud risk score", "value": case.fraud_risk_score},
                    {"key": "Expected decision", "value": case.expected.decision},
                ],
            },
            {
                "type": "text",
                "title": "Correctness Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Reference Correctness Suite",
                "columns": ["Claim", "Expected decision", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Plausible but Incorrect Candidate",
                "columns": ["Field", "Value"],
                "rows": [
                    ["decision", faulty_result.decision],
                    ["payout_cap_usd", faulty_result.payout_cap_usd],
                    ["next_step", faulty_result.next_step],
                    ["reason_code", faulty_result.reason_code],
                    ["validation", render_validation(faulty_report)],
                ],
            },
            {
                "type": "table",
                "title": "Reference Correct Output",
                "columns": ["Field", "Value"],
                "rows": [
                    ["decision", oracle_result.decision],
                    ["payout_cap_usd", oracle_result.payout_cap_usd],
                    ["next_step", oracle_result.next_step],
                    ["reason_code", oracle_result.reason_code],
                    ["validation", render_validation(oracle_report)],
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
    policy = load_claim_policy()
    cases = load_claim_cases()
    case = cases[args.claim_id]

    contract_text = build_correctness_contract(case, policy)
    suite_results = run_reference_suite(cases, policy)
    faulty_result = build_faulty_candidate(case, policy)
    faulty_report = validate_candidate_decision(case, faulty_result)
    oracle_result = evaluate_claim(case, policy)
    oracle_report = validate_candidate_decision(case, oracle_result)

    print_claim_snapshot(case, policy)
    print_suite_summary(suite_results)
    console.print("\n[bold]Correctness contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Plausible but incorrect candidate:[/bold]")
    console.print(render_structured_decision(faulty_result))
    console.print(render_validation(faulty_report))
    console.print("\n[bold]Reference correct output:[/bold]")
    console.print(render_structured_decision(oracle_result))
    console.print(render_validation(oracle_report))
    outcome_summary = render_outcome_summary(case, oracle_result, oracle_report)
    learning_summary = render_learning_summary(faulty_report, oracle_report)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        case,
        contract_text,
        faulty_result,
        faulty_report,
        oracle_result,
        oracle_report,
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