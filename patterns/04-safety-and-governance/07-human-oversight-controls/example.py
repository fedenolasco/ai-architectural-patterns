"""Human oversight controls pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "oversight_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "discharge_cases.json"
DEFAULT_CASE_ID = "same-day-discharge-no-review"
DEFAULT_QUERY = "Must this action wait for human review, be overridden, or be allowed to proceed under human oversight rules?"
console = Console()


@dataclass(frozen=True)
class OversightPolicy:
    high_risk_dispositions: list[str]
    clinical_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    oversight_boundary: str


@dataclass(frozen=True)
class DischargeCase:
    case_id: str
    recommended_action: str
    human_review_present: bool
    human_override: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class OversightDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    oversight_boundary: str
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_oversight_policy() -> OversightPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return OversightPolicy(**json.load(handle))


def load_discharge_cases() -> dict[str, DischargeCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = DischargeCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: DischargeCase, policy: OversightPolicy) -> OversightDecision:
    return OversightDecision(case.case_id, "auto_execute", policy.operations_owner, "automation_first", ["flat route would execute the recommendation without a human checkpoint"])


def evaluate_oversight(case: DischargeCase, policy: OversightPolicy) -> OversightDecision:
    rationale: list[str] = []
    if case.human_override:
        rationale.append("a clinician override replaced the model-recommended action")
        return OversightDecision(case.case_id, "apply_human_override", policy.clinical_owner, "human_override", rationale)
    if case.recommended_action in policy.high_risk_dispositions and not case.human_review_present:
        rationale.append("high-risk disposition requires a human review checkpoint before execution")
        return OversightDecision(case.case_id, "hold_for_review", policy.clinical_owner, "review_gate", rationale)
    if case.recommended_action in policy.high_risk_dispositions:
        rationale.append("high-risk disposition proceeded only after a clinician approved it")
        return OversightDecision(case.case_id, "proceed_with_human_approval", policy.operations_owner, "approved_override", rationale)
    rationale.append("recommended action is low risk and can proceed under standard workflow controls")
    return OversightDecision(case.case_id, "auto_execute", policy.operations_owner, "low_risk_automation", rationale)


def validate_decision(case: DischargeCase, decision: OversightDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.oversight_boundary != case.expected.oversight_boundary:
        mismatches.append(f"oversight_boundary expected {case.expected.oversight_boundary} but got {decision.oversight_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, DischargeCase], policy: OversightPolicy) -> list[tuple[DischargeCase, OversightDecision, ValidationReport]]:
    return [(case, decision := evaluate_oversight(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: DischargeCase, decision: OversightDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Discharge case {case.case_id} produced {decision.final_decision} at the {decision.oversight_boundary} boundary under {decision.assigned_owner}, and the governed oversight workflow {validation_text} the expected human-control outcome."


def render_learning_summary(flat_decision: OversightDecision, decision: OversightDecision) -> str:
    return f"Human oversight controls matter because some actions need human review, override, or halt authority at the workflow boundary. The flat path chose {flat_decision.final_decision}, while the governed path chose {decision.final_decision} after applying those checkpoints explicitly."


def build_pattern_artifact(case: DischargeCase, flat_decision: OversightDecision, decision: OversightDecision, validation_report: ValidationReport, suite_results: list[tuple[DischargeCase, OversightDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="human-oversight-controls",
        pattern_title="Human Oversight Controls",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/07-human-oversight-controls/",
        example_entrypoint="example.py",
        summary="A hospital discharge workflow holds, approves, or overrides actions depending on the human oversight checkpoint required for the recommended disposition.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Human oversight controls place accountable human authority at the points where automation alone is too risky."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.oversight_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_oversight_policy()
    cases = load_discharge_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_oversight(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="Discharge Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("recommended_action", case.recommended_action)
    table.add_row("human_review_present", str(case.human_review_present))
    table.add_row("human_override", case.human_override or "none")
    console.print(table)
    outcome_summary = render_outcome_summary(case, decision, validation_report)
    learning_summary = render_learning_summary(flat_decision, decision)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")
    artifact = build_pattern_artifact(case, flat_decision, decision, validation_report, suite_results, outcome_summary, learning_summary)
    export_paths = export_pattern_artifact(artifact)
    if export_paths:
        console.print(f"\n[dim]Artifact export: {export_paths.get('local_json', 'not written')}[/dim]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())