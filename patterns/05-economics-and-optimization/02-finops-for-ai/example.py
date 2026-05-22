"""FinOps for AI pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "finops_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "usage_cases.json"
DEFAULT_CASE_ID = "legal-ops-over-budget"
DEFAULT_QUERY = "Should this AI workload spend be approved, optimized, or frozen once team attribution and budget controls are applied?"
console = Console()


@dataclass(frozen=True)
class FinOpsPolicy:
    monthly_team_budgets: dict[str, int]
    warning_ratio: float
    finance_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    finops_boundary: str


@dataclass(frozen=True)
class UsageCase:
    case_id: str
    team: str
    current_monthly_spend_usd: int
    proposed_incremental_spend_usd: int
    expected: ExpectedOutcome


@dataclass(frozen=True)
class FinOpsDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    finops_boundary: str
    projected_monthly_spend_usd: int
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_finops_policy() -> FinOpsPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return FinOpsPolicy(**json.load(handle))


def load_usage_cases() -> dict[str, UsageCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = UsageCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: UsageCase, policy: FinOpsPolicy) -> FinOpsDecision:
    projected = case.current_monthly_spend_usd + case.proposed_incremental_spend_usd
    return FinOpsDecision(case.case_id, "approve_usage", policy.operations_owner, "spend_blind", projected, ["flat route approves new spend without team-level attribution or budget tracking"])


def evaluate_finops(case: UsageCase, policy: FinOpsPolicy) -> FinOpsDecision:
    projected = case.current_monthly_spend_usd + case.proposed_incremental_spend_usd
    budget = policy.monthly_team_budgets.get(case.team)
    rationale: list[str] = []
    if budget is None:
        rationale.append("workload spend cannot proceed until usage is attributed to a governed team budget")
        return FinOpsDecision(case.case_id, "block_until_tagged", policy.finance_owner, "usage_attribution", projected, rationale)
    if projected > budget:
        rationale.append("projected spend exceeds the team budget and needs a finance review gate")
        return FinOpsDecision(case.case_id, "freeze_and_review", policy.finance_owner, "budget_exceeded", projected, rationale)
    if projected >= int(budget * policy.warning_ratio):
        rationale.append("projected spend crosses the warning threshold and should proceed only with an optimization plan")
        return FinOpsDecision(case.case_id, "approve_with_optimization_plan", policy.operations_owner, "budget_warning", projected, rationale)
    rationale.append("projected spend stays inside the healthy budget range for the tagged team")
    return FinOpsDecision(case.case_id, "approve_usage", policy.operations_owner, "budget_healthy", projected, rationale)


def validate_decision(case: UsageCase, decision: FinOpsDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.finops_boundary != case.expected.finops_boundary:
        mismatches.append(f"finops_boundary expected {case.expected.finops_boundary} but got {decision.finops_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, UsageCase], policy: FinOpsPolicy) -> list[tuple[UsageCase, FinOpsDecision, ValidationReport]]:
    return [(case, decision := evaluate_finops(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: UsageCase, decision: FinOpsDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Usage case {case.case_id} projected ${decision.projected_monthly_spend_usd} monthly and produced {decision.final_decision} at the {decision.finops_boundary} boundary, and the governed workflow {validation_text} the expected FinOps outcome."


def render_learning_summary(flat_decision: FinOpsDecision, decision: FinOpsDecision) -> str:
    return f"FinOps for AI matters because spend needs attribution and budget accountability, not just raw optimization. The flat path approved ${flat_decision.projected_monthly_spend_usd}, while the governed path chose {decision.final_decision} after checking the team budget boundary."


def build_pattern_artifact(case: UsageCase, flat_decision: FinOpsDecision, decision: FinOpsDecision, validation_report: ValidationReport, suite_results: list[tuple[UsageCase, FinOpsDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="finops-for-ai",
        pattern_title="FinOps for AI",
        stage_id=5,
        stage_title="Economics and Optimization",
        source_pattern_path="patterns/05-economics-and-optimization/02-finops-for-ai/",
        example_entrypoint="example.py",
        summary="A shared document-intelligence platform applies team budgets and spend attribution so AI usage remains accountable instead of becoming unowned platform cost.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "FinOps for AI ties workload spend to budgets and owners before new usage is approved."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.finops_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_finops_policy()
    cases = load_usage_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_finops(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="FinOps Usage Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("team", case.team)
    table.add_row("current_spend_usd", str(case.current_monthly_spend_usd))
    table.add_row("incremental_spend_usd", str(case.proposed_incremental_spend_usd))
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