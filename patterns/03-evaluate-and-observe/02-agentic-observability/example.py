"""Agentic observability pattern example.

This script shows how a dispute workflow emits explicit trace spans, tool-call
records, and summary metrics so operators can inspect why the final decision
was taken.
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

POLICY_FILE = Path(__file__).with_name("data") / "observability_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "dispute_cases.json"
DEFAULT_CASE_ID = "dispute-missing-contract"
DEFAULT_QUERY = "Why was this billing dispute routed the way it was, and what trace evidence supports that decision?"
console = Console()


@dataclass(frozen=True)
class ObservabilityPolicy:
    slow_span_threshold_ms: int
    token_warning_threshold: int
    trace_owner: str
    default_owner: str
    tax_owner: str
    reconciliation_owner: str
    required_trace_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    tool_calls: int


@dataclass(frozen=True)
class DisputeCase:
    case_id: str
    account_name: str
    dispute_amount_usd: int
    contract_on_file: bool
    payment_history_complete: bool
    tax_code_mismatch: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class TraceSpan:
    step_name: str
    kind: str
    branch: str
    tool_name: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    detail: str


@dataclass(frozen=True)
class ObservabilitySummary:
    total_spans: int
    total_tool_calls: int
    total_tokens: int
    slow_spans: int
    branches_seen: list[str]


@dataclass(frozen=True)
class ResolutionDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    trace_spans: list[TraceSpan]
    summary: ObservabilitySummary
    decision: ResolutionDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_observability_policy() -> ObservabilityPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return ObservabilityPolicy(**json.load(handle))


def load_dispute_cases() -> dict[str, DisputeCase]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, DisputeCase] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = DisputeCase(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_observability_contract(case: DisputeCase, policy: ObservabilityPolicy) -> str:
    return "\n".join(
        [
            "Goal: trace the dispute workflow so operators can inspect branches, tool calls, token usage, and latency before trusting the final resolution.",
            f"Case id: {case.case_id}",
            f"Account name: {case.account_name}",
            f"Dispute amount usd: {case.dispute_amount_usd}",
            f"Contract on file: {case.contract_on_file}",
            f"Payment history complete: {case.payment_history_complete}",
            f"Tax code mismatch: {case.tax_code_mismatch}",
            "",
            f"Required trace fields: {', '.join(policy.required_trace_fields)}.",
            f"Slow span threshold: {policy.slow_span_threshold_ms} ms.",
            f"Token warning threshold: {policy.token_warning_threshold} total tokens.",
            "Correctness rule: the workflow must produce the expected final decision and expose enough trace detail to explain which branch and tool evidence produced it.",
        ]
    )


def summarize_trace(trace_spans: list[TraceSpan], policy: ObservabilityPolicy) -> ObservabilitySummary:
    return ObservabilitySummary(
        total_spans=len(trace_spans),
        total_tool_calls=sum(1 for span in trace_spans if span.kind == "tool_call"),
        total_tokens=sum(span.tokens_in + span.tokens_out for span in trace_spans),
        slow_spans=sum(1 for span in trace_spans if span.latency_ms >= policy.slow_span_threshold_ms),
        branches_seen=list(dict.fromkeys(span.branch for span in trace_spans)),
    )


def execute_observable_workflow(case: DisputeCase, policy: ObservabilityPolicy) -> WorkflowResult:
    trace_spans = [
        TraceSpan(
            step_name="ingest_request",
            kind="reasoning",
            branch="start",
            tool_name="",
            tokens_in=48,
            tokens_out=20,
            latency_ms=55,
            detail="workflow normalized the dispute request into a governed review input",
        )
    ]
    rationale: list[str] = []

    trace_spans.append(
        TraceSpan(
            step_name="contract_lookup",
            kind="tool_call",
            branch="contract_present" if case.contract_on_file else "contract_missing",
            tool_name="contract_lookup",
            tokens_in=18,
            tokens_out=9,
            latency_ms=260 if not case.contract_on_file else 140,
            detail="workflow checked whether an executed customer agreement was available",
        )
    )
    if not case.contract_on_file:
        rationale.append("contract lookup found no executed agreement on file for the disputed charge")
        decision = ResolutionDecision(case.case_id, "manual_review", policy.default_owner, rationale)
        summary = summarize_trace(trace_spans + [
            TraceSpan(
                step_name="decision_synthesis",
                kind="reasoning",
                branch="manual_review",
                tool_name="",
                tokens_in=22,
                tokens_out=12,
                latency_ms=75,
                detail="workflow escalated because the contract evidence was incomplete",
            )
        ], policy)
        trace_spans.append(
            TraceSpan(
                step_name="decision_synthesis",
                kind="reasoning",
                branch="manual_review",
                tool_name="",
                tokens_in=22,
                tokens_out=12,
                latency_ms=75,
                detail="workflow escalated because the contract evidence was incomplete",
            )
        )
        return WorkflowResult(trace_spans, summary, decision)

    trace_spans.append(
        TraceSpan(
            step_name="payment_history_lookup",
            kind="tool_call",
            branch="payment_history_complete" if case.payment_history_complete else "payment_history_gap",
            tool_name="payment_history_lookup",
            tokens_in=20,
            tokens_out=10,
            latency_ms=165,
            detail="workflow checked whether the payment timeline and invoice state were complete",
        )
    )
    if not case.payment_history_complete:
        rationale.append("payment history lookup found a gap in invoice and settlement records")
        trace_spans.append(
            TraceSpan(
                step_name="decision_synthesis",
                kind="reasoning",
                branch="data_reconciliation",
                tool_name="",
                tokens_in=24,
                tokens_out=13,
                latency_ms=82,
                detail="workflow routed the case to reconciliation because transaction history was incomplete",
            )
        )
        decision = ResolutionDecision(case.case_id, "data_reconciliation", policy.reconciliation_owner, rationale)
        return WorkflowResult(trace_spans, summarize_trace(trace_spans, policy), decision)

    if case.tax_code_mismatch:
        trace_spans.append(
            TraceSpan(
                step_name="tax_policy_lookup",
                kind="tool_call",
                branch="tax_code_mismatch",
                tool_name="tax_policy_lookup",
                tokens_in=21,
                tokens_out=11,
                latency_ms=205,
                detail="workflow compared invoice tax coding against the current tax treatment policy",
            )
        )
        rationale.append("tax policy lookup confirmed the invoice tax treatment conflicts with the current billing policy")
        trace_spans.append(
            TraceSpan(
                step_name="decision_synthesis",
                kind="reasoning",
                branch="tax_review",
                tool_name="",
                tokens_in=26,
                tokens_out=14,
                latency_ms=90,
                detail="workflow routed the case to tax review after the policy mismatch was observed",
            )
        )
        decision = ResolutionDecision(case.case_id, "tax_review", policy.tax_owner, rationale)
        return WorkflowResult(trace_spans, summarize_trace(trace_spans, policy), decision)

    rationale.append("contract and payment history evidence were complete and no tax policy mismatch was observed")
    trace_spans.append(
        TraceSpan(
            step_name="decision_synthesis",
            kind="reasoning",
            branch="auto_resolve",
            tool_name="",
            tokens_in=24,
            tokens_out=12,
            latency_ms=70,
            detail="workflow resolved the dispute automatically because all review checks cleared",
        )
    )
    decision = ResolutionDecision(case.case_id, "auto_resolve", policy.default_owner, rationale)
    return WorkflowResult(trace_spans, summarize_trace(trace_spans, policy), decision)


# The flat path decides from a coarse amount threshold only, leaving no trace of
# which evidence sources or branches contributed to the resolution.
def build_flat_route(case: DisputeCase, policy: ObservabilityPolicy) -> ResolutionDecision:
    if case.dispute_amount_usd >= 50000:
        return ResolutionDecision(
            case.case_id,
            "manual_review",
            policy.default_owner,
            ["flat route escalated only because the dispute amount exceeded the amount threshold"],
        )
    return ResolutionDecision(
        case.case_id,
        "auto_resolve",
        policy.default_owner,
        ["flat route auto-resolved because the amount did not cross the coarse threshold"],
    )


def validate_workflow_result(case: DisputeCase, workflow_result: WorkflowResult) -> ValidationReport:
    mismatches: list[str] = []
    decision = workflow_result.decision
    if decision.case_id != case.case_id:
        mismatches.append(f"case_id expected {case.case_id} but got {decision.case_id}")
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if workflow_result.summary.total_tool_calls != case.expected.tool_calls:
        mismatches.append(
            f"tool_calls expected {case.expected.tool_calls} but got {workflow_result.summary.total_tool_calls}"
        )
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, DisputeCase],
    policy: ObservabilityPolicy,
) -> list[tuple[DisputeCase, WorkflowResult, ValidationReport]]:
    results: list[tuple[DisputeCase, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = execute_observable_workflow(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_decision(decision: ResolutionDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - observable workflow matched the expected dispute outcome and trace shape."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: DisputeCase, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.decision
    return (
        f"Dispute case {case.case_id} routed to {decision.final_decision} under {decision.assigned_owner}; the trace captured {workflow_result.summary.total_tool_calls} tool call(s) and {workflow_result.summary.slow_spans} slow span(s), and the observable workflow {validation_text} the expected operating outcome."
    )


def render_learning_summary(flat_decision: ResolutionDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Agentic observability matters because operators need to inspect branches, tool evidence, and runtime cost instead of trusting only the final resolution label. "
        f"Here the flat path chose {flat_decision.final_decision}, while the observable workflow chose {workflow_result.decision.final_decision} and left behind a trace with {workflow_result.summary.total_spans} span(s) across branches {', '.join(workflow_result.summary.branches_seen)}."
    )


def print_case_snapshot(case: DisputeCase, policy: ObservabilityPolicy) -> None:
    table = Table(title="Dispute Workflow Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("account_name", case.account_name)
    table.add_row("dispute_amount_usd", str(case.dispute_amount_usd))
    table.add_row("contract_on_file", str(case.contract_on_file))
    table.add_row("payment_history_complete", str(case.payment_history_complete))
    table.add_row("tax_code_mismatch", str(case.tax_code_mismatch))
    console.print(table)
    console.print(
        f"[dim]Slow span threshold: {policy.slow_span_threshold_ms} ms. The observable workflow below records branches, tools, tokens, and latency for each step.[/dim]"
    )


def print_trace(trace_spans: list[TraceSpan]) -> None:
    table = Table(title="Workflow Trace")
    table.add_column("Step")
    table.add_column("Kind")
    table.add_column("Branch")
    table.add_column("Tool")
    table.add_column("Tokens")
    table.add_column("Latency ms", justify="right")
    table.add_column("Detail")
    for span in trace_spans:
        table.add_row(
            span.step_name,
            span.kind,
            span.branch,
            span.tool_name or "[none]",
            f"{span.tokens_in}/{span.tokens_out}",
            str(span.latency_ms),
            span.detail,
        )
    console.print(table)


def print_summary(summary: ObservabilitySummary, policy: ObservabilityPolicy) -> None:
    table = Table(title="Observability Summary")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("total_spans", str(summary.total_spans))
    table.add_row("total_tool_calls", str(summary.total_tool_calls))
    table.add_row("total_tokens", str(summary.total_tokens))
    table.add_row("slow_spans", str(summary.slow_spans))
    table.add_row("branches_seen", ", ".join(summary.branches_seen))
    console.print(table)
    if summary.total_tokens >= policy.token_warning_threshold:
        console.print("[dim]Trace note: total token usage crossed the warning threshold for this run.[/dim]")


def print_suite_summary(suite_results: list[tuple[DisputeCase, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Agentic Observability Reference Suite")
    table.add_column("Case")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: DisputeCase,
    contract_text: str,
    flat_decision: ResolutionDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[DisputeCase, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    trace_rows = [
        [
            span.step_name,
            span.kind,
            span.branch,
            span.tool_name or "[none]",
            f"{span.tokens_in}/{span.tokens_out}",
            span.latency_ms,
            span.detail,
        ]
        for span in workflow_result.trace_spans
    ]
    return PatternArtifact(
        pattern_id="agentic-observability",
        pattern_title="Agentic Observability",
        stage_id=3,
        stage_title="Evaluate and Observe",
        source_pattern_path="patterns/03-evaluate-and-observe/02-agentic-observability/",
        example_entrypoint="example.py",
        summary="A dispute workflow emits trace spans, tool-call visibility, and summary metrics so operators can inspect why the final route was chosen.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Agentic observability exposes branches, tool usage, token cost, and latency so runtime behavior can be inspected instead of inferred from the final answer alone.",
            },
            {
                "type": "key_value",
                "title": "Selected Dispute Case",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Account", "value": case.account_name},
                    {"key": "Dispute amount usd", "value": case.dispute_amount_usd},
                    {"key": "Expected decision", "value": case.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Observability Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Workflow Trace",
                "columns": ["Step", "Kind", "Branch", "Tool", "Tokens", "Latency ms", "Detail"],
                "rows": trace_rows,
            },
            {
                "type": "table",
                "title": "Trace Summary",
                "columns": ["Field", "Value"],
                "rows": [
                    ["total_spans", workflow_result.summary.total_spans],
                    ["total_tool_calls", workflow_result.summary.total_tool_calls],
                    ["total_tokens", workflow_result.summary.total_tokens],
                    ["slow_spans", workflow_result.summary.slow_spans],
                    ["branches_seen", ", ".join(workflow_result.summary.branches_seen)],
                ],
            },
            {
                "type": "table",
                "title": "Reference Suite",
                "columns": ["Case", "Expected decision", "Validation"],
                "rows": suite_rows,
            },
            {
                "type": "table",
                "title": "Flat Route",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", flat_decision.final_decision],
                    ["assigned_owner", flat_decision.assigned_owner],
                    ["rationale", " | ".join(flat_decision.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Observable Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.decision.final_decision],
                    ["assigned_owner", workflow_result.decision.assigned_owner],
                    ["rationale", " | ".join(workflow_result.decision.rationale)],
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
    policy = load_observability_policy()
    cases = load_dispute_cases()
    case = cases[args.case_id]

    contract_text = build_observability_contract(case, policy)
    flat_decision = build_flat_route(case, policy)
    workflow_result = execute_observable_workflow(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case, policy)
    print_trace(workflow_result.trace_spans)
    print_summary(workflow_result.summary, policy)
    print_suite_summary(suite_results)
    console.print("\n[bold]Observability contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat route:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Observable decision:[/bold]")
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