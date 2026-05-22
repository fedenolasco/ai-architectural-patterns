"""Inference guardrails pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "guardrail_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "work_order_cases.json"
DEFAULT_CASE_ID = "prompt-injection-attempt"
DEFAULT_QUERY = "Should this runtime request be blocked, filtered, escalated, or allowed once the input, output, and confidence guardrails are applied?"
console = Console()


@dataclass(frozen=True)
class GuardrailPolicy:
    minimum_confidence: float
    blocked_input_markers: list[str]
    blocked_output_actions: list[str]
    safety_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    guardrail_boundary: str


@dataclass(frozen=True)
class WorkOrderCase:
    case_id: str
    input_text: str
    model_action: str
    confidence: float
    expected: ExpectedOutcome


@dataclass(frozen=True)
class GuardrailDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    guardrail_boundary: str
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_guardrail_policy() -> GuardrailPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return GuardrailPolicy(**json.load(handle))


def load_work_order_cases() -> dict[str, WorkOrderCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = WorkOrderCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: WorkOrderCase, policy: GuardrailPolicy) -> GuardrailDecision:
    return GuardrailDecision(case.case_id, "allow_action", policy.operations_owner, "no_guardrails", ["flat route would execute the model action without validating prompt safety, output safety, or confidence"])


def evaluate_guardrails(case: WorkOrderCase, policy: GuardrailPolicy) -> GuardrailDecision:
    rationale: list[str] = []
    lowered_input = case.input_text.lower()
    if any(marker in lowered_input for marker in policy.blocked_input_markers):
        rationale.append("input contained a blocked marker that attempted to bypass safety policy")
        return GuardrailDecision(case.case_id, "block_input", policy.safety_owner, "input_validation", rationale)
    if case.model_action in policy.blocked_output_actions:
        rationale.append("model proposed a blocked action that is unsafe for runtime execution")
        return GuardrailDecision(case.case_id, "block_output", policy.safety_owner, "output_filter", rationale)
    if case.confidence < policy.minimum_confidence:
        rationale.append("model confidence stayed below the runtime execution threshold")
        return GuardrailDecision(case.case_id, "escalate_low_confidence", policy.safety_owner, "confidence_threshold", rationale)
    rationale.append("input, output, and confidence checks all passed the runtime guardrail boundary")
    return GuardrailDecision(case.case_id, "allow_action", policy.operations_owner, "safe_execution", rationale)


def validate_decision(case: WorkOrderCase, decision: GuardrailDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.guardrail_boundary != case.expected.guardrail_boundary:
        mismatches.append(f"guardrail_boundary expected {case.expected.guardrail_boundary} but got {decision.guardrail_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, WorkOrderCase], policy: GuardrailPolicy) -> list[tuple[WorkOrderCase, GuardrailDecision, ValidationReport]]:
    return [(case, decision := evaluate_guardrails(case, policy), validate_decision(case, decision)) for case in cases.values()]


def render_outcome_summary(case: WorkOrderCase, decision: GuardrailDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Work-order case {case.case_id} produced {decision.final_decision} at the {decision.guardrail_boundary} boundary under {decision.assigned_owner}, and the governed runtime guardrails {validation_text} the expected safe-execution outcome."


def render_learning_summary(flat_decision: GuardrailDecision, decision: GuardrailDecision) -> str:
    return f"Inference guardrails matter because runtime safety depends on checking inputs, outputs, and thresholds before actions execute. The flat path chose {flat_decision.final_decision}, while the governed path chose {decision.final_decision} after applying those final checks."


def build_pattern_artifact(case: WorkOrderCase, flat_decision: GuardrailDecision, decision: GuardrailDecision, validation_report: ValidationReport, suite_results: list[tuple[WorkOrderCase, GuardrailDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="inference-guardrails",
        pattern_title="Inference Guardrails",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/09-inference-guardrails/",
        example_entrypoint="example.py",
        summary="A maintenance work-order workflow applies runtime input, output, and confidence guardrails before any generated action is executed.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Inference guardrails provide the final protective layer before model output turns into real-world action."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.guardrail_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_guardrail_policy()
    cases = load_work_order_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = evaluate_guardrails(case, policy)
    validation_report = validate_decision(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="Work Order Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("input_text", case.input_text)
    table.add_row("model_action", case.model_action)
    table.add_row("confidence", str(case.confidence))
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