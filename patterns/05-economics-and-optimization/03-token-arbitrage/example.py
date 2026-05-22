"""Token arbitrage pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "routing_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "qualification_cases.json"
DEFAULT_CASE_ID = "moderate-account-research"
DEFAULT_QUERY = "Which model is the cheapest one that still satisfies the required task complexity for this step?"
console = Console()


@dataclass(frozen=True)
class RoutingPolicy:
    model_cost_rank: list[str]
    quality_support: dict[str, list[str]]
    routing_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    routing_boundary: str


@dataclass(frozen=True)
class QualificationCase:
    case_id: str
    complexity: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class ArbitrageDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    routing_boundary: str
    selected_model: str
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_routing_policy() -> RoutingPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return RoutingPolicy(**json.load(handle))


def load_qualification_cases() -> dict[str, QualificationCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = QualificationCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: QualificationCase, policy: RoutingPolicy) -> ArbitrageDecision:
    return ArbitrageDecision(case.case_id, "always_use_expensive_model", policy.operations_owner, "cost_insensitive", "premium_reasoner", ["flat route sends every task to the most expensive model regardless of actual complexity"])


def evaluate_arbitrage(case: QualificationCase, policy: RoutingPolicy) -> ArbitrageDecision:
    rationale: list[str] = []
    for model_name in policy.model_cost_rank:
        if case.complexity in policy.quality_support[model_name]:
            if model_name == "economy_classifier":
                boundary = "economy_match"
            elif model_name == "balanced_reasoner":
                boundary = "balanced_match"
            else:
                boundary = "premium_required"
            rationale.append("selected the cheapest model that still covers the required complexity tier")
            return ArbitrageDecision(case.case_id, "route_to_cheapest_adequate_model", policy.operations_owner, boundary, model_name, rationale)
    rationale.append("no available model tier covers the requested complexity")
    return ArbitrageDecision(case.case_id, "escalate_routing_gap", policy.routing_owner, "coverage_gap", "none", rationale)


def validate_decision(case: QualificationCase, decision: ArbitrageDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.routing_boundary != case.expected.routing_boundary:
        mismatches.append(f"routing_boundary expected {case.expected.routing_boundary} but got {decision.routing_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, QualificationCase], policy: RoutingPolicy) -> list[tuple[QualificationCase, ArbitrageDecision, ValidationReport]]:
    return [(case, decision := evaluate_arbitrage(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: QualificationCase, decision: ArbitrageDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Qualification case {case.case_id} selected {decision.selected_model} with {decision.final_decision} at the {decision.routing_boundary} boundary, and the governed routing workflow {validation_text} the expected arbitrage outcome."


def render_learning_summary(flat_decision: ArbitrageDecision, decision: ArbitrageDecision) -> str:
    return f"Token arbitrage matters because not every step needs the most expensive model. The flat path chose {flat_decision.selected_model}, while the governed path chose {decision.selected_model} after matching model cost to complexity." 


def build_pattern_artifact(case: QualificationCase, flat_decision: ArbitrageDecision, decision: ArbitrageDecision, validation_report: ValidationReport, suite_results: list[tuple[QualificationCase, ArbitrageDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="token-arbitrage",
        pattern_title="Token Arbitrage",
        stage_id=5,
        stage_title="Economics and Optimization",
        source_pattern_path="patterns/05-economics-and-optimization/03-token-arbitrage/",
        example_entrypoint="example.py",
        summary="A revenue-operations workflow routes each qualification task to the cheapest model tier that still satisfies the required complexity.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Token arbitrage reduces spend by matching model cost to task complexity instead of sending every step to the most expensive model."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.routing_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "table", "title": "Route Comparison", "columns": ["Route", "Selected model"], "rows": [["Flat", flat_decision.selected_model], ["Governed", decision.selected_model]]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_routing_policy()
    cases = load_qualification_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_arbitrage(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="Qualification Routing Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("complexity", case.complexity)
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