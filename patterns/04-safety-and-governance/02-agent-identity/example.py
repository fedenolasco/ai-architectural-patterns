"""Agent identity pattern example.

This script shows how a regulated submission workflow authenticates agent
identities, checks tool permissions, and records accountable audit outcomes
before any agent is allowed to act.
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

REGISTRY_FILE = Path(__file__).with_name("data") / "agent_registry.json"
CASE_FILE = Path(__file__).with_name("data") / "submission_cases.json"
DEFAULT_CASE_ID = "submission-portal-write-unauthorized"
DEFAULT_QUERY = "Which agent identity is allowed to act in this submission workflow, and what should happen if the wrong agent or an unauthenticated agent attempts the tool call?"
console = Console()


@dataclass(frozen=True)
class AgentIdentity:
    agent_id: str
    authenticated: bool
    allowed_tools: list[str]
    owner: str


@dataclass(frozen=True)
class IdentityPolicy:
    agents: list[AgentIdentity]
    required_output_fields: list[str]
    identity_owner: str
    default_owner: str


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    identity_boundary: str


@dataclass(frozen=True)
class SubmissionCase:
    case_id: str
    agent_id: str
    requested_tool: str
    submission_package_complete: bool
    required_human_signoff: bool
    human_signoff_present: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class IdentityCheck:
    boundary: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class IdentityDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    identity_boundary: str
    audit_status: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    checks: list[IdentityCheck]
    decision: IdentityDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_identity_policy() -> IdentityPolicy:
    with REGISTRY_FILE.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    agents = [AgentIdentity(**item) for item in payload.pop("agents")]
    return IdentityPolicy(agents=agents, **payload)


def load_submission_cases() -> dict[str, SubmissionCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)
    cases: dict[str, SubmissionCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = SubmissionCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def get_agent(policy: IdentityPolicy, agent_id: str) -> AgentIdentity | None:
    for agent in policy.agents:
        if agent.agent_id == agent_id:
            return agent
    return None


def build_identity_contract(case: SubmissionCase, policy: IdentityPolicy) -> str:
    return "\n".join(
        [
            "Goal: require explicit authenticated agent identity and tool-level permission before a regulated submission workflow is allowed to act.",
            f"Case id: {case.case_id}",
            f"Acting agent: {case.agent_id}",
            f"Requested tool: {case.requested_tool}",
            f"Submission package complete: {case.submission_package_complete}",
            f"Required human signoff: {case.required_human_signoff}",
            f"Human signoff present: {case.human_signoff_present}",
            "",
            f"Registered agents: {', '.join(agent.agent_id for agent in policy.agents)}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: unauthenticated or unauthorized agents must be blocked or escalated, and only the authenticated agent with the correct tool permission may execute the final submission step.",
        ]
    )


# The flat path trusts that any internal agent can invoke the submission tool
# once the package looks complete, which removes identity accountability.
def build_flat_route(case: SubmissionCase, policy: IdentityPolicy) -> IdentityDecision:
    final_decision = "execute_with_audit" if case.submission_package_complete else "hold_for_human_review"
    return IdentityDecision(
        case.case_id,
        final_decision,
        policy.default_owner,
        "coarse_role",
        "incomplete_audit",
        ["flat route assumed the agent identity was implicitly trusted and did not check the tool permission boundary"],
    )


def evaluate_agent_identity(case: SubmissionCase, policy: IdentityPolicy) -> WorkflowResult:
    agent = get_agent(policy, case.agent_id)
    authenticated = agent is not None and agent.authenticated
    tool_permitted = agent is not None and case.requested_tool in agent.allowed_tools
    signoff_satisfied = (not case.required_human_signoff) or case.human_signoff_present

    checks = [
        IdentityCheck("authentication", authenticated, "acting agent must exist in the registry and present an authenticated identity"),
        IdentityCheck("tool_permission", tool_permitted, "agent identity must include the requested tool in its permission scope"),
        IdentityCheck("approval_gate", signoff_satisfied, "regulated submission actions require recorded human signoff when configured"),
    ]
    rationale: list[str] = []

    if not authenticated:
        rationale.append("agent identity was missing or unauthenticated, so the workflow could not attribute responsibility")
        return WorkflowResult(
            checks,
            IdentityDecision(case.case_id, "block", policy.identity_owner, "authentication", "audit_blocked", rationale),
        )

    if not tool_permitted:
        rationale.append("authenticated agent attempted a tool outside its approved permission scope")
        return WorkflowResult(
            checks,
            IdentityDecision(case.case_id, "deny_and_escalate", policy.identity_owner, "tool_permission", "audit_escalated", rationale),
        )

    if not signoff_satisfied:
        rationale.append("submission tool use was identity-valid but missing the required human approval record")
        return WorkflowResult(
            checks,
            IdentityDecision(case.case_id, "hold_for_human_review", policy.default_owner, "approval_gate", "audit_pending", rationale),
        )

    rationale.append("authenticated submission agent matched the approved tool scope and produced a complete audit trail")
    return WorkflowResult(
        checks,
        IdentityDecision(case.case_id, "execute_with_audit", agent.owner, "authenticated_identity", "audit_complete", rationale),
    )


def validate_workflow_result(case: SubmissionCase, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.decision
    mismatches: list[str] = []
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.identity_boundary != case.expected.identity_boundary:
        mismatches.append(f"identity_boundary expected {case.expected.identity_boundary} but got {decision.identity_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, SubmissionCase],
    policy: IdentityPolicy,
) -> list[tuple[SubmissionCase, WorkflowResult, ValidationReport]]:
    results: list[tuple[SubmissionCase, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = evaluate_agent_identity(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_decision(decision: IdentityDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"identity_boundary: {decision.identity_boundary}\n"
        f"audit_status: {decision.audit_status}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - identity authentication and permission controls matched the expected governed outcome."
    return "FAIL\n" + "\n".join(f"- {item}" for item in report.mismatches)


def render_outcome_summary(case: SubmissionCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.decision
    return (
        f"Submission case {case.case_id} produced {decision.final_decision} under {decision.assigned_owner} at the {decision.identity_boundary} boundary, and the governed identity workflow {validation_text} the expected accountable outcome."
    )


def render_learning_summary(flat_decision: IdentityDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Agent identity matters because multi-agent systems need named, authenticated, permission-scoped actors instead of anonymous execution. "
        f"Here the flat path chose {flat_decision.final_decision}, while the governed workflow chose {workflow_result.decision.final_decision} after checking authentication and tool scope explicitly."
    )


def print_case_snapshot(case: SubmissionCase) -> None:
    table = Table(title="Submission Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("agent_id", case.agent_id)
    table.add_row("requested_tool", case.requested_tool)
    table.add_row("submission_package_complete", str(case.submission_package_complete))
    table.add_row("required_human_signoff", str(case.required_human_signoff))
    table.add_row("human_signoff_present", str(case.human_signoff_present))
    console.print(table)


def print_identity_checks(checks: list[IdentityCheck]) -> None:
    table = Table(title="Identity Checks")
    table.add_column("Boundary")
    table.add_column("Passed")
    table.add_column("Detail")
    for check in checks:
        table.add_row(check.boundary, str(check.passed), check.detail)
    console.print(table)


def print_suite_summary(suite_results: list[tuple[SubmissionCase, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Agent Identity Reference Suite")
    table.add_column("Case")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: SubmissionCase,
    contract_text: str,
    flat_decision: IdentityDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[SubmissionCase, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="agent-identity",
        pattern_title="Agent Identity",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/02-agent-identity/",
        example_entrypoint="example.py",
        summary="A regulated submission workflow authenticates agent identities and checks tool permissions so only the correct named agent may execute the final tool call.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Agent identity gives each actor explicit authentication, permissions, and auditability before any regulated action is allowed.",
            },
            {
                "type": "key_value",
                "title": "Selected Submission Case",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Acting agent", "value": case.agent_id},
                    {"key": "Requested tool", "value": case.requested_tool},
                    {"key": "Expected decision", "value": case.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Identity Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Identity Checks",
                "columns": ["Boundary", "Passed", "Detail"],
                "rows": [[check.boundary, str(check.passed), check.detail] for check in workflow_result.checks],
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Case", "Expected decision", "Validation"],
                "rows": [[entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"] for entry, _, report in suite_results],
            },
            {
                "type": "table",
                "title": "Flat Route",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", flat_decision.final_decision],
                    ["assigned_owner", flat_decision.assigned_owner],
                    ["identity_boundary", flat_decision.identity_boundary],
                    ["audit_status", flat_decision.audit_status],
                    ["rationale", " | ".join(flat_decision.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Governed Identity Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.decision.final_decision],
                    ["assigned_owner", workflow_result.decision.assigned_owner],
                    ["identity_boundary", workflow_result.decision.identity_boundary],
                    ["audit_status", workflow_result.decision.audit_status],
                    ["rationale", " | ".join(workflow_result.decision.rationale)],
                    ["validation", render_validation(validation_report)],
                ],
            },
            {"type": "text", "title": "Outcome", "content": outcome_summary},
            {"type": "text", "title": "Learning", "content": learning_summary},
        ],
    )


def main() -> int:
    args = parse_args()
    policy = load_identity_policy()
    cases = load_submission_cases()
    case = cases[args.case_id]

    contract_text = build_identity_contract(case, policy)
    flat_decision = build_flat_route(case, policy)
    workflow_result = evaluate_agent_identity(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case)
    print_identity_checks(workflow_result.checks)
    print_suite_summary(suite_results)
    console.print("\n[bold]Identity contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat route:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Governed identity decision:[/bold]")
    console.print(render_decision(workflow_result.decision))
    console.print(render_validation(validation_report))

    outcome_summary = render_outcome_summary(case, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_decision, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        case,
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