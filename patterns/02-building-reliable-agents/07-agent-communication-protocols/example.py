"""Agent communication protocols pattern example.

This script shows how an access coordinator can discover agent capabilities,
send typed protocol envelopes, and validate auth scope before cross-agent work
is accepted.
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

POLICY_FILE = Path(__file__).with_name("data") / "protocol_policy.json"
REQUEST_FILE = Path(__file__).with_name("data") / "access_requests.json"
DEFAULT_REQUEST_ID = "req-bi-license-under-scoped"
DEFAULT_QUERY = "What is the correct protocol-mediated outcome for this access request?"
console = Console()


@dataclass(frozen=True)
class ProtocolPolicy:
    supported_protocol_version: str
    capability_scopes: dict[str, str]
    protocol_owner: str
    identity_owner: str
    saas_owner: str
    governance_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str


@dataclass(frozen=True)
class AccessRequest:
    request_id: str
    employee_name: str
    system_name: str
    privileged_access: bool
    manager_approved: bool
    identity_account_ready: bool
    granted_scopes: list[str]
    expected: ExpectedOutcome


@dataclass(frozen=True)
class AgentCard:
    agent_name: str
    capabilities: list[str]
    owner: str


@dataclass(frozen=True)
class MessageEnvelope:
    protocol_version: str
    sender_agent: str
    recipient_agent: str
    capability: str
    auth_scope: str
    correlation_id: str
    payload: dict[str, str | bool]


@dataclass(frozen=True)
class ProtocolResponse:
    accepted: bool
    status: str
    owner: str
    details: list[str]


@dataclass(frozen=True)
class ProtocolDecision:
    request_id: str
    final_decision: str
    assigned_owner: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    registry: list[AgentCard]
    outbound_messages: list[MessageEnvelope]
    protocol_responses: list[ProtocolResponse]
    protocol_decision: ProtocolDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-id", default=DEFAULT_REQUEST_ID)
    return parser.parse_args()


def load_protocol_policy() -> ProtocolPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return ProtocolPolicy(**json.load(handle))


def load_access_requests() -> dict[str, AccessRequest]:
    with REQUEST_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    requests: dict[str, AccessRequest] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        request = AccessRequest(expected=expected, **item)
        requests[request.request_id] = request
    return requests


def build_agent_registry(policy: ProtocolPolicy) -> list[AgentCard]:
    return [
        AgentCard("identity_agent", ["identity_account_check"], policy.identity_owner),
        AgentCard("saas_admin_agent", ["saas_license_assignment"], policy.saas_owner),
        AgentCard("governance_agent", ["privileged_access_review"], policy.governance_owner),
    ]


def build_protocol_contract(request: AccessRequest, policy: ProtocolPolicy) -> str:
    return "\n".join(
        [
            "Goal: exchange cross-agent work through a discoverable, authenticated, typed protocol rather than brittle custom bridges.",
            f"Request id: {request.request_id}",
            f"Employee name: {request.employee_name}",
            f"System name: {request.system_name}",
            f"Privileged access: {request.privileged_access}",
            f"Manager approved: {request.manager_approved}",
            f"Identity account ready: {request.identity_account_ready}",
            f"Granted scopes: {', '.join(request.granted_scopes)}",
            "",
            f"Supported protocol version: {policy.supported_protocol_version}.",
            f"Capability scopes: {json.dumps(policy.capability_scopes, sort_keys=True)}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: recipients must validate capability ownership, protocol version, and auth scope before they accept a cross-agent message.",
        ]
    )


def discover_agent_for_capability(capability: str, registry: list[AgentCard]) -> AgentCard:
    for card in registry:
        if capability in card.capabilities:
            return card
    raise ValueError(f"No agent registered for capability: {capability}")


def build_protocol_plan(request: AccessRequest) -> list[str]:
    plan = ["identity_account_check"]
    if request.privileged_access:
        plan.append("privileged_access_review")
    else:
        plan.append("saas_license_assignment")
    return plan


def build_message_envelope(
    request: AccessRequest,
    policy: ProtocolPolicy,
    recipient: AgentCard,
    capability: str,
) -> MessageEnvelope:
    required_scope = policy.capability_scopes[capability]
    return MessageEnvelope(
        protocol_version=policy.supported_protocol_version,
        sender_agent="access_coordinator_agent",
        recipient_agent=recipient.agent_name,
        capability=capability,
        auth_scope=required_scope,
        correlation_id=request.request_id,
        payload={
            "employee_name": request.employee_name,
            "system_name": request.system_name,
            "privileged_access": request.privileged_access,
            "manager_approved": request.manager_approved,
            "identity_account_ready": request.identity_account_ready,
        },
    )


# The protocol boundary is the pattern-critical step: recipients accept work only
# after validating the envelope instead of trusting a custom direct call.
def validate_message_envelope(
    envelope: MessageEnvelope,
    request: AccessRequest,
    registry: list[AgentCard],
    policy: ProtocolPolicy,
) -> list[str]:
    errors: list[str] = []
    if envelope.protocol_version != policy.supported_protocol_version:
        errors.append("protocol version is not supported")

    recipient = discover_agent_for_capability(envelope.capability, registry)
    if recipient.agent_name != envelope.recipient_agent:
        errors.append("recipient does not own the advertised capability")

    required_scope = policy.capability_scopes[envelope.capability]
    if envelope.auth_scope != required_scope:
        errors.append("message scope does not match the capability contract")
    if required_scope not in request.granted_scopes:
        errors.append(
            f"auth scope set {', '.join(request.granted_scopes)} is not sufficient for capability {envelope.capability}; expected {required_scope}"
        )

    return errors


def handle_protocol_message(
    envelope: MessageEnvelope,
    request: AccessRequest,
    registry: list[AgentCard],
    policy: ProtocolPolicy,
) -> ProtocolResponse:
    errors = validate_message_envelope(envelope, request, registry, policy)
    if errors:
        return ProtocolResponse(False, "rejected", policy.protocol_owner, errors)

    if envelope.capability == "identity_account_check":
        if not request.identity_account_ready:
            return ProtocolResponse(True, "identity_pending", policy.identity_owner, ["identity account is not ready for provisioning"])
        return ProtocolResponse(True, "identity_ready", policy.identity_owner, ["identity account is ready"])

    if envelope.capability == "privileged_access_review":
        return ProtocolResponse(True, "governance_review", policy.governance_owner, ["privileged access requires governance review"])

    if envelope.capability == "saas_license_assignment":
        return ProtocolResponse(True, "provision_ready", policy.saas_owner, ["protocol authorized the SaaS license assignment"])

    raise ValueError(f"Unsupported capability: {envelope.capability}")


def execute_protocol_workflow(request: AccessRequest, policy: ProtocolPolicy) -> WorkflowResult:
    registry = build_agent_registry(policy)
    outbound_messages: list[MessageEnvelope] = []
    protocol_responses: list[ProtocolResponse] = []
    rationale: list[str] = []

    final_decision = "protocol_rejected"
    assigned_owner = policy.protocol_owner

    for capability in build_protocol_plan(request):
        recipient = discover_agent_for_capability(capability, registry)
        envelope = build_message_envelope(request, policy, recipient, capability)
        outbound_messages.append(envelope)
        response = handle_protocol_message(envelope, request, registry, policy)
        protocol_responses.append(response)
        rationale.extend(response.details)

        if not response.accepted:
            final_decision = "protocol_rejected"
            assigned_owner = response.owner
            break
        if response.status == "identity_pending":
            final_decision = "await_identity"
            assigned_owner = response.owner
            break
        if response.status == "governance_review":
            final_decision = "governance_review"
            assigned_owner = response.owner
            break
        if response.status == "provision_ready":
            final_decision = "provision_access"
            assigned_owner = response.owner

    decision = ProtocolDecision(request.request_id, final_decision, assigned_owner, rationale)
    return WorkflowResult(registry, outbound_messages, protocol_responses, decision)


# This flat path skips discovery and envelope validation, so it can call the
# SaaS agent directly even when the auth scope is too narrow.
def build_flat_bridge_decision(request: AccessRequest, policy: ProtocolPolicy) -> ProtocolDecision:
    if not request.identity_account_ready:
        return ProtocolDecision(request.request_id, "await_identity", policy.identity_owner, ["custom bridge noticed identity is not ready"])
    if request.privileged_access:
        return ProtocolDecision(request.request_id, "governance_review", policy.governance_owner, ["custom bridge routed privileged access to governance"])
    return ProtocolDecision(request.request_id, "provision_access", policy.saas_owner, ["custom bridge called SaaS provisioning directly"])


def validate_workflow_result(request: AccessRequest, workflow_result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    decision = workflow_result.protocol_decision
    if decision.request_id != request.request_id:
        mismatches.append(f"request_id expected {request.request_id} but got {decision.request_id}")
    if decision.final_decision != request.expected.final_decision:
        mismatches.append(f"final_decision expected {request.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != request.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {request.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    requests: dict[str, AccessRequest],
    policy: ProtocolPolicy,
) -> list[tuple[AccessRequest, WorkflowResult, ValidationReport]]:
    results: list[tuple[AccessRequest, WorkflowResult, ValidationReport]] = []
    for request in requests.values():
        workflow_result = execute_protocol_workflow(request, policy)
        report = validate_workflow_result(request, workflow_result)
        results.append((request, workflow_result, report))
    return results


def render_decision(decision: ProtocolDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"request_id: {decision.request_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - protocol exchange matched the expected access outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(request: AccessRequest, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.protocol_decision
    return (
        f"Access request {request.request_id} routed to {decision.final_decision} under {decision.assigned_owner}, and the protocol workflow "
        f"{validation_text} the expected interoperability outcome for this scenario."
    )


def render_learning_summary(flat_bridge: ProtocolDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Agent communication protocols matter because discovery, authentication, and typed envelopes prevent unsafe cross-agent calls. "
        f"Here the flat bridge chose {flat_bridge.final_decision}, but the protocol workflow chose "
        f"{workflow_result.protocol_decision.final_decision} after validating scope and recipient capability ownership, which makes the integration safer and more composable."
    )


def print_request_snapshot(request: AccessRequest, policy: ProtocolPolicy) -> None:
    table = Table(title="Access Request Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("request_id", request.request_id)
    table.add_row("employee_name", request.employee_name)
    table.add_row("system_name", request.system_name)
    table.add_row("privileged_access", str(request.privileged_access))
    table.add_row("manager_approved", str(request.manager_approved))
    table.add_row("identity_account_ready", str(request.identity_account_ready))
    table.add_row("granted_scopes", ", ".join(request.granted_scopes))
    console.print(table)
    console.print(
        f"[dim]Protocol version: {policy.supported_protocol_version}. "
        "The workflow below discovers agents and validates envelopes before any cross-agent action is accepted.[/dim]"
    )


def print_registry(registry: list[AgentCard]) -> None:
    table = Table(title="Agent Registry")
    table.add_column("Agent")
    table.add_column("Capabilities")
    table.add_column("Owner")
    for card in registry:
        table.add_row(card.agent_name, ", ".join(card.capabilities), card.owner)
    console.print(table)


def print_messages(messages: list[MessageEnvelope]) -> None:
    table = Table(title="Protocol Messages")
    table.add_column("Sender")
    table.add_column("Recipient")
    table.add_column("Capability")
    table.add_column("Scope")
    for message in messages:
        table.add_row(message.sender_agent, message.recipient_agent, message.capability, message.auth_scope)
    console.print(table)


def print_responses(responses: list[ProtocolResponse]) -> None:
    table = Table(title="Protocol Responses")
    table.add_column("Accepted")
    table.add_column("Status")
    table.add_column("Owner")
    table.add_column("Details")
    for response in responses:
        table.add_row(str(response.accepted), response.status, response.owner, " | ".join(response.details))
    console.print(table)


def print_suite_summary(suite_results: list[tuple[AccessRequest, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Agent Communication Protocols Reference Suite")
    table.add_column("Request")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for request, _, report in suite_results:
        table.add_row(request.request_id, request.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    request: AccessRequest,
    contract_text: str,
    flat_bridge: ProtocolDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[AccessRequest, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.request_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    registry_rows = [[card.agent_name, ", ".join(card.capabilities), card.owner] for card in workflow_result.registry]
    message_rows = [
        [message.sender_agent, message.recipient_agent, message.capability, message.auth_scope]
        for message in workflow_result.outbound_messages
    ]
    return PatternArtifact(
        pattern_id="agent-communication-protocols",
        pattern_title="Agent Communication Protocols",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/07-agent-communication-protocols/",
        example_entrypoint="example.py",
        summary="An access coordinator uses discovery, typed envelopes, and auth-scope validation to exchange work safely across agent boundaries.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Agent communication protocols make discovery, authentication, and cross-agent exchange explicit so integrations remain composable instead of brittle.",
            },
            {
                "type": "key_value",
                "title": "Selected Request",
                "items": [
                    {"key": "Request id", "value": request.request_id},
                    {"key": "System name", "value": request.system_name},
                    {"key": "Privileged access", "value": request.privileged_access},
                    {"key": "Granted scopes", "value": ", ".join(request.granted_scopes)},
                    {"key": "Expected decision", "value": request.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Protocol Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Agent Registry",
                "columns": ["Agent", "Capabilities", "Owner"],
                "rows": registry_rows,
            },
            {
                "type": "table",
                "title": "Protocol Messages",
                "columns": ["Sender", "Recipient", "Capability", "Scope"],
                "rows": message_rows,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Request", "Expected decision", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Bridge",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", flat_bridge.final_decision],
                    ["assigned_owner", flat_bridge.assigned_owner],
                    ["rationale", " | ".join(flat_bridge.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Protocol Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.protocol_decision.final_decision],
                    ["assigned_owner", workflow_result.protocol_decision.assigned_owner],
                    ["rationale", " | ".join(workflow_result.protocol_decision.rationale)],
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
    policy = load_protocol_policy()
    requests = load_access_requests()
    request = requests[args.request_id]

    contract_text = build_protocol_contract(request, policy)
    workflow_result = execute_protocol_workflow(request, policy)
    flat_bridge = build_flat_bridge_decision(request, policy)
    validation_report = validate_workflow_result(request, workflow_result)
    suite_results = run_reference_suite(requests, policy)

    print_request_snapshot(request, policy)
    print_registry(workflow_result.registry)
    print_messages(workflow_result.outbound_messages)
    print_responses(workflow_result.protocol_responses)
    print_suite_summary(suite_results)
    console.print("\n[bold]Protocol contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat bridge:[/bold]")
    console.print(render_decision(flat_bridge))
    console.print("\n[bold]Protocol decision:[/bold]")
    console.print(render_decision(workflow_result.protocol_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(request, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_bridge, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        request,
        contract_text,
        flat_bridge,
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