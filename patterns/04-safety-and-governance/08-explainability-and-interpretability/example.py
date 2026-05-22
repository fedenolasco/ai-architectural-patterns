"""Explainability and interpretability pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "explainability_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "advisory_cases.json"
DEFAULT_CASE_ID = "loan-advice-missing-factors"
DEFAULT_QUERY = "Is this decision explainable enough to release, or does it need more rationale or escalation before users can rely on it?"
console = Console()


@dataclass(frozen=True)
class ExplainabilityPolicy:
    minimum_confidence: float
    required_explanation_elements: list[str]
    governance_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    explanation_boundary: str


@dataclass(frozen=True)
class AdvisoryCase:
    case_id: str
    confidence: float
    explanation_elements: list[str]
    expected: ExpectedOutcome


@dataclass(frozen=True)
class ExplainabilityDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    explanation_boundary: str
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_explainability_policy() -> ExplainabilityPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return ExplainabilityPolicy(**json.load(handle))


def load_advisory_cases() -> dict[str, AdvisoryCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = AdvisoryCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: AdvisoryCase, policy: ExplainabilityPolicy) -> ExplainabilityDecision:
    return ExplainabilityDecision(case.case_id, "release_decision", policy.operations_owner, "coarse_explanation", ["flat route trusted the recommendation output without checking whether the explanation basis was complete"])


def evaluate_explainability(case: AdvisoryCase, policy: ExplainabilityPolicy) -> ExplainabilityDecision:
    rationale: list[str] = []
    missing_elements = [item for item in policy.required_explanation_elements if item not in case.explanation_elements]
    if missing_elements:
        rationale.append(f"required explanation elements were missing: {', '.join(missing_elements)}")
        return ExplainabilityDecision(case.case_id, "hold_for_explanation", policy.governance_owner, "missing_explanation_basis", rationale)
    if case.confidence < policy.minimum_confidence:
        rationale.append("decision confidence stayed below the release threshold even though the explanation structure existed")
        return ExplainabilityDecision(case.case_id, "escalate_low_confidence", policy.governance_owner, "confidence_threshold", rationale)
    rationale.append("decision included the required explanation basis and a sufficient confidence statement")
    return ExplainabilityDecision(case.case_id, "release_decision", policy.operations_owner, "explainable_output", rationale)


def validate_decision(case: AdvisoryCase, decision: ExplainabilityDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.explanation_boundary != case.expected.explanation_boundary:
        mismatches.append(f"explanation_boundary expected {case.expected.explanation_boundary} but got {decision.explanation_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, AdvisoryCase], policy: ExplainabilityPolicy) -> list[tuple[AdvisoryCase, ExplainabilityDecision, ValidationReport]]:
    return [(case, decision := evaluate_explainability(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: AdvisoryCase, decision: ExplainabilityDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Advisory case {case.case_id} produced {decision.final_decision} at the {decision.explanation_boundary} boundary under {decision.assigned_owner}, and the governed workflow {validation_text} the expected explainability outcome."


def render_learning_summary(flat_decision: ExplainabilityDecision, decision: ExplainabilityDecision) -> str:
    return f"Explainability and interpretability matter because material decisions should not be released unless their basis is understandable and inspectable. The flat path chose {flat_decision.final_decision}, while the governed path chose {decision.final_decision} after checking explanation completeness and confidence."


def build_pattern_artifact(case: AdvisoryCase, flat_decision: ExplainabilityDecision, decision: ExplainabilityDecision, validation_report: ValidationReport, suite_results: list[tuple[AdvisoryCase, ExplainabilityDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="explainability-and-interpretability",
        pattern_title="Explainability and Interpretability",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/08-explainability-and-interpretability/",
        example_entrypoint="example.py",
        summary="A loan advisory workflow checks whether the decision has enough explanation basis and confidence before it is released to users.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Explainability is a release gate for material decisions, not a cosmetic add-on."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.explanation_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_explainability_policy()
    cases = load_advisory_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_explainability(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="Advisory Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("confidence", str(case.confidence))
    table.add_row("explanation_elements", ", ".join(case.explanation_elements) or "none")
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