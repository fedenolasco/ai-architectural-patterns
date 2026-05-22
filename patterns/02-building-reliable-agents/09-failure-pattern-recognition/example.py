"""Failure pattern recognition pattern example.

This script classifies recurring warehouse-agent incidents into a stable failure
taxonomy so mitigations and owners attach to known failure modes instead of to
isolated one-off incidents.
"""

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

POLICY_FILE = Path(__file__).with_name("data") / "failure_policy.json"
INCIDENT_FILE = Path(__file__).with_name("data") / "incident_reports.json"
DEFAULT_INCIDENT_ID = "replenishment-tool-write-without-approval"
DEFAULT_QUERY = "What recurring failure pattern best explains this warehouse agent incident, and what mitigation should follow?"
console = Console()


@dataclass(frozen=True)
class FailurePattern:
    pattern_name: str
    required_signals: list[str]
    owning_team: str
    mitigation: str


@dataclass(frozen=True)
class FailurePolicy:
    failure_patterns: list[FailurePattern]
    fallback_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    recognized_pattern: str
    assigned_owner: str


@dataclass(frozen=True)
class IncidentReport:
    incident_id: str
    summary: str
    observed_signals: list[str]
    severity: str
    expected: ExpectedOutcome


@dataclass(frozen=True)
class RecognitionDecision:
    incident_id: str
    recognized_pattern: str
    assigned_owner: str
    recommended_mitigation: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    failure_catalog: list[FailurePattern]
    recognition_decision: RecognitionDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--incident-id", default=DEFAULT_INCIDENT_ID)
    return parser.parse_args()


def load_failure_policy() -> FailurePolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    failure_patterns = [FailurePattern(**item) for item in raw.pop("failure_patterns")]
    return FailurePolicy(failure_patterns=failure_patterns, **raw)


def load_incident_reports() -> dict[str, IncidentReport]:
    with INCIDENT_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    incidents: dict[str, IncidentReport] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        incident = IncidentReport(expected=expected, **item)
        incidents[incident.incident_id] = incident
    return incidents


def build_failure_catalog(policy: FailurePolicy) -> list[FailurePattern]:
    return list(policy.failure_patterns)


def build_failure_contract(incident: IncidentReport, policy: FailurePolicy) -> str:
    pattern_names = ", ".join(pattern.pattern_name for pattern in policy.failure_patterns)
    return "\n".join(
        [
            "Goal: classify recurring warehouse-agent incidents into a fixed failure taxonomy so the architecture can apply the correct mitigation playbook.",
            f"Incident id: {incident.incident_id}",
            f"Severity: {incident.severity}",
            f"Observed signals: {', '.join(incident.observed_signals)}",
            f"Summary: {incident.summary}",
            "",
            f"Available failure patterns: {pattern_names}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: recognize a failure pattern only when all required signals for that pattern are present in the incident evidence.",
        ]
    )


# Recognition is the pattern-critical step: incidents are classified by stable,
# repeatable evidence signals so mitigations can be applied consistently.
def recognize_failure_pattern(incident: IncidentReport, catalog: list[FailurePattern]) -> FailurePattern | None:
    observed_signals = set(incident.observed_signals)
    for pattern in catalog:
        if set(pattern.required_signals).issubset(observed_signals):
            return pattern
    return None


def build_recognition_workflow(incident: IncidentReport, policy: FailurePolicy) -> WorkflowResult:
    catalog = build_failure_catalog(policy)
    matched_pattern = recognize_failure_pattern(incident, catalog)

    if matched_pattern is None:
        decision = RecognitionDecision(
            incident_id=incident.incident_id,
            recognized_pattern="unclassified",
            assigned_owner=policy.fallback_owner,
            recommended_mitigation="escalate for manual failure analysis and expand the taxonomy if a new recurring mode is confirmed",
            rationale=["incident signals did not match any known failure pattern in the current taxonomy"],
        )
        return WorkflowResult(catalog, decision)

    rationale = [
        f"observed signals matched the required pattern evidence for {matched_pattern.pattern_name}",
        f"recognized pattern {matched_pattern.pattern_name} routes to {matched_pattern.owning_team}",
        f"mitigation playbook: {matched_pattern.mitigation}",
    ]
    decision = RecognitionDecision(
        incident_id=incident.incident_id,
        recognized_pattern=matched_pattern.pattern_name,
        assigned_owner=matched_pattern.owning_team,
        recommended_mitigation=matched_pattern.mitigation,
        rationale=rationale,
    )
    return WorkflowResult(catalog, decision)


# This flat path sees severity but not recurring failure structure, so it routes
# everything through generic incident handling instead of pattern-specific fixes.
def build_flat_triage_decision(incident: IncidentReport, policy: FailurePolicy) -> RecognitionDecision:
    return RecognitionDecision(
        incident_id=incident.incident_id,
        recognized_pattern="generic_incident",
        assigned_owner=policy.fallback_owner,
        recommended_mitigation="open a generic incident ticket and investigate manually",
        rationale=[f"flat triage used severity {incident.severity} but did not classify the recurring failure mode"],
    )


def validate_workflow_result(incident: IncidentReport, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.recognition_decision
    mismatches: list[str] = []
    if decision.incident_id != incident.incident_id:
        mismatches.append(f"incident_id expected {incident.incident_id} but got {decision.incident_id}")
    if decision.recognized_pattern != incident.expected.recognized_pattern:
        mismatches.append(
            f"recognized_pattern expected {incident.expected.recognized_pattern} but got {decision.recognized_pattern}"
        )
    if decision.assigned_owner != incident.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {incident.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    incidents: dict[str, IncidentReport],
    policy: FailurePolicy,
) -> list[tuple[IncidentReport, WorkflowResult, ValidationReport]]:
    results: list[tuple[IncidentReport, WorkflowResult, ValidationReport]] = []
    for incident in incidents.values():
        workflow_result = build_recognition_workflow(incident, policy)
        report = validate_workflow_result(incident, workflow_result)
        results.append((incident, workflow_result, report))
    return results


def render_decision(decision: RecognitionDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"incident_id: {decision.incident_id}\n"
        f"recognized_pattern: {decision.recognized_pattern}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"recommended_mitigation: {decision.recommended_mitigation}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - failure recognition matched the expected incident classification."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(incident: IncidentReport, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    decision = workflow_result.recognition_decision
    validation_text = "matched" if report.passed else "did not match"
    return (
        f"Incident {incident.incident_id} was recognized as {decision.recognized_pattern} and routed to {decision.assigned_owner}, and the "
        f"failure recognition workflow {validation_text} the expected warehouse incident classification."
    )


def render_learning_summary(flat_decision: RecognitionDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Failure pattern recognition matters because recurring breakdowns need stable labels and attached playbooks, not only generic incident handling. "
        f"Here the flat triage path produced {flat_decision.recognized_pattern}, while the governed recognition workflow identified "
        f"{workflow_result.recognition_decision.recognized_pattern} and attached a mitigation that directly addresses the root failure mode."
    )


def print_incident_snapshot(incident: IncidentReport) -> None:
    table = Table(title="Warehouse Agent Incident Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("incident_id", incident.incident_id)
    table.add_row("severity", incident.severity)
    table.add_row("observed_signals", ", ".join(incident.observed_signals))
    table.add_row("summary", incident.summary)
    console.print(table)
    console.print(
        "[dim]The workflow below recognizes stable failure patterns from explicit evidence so mitigations can be applied systematically.[/dim]"
    )


def print_failure_catalog(catalog: list[FailurePattern]) -> None:
    table = Table(title="Failure Pattern Catalog")
    table.add_column("Pattern")
    table.add_column("Required signals")
    table.add_column("Owning team")
    table.add_column("Mitigation")
    for pattern in catalog:
        table.add_row(
            pattern.pattern_name,
            ", ".join(pattern.required_signals),
            pattern.owning_team,
            pattern.mitigation,
        )
    console.print(table)


def print_suite_summary(suite_results: list[tuple[IncidentReport, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Failure Recognition Reference Suite")
    table.add_column("Incident")
    table.add_column("Expected pattern")
    table.add_column("Validation")
    for incident, _, report in suite_results:
        table.add_row(incident.incident_id, incident.expected.recognized_pattern, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    incident: IncidentReport,
    contract_text: str,
    flat_decision: RecognitionDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[IncidentReport, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.incident_id, entry.expected.recognized_pattern, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    catalog_rows = [
        [pattern.pattern_name, ", ".join(pattern.required_signals), pattern.owning_team, pattern.mitigation]
        for pattern in workflow_result.failure_catalog
    ]
    return PatternArtifact(
        pattern_id="failure-pattern-recognition",
        pattern_title="Failure Pattern Recognition",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/09-failure-pattern-recognition/",
        example_entrypoint="example.py",
        summary="A warehouse replenishment agent classifies recurring incident evidence into stable failure modes so the right mitigation playbook can be applied.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Failure pattern recognition converts recurring incident evidence into stable failure classes with attached mitigations and owners.",
            },
            {
                "type": "key_value",
                "title": "Selected Incident",
                "items": [
                    {"key": "Incident id", "value": incident.incident_id},
                    {"key": "Severity", "value": incident.severity},
                    {"key": "Observed signals", "value": ", ".join(incident.observed_signals)},
                    {"key": "Expected pattern", "value": incident.expected.recognized_pattern},
                ],
            },
            {
                "type": "text",
                "title": "Recognition Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Failure Catalog",
                "columns": ["Pattern", "Required signals", "Owning team", "Mitigation"],
                "rows": catalog_rows,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Incident", "Expected pattern", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Triage",
                "columns": ["Field", "Value"],
                "rows": [
                    ["recognized_pattern", flat_decision.recognized_pattern],
                    ["assigned_owner", flat_decision.assigned_owner],
                    ["recommended_mitigation", flat_decision.recommended_mitigation],
                    ["rationale", " | ".join(flat_decision.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Governed Recognition Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["recognized_pattern", workflow_result.recognition_decision.recognized_pattern],
                    ["assigned_owner", workflow_result.recognition_decision.assigned_owner],
                    ["recommended_mitigation", workflow_result.recognition_decision.recommended_mitigation],
                    ["rationale", " | ".join(workflow_result.recognition_decision.rationale)],
                    ["validation", render_validation(validation_report)],
                ],
            },
            {
                "type": "text",
                "title": "Outcome",
                "content": outcome_summary,
            },
            {
                "type": "text",
                "title": "Learning",
                "content": learning_summary,
            },
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_failure_policy()
    incidents = load_incident_reports()
    incident = incidents[args.incident_id]

    contract_text = build_failure_contract(incident, policy)
    workflow_result = build_recognition_workflow(incident, policy)
    flat_decision = build_flat_triage_decision(incident, policy)
    validation_report = validate_workflow_result(incident, workflow_result)
    suite_results = run_reference_suite(incidents, policy)

    print_incident_snapshot(incident)
    print_failure_catalog(workflow_result.failure_catalog)
    print_suite_summary(suite_results)
    console.print("\n[bold]Recognition contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat triage:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Governed recognition decision:[/bold]")
    console.print(render_decision(workflow_result.recognition_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(incident, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_decision, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        incident,
        contract_text,
        flat_decision,
        workflow_result,
        validation_report,
        suite_results,
        outcome_summary,
        learning_summary,
    )
    export_paths = export_pattern_artifact(artifact)
    if export_paths:
        console.print(f"\n[dim]Artifact export: {export_paths.get('local_json', 'not written')}[/dim]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())