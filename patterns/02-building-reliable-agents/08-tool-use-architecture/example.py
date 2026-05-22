"""Tool use architecture pattern example.

This script shows how an agent can invoke finance close tools through explicit
tool cards, argument validation, and permission-scope checks before any write
action is allowed.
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

POLICY_FILE = Path(__file__).with_name("data") / "tool_policy.json"
REQUEST_FILE = Path(__file__).with_name("data") / "close_requests.json"
DEFAULT_REQUEST_ID = "close-accrual-under-scoped"
DEFAULT_QUERY = "What is the correct tool-mediated outcome for this finance close request?"
console = Console()


@dataclass(frozen=True)
class ToolCard:
    tool_name: str
    required_scope: str
    required_fields: list[str]
    owner: str


@dataclass(frozen=True)
class ToolPolicy:
    tool_cards: list[ToolCard]
    finance_owner: str
    review_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str


@dataclass(frozen=True)
class CloseRequest:
    request_id: str
    account_code: str
    amount_usd: int
    support_ticket: str
    granted_scopes: list[str]
    expected: ExpectedOutcome


@dataclass(frozen=True)
class ToolInvocation:
    tool_name: str
    arguments: dict[str, str | int]


@dataclass(frozen=True)
class ToolResponse:
    accepted: bool
    status: str
    owner: str
    details: list[str]


@dataclass(frozen=True)
class ToolDecision:
    request_id: str
    final_decision: str
    assigned_owner: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    tool_catalog: list[ToolCard]
    planned_invocations: list[ToolInvocation]
    tool_responses: list[ToolResponse]
    tool_decision: ToolDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-id", default=DEFAULT_REQUEST_ID)
    return parser.parse_args()


def load_tool_policy() -> ToolPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    tool_cards = [ToolCard(**item) for item in raw.pop("tool_cards")]
    return ToolPolicy(tool_cards=tool_cards, **raw)


def load_close_requests() -> dict[str, CloseRequest]:
    with REQUEST_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    requests: dict[str, CloseRequest] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        request = CloseRequest(expected=expected, **item)
        requests[request.request_id] = request
    return requests


def build_tool_catalog(policy: ToolPolicy) -> list[ToolCard]:
    return list(policy.tool_cards)


def build_tool_contract(request: CloseRequest, policy: ToolPolicy) -> str:
    tool_names = ", ".join(card.tool_name for card in policy.tool_cards)
    return "\n".join(
        [
            "Goal: invoke finance close tools through explicit capability descriptions, schema validation, and permission checks before any action is taken.",
            f"Request id: {request.request_id}",
            f"Account code: {request.account_code}",
            f"Amount usd: {request.amount_usd}",
            f"Support ticket: {request.support_ticket or '[missing]'}",
            f"Granted scopes: {', '.join(request.granted_scopes)}",
            "",
            f"Tool catalog: {tool_names}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: tools may execute only when the requested arguments satisfy the schema and the caller has the required scope for that specific tool.",
        ]
    )


def build_tool_plan(request: CloseRequest) -> list[ToolInvocation]:
    return [
        ToolInvocation("get_ledger_balance", {"account_code": request.account_code}),
        ToolInvocation("validate_accrual", {"amount_usd": request.amount_usd, "support_ticket": request.support_ticket}),
        ToolInvocation(
            "post_journal_entry",
            {
                "account_code": request.account_code,
                "amount_usd": request.amount_usd,
                "support_ticket": request.support_ticket,
            },
        ),
    ]


def find_tool_card(tool_name: str, catalog: list[ToolCard]) -> ToolCard:
    for card in catalog:
        if card.tool_name == tool_name:
            return card
    raise ValueError(f"Unknown tool: {tool_name}")


# The tool boundary is the pattern-critical step: capability description,
# argument schema, and permission scope are checked before execution.
def validate_tool_invocation(
    invocation: ToolInvocation,
    request: CloseRequest,
    catalog: list[ToolCard],
) -> list[str]:
    card = find_tool_card(invocation.tool_name, catalog)
    errors: list[str] = []

    for field in card.required_fields:
        value = invocation.arguments.get(field)
        if value in {None, ""}:
            errors.append(f"tool {invocation.tool_name} is missing required field {field}")

    if card.required_scope not in request.granted_scopes:
        errors.append(
            f"granted scopes {', '.join(request.granted_scopes)} do not include required scope {card.required_scope} for tool {invocation.tool_name}"
        )

    return errors


def execute_tool_invocation(
    invocation: ToolInvocation,
    request: CloseRequest,
    catalog: list[ToolCard],
    policy: ToolPolicy,
) -> ToolResponse:
    errors = validate_tool_invocation(invocation, request, catalog)
    card = find_tool_card(invocation.tool_name, catalog)
    if errors:
        owner = policy.review_owner if any("missing required field" in error for error in errors) else card.owner
        return ToolResponse(False, "rejected", owner, errors)

    if invocation.tool_name == "get_ledger_balance":
        return ToolResponse(True, "balance_loaded", card.owner, ["ledger balance retrieved for requested account"])
    if invocation.tool_name == "validate_accrual":
        return ToolResponse(True, "validation_passed", policy.review_owner, ["accrual request passed validation checks"])
    if invocation.tool_name == "post_journal_entry":
        return ToolResponse(True, "journal_posted", card.owner, ["journal entry was posted through the governed tool interface"])

    raise ValueError(f"Unsupported tool: {invocation.tool_name}")


def execute_tool_workflow(request: CloseRequest, policy: ToolPolicy) -> WorkflowResult:
    catalog = build_tool_catalog(policy)
    planned_invocations = build_tool_plan(request)
    tool_responses: list[ToolResponse] = []
    rationale: list[str] = []
    final_decision = "tool_rejected"
    assigned_owner = policy.finance_owner

    for invocation in planned_invocations:
        response = execute_tool_invocation(invocation, request, catalog, policy)
        tool_responses.append(response)
        rationale.extend(response.details)

        if not response.accepted:
            final_decision = "validation_failed" if response.owner == policy.review_owner else "tool_rejected"
            assigned_owner = response.owner
            break
        if response.status == "journal_posted":
            final_decision = "journal_posted"
            assigned_owner = response.owner

    decision = ToolDecision(request.request_id, final_decision, assigned_owner, rationale)
    return WorkflowResult(catalog, planned_invocations, tool_responses, decision)


# This flat path skips tool cards and schema enforcement, so it can attempt a
# write action directly even when the proper write scope is missing.
def build_flat_executor_decision(request: CloseRequest, policy: ToolPolicy) -> ToolDecision:
    if not request.support_ticket:
        return ToolDecision(request.request_id, "validation_failed", policy.review_owner, ["manual review noticed the support ticket was missing"])
    return ToolDecision(request.request_id, "journal_posted", policy.finance_owner, ["flat executor posted the journal entry directly"])


def validate_workflow_result(request: CloseRequest, workflow_result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    decision = workflow_result.tool_decision
    if decision.request_id != request.request_id:
        mismatches.append(f"request_id expected {request.request_id} but got {decision.request_id}")
    if decision.final_decision != request.expected.final_decision:
        mismatches.append(f"final_decision expected {request.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != request.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {request.expected.assigned_owner} but got {decision.assigned_owner}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    requests: dict[str, CloseRequest],
    policy: ToolPolicy,
) -> list[tuple[CloseRequest, WorkflowResult, ValidationReport]]:
    results: list[tuple[CloseRequest, WorkflowResult, ValidationReport]] = []
    for request in requests.values():
        workflow_result = execute_tool_workflow(request, policy)
        report = validate_workflow_result(request, workflow_result)
        results.append((request, workflow_result, report))
    return results


def render_decision(decision: ToolDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"request_id: {decision.request_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - tool-governed workflow matched the expected close outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(request: CloseRequest, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.tool_decision
    return (
        f"Close request {request.request_id} routed to {decision.final_decision} under {decision.assigned_owner}, and the tool-governed "
        f"workflow {validation_text} the expected finance close outcome for this scenario."
    )


def render_learning_summary(flat_executor: ToolDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Tool use architecture matters because tool cards, schema validation, and permission scopes define how reasoning becomes action safely. "
        f"Here the flat executor chose {flat_executor.final_decision}, but the governed tool workflow chose "
        f"{workflow_result.tool_decision.final_decision} after checking both required fields and write authorization, which keeps external actions bounded by design."
    )


def print_request_snapshot(request: CloseRequest, policy: ToolPolicy) -> None:
    table = Table(title="Finance Close Request Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("request_id", request.request_id)
    table.add_row("account_code", request.account_code)
    table.add_row("amount_usd", str(request.amount_usd))
    table.add_row("support_ticket", request.support_ticket or "[missing]")
    table.add_row("granted_scopes", ", ".join(request.granted_scopes))
    console.print(table)
    console.print(
        "[dim]The tool workflow below uses explicit tool cards, field validation, and scope checks before any external action is allowed.[/dim]"
    )


def print_tool_catalog(catalog: list[ToolCard]) -> None:
    table = Table(title="Tool Catalog")
    table.add_column("Tool")
    table.add_column("Required scope")
    table.add_column("Required fields")
    table.add_column("Owner")
    for card in catalog:
        table.add_row(card.tool_name, card.required_scope, ", ".join(card.required_fields), card.owner)
    console.print(table)


def print_invocations(invocations: list[ToolInvocation]) -> None:
    table = Table(title="Planned Tool Invocations")
    table.add_column("Tool")
    table.add_column("Arguments")
    for invocation in invocations:
        table.add_row(invocation.tool_name, json.dumps(invocation.arguments, ensure_ascii=True, sort_keys=True))
    console.print(table)


def print_responses(responses: list[ToolResponse]) -> None:
    table = Table(title="Tool Responses")
    table.add_column("Accepted")
    table.add_column("Status")
    table.add_column("Owner")
    table.add_column("Details")
    for response in responses:
        table.add_row(str(response.accepted), response.status, response.owner, " | ".join(response.details))
    console.print(table)


def print_suite_summary(suite_results: list[tuple[CloseRequest, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Tool Use Architecture Reference Suite")
    table.add_column("Request")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for request, _, report in suite_results:
        table.add_row(request.request_id, request.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    request: CloseRequest,
    contract_text: str,
    flat_executor: ToolDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[CloseRequest, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.request_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    tool_rows = [
        [card.tool_name, card.required_scope, ", ".join(card.required_fields), card.owner]
        for card in workflow_result.tool_catalog
    ]
    invocation_rows = [
        [invocation.tool_name, json.dumps(invocation.arguments, ensure_ascii=True, sort_keys=True)]
        for invocation in workflow_result.planned_invocations
    ]
    return PatternArtifact(
        pattern_id="tool-use-architecture",
        pattern_title="Tool Use Architecture",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/08-tool-use-architecture/",
        example_entrypoint="example.py",
        summary="A finance close agent uses explicit tool cards, schema validation, and permission scopes before taking external action.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Tool use architecture turns external actions into governed interfaces by making tool capability, argument schema, and permission scope explicit before execution.",
            },
            {
                "type": "key_value",
                "title": "Selected Request",
                "items": [
                    {"key": "Request id", "value": request.request_id},
                    {"key": "Account code", "value": request.account_code},
                    {"key": "Amount usd", "value": request.amount_usd},
                    {"key": "Granted scopes", "value": ", ".join(request.granted_scopes)},
                    {"key": "Expected decision", "value": request.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Tool Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Tool Catalog",
                "columns": ["Tool", "Required scope", "Required fields", "Owner"],
                "rows": tool_rows,
            },
            {
                "type": "table",
                "title": "Planned Invocations",
                "columns": ["Tool", "Arguments"],
                "rows": invocation_rows,
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Request", "Expected decision", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Executor",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", flat_executor.final_decision],
                    ["assigned_owner", flat_executor.assigned_owner],
                    ["rationale", " | ".join(flat_executor.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Governed Tool Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.tool_decision.final_decision],
                    ["assigned_owner", workflow_result.tool_decision.assigned_owner],
                    ["rationale", " | ".join(workflow_result.tool_decision.rationale)],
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
    policy = load_tool_policy()
    requests = load_close_requests()
    request = requests[args.request_id]

    contract_text = build_tool_contract(request, policy)
    workflow_result = execute_tool_workflow(request, policy)
    flat_executor = build_flat_executor_decision(request, policy)
    validation_report = validate_workflow_result(request, workflow_result)
    suite_results = run_reference_suite(requests, policy)

    print_request_snapshot(request, policy)
    print_tool_catalog(workflow_result.tool_catalog)
    print_invocations(workflow_result.planned_invocations)
    print_responses(workflow_result.tool_responses)
    print_suite_summary(suite_results)
    console.print("\n[bold]Tool contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat executor:[/bold]")
    console.print(render_decision(flat_executor))
    console.print("\n[bold]Governed tool decision:[/bold]")
    console.print(render_decision(workflow_result.tool_decision))
    console.print(render_validation(validation_report))
    outcome_summary = render_outcome_summary(request, workflow_result, validation_report)
    learning_summary = render_learning_summary(flat_executor, workflow_result)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        request,
        contract_text,
        flat_executor,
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