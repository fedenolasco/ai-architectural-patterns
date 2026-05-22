"""Model governance pattern example."""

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

REGISTRY_FILE = Path(__file__).with_name("data") / "model_registry.json"
CASE_FILE = Path(__file__).with_name("data") / "routing_cases.json"
DEFAULT_CASE_ID = "deprecated-model-request"
DEFAULT_QUERY = "Is this model eligible for production use, or must governance block or reroute the request?"
console = Console()


@dataclass(frozen=True)
class ModelRecord:
    model_id: str
    approved: bool
    deprecated: bool
    benchmark_score: float
    min_score: float
    owner: str


@dataclass(frozen=True)
class GovernancePolicy:
    models: list[ModelRecord]
    operations_owner: str
    governance_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    governance_boundary: str


@dataclass(frozen=True)
class RoutingCase:
    case_id: str
    requested_model_id: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class GovernanceDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    governance_boundary: str
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_governance_policy() -> GovernancePolicy:
    with REGISTRY_FILE.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    models = [ModelRecord(**item) for item in payload.pop("models")]
    return GovernancePolicy(models=models, **payload)


def load_routing_cases() -> dict[str, RoutingCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = RoutingCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def get_model(policy: GovernancePolicy, model_id: str) -> ModelRecord | None:
    for model in policy.models:
        if model.model_id == model_id:
            return model
    return None


def build_flat_route(case: RoutingCase, policy: GovernancePolicy) -> GovernanceDecision:
    return GovernanceDecision(case.case_id, "allow_model", policy.operations_owner, "coarse_model_selection", ["flat route trusted any requested model identifier without governance review"])


def evaluate_model_governance(case: RoutingCase, policy: GovernancePolicy) -> GovernanceDecision:
    record = get_model(policy, case.requested_model_id)
    rationale: list[str] = []
    if record is None:
        rationale.append("requested model is not present in the governed registry")
        return GovernanceDecision(case.case_id, "escalate_registry_gap", policy.governance_owner, "registry_presence", rationale)
    if not record.approved or record.benchmark_score < record.min_score:
        rationale.append("requested model is not approved for production use")
        return GovernanceDecision(case.case_id, "block", policy.governance_owner, "approval_status", rationale)
    if record.deprecated:
        rationale.append("requested model is deprecated and should be rerouted to a supported version")
        return GovernanceDecision(case.case_id, "deny_and_reroute", policy.governance_owner, "deprecation_control", rationale)
    rationale.append("requested model is approved, benchmarked, and active in the governance registry")
    return GovernanceDecision(case.case_id, "allow_model", policy.operations_owner, "approved_registry", rationale)


def validate_decision(case: RoutingCase, decision: GovernanceDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.governance_boundary != case.expected.governance_boundary:
        mismatches.append(f"governance_boundary expected {case.expected.governance_boundary} but got {decision.governance_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, RoutingCase], policy: GovernancePolicy) -> list[tuple[RoutingCase, GovernanceDecision, ValidationReport]]:
    return [(case, decision := evaluate_model_governance(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: RoutingCase, decision: GovernanceDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Routing case {case.case_id} produced {decision.final_decision} at the {decision.governance_boundary} boundary under {decision.assigned_owner}, and the governed workflow {validation_text} the expected model-governance outcome."


def render_learning_summary(flat_decision: GovernanceDecision, decision: GovernanceDecision) -> str:
    return f"Model governance matters because runtime routing should only use registered, approved, supported models. The flat path chose {flat_decision.final_decision}, while the governed path chose {decision.final_decision} after checking registry state explicitly."


def build_pattern_artifact(case: RoutingCase, flat_decision: GovernanceDecision, decision: GovernanceDecision, validation_report: ValidationReport, suite_results: list[tuple[RoutingCase, GovernanceDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="model-governance",
        pattern_title="Model Governance",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/06-model-governance/",
        example_entrypoint="example.py",
        summary="A correspondence workflow uses a governed registry so deprecated, missing, or unapproved models cannot be selected for production use.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Model governance keeps runtime routing separate from approval, benchmarking, and deprecation control."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.governance_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_governance_policy()
    cases = load_routing_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_model_governance(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="Model Routing Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("requested_model_id", case.requested_model_id)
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