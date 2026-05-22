"""Application rationalization pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "portfolio_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "application_cases.json"
DEFAULT_CASE_ID = "legacy-service-desk-tool"
DEFAULT_QUERY = "Should this application be augmented, consolidated, replaced, retired, or retained once AI-era portfolio value is evaluated?"
console = Console()


@dataclass(frozen=True)
class PortfolioPolicy:
    high_overlap_threshold: float
    high_manual_effort_threshold: float
    high_run_cost_threshold_usd: int
    portfolio_owner: str
    delivery_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    portfolio_boundary: str


@dataclass(frozen=True)
class ApplicationCase:
    case_id: str
    functional_overlap_ratio: float
    manual_effort_ratio: float
    annual_run_cost_usd: int
    expected: ExpectedOutcome


@dataclass(frozen=True)
class PortfolioDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    portfolio_boundary: str
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_portfolio_policy() -> PortfolioPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return PortfolioPolicy(**json.load(handle))


def load_application_cases() -> dict[str, ApplicationCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = ApplicationCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: ApplicationCase, policy: PortfolioPolicy) -> PortfolioDecision:
    return PortfolioDecision(case.case_id, "retain_as_is", policy.delivery_owner, "status_quo", ["flat route keeps the existing application footprint without portfolio-level AI rationalization"]) 


def evaluate_portfolio(case: ApplicationCase, policy: PortfolioPolicy) -> PortfolioDecision:
    rationale: list[str] = []
    if case.functional_overlap_ratio >= policy.high_overlap_threshold:
        rationale.append("application overlaps heavily with other capabilities and is a consolidation candidate")
        return PortfolioDecision(case.case_id, "consolidate", policy.portfolio_owner, "overlap_consolidation", rationale)
    if case.manual_effort_ratio >= policy.high_manual_effort_threshold:
        rationale.append("application still supports a differentiated workflow but is manual enough to justify AI augmentation")
        return PortfolioDecision(case.case_id, "augment_with_ai", policy.delivery_owner, "augmentation_candidate", rationale)
    if case.annual_run_cost_usd >= policy.high_run_cost_threshold_usd:
        rationale.append("application is expensive to run without enough differentiated value and should be replaced or retired")
        return PortfolioDecision(case.case_id, "retire_or_replace", policy.portfolio_owner, "cost_replacement", rationale)
    rationale.append("application remains differentiated and economically acceptable in the current portfolio")
    return PortfolioDecision(case.case_id, "retain_as_is", policy.delivery_owner, "retain_target", rationale)


def validate_decision(case: ApplicationCase, decision: PortfolioDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.portfolio_boundary != case.expected.portfolio_boundary:
        mismatches.append(f"portfolio_boundary expected {case.expected.portfolio_boundary} but got {decision.portfolio_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, ApplicationCase], policy: PortfolioPolicy) -> list[tuple[ApplicationCase, PortfolioDecision, ValidationReport]]:
    return [(case, decision := evaluate_portfolio(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: ApplicationCase, decision: PortfolioDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Application case {case.case_id} produced {decision.final_decision} at the {decision.portfolio_boundary} boundary under {decision.assigned_owner}, and the governed portfolio workflow {validation_text} the expected rationalization outcome."


def render_learning_summary(flat_decision: PortfolioDecision, decision: PortfolioDecision) -> str:
    return f"Application rationalization matters because AI-era investment should go to the highest-value portfolio targets instead of preserving redundant systems by default. The flat path chose {flat_decision.final_decision}, while the governed path chose {decision.final_decision} after evaluating overlap, manual effort, and run cost." 


def build_pattern_artifact(case: ApplicationCase, flat_decision: PortfolioDecision, decision: PortfolioDecision, validation_report: ValidationReport, suite_results: list[tuple[ApplicationCase, PortfolioDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="application-rationalization",
        pattern_title="Application Rationalization",
        stage_id=5,
        stage_title="Economics and Optimization",
        source_pattern_path="patterns/05-economics-and-optimization/05-application-rationalization/",
        example_entrypoint="example.py",
        summary="An application portfolio review chooses whether a system should be augmented, consolidated, replaced, retired, or retained under AI-era value and cost criteria.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Application rationalization evaluates overlap, manual effort, and run cost so AI investment shifts to the best portfolio targets."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.portfolio_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_portfolio_policy()
    cases = load_application_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_portfolio(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="Application Portfolio Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("functional_overlap_ratio", f"{case.functional_overlap_ratio:.2f}")
    table.add_row("manual_effort_ratio", f"{case.manual_effort_ratio:.2f}")
    table.add_row("annual_run_cost_usd", str(case.annual_run_cost_usd))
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