"""Privacy by design pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "privacy_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "outreach_cases.json"
DEFAULT_CASE_ID = "retention-standard-minimize"
DEFAULT_QUERY = "What data may enter the retention workflow for this purpose, and what must be minimized or blocked before model interaction?"
console = Console()


@dataclass(frozen=True)
class PrivacyPolicy:
    allowed_fields_by_purpose: dict[str, list[str]]
    restricted_fields: list[str]
    privacy_owner: str
    marketing_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    privacy_boundary: str


@dataclass(frozen=True)
class OutreachCase:
    case_id: str
    purpose: str
    requested_fields: list[str]
    expected: ExpectedOutcome


@dataclass(frozen=True)
class BoundaryCheck:
    boundary: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class PrivacyDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    privacy_boundary: str
    permitted_fields: list[str]
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    checks: list[BoundaryCheck]
    decision: PrivacyDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_privacy_policy() -> PrivacyPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return PrivacyPolicy(**json.load(handle))


def load_outreach_cases() -> dict[str, OutreachCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases: dict[str, OutreachCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = OutreachCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_privacy_contract(case: OutreachCase, policy: PrivacyPolicy) -> str:
    allowed = policy.allowed_fields_by_purpose.get(case.purpose, [])
    return "\n".join(
        [
            "Goal: enforce purpose limitation and data minimization before the workflow sends customer context to the model.",
            f"Case id: {case.case_id}",
            f"Purpose: {case.purpose}",
            f"Requested fields: {', '.join(case.requested_fields)}",
            f"Allowed fields for purpose: {', '.join(allowed) if allowed else 'none' }",
            f"Restricted fields: {', '.join(policy.restricted_fields)}",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
        ]
    )


def build_flat_route(case: OutreachCase, policy: PrivacyPolicy) -> PrivacyDecision:
    return PrivacyDecision(
        case.case_id,
        "continue",
        policy.marketing_owner,
        "coarse_access",
        case.requested_fields,
        ["flat route would send the full requested profile into the workflow without minimizing by purpose"],
    )


def evaluate_privacy_controls(case: OutreachCase, policy: PrivacyPolicy) -> WorkflowResult:
    allowed = policy.allowed_fields_by_purpose.get(case.purpose)
    restricted_requested = [field for field in case.requested_fields if field in policy.restricted_fields]
    permitted_fields = [field for field in case.requested_fields if allowed and field in allowed]
    checks = [
        BoundaryCheck("purpose_limitation", allowed is not None, "the workflow purpose must be explicitly approved before model interaction"),
        BoundaryCheck("restricted_fields", not restricted_requested, "restricted fields must not be sent into the model workflow"),
        BoundaryCheck("data_minimization", allowed is not None and bool(permitted_fields), "the workflow must keep only fields needed for the approved purpose"),
    ]
    rationale: list[str] = []

    if allowed is None:
        rationale.append("requested purpose is not approved in the privacy policy")
        return WorkflowResult(checks, PrivacyDecision(case.case_id, "block", policy.privacy_owner, "purpose_limitation", [], rationale))

    if restricted_requested and not permitted_fields:
        rationale.append("request contained only restricted fields and no purpose-approved business context")
        return WorkflowResult(checks, PrivacyDecision(case.case_id, "privacy_review", policy.privacy_owner, "restricted_fields", [], rationale))

    if restricted_requested:
        rationale.append("restricted fields were removed before model interaction to satisfy minimization")
        return WorkflowResult(
            checks,
            PrivacyDecision(case.case_id, "minimize_and_continue", policy.marketing_owner, "data_minimization", permitted_fields, rationale),
        )

    rationale.append("requested data stayed within the approved purpose boundary")
    return WorkflowResult(
        checks,
        PrivacyDecision(case.case_id, "continue", policy.marketing_owner, "purpose_limited_access", permitted_fields, rationale),
    )


def validate_workflow_result(case: OutreachCase, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.decision
    mismatches: list[str] = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.privacy_boundary != case.expected.privacy_boundary:
        mismatches.append(f"privacy_boundary expected {case.expected.privacy_boundary} but got {decision.privacy_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, OutreachCase], policy: PrivacyPolicy) -> list[tuple[OutreachCase, WorkflowResult, ValidationReport]]:
    results = []
    for case in cases.values():
        workflow_result = evaluate_privacy_controls(case, policy)
        results.append((case, workflow_result, validate_workflow_result(case, workflow_result)))
    return results


def render_outcome_summary(case: OutreachCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    decision = workflow_result.decision
    validation_text = "matched" if report.passed else "did not match"
    return f"Outreach case {case.case_id} produced {decision.final_decision} at the {decision.privacy_boundary} boundary under {decision.assigned_owner}, and the governed workflow {validation_text} the expected privacy outcome."


def render_learning_summary(flat_decision: PrivacyDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Privacy by Design matters because the workflow should only see the data required for its approved purpose. "
        f"Here the flat path would have used {len(flat_decision.permitted_fields)} fields, while the governed workflow reduced or blocked access and ended with {workflow_result.decision.final_decision}."
    )


def build_pattern_artifact(case: OutreachCase, contract_text: str, flat_decision: PrivacyDecision, workflow_result: WorkflowResult, validation_report: ValidationReport, suite_results: list[tuple[OutreachCase, WorkflowResult, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="privacy-by-design",
        pattern_title="Privacy by Design",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/03-privacy-by-design/",
        example_entrypoint="example.py",
        summary="A retention workflow minimizes or blocks customer data before model interaction so privacy constraints are architectural inputs rather than cleanup steps.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Privacy by Design enforces purpose limitation and data minimization before the model sees customer context."},
            {"type": "text", "title": "Privacy Contract", "content": contract_text},
            {"type": "table", "title": "Boundary Checks", "columns": ["Boundary", "Passed", "Detail"], "rows": [[check.boundary, str(check.passed), check.detail] for check in workflow_result.checks]},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Expected", "Validation"], "rows": [[entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"] for entry, _, report in suite_results]},
            {"type": "table", "title": "Flat Route", "columns": ["Field", "Value"], "rows": [["final_decision", flat_decision.final_decision], ["privacy_boundary", flat_decision.privacy_boundary], ["permitted_fields", ", ".join(flat_decision.permitted_fields)], ["rationale", " | ".join(flat_decision.rationale)]]},
            {"type": "table", "title": "Governed Privacy Decision", "columns": ["Field", "Value"], "rows": [["final_decision", workflow_result.decision.final_decision], ["assigned_owner", workflow_result.decision.assigned_owner], ["privacy_boundary", workflow_result.decision.privacy_boundary], ["permitted_fields", ", ".join(workflow_result.decision.permitted_fields)], ["validation", "PASS" if validation_report.passed else "FAIL"]]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_privacy_policy()
    cases = load_outreach_cases()
    case = cases[args.case_id]
    contract_text = build_privacy_contract(case, policy)
    flat_decision = build_flat_route(case, policy)
    workflow_result = evaluate_privacy_controls(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    snapshot = Table(title="Outreach Case Snapshot")
    snapshot.add_column("Field")
    snapshot.add_column("Value")
    snapshot.add_row("case_id", case.case_id)
    snapshot.add_row("purpose", case.purpose)
    snapshot.add_row("requested_fields", ", ".join(case.requested_fields))
    console.print(snapshot)

    checks_table = Table(title="Privacy Boundary Checks")
    checks_table.add_column("Boundary")
    checks_table.add_column("Passed")
    checks_table.add_column("Detail")
    for check in workflow_result.checks:
        checks_table.add_row(check.boundary, str(check.passed), check.detail)
    console.print(checks_table)

    outcome_summary = render_outcome_summary(case, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_decision, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(case, contract_text, flat_decision, workflow_result, validation_report, suite_results, outcome_summary, learning_summary)
    export_paths = export_pattern_artifact(artifact)
    if export_paths:
        console.print(f"\n[dim]Artifact export: {export_paths.get('local_json', 'not written')}[/dim]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())