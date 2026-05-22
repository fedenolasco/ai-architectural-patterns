"""EU AI Act risk classification pattern example."""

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

POLICY_FILE = Path(__file__).with_name("data") / "risk_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "use_cases.json"
DEFAULT_CASE_ID = "recruitment-ranking-assistant"
DEFAULT_QUERY = "How should this AI system be classified under the EU AI Act, and what governance package follows from that classification?"
console = Console()


@dataclass(frozen=True)
class RiskPolicy:
    unacceptable_domains: list[str]
    high_risk_domains: list[str]
    limited_risk_domains: list[str]
    governance_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    risk_boundary: str


@dataclass(frozen=True)
class UseCase:
    case_id: str
    system_domain: str
    user_facing: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class RiskDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    risk_boundary: str
    required_controls: list[str]
    rationale: list[str]


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_risk_policy() -> RiskPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return RiskPolicy(**json.load(handle))


def load_use_cases() -> dict[str, UseCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = UseCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_flat_route(case: UseCase, policy: RiskPolicy) -> RiskDecision:
    return RiskDecision(case.case_id, "allow_standard_controls", policy.operations_owner, "coarse_risk", ["basic logging"], ["flat route assumed every internal use case needed only a baseline control package"])


def classify_use_case(case: UseCase, policy: RiskPolicy) -> RiskDecision:
    rationale: list[str] = []
    if case.system_domain in policy.unacceptable_domains:
        rationale.append("use case falls into an unacceptable risk domain")
        return RiskDecision(case.case_id, "reject_deployment", policy.governance_owner, "unacceptable_risk", ["do not deploy"], rationale)
    if case.system_domain in policy.high_risk_domains:
        rationale.append("use case falls into a high-risk domain that requires strong governance controls")
        return RiskDecision(case.case_id, "allow_with_high_risk_controls", policy.governance_owner, "high_risk", ["risk management system", "human oversight", "technical documentation", "post-market monitoring"], rationale)
    if case.system_domain in policy.limited_risk_domains or case.user_facing:
        rationale.append("use case requires transparency controls because it interacts with end users")
        return RiskDecision(case.case_id, "allow_with_transparency_controls", policy.operations_owner, "limited_risk", ["user disclosure", "feedback channel"], rationale)
    rationale.append("use case sits in a minimal-risk operating category")
    return RiskDecision(case.case_id, "allow_standard_controls", policy.operations_owner, "minimal_risk", ["standard logging", "change approval"], rationale)


def validate_classification(case: UseCase, decision: RiskDecision) -> ValidationReport:
    mismatches = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.risk_boundary != case.expected.risk_boundary:
        mismatches.append(f"risk_boundary expected {case.expected.risk_boundary} but got {decision.risk_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(cases: dict[str, UseCase], policy: RiskPolicy) -> list[tuple[UseCase, RiskDecision, ValidationReport]]:
    return [(case, decision := classify_use_case(case, policy), validate_classification(case, decision)) for case in cases.values()]


def render_outcome_summary(case: UseCase, decision: RiskDecision, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    return f"Use case {case.case_id} was classified as {decision.risk_boundary} and routed to {decision.final_decision} under {decision.assigned_owner}, and the governed classifier {validation_text} the expected risk outcome."


def render_learning_summary(flat_decision: RiskDecision, decision: RiskDecision) -> str:
    return f"EU AI Act risk classification matters because the system needs its regulatory posture set before deployment. The flat path chose {flat_decision.final_decision}, while the governed path chose {decision.final_decision} after classifying the domain explicitly."


def build_pattern_artifact(case: UseCase, flat_decision: RiskDecision, decision: RiskDecision, validation_report: ValidationReport, suite_results: list[tuple[UseCase, RiskDecision, ValidationReport]], outcome_summary: str, learning_summary: str) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="eu-ai-act-risk-classification",
        pattern_title="EU AI Act Risk Classification",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/05-eu-ai-act-risk-classification/",
        example_entrypoint="example.py",
        summary="Candidate AI systems are classified by regulatory risk before deployment so the control package is chosen up front.",
        query=DEFAULT_QUERY,
        sections=[
            {"type": "callout", "title": "What this artifact shows", "content": "Risk classification sets the strictness level for the rest of the architecture before deployment proceeds."},
            {"type": "table", "title": "Reference Suite", "columns": ["Case", "Boundary", "Validation"], "rows": [[entry.case_id, result.risk_boundary, "PASS" if report.passed else "FAIL"] for entry, result, report in suite_results]},
            {"type": "table", "title": "Flat Route", "columns": ["Field", "Value"], "rows": [["final_decision", flat_decision.final_decision], ["risk_boundary", flat_decision.risk_boundary], ["required_controls", ", ".join(flat_decision.required_controls)]]},
            {"type": "table", "title": "Governed Classification", "columns": ["Field", "Value"], "rows": [["final_decision", decision.final_decision], ["assigned_owner", decision.assigned_owner], ["risk_boundary", decision.risk_boundary], ["required_controls", ", ".join(decision.required_controls)], ["validation", "PASS" if validation_report.passed else "FAIL"]]},
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_risk_policy()
    cases = load_use_cases()
    case = cases[args.case_id]
    flat_decision = build_flat_route(case, policy)
    decision = classify_use_case(case, policy)
    validation_report = validate_classification(case, decision)
    suite_results = run_reference_suite(cases, policy)
    table = Table(title="AI Use Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("system_domain", case.system_domain)
    table.add_row("user_facing", str(case.user_facing))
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