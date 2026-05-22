"""Multi-agent coordination pattern example.

This script shows how triage, billing, and platform agents can share state,
pass handoff messages, and avoid duplicate customer outreach while working on
the same enterprise support case.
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

POLICY_FILE = Path(__file__).with_name("data") / "support_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "support_cases.json"
DEFAULT_CASE_ID = "case-merchant-sync"
DEFAULT_QUERY = "What is the correct coordinated outcome for this enterprise support case?"
console = Console()


@dataclass(frozen=True)
class SupportPolicy:
    incident_severity_threshold: int
    required_agents: list[str]
    support_owner: str
    billing_owner: str
    platform_owner: str
    incident_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str


@dataclass(frozen=True)
class SupportCase:
    case_id: str
    title: str
    enterprise_tier: str
    severity: int
    billing_issue: bool
    platform_issue: bool
    recent_outage: bool
    telemetry_attached: bool
    reproduction_steps_present: bool
    customer_requested_update: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class AgentMessage:
    sender: str
    recipient: str
    content: str


@dataclass(frozen=True)
class AgentResult:
    agent_name: str
    claimed_tasks: list[str]
    findings: list[str]
    handoffs: list[AgentMessage]
    requested_customer_update: bool


@dataclass(frozen=True)
class ResolutionDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    rationale: list[str]


@dataclass(frozen=True)
class CoordinationState:
    pending_agents: list[str]
    completed_agents: list[str]
    claimed_tasks: list[str]
    shared_findings: list[str]
    handoff_log: list[str]
    customer_update_owner: str | None
    outbound_updates: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    coordination_state: CoordinationState
    message_log: list[AgentMessage]
    agent_results: list[AgentResult]
    resolution_decision: ResolutionDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_support_policy() -> SupportPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return SupportPolicy(**json.load(handle))


def load_support_cases() -> dict[str, SupportCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, SupportCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = SupportCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_agent_roster(policy: SupportPolicy) -> list[str]:
    return list(policy.required_agents)


def build_coordination_contract(case: SupportCase, policy: SupportPolicy) -> str:
    agent_names = ", ".join(policy.required_agents)
    return "\n".join(
        [
            "Goal: coordinate multiple specialists through shared state and explicit handoffs so they act on one support objective without duplicating work.",
            f"Case id: {case.case_id}",
            f"Title: {case.title}",
            f"Enterprise tier: {case.enterprise_tier}",
            f"Severity: {case.severity}",
            f"Billing issue: {case.billing_issue}",
            f"Platform issue: {case.platform_issue}",
            f"Recent outage: {case.recent_outage}",
            f"Telemetry attached: {case.telemetry_attached}",
            f"Reproduction steps present: {case.reproduction_steps_present}",
            f"Customer requested update: {case.customer_requested_update}",
            "",
            f"Required agents: {agent_names}.",
            f"Incident severity threshold: {policy.incident_severity_threshold}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: agents must coordinate through shared state, explicit handoffs, and a single customer-update owner before the final outcome is determined.",
        ]
    )


def initialize_coordination_state(case: SupportCase) -> CoordinationState:
    return CoordinationState(
        pending_agents=["triage_agent"],
        completed_agents=[],
        claimed_tasks=[],
        shared_findings=[],
        handoff_log=[],
        customer_update_owner=None,
        outbound_updates=[],
    )


def enqueue_agent(state: CoordinationState, agent_name: str) -> CoordinationState:
    if agent_name in state.pending_agents or agent_name in state.completed_agents:
        return state
    return CoordinationState(
        pending_agents=state.pending_agents + [agent_name],
        completed_agents=state.completed_agents,
        claimed_tasks=state.claimed_tasks,
        shared_findings=state.shared_findings,
        handoff_log=state.handoff_log,
        customer_update_owner=state.customer_update_owner,
        outbound_updates=state.outbound_updates,
    )


def claim_customer_update(state: CoordinationState, agent_name: str, message: str) -> CoordinationState:
    if state.customer_update_owner is None:
        return CoordinationState(
            pending_agents=state.pending_agents,
            completed_agents=state.completed_agents,
            claimed_tasks=state.claimed_tasks,
            shared_findings=state.shared_findings,
            handoff_log=state.handoff_log,
            customer_update_owner=agent_name,
            outbound_updates=state.outbound_updates + [message],
        )

    if state.customer_update_owner == agent_name:
        return state

    return CoordinationState(
        pending_agents=state.pending_agents,
        completed_agents=state.completed_agents,
        claimed_tasks=state.claimed_tasks,
        shared_findings=state.shared_findings,
        handoff_log=state.handoff_log + [
            f"{agent_name} skipped duplicate customer update because {state.customer_update_owner} already owns communication"
        ],
        customer_update_owner=state.customer_update_owner,
        outbound_updates=state.outbound_updates,
    )


def apply_agent_result(state: CoordinationState, result: AgentResult) -> CoordinationState:
    next_state = state
    for task in result.claimed_tasks:
        if task not in next_state.claimed_tasks:
            next_state = CoordinationState(
                pending_agents=next_state.pending_agents,
                completed_agents=next_state.completed_agents,
                claimed_tasks=next_state.claimed_tasks + [task],
                shared_findings=next_state.shared_findings,
                handoff_log=next_state.handoff_log,
                customer_update_owner=next_state.customer_update_owner,
                outbound_updates=next_state.outbound_updates,
            )

    if result.findings:
        next_state = CoordinationState(
            pending_agents=next_state.pending_agents,
            completed_agents=next_state.completed_agents,
            claimed_tasks=next_state.claimed_tasks,
            shared_findings=next_state.shared_findings + result.findings,
            handoff_log=next_state.handoff_log,
            customer_update_owner=next_state.customer_update_owner,
            outbound_updates=next_state.outbound_updates,
        )

    for handoff in result.handoffs:
        next_state = enqueue_agent(next_state, handoff.recipient)
        next_state = CoordinationState(
            pending_agents=next_state.pending_agents,
            completed_agents=next_state.completed_agents,
            claimed_tasks=next_state.claimed_tasks,
            shared_findings=next_state.shared_findings,
            handoff_log=next_state.handoff_log + [f"{handoff.sender} -> {handoff.recipient}: {handoff.content}"],
            customer_update_owner=next_state.customer_update_owner,
            outbound_updates=next_state.outbound_updates,
        )

    if result.requested_customer_update:
        next_state = claim_customer_update(
            next_state,
            result.agent_name,
            f"{result.agent_name} sent the coordinated customer update for {result.agent_name.replace('_', ' ')} findings",
        )

    return next_state


def triage_agent(case: SupportCase, state: CoordinationState) -> AgentResult:
    handoffs: list[AgentMessage] = []
    findings = ["triage agent opened the shared case context"]
    if case.billing_issue:
        handoffs.append(AgentMessage("triage_agent", "billing_agent", "billing review requested"))
    if case.platform_issue:
        handoffs.append(AgentMessage("triage_agent", "platform_agent", "platform review requested"))
    return AgentResult(
        agent_name="triage_agent",
        claimed_tasks=["case_triage"],
        findings=findings,
        handoffs=handoffs,
        requested_customer_update=case.customer_requested_update,
    )


def billing_agent(case: SupportCase, state: CoordinationState) -> AgentResult:
    findings: list[str] = []
    if case.billing_issue:
        findings.append("billing review confirmed that invoice handling is part of the case")
    return AgentResult(
        agent_name="billing_agent",
        claimed_tasks=["billing_review"] if case.billing_issue else [],
        findings=findings,
        handoffs=[],
        requested_customer_update=case.billing_issue and case.customer_requested_update,
    )


def platform_agent(case: SupportCase, state: CoordinationState, policy: SupportPolicy) -> AgentResult:
    findings: list[str] = []
    if case.platform_issue and not case.telemetry_attached and not case.reproduction_steps_present:
        findings.append("platform review needs telemetry and reproduction steps from the customer")
    elif case.platform_issue and case.recent_outage and case.severity <= policy.incident_severity_threshold:
        findings.append("platform review correlated the case with an active high-severity incident")
    elif case.platform_issue:
        findings.append("platform review confirmed a reproducible product issue")

    return AgentResult(
        agent_name="platform_agent",
        claimed_tasks=["platform_review"] if case.platform_issue else [],
        findings=findings,
        handoffs=[],
        requested_customer_update=case.platform_issue and case.customer_requested_update,
    )


def run_agent(agent_name: str, case: SupportCase, state: CoordinationState, policy: SupportPolicy) -> AgentResult:
    if agent_name == "triage_agent":
        return triage_agent(case, state)
    if agent_name == "billing_agent":
        return billing_agent(case, state)
    if agent_name == "platform_agent":
        return platform_agent(case, state, policy)
    raise ValueError(f"Unknown agent: {agent_name}")


# The coordination engine makes peer collaboration explicit: agents read shared
# state, claim work, pass messages, and leave the case in one coherent context.
def execute_coordinated_workflow(case: SupportCase, policy: SupportPolicy) -> WorkflowResult:
    state = initialize_coordination_state(case)
    message_log: list[AgentMessage] = []
    agent_results: list[AgentResult] = []

    while state.pending_agents:
        agent_name = state.pending_agents[0]
        state = CoordinationState(
            pending_agents=state.pending_agents[1:],
            completed_agents=state.completed_agents,
            claimed_tasks=state.claimed_tasks,
            shared_findings=state.shared_findings,
            handoff_log=state.handoff_log,
            customer_update_owner=state.customer_update_owner,
            outbound_updates=state.outbound_updates,
        )

        result = run_agent(agent_name, case, state, policy)
        agent_results.append(result)
        message_log.extend(result.handoffs)
        state = apply_agent_result(state, result)
        state = CoordinationState(
            pending_agents=state.pending_agents,
            completed_agents=state.completed_agents + [agent_name],
            claimed_tasks=state.claimed_tasks,
            shared_findings=state.shared_findings,
            handoff_log=state.handoff_log,
            customer_update_owner=state.customer_update_owner,
            outbound_updates=state.outbound_updates,
        )

    resolution_decision = determine_final_resolution(case, state, policy)
    return WorkflowResult(state, message_log, agent_results, resolution_decision)


def determine_final_resolution(case: SupportCase, state: CoordinationState, policy: SupportPolicy) -> ResolutionDecision:
    findings = state.shared_findings
    if any("active high-severity incident" in finding for finding in findings):
        return ResolutionDecision(case.case_id, "incident_escalation", policy.incident_owner, findings)
    if any("needs telemetry and reproduction steps" in finding for finding in findings):
        return ResolutionDecision(case.case_id, "await_customer", policy.support_owner, findings)
    if case.billing_issue and case.platform_issue:
        return ResolutionDecision(case.case_id, "coordinated_resolution", policy.support_owner, findings)
    if case.billing_issue:
        return ResolutionDecision(case.case_id, "resolve_case", policy.billing_owner, findings)
    return ResolutionDecision(case.case_id, "resolve_case", policy.support_owner, findings)


# This flat path lets each specialist act alone, which creates duplicate customer
# updates because no shared communication owner exists.
def build_flat_updates(case: SupportCase) -> list[str]:
    updates: list[str] = []
    if case.customer_requested_update:
        updates.append("triage_agent sent a standalone customer update")
    if case.billing_issue and case.customer_requested_update:
        updates.append("billing_agent sent a standalone customer update")
    if case.platform_issue and case.customer_requested_update:
        updates.append("platform_agent sent a standalone customer update")
    return updates


def validate_workflow_result(case: SupportCase, workflow_result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    decision = workflow_result.resolution_decision
    if decision.case_id != case.case_id:
        mismatches.append(f"case_id expected {case.case_id} but got {decision.case_id}")
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, SupportCase],
    policy: SupportPolicy,
) -> list[tuple[SupportCase, WorkflowResult, ValidationReport]]:
    results: list[tuple[SupportCase, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = execute_coordinated_workflow(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_resolution(decision: ResolutionDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - coordinated workflow matched the expected case outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: SupportCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.resolution_decision
    return (
        f"Case {case.case_id} routed to {decision.final_decision} under {decision.assigned_owner}, and the coordinated "
        f"workflow {validation_text} the expected support outcome for this scenario."
    )


def render_learning_summary(flat_updates: list[str], workflow_result: WorkflowResult) -> str:
    return (
        "Multi-agent coordination works when specialists share state, use explicit handoffs, and respect shared ownership of customer communication. "
        f"Here the flat path produced {len(flat_updates)} customer updates, while the coordinated workflow produced "
        f"{len(workflow_result.coordination_state.outbound_updates)} by assigning one communication owner, which makes duplicate outreach avoidable by design."
    )


def print_case_snapshot(case: SupportCase, policy: SupportPolicy) -> None:
    table = Table(title="Support Case Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("title", case.title)
    table.add_row("enterprise_tier", case.enterprise_tier)
    table.add_row("severity", str(case.severity))
    table.add_row("billing_issue", str(case.billing_issue))
    table.add_row("platform_issue", str(case.platform_issue))
    table.add_row("recent_outage", str(case.recent_outage))
    table.add_row("telemetry_attached", str(case.telemetry_attached))
    table.add_row("reproduction_steps_present", str(case.reproduction_steps_present))
    table.add_row("customer_requested_update", str(case.customer_requested_update))
    console.print(table)
    console.print(
        f"[dim]Incident severity threshold: {policy.incident_severity_threshold}. "
        "The coordinated workflow below shares case state and assigns one customer-update owner across agents.[/dim]"
    )


def print_agent_roster(agent_roster: list[str]) -> None:
    table = Table(title="Coordinated Agent Roster")
    table.add_column("Agent")
    for agent_name in agent_roster:
        table.add_row(agent_name)
    console.print(table)


def print_message_log(message_log: list[AgentMessage]) -> None:
    table = Table(title="Agent Handoffs")
    table.add_column("Sender")
    table.add_column("Recipient")
    table.add_column("Content")
    for message in message_log:
        table.add_row(message.sender, message.recipient, message.content)
    console.print(table)


def print_state_summary(state: CoordinationState) -> None:
    table = Table(title="Shared Coordination State")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("completed_agents", ", ".join(state.completed_agents))
    table.add_row("claimed_tasks", ", ".join(state.claimed_tasks))
    table.add_row("customer_update_owner", state.customer_update_owner or "none")
    table.add_row("outbound_updates", " | ".join(state.outbound_updates) if state.outbound_updates else "none")
    table.add_row("handoff_log", " | ".join(state.handoff_log) if state.handoff_log else "none")
    console.print(table)


def print_suite_summary(suite_results: list[tuple[SupportCase, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Multi-Agent Coordination Reference Suite")
    table.add_column("Case")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: SupportCase,
    contract_text: str,
    flat_updates: list[str],
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[SupportCase, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    message_rows = [[message.sender, message.recipient, message.content] for message in workflow_result.message_log]
    return PatternArtifact(
        pattern_id="multi-agent-coordination",
        pattern_title="Multi-Agent Coordination",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/05-multi-agent-coordination/",
        example_entrypoint="example.py",
        summary="Support specialists share case state, pass handoffs, and avoid duplicate outreach while working on the same enterprise support objective.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Multi-agent coordination depends on shared state, explicit handoffs, and communication ownership so specialists do not duplicate or conflict with one another.",
            },
            {
                "type": "key_value",
                "title": "Selected Case",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Severity", "value": case.severity},
                    {"key": "Billing issue", "value": case.billing_issue},
                    {"key": "Platform issue", "value": case.platform_issue},
                    {"key": "Expected decision", "value": case.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Coordination Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Agent Handoffs",
                "columns": ["Sender", "Recipient", "Content"],
                "rows": message_rows,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Case", "Expected decision", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Customer Updates",
                "columns": ["Update", "Value"],
                "rows": [[str(index + 1), update] for index, update in enumerate(flat_updates)],
            },
            {
                "type": "table",
                "title": "Coordinated Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.resolution_decision.final_decision],
                    ["assigned_owner", workflow_result.resolution_decision.assigned_owner],
                    ["customer_update_owner", workflow_result.coordination_state.customer_update_owner or "none"],
                    ["outbound_updates", " | ".join(workflow_result.coordination_state.outbound_updates)],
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
    policy = load_support_policy()
    cases = load_support_cases()
    case = cases[args.case_id]

    agent_roster = build_agent_roster(policy)
    contract_text = build_coordination_contract(case, policy)
    workflow_result = execute_coordinated_workflow(case, policy)
    flat_updates = build_flat_updates(case)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case, policy)
    print_agent_roster(agent_roster)
    print_message_log(workflow_result.message_log)
    print_state_summary(workflow_result.coordination_state)
    print_suite_summary(suite_results)
    console.print("\n[bold]Coordination contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat customer updates:[/bold]")
    for update in flat_updates:
        console.print(f"- {update}")
    console.print("\n[bold]Coordinated decision:[/bold]")
    console.print(render_resolution(workflow_result.resolution_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(case, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_updates, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        case,
        contract_text,
        flat_updates,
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