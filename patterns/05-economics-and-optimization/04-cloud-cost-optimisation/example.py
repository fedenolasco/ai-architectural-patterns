"""Cloud cost optimisation pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "cloud_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "pipeline_cases.json"
DEFAULT_CASE_ID = "catalog-batch-ready"
DEFAULT_QUERY = "Which platform-level cost control should this pipeline use to lower unit cost without changing the output quality requirement?"
console = Console()


@dataclass(frozen=True)
class CloudPolicy:
    batch_discount_ratio: float
    cache_hit_cost_ratio: float
    async_queue_discount_ratio: float
    max_unit_cost_usd: float
    platform_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    cloud_boundary: str


@dataclass(frozen=True)
class PipelineCase:
    case_id: str
    base_unit_cost_usd: float
    cache_hit_available: bool
    batch_eligible: bool
    async_eligible: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class CloudDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    cloud_boundary: str
    estimated_unit_cost_usd: float
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_cloud_policy() -> CloudPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return CloudPolicy(**json.load(handle))


def load_pipeline_cases() -> dict[str, PipelineCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = PipelineCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: PipelineCase, policy: CloudPolicy) -> CloudDecision:
    return CloudDecision(case.case_id, "run_sync_without_optimization", policy.operations_owner, "cost_unmanaged", round(case.base_unit_cost_usd, 2), ["flat route ignores platform controls such as caching, batching, and async smoothing"])


def evaluate_cloud_cost(case: PipelineCase, policy: CloudPolicy) -> CloudDecision:
    rationale: list[str] = []
    if case.cache_hit_available:
        cost = round(case.base_unit_cost_usd * policy.cache_hit_cost_ratio, 2)
        rationale.append("cache reuse avoids recomputing an already-known enrichment result")
        return CloudDecision(case.case_id, "serve_from_cache", policy.operations_owner, "cache_reuse", cost, rationale)
    if case.batch_eligible:
        batched_cost = round(case.base_unit_cost_usd * policy.batch_discount_ratio * policy.async_queue_discount_ratio, 2)
        rationale.append("batching and async queueing reduce per-item infrastructure and scheduling cost")
        return CloudDecision(case.case_id, "use_batch_and_async", policy.operations_owner, "batched_optimization", batched_cost, rationale)
    if case.async_eligible:
        async_cost = round(case.base_unit_cost_usd * policy.async_queue_discount_ratio, 2)
        rationale.append("async queueing shifts work away from the expensive synchronous execution path")
        return CloudDecision(case.case_id, "shift_to_async_queue", policy.operations_owner, "async_smoothing", async_cost, rationale)
    rationale.append("no cache, batching, or async option keeps the unit cost under the platform ceiling")
    return CloudDecision(case.case_id, "escalate_platform_review", policy.platform_owner, "cost_ceiling", round(case.base_unit_cost_usd, 2), rationale)


def validate_decision(case: PipelineCase, decision: CloudDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.cloud_boundary != case.expected.cloud_boundary:
        mismatches.append(f"cloud_boundary expected {case.expected.cloud_boundary} but got {decision.cloud_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, PipelineCase], policy: CloudPolicy) -> list[tuple[PipelineCase, CloudDecision, ValidationReport]]:
    return [(case, decision := evaluate_cloud_cost(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: PipelineCase, decision: CloudDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Pipeline case {case.case_id} produced {decision.final_decision} at the {decision.cloud_boundary} boundary with estimated unit cost ${decision.estimated_unit_cost_usd:.2f}, and the governed workflow {validation_text} the expected cloud-cost outcome."


def render_learning_summary(flat_decision: CloudDecision, decision: CloudDecision) -> str:
    return f"Cloud cost optimisation matters because platform controls can lower unit cost without changing the business result. The flat path cost ${flat_decision.estimated_unit_cost_usd:.2f}, while the governed path cost ${decision.estimated_unit_cost_usd:.2f} after applying the right infrastructure lever."


def build_pattern_artifact(case: PipelineCase, flat_decision: CloudDecision, decision: CloudDecision, validation_report: ValidationReport, suite_results: list[tuple[PipelineCase, CloudDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="cloud-cost-optimisation",
        pattern_title="Cloud Cost Optimisation",
        stage_id=5,
        stage_title="Economics and Optimization",
        source_pattern_path="patterns/05-economics-and-optimization/04-cloud-cost-optimisation/",
        example_entrypoint="example.py",
        summary="A catalog-enrichment pipeline applies caching, batching, and async queueing to reduce unit cost before infrastructure waste becomes the default operating model.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Cloud cost optimisation improves the platform path with caching, batching, and async controls instead of relying only on model routing."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.cloud_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_cloud_policy()
    cases = load_pipeline_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_cloud_cost(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="Pipeline Cost Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("base_unit_cost_usd", f"{case.base_unit_cost_usd:.2f}")
    table.add_row("cache_hit_available", str(case.cache_hit_available))
    table.add_row("batch_eligible", str(case.batch_eligible))
    table.add_row("async_eligible", str(case.async_eligible))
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