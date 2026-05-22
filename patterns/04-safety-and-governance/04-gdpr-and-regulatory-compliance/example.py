"""GDPR and regulatory compliance pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "compliance_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "processing_cases.json"
DEFAULT_CASE_ID = "eu-survey-retention-expired"
DEFAULT_QUERY = "May this employee analytics request be processed under GDPR constraints, or must it stop because of lawful-basis, retention, or transfer limits?"
console = Console()


@dataclass(frozen=True)
class CompliancePolicy:
    allowed_legal_bases: list[str]
    max_retention_days: int
    allowed_transfer_regions: list[str]
    compliance_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    compliance_boundary: str


@dataclass(frozen=True)
class ProcessingCase:
    case_id: str
    legal_basis: str
    retention_days: int
    transfer_region: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class ComplianceCheck:
    boundary: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class ComplianceDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    compliance_boundary: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    checks: list[ComplianceCheck]
    decision: ComplianceDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_compliance_policy() -> CompliancePolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return CompliancePolicy(**json.load(handle))


def load_processing_cases() -> dict[str, ProcessingCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = ProcessingCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_compliance_contract(case: ProcessingCase, policy: CompliancePolicy) -> str:
    return "\n".join(
        [
            "Goal: evaluate lawful basis, retention, and transfer controls before employee analytics data is processed.",
            f"Case id: {case.case_id}",
            f"Legal basis: {case.legal_basis}",
            f"Retention days: {case.retention_days}",
            f"Transfer region: {case.transfer_region}",
            f"Allowed legal bases: {', '.join(policy.allowed_legal_bases)}",
            f"Max retention days: {policy.max_retention_days}",
            f"Allowed transfer regions: {', '.join(policy.allowed_transfer_regions)}",
        ]
    )


def build_flat_route(case: ProcessingCase, policy: CompliancePolicy) -> ComplianceDecision:
    return ComplianceDecision(case.case_id, "process", policy.operations_owner, "coarse_compliance", ["flat route assumed internal HR data could proceed without a full compliance gate"])


def evaluate_compliance(case: ProcessingCase, policy: CompliancePolicy) -> WorkflowResult:
    checks = [
        ComplianceCheck("lawful_basis", case.legal_basis in policy.allowed_legal_bases, "processing must rest on an approved legal basis"),
        ComplianceCheck("retention_limit", case.retention_days <= policy.max_retention_days, "retention must stay within the approved time boundary"),
        ComplianceCheck("transfer_control", case.transfer_region in policy.allowed_transfer_regions, "data transfer region must be approved before processing"),
    ]
    rationale: list[str] = []
    if case.legal_basis not in policy.allowed_legal_bases:
        rationale.append("requested processing had no approved lawful basis")
        return WorkflowResult(checks, ComplianceDecision(case.case_id, "block", policy.compliance_owner, "lawful_basis", rationale))
    if case.retention_days > policy.max_retention_days:
        rationale.append("data exceeded the permitted retention window and must not continue in workflow")
        return WorkflowResult(checks, ComplianceDecision(case.case_id, "delete_and_stop", policy.compliance_owner, "retention_limit", rationale))
    if case.transfer_region not in policy.allowed_transfer_regions:
        rationale.append("transfer destination requires regulatory review before processing")
        return WorkflowResult(checks, ComplianceDecision(case.case_id, "escalate_transfer_review", policy.compliance_owner, "transfer_control", rationale))
    rationale.append("processing request satisfied lawful basis, retention, and transfer constraints")
    return WorkflowResult(checks, ComplianceDecision(case.case_id, "process", policy.operations_owner, "compliant_processing", rationale))


def validate_workflow_result(case: ProcessingCase, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.decision
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.compliance_boundary != case.expected.compliance_boundary:
        mismatches.append(f"compliance_boundary expected {case.expected.compliance_boundary} but got {decision.compliance_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, ProcessingCase], policy: CompliancePolicy) -> list[tuple[ProcessingCase, WorkflowResult, ValidationReport]]:
    return [(case, result := evaluate_compliance(case, policy), validate_workflow_result(case, result)) for case in cases.values()]


def render_outcome_summary(case: ProcessingCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    decision = workflow_result.decision
    validation_text = "matched" if report.passed else "did not match"
    return f"Processing case {case.case_id} produced {decision.final_decision} at the {decision.compliance_boundary} boundary under {decision.assigned_owner}, and the governed workflow {validation_text} the expected compliance outcome."


def render_learning_summary(flat_decision: ComplianceDecision, workflow_result: WorkflowResult) -> str:
    return f"GDPR and regulatory compliance matters because legal constraints must shape the workflow before processing begins. The flat path chose {flat_decision.final_decision}, while the governed path chose {workflow_result.decision.final_decision} after evaluating lawful basis, retention, and transfer rules explicitly."


def build_pattern_artifact(case: ProcessingCase, contract_text: str, flat_decision: ComplianceDecision, workflow_result: WorkflowResult, validation_report: ValidationReport, suite_results: list[tuple[ProcessingCase, WorkflowResult, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="gdpr-and-regulatory-compliance",
        pattern_title="GDPR and Regulatory Compliance",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/04-gdpr-and-regulatory-compliance/",
        example_entrypoint="example.py",
        summary="An employee analytics workflow evaluates lawful basis, retention, and transfer constraints before processing any governed HR data.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "GDPR and regulatory compliance act as pre-processing constraints, not late-stage review notes."},
            {"type": "text", "title": "Compliance Contract", "content": contract_text},
            {"type": "table", "title": "Compliance Checks", "columns": ["Boundary", "Passed", "Detail"], "rows": [[check.boundary, str(check.passed), check.detail] for check in workflow_result.checks]},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Expected", "Validation"], "rows": [[entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"] for entry, _, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_compliance_policy()
    cases = load_processing_cases()
    case = cases[args.case_id]
    contract_text = build_compliance_contract(case, policy)
    flat_decision = build_flat_route(case, policy)
    workflow_result = evaluate_compliance(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    table = Table(title="Processing Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("legal_basis", case.legal_basis)
    table.add_row("retention_days", str(case.retention_days))
    table.add_row("transfer_region", case.transfer_region)
    console.print(table)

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