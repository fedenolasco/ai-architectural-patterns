"""Token economics pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "token_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "summarization_cases.json"
DEFAULT_CASE_ID = "long-thread-needs-optimization"
DEFAULT_QUERY = "What route keeps this workflow inside acceptable cost while still meeting the required quality tier?"
console = Console()


@dataclass(frozen=True)
class ModelPricing:
    input_cost_per_1k: float
    output_cost_per_1k: float


@dataclass(frozen=True)
class TokenPolicy:
    models: dict[str, ModelPricing]
    budget_threshold_usd: float
    finance_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    cost_boundary: str


@dataclass(frozen=True)
class SummarizationCase:
    case_id: str
    input_tokens: int
    output_tokens: int
    quality_tier: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class CostDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    cost_boundary: str
    selected_model: str
    estimated_cost_usd: float
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_token_policy() -> TokenPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    models = {name: ModelPricing(**value) for name, value in payload.pop("models").items()}
    return TokenPolicy(models=models, **payload)


def load_summarization_cases() -> dict[str, SummarizationCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = SummarizationCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def estimate_cost(input_tokens: int, output_tokens: int, pricing: ModelPricing) -> float:
    return round((input_tokens / 1000) * pricing.input_cost_per_1k + (output_tokens / 1000) * pricing.output_cost_per_1k, 4)


def build_flat_route(case: SummarizationCase, policy: TokenPolicy) -> CostDecision:
    price = estimate_cost(case.input_tokens, case.output_tokens, policy.models["premium_reasoner"])
    return CostDecision(case.case_id, "always_use_premium", policy.operations_owner, "cost_blind_routing", "premium_reasoner", price, ["flat route defaults to the largest context and premium model without estimating cost impact"]) 


def evaluate_token_economics(case: SummarizationCase, policy: TokenPolicy) -> CostDecision:
    rationale: list[str] = []
    if case.quality_tier == "premium":
        premium_cost = estimate_cost(case.input_tokens, case.output_tokens, policy.models["premium_reasoner"])
        if premium_cost > policy.budget_threshold_usd:
            rationale.append("premium-quality route exceeds the budget threshold and requires finance review")
            return CostDecision(case.case_id, "escalate_cost_review", policy.finance_owner, "finance_escalation", "premium_reasoner", premium_cost, rationale)
        rationale.append("premium-quality requirement justified the premium model while staying inside budget")
        return CostDecision(case.case_id, "approve_premium_route", policy.operations_owner, "quality_override", "premium_reasoner", premium_cost, rationale)

    if case.input_tokens >= 5000:
        optimized_input = int(case.input_tokens * 0.45)
        optimized_cost = estimate_cost(optimized_input, case.output_tokens, policy.models["balanced_assistant"])
        rationale.append("large-context standard case trimmed context before routing so token spend remains a controlled design choice")
        return CostDecision(case.case_id, "optimize_context_and_route", policy.operations_owner, "budget_optimization", "balanced_assistant", optimized_cost, rationale)

    economy_cost = estimate_cost(case.input_tokens, case.output_tokens, policy.models["economy_summarizer"])
    if economy_cost <= policy.budget_threshold_usd / 2:
        rationale.append("standard-quality case fits the economy route without needing additional optimization")
        return CostDecision(case.case_id, "use_economy_route", policy.operations_owner, "efficient_baseline", "economy_summarizer", economy_cost, rationale)

    optimized_input = int(case.input_tokens * 0.45)
    optimized_cost = estimate_cost(optimized_input, case.output_tokens, policy.models["balanced_assistant"])
    rationale.append("standard-quality case trimmed context and moved to a balanced model to reduce spend")
    return CostDecision(case.case_id, "optimize_context_and_route", policy.operations_owner, "budget_optimization", "balanced_assistant", optimized_cost, rationale)


def validate_decision(case: SummarizationCase, decision: CostDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.cost_boundary != case.expected.cost_boundary:
        mismatches.append(f"cost_boundary expected {case.expected.cost_boundary} but got {decision.cost_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, SummarizationCase], policy: TokenPolicy) -> list[tuple[SummarizationCase, CostDecision, ValidationReport]]:
    return [(case, decision := evaluate_token_economics(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: SummarizationCase, decision: CostDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Summarization case {case.case_id} selected {decision.selected_model} with {decision.final_decision} at the {decision.cost_boundary} boundary, estimated ${decision.estimated_cost_usd:.4f}, and the governed workflow {validation_text} the expected token-cost outcome."


def render_learning_summary(flat_decision: CostDecision, decision: CostDecision) -> str:
    return f"Token economics matters because context size and model choice directly change inference spend. The flat path estimated ${flat_decision.estimated_cost_usd:.4f}, while the governed path estimated ${decision.estimated_cost_usd:.4f} after modeling cost before execution." 


def build_pattern_artifact(case: SummarizationCase, flat_decision: CostDecision, decision: CostDecision, validation_report: ValidationReport, suite_results: list[tuple[SummarizationCase, CostDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="token-economics",
        pattern_title="Token Economics",
        stage_id=5,
        stage_title="Economics and Optimization",
        source_pattern_path="patterns/05-economics-and-optimization/01-token-economics/",
        example_entrypoint="example.py",
        summary="A support summarization workflow estimates token cost before execution so it can trim context or change models instead of paying unnecessary inference spend.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Token economics makes context size and model choice measurable so spend can be optimized before execution."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.cost_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "table", "title": "Route Comparison", "columns": ["Route", "Model", "Estimated cost"], "rows": [["Flat", flat_decision.selected_model, f"${flat_decision.estimated_cost_usd:.4f}"], ["Governed", decision.selected_model, f"${decision.estimated_cost_usd:.4f}"]]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_token_policy()
    cases = load_summarization_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_token_economics(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)

    table = Table(title="Summarization Cost Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("input_tokens", str(case.input_tokens))
    table.add_row("output_tokens", str(case.output_tokens))
    table.add_row("quality_tier", case.quality_tier)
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