"""Specification precision pattern example.

This script contrasts a vague vendor-onboarding request with a precise task
specification that defines the exact inputs, decision boundaries, and output
contract required for reliable execution.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.table import Table

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_architectural_patterns.artifact_export import PatternArtifact, export_pattern_artifact

REQUEST_FILE = Path(__file__).with_name("data") / "vendor_requests.json"
POLICY_FILE = Path(__file__).with_name("data") / "approval_policy.json"
DEFAULT_VENDOR_ID = "vendor-apex-circuits"
DEFAULT_QUERY = "Should Apex Circuits be approved for expedited onboarding and what actions are required?"
console = Console()


@dataclass(frozen=True)
class VendorRequest:
    vendor_id: str
    supplier_name: str
    category: str
    country: str
    criticality: str
    requested_go_live_days: int
    handles_customer_data: bool
    sanctions_screen: str
    security_assessment: str
    insurance_coverage: str
    msa_signed: bool
    requested_by: str


@dataclass(frozen=True)
class ApprovalPolicy:
    expedited_days_threshold: int
    required_output_fields: list[str]
    allowed_decisions: list[str]
    high_risk_countries: list[str]
    blocking_conditions: list[str]
    control_conditions: list[str]


@dataclass(frozen=True)
class DecisionResult:
    decision: str
    rationale: list[str]
    required_actions: list[str]
    escalation_owner: str
    target_completion_hours: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vendor-id", default=DEFAULT_VENDOR_ID)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    return parser.parse_args()


def load_vendor_requests() -> dict[str, VendorRequest]:
    with REQUEST_FILE.open("r", encoding="utf-8") as handle:
        rows = [VendorRequest(**item) for item in json.load(handle)]
    return {row.vendor_id: row for row in rows}


def load_approval_policy() -> ApprovalPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return ApprovalPolicy(**json.load(handle))


def build_ambiguous_request(query: str, vendor: VendorRequest) -> str:
    return (
        f"Please review supplier {vendor.supplier_name} for onboarding. "
        f"We need to move quickly because the request came from {vendor.requested_by}. "
        f"Question: {query}"
    )


# The pattern-critical step is to convert a vague ask into an explicit contract
# that states inputs, allowed decisions, blocking conditions, and output fields.
def build_precise_spec(query: str, vendor: VendorRequest, policy: ApprovalPolicy) -> str:
    lines = [
        "Goal: decide whether the supplier can be onboarded under the enterprise expedited onboarding policy.",
        f"Question: {query}",
        "",
        "Inputs:",
        f"- vendor_id: {vendor.vendor_id}",
        f"- supplier_name: {vendor.supplier_name}",
        f"- category: {vendor.category}",
        f"- country: {vendor.country}",
        f"- criticality: {vendor.criticality}",
        f"- requested_go_live_days: {vendor.requested_go_live_days}",
        f"- handles_customer_data: {vendor.handles_customer_data}",
        f"- sanctions_screen: {vendor.sanctions_screen}",
        f"- security_assessment: {vendor.security_assessment}",
        f"- insurance_coverage: {vendor.insurance_coverage}",
        f"- msa_signed: {vendor.msa_signed}",
        "",
        f"Allowed decisions: {', '.join(policy.allowed_decisions)}.",
        "Blocking conditions:",
    ]
    lines.extend(f"- {condition}" for condition in policy.blocking_conditions)
    lines.append("Control conditions:")
    lines.extend(f"- {condition}" for condition in policy.control_conditions)
    lines.extend(
        [
            "Success criteria:",
            f"- Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "- Rationale must cite the blocking or control conditions that affected the decision.",
            f"- Treat requests within {policy.expedited_days_threshold} days as expedited and set a shorter completion target.",
            "- Do not invent policy terms that are not present in the supplied inputs or policy.",
        ]
    )
    return "\n".join(lines)


# The local evaluator makes the specification mechanically visible: the policy
# decides the outcome, not a loosely phrased prompt.
def evaluate_vendor_request(vendor: VendorRequest, policy: ApprovalPolicy) -> DecisionResult:
    rationale: list[str] = []
    required_actions: list[str] = []
    escalation_owner = "procurement operations"

    if vendor.sanctions_screen != "clear":
        rationale.append("sanctions screen is not clear, which is an explicit blocking condition")
        required_actions.append("Complete trade compliance review and clear the sanctions screen")
        return DecisionResult("reject", rationale, required_actions, "trade compliance", 4)

    if not vendor.msa_signed:
        rationale.append("master services agreement is not signed, which is an explicit blocking condition")
        required_actions.append("Obtain a signed master services agreement before onboarding")
        return DecisionResult("reject", rationale, required_actions, "procurement legal", 8)

    if vendor.security_assessment == "fail":
        rationale.append("security assessment failed, which is an explicit blocking condition")
        required_actions.append("Remediate failed security controls and rerun the assessment")
        return DecisionResult("reject", rationale, required_actions, "security assurance", 8)

    decision = "approve"
    if vendor.handles_customer_data and vendor.security_assessment == "conditional_pass":
        decision = "approve_with_controls"
        escalation_owner = "security architecture"
        rationale.append("vendor handles customer data and only has a conditional security pass")
        required_actions.append("Complete security architecture review before production access")

    if vendor.insurance_coverage != "adequate":
        decision = "approve_with_controls"
        escalation_owner = "third-party risk"
        rationale.append("insurance coverage is not adequate for the requested onboarding path")
        required_actions.append("Collect updated insurance certificate with required coverage limits")

    if vendor.country in policy.high_risk_countries:
        decision = "approve_with_controls"
        escalation_owner = "trade compliance"
        rationale.append("vendor country is on the high-risk watchlist")
        required_actions.append("Run enhanced trade compliance review before activation")

    if vendor.requested_go_live_days <= policy.expedited_days_threshold:
        rationale.append(
            f"request is inside the expedited window of {policy.expedited_days_threshold} days"
        )
        target_completion_hours = 24
    else:
        rationale.append("request is outside the expedited window, so standard timing applies")
        target_completion_hours = 72

    if decision == "approve" and not required_actions:
        required_actions.append("Proceed with standard supplier onboarding controls")

    return DecisionResult(decision, rationale, required_actions, escalation_owner, target_completion_hours)


def render_structured_decision(result: DecisionResult) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in result.rationale)
    action_lines = "\n".join(f"- {item}" for item in result.required_actions)
    return (
        f"decision: {result.decision}\n"
        f"rationale:\n{rationale_lines}\n"
        f"required_actions:\n{action_lines}\n"
        f"escalation_owner: {result.escalation_owner}\n"
        f"target_completion_hours: {result.target_completion_hours}"
    )


def render_outcome_summary(vendor: VendorRequest, result: DecisionResult, answer_label: str) -> str:
    return (
        f"Supplier {vendor.supplier_name} routed to {result.decision} under {result.escalation_owner}, "
        f"with a target completion window of {result.target_completion_hours} hours. This run used {answer_label.lower()} "
        "to express the decision after the request was converted into an explicit execution contract."
    )


def render_learning_summary(result: DecisionResult, ambiguous_request: str, precise_spec: str) -> str:
    return (
        "Specification precision makes the task controllable because the system no longer has to infer the "
        f"decision boundary from an underspecified request. In this example, a short ambiguous request of {len(ambiguous_request.split())} "
        f"words became an explicit specification of {len(precise_spec.splitlines())} lines, which made the required fields, "
        f"blocking conditions, and control actions behind the {result.decision} outcome inspectable."
    )


def print_vendor_snapshot(vendor: VendorRequest, policy: ApprovalPolicy) -> None:
    table = Table(title="Vendor Onboarding Request")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("supplier_name", vendor.supplier_name)
    table.add_row("category", vendor.category)
    table.add_row("country", vendor.country)
    table.add_row("criticality", vendor.criticality)
    table.add_row("requested_go_live_days", str(vendor.requested_go_live_days))
    table.add_row("handles_customer_data", str(vendor.handles_customer_data))
    table.add_row("sanctions_screen", vendor.sanctions_screen)
    table.add_row("security_assessment", vendor.security_assessment)
    table.add_row("insurance_coverage", vendor.insurance_coverage)
    table.add_row("msa_signed", str(vendor.msa_signed))
    console.print(table)
    console.print(
        f"[dim]Expedited policy threshold: {policy.expedited_days_threshold} days. "
        "The precise specification below turns the policy into an explicit execution contract.[/dim]"
    )


def answer_with_openai(query: str, precise_spec: str) -> str:
    model = os.getenv("DEFAULT_OPENAI_MODEL", "gpt-4.1-mini")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [{"type": "input_text", "text": (
                    "Follow the specification exactly. Return only the required fields and do not add extra sections."
                )}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": f"Question: {query}\n\nSpecification:\n{precise_spec}"}],
            },
        ],
    )
    return response.output_text


def build_pattern_artifact(
    query: str,
    vendor: VendorRequest,
    ambiguous_request: str,
    precise_spec: str,
    result: DecisionResult,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    return PatternArtifact(
        pattern_id="specification-precision",
        pattern_title="Specification Precision",
        stage_id=2,
        stage_title="Building Reliable Agents",
        source_pattern_path="patterns/02-building-reliable-agents/01-specification-precision/",
        example_entrypoint="example.py",
        summary="A vague supplier-onboarding ask is converted into an explicit decision contract with blocking conditions and required output fields.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "The same business request becomes testable once the task states explicit inputs, allowed decisions, blocking conditions, and required output fields.",
            },
            {
                "type": "key_value",
                "title": "Vendor Request Snapshot",
                "items": [
                    {"key": "Supplier", "value": vendor.supplier_name},
                    {"key": "Country", "value": vendor.country},
                    {"key": "Criticality", "value": vendor.criticality},
                    {"key": "Requested go-live days", "value": vendor.requested_go_live_days},
                    {"key": "Security assessment", "value": vendor.security_assessment},
                    {"key": "MSA signed", "value": vendor.msa_signed},
                ],
            },
            {
                "type": "text",
                "title": "Ambiguous Request",
                "content": ambiguous_request,
            },
            {
                "type": "text",
                "title": "Precise Specification",
                "content": precise_spec,
            },
            {
                "type": "table",
                "title": "Deterministic Decision Output",
                "columns": ["Field", "Value"],
                "rows": [
                    ["decision", result.decision],
                    ["rationale", " | ".join(result.rationale)],
                    ["required_actions", " | ".join(result.required_actions)],
                    ["escalation_owner", result.escalation_owner],
                    ["target_completion_hours", result.target_completion_hours],
                ],
            },
            {
                "type": "text",
                "title": answer_label,
                "content": answer_text,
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
    load_dotenv()
    args = parse_args()

    vendor = load_vendor_requests()[args.vendor_id]
    policy = load_approval_policy()
    ambiguous_request = build_ambiguous_request(args.query, vendor)
    precise_spec = build_precise_spec(args.query, vendor, policy)
    result = evaluate_vendor_request(vendor, policy)
    local_answer = render_structured_decision(result)

    console.print(f"[bold]Query:[/bold] {args.query}")
    print_vendor_snapshot(vendor, policy)
    console.print("\n[bold]Ambiguous request:[/bold]")
    console.print(ambiguous_request)
    console.print("\n[bold]Precise specification:[/bold]")
    console.print(precise_spec)

    answer_label = "Decision output (local deterministic evaluator):"
    if os.getenv("OPENAI_API_KEY"):
        try:
            answer = answer_with_openai(args.query, precise_spec)
            answer_label = "Decision output (OpenAI following precise specification):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, falling back to local evaluator:[/bold yellow] {exc}")
            answer = local_answer
    else:
        console.print("\n[bold yellow]OPENAI_API_KEY is not set - using local deterministic evaluator.[/bold yellow]")
        answer = local_answer

    if answer_label.startswith("Decision output (local deterministic evaluator"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(vendor, result, answer_label)
    learning_summary = render_learning_summary(result, ambiguous_request, precise_spec)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        args.query,
        vendor,
        ambiguous_request,
        precise_spec,
        result,
        answer_label,
        answer,
        outcome_summary,
        learning_summary,
    )
    export_paths = export_pattern_artifact(artifact)
    if export_paths:
        console.print(f"\n[dim]Artifact export: {export_paths.get('local_json', 'not written')}[/dim]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())