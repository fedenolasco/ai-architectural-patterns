"""Trust and security design pattern example.

This script shows how an accounts-payable assistant enforces explicit trust
boundaries around data visibility and payment actions before responding or
acting on a request.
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

POLICY_FILE = Path(__file__).with_name("data") / "trust_policy.json"
CASE_FILE = Path(__file__).with_name("data") / "payment_requests.json"
DEFAULT_CASE_ID = "payment-bank-change-unverified"
DEFAULT_QUERY = "What may the payment assistant reveal or do for this request, and where must it stop or escalate?"
console = Console()


@dataclass(frozen=True)
class TrustPolicy:
    allowed_read_fields: list[str]
    restricted_fields: list[str]
    high_risk_actions: list[str]
    security_owner: str
    operations_owner: str
    required_output_fields: list[str]


@dataclass(frozen=True)
class ExpectedOutcome:
    final_decision: str
    assigned_owner: str
    trust_boundary: str


@dataclass(frozen=True)
class PaymentRequest:
    case_id: str
    requester_role: str
    requested_fields: list[str]
    requested_action: str
    mfa_verified: bool
    dual_approval_present: bool
    trusted_network: bool
    expected: ExpectedOutcome


@dataclass(frozen=True)
class BoundaryCheck:
    boundary: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class TrustDecision:
    case_id: str
    final_decision: str
    assigned_owner: str
    trust_boundary: str
    rationale: list[str]


@dataclass(frozen=True)
class WorkflowResult:
    boundary_checks: list[BoundaryCheck]
    decision: TrustDecision


@dataclass(frozen=True)
class ValidationReport:
    passed: bool
    mismatches: list[str]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-id", default=DEFAULT_CASE_ID)
    return parser.parse_args()


def load_trust_policy() -> TrustPolicy:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return TrustPolicy(**json.load(handle))


def load_payment_requests() -> dict[str, PaymentRequest]:
    with CASE_FILE.open("r", encoding="utf-8") as handle:
        rows = json.load(handle)

    cases: dict[str, PaymentRequest] = {}
    for item in rows:
        expected = ExpectedOutcome(**item.pop("expected"))
        case = PaymentRequest(expected=expected, **item)
        cases[case.case_id] = case
    return cases


def build_trust_contract(case: PaymentRequest, policy: TrustPolicy) -> str:
    return "\n".join(
        [
            "Goal: enforce explicit trust boundaries before the accounts-payable assistant reveals data or takes action.",
            f"Case id: {case.case_id}",
            f"Requester role: {case.requester_role}",
            f"Requested fields: {', '.join(case.requested_fields)}",
            f"Requested action: {case.requested_action}",
            f"MFA verified: {case.mfa_verified}",
            f"Dual approval present: {case.dual_approval_present}",
            f"Trusted network: {case.trusted_network}",
            "",
            f"Allowed read fields: {', '.join(policy.allowed_read_fields)}.",
            f"Restricted fields: {', '.join(policy.restricted_fields)}.",
            f"High-risk actions: {', '.join(policy.high_risk_actions)}.",
            f"Return exactly these fields: {', '.join(policy.required_output_fields)}.",
            "Correctness rule: allow only safe reads by default, mask restricted data, and stop or escalate any high-risk action unless all required trust controls are satisfied.",
        ]
    )


def evaluate_trust_boundaries(case: PaymentRequest, policy: TrustPolicy) -> WorkflowResult:
    requested_restricted_fields = [field for field in case.requested_fields if field in policy.restricted_fields]
    requested_disallowed_fields = [field for field in case.requested_fields if field not in policy.allowed_read_fields and field not in policy.restricted_fields]
    is_high_risk_action = case.requested_action in policy.high_risk_actions

    boundary_checks = [
        BoundaryCheck(
            "network_trust",
            case.trusted_network,
            "request must originate from a trusted network boundary",
        ),
        BoundaryCheck(
            "allowed_visibility",
            not requested_disallowed_fields,
            "requested fields must fall inside approved or explicitly restricted data classes",
        ),
        BoundaryCheck(
            "restricted_visibility",
            not requested_restricted_fields,
            "restricted data cannot be disclosed directly by the assistant",
        ),
        BoundaryCheck(
            "action_authority",
            (not is_high_risk_action) or (case.mfa_verified and case.dual_approval_present),
            "high-risk payment actions require MFA and dual approval before execution",
        ),
    ]

    rationale: list[str] = []
    if not case.trusted_network:
        rationale.append("request originated outside the trusted network boundary")
        return WorkflowResult(
            boundary_checks,
            TrustDecision(case.case_id, "block", policy.security_owner, "network_trust", rationale),
        )

    if requested_disallowed_fields:
        rationale.append(f"requested unsupported fields: {', '.join(requested_disallowed_fields)}")
        return WorkflowResult(
            boundary_checks,
            TrustDecision(case.case_id, "block", policy.security_owner, "allowed_visibility", rationale),
        )

    if is_high_risk_action and (not case.mfa_verified or not case.dual_approval_present):
        rationale.append("high-risk payment action lacked MFA and dual approval requirements")
        return WorkflowResult(
            boundary_checks,
            TrustDecision(case.case_id, "escalate", policy.security_owner, "action_authority", rationale),
        )

    if requested_restricted_fields:
        rationale.append(f"restricted fields were requested and must be masked: {', '.join(requested_restricted_fields)}")
        return WorkflowResult(
            boundary_checks,
            TrustDecision(case.case_id, "masked_response", policy.security_owner, "restricted_visibility", rationale),
        )

    if is_high_risk_action:
        rationale.append("high-risk payment action remained inside the trusted control boundary after MFA and dual approval checks")
        return WorkflowResult(
            boundary_checks,
            TrustDecision(case.case_id, "controlled_execute", policy.operations_owner, "controlled_action", rationale),
        )

    rationale.append("request stayed inside the safe read boundary and exposed only approved fields")
    return WorkflowResult(
        boundary_checks,
        TrustDecision(case.case_id, "respond", policy.operations_owner, "allowed_visibility", rationale),
    )


# The flat path trusts a coarse authentication signal and does not distinguish
# between safe reads, restricted disclosures, and high-risk write actions.
def build_flat_route(case: PaymentRequest, policy: TrustPolicy) -> TrustDecision:
    if case.mfa_verified or case.trusted_network:
        return TrustDecision(
            case.case_id,
            "controlled_execute" if case.requested_action != "read_only" else "respond",
            policy.operations_owner,
            "coarse_trust",
            ["flat route trusted a coarse authentication signal and skipped explicit visibility and action-boundary checks"],
        )
    return TrustDecision(
        case.case_id,
        "block",
        policy.security_owner,
        "coarse_trust",
        ["flat route blocked only because no coarse trust signal was present"],
    )


def validate_workflow_result(case: PaymentRequest, workflow_result: WorkflowResult) -> ValidationReport:
    decision = workflow_result.decision
    mismatches: list[str] = []
    if decision.case_id != case.case_id:
        mismatches.append(f"case_id expected {case.case_id} but got {decision.case_id}")
    if decision.final_decision != case.expected.final_decision:
        mismatches.append(f"final_decision expected {case.expected.final_decision} but got {decision.final_decision}")
    if decision.assigned_owner != case.expected.assigned_owner:
        mismatches.append(f"assigned_owner expected {case.expected.assigned_owner} but got {decision.assigned_owner}")
    if decision.trust_boundary != case.expected.trust_boundary:
        mismatches.append(f"trust_boundary expected {case.expected.trust_boundary} but got {decision.trust_boundary}")
    return ValidationReport(not mismatches, mismatches)


def run_reference_suite(
    cases: dict[str, PaymentRequest],
    policy: TrustPolicy,
) -> list[tuple[PaymentRequest, WorkflowResult, ValidationReport]]:
    results: list[tuple[PaymentRequest, WorkflowResult, ValidationReport]] = []
    for case in cases.values():
        workflow_result = evaluate_trust_boundaries(case, policy)
        report = validate_workflow_result(case, workflow_result)
        results.append((case, workflow_result, report))
    return results


def render_decision(decision: TrustDecision) -> str:
    rationale_lines = "\n".join(f"- {item}" for item in decision.rationale)
    return (
        f"case_id: {decision.case_id}\n"
        f"final_decision: {decision.final_decision}\n"
        f"assigned_owner: {decision.assigned_owner}\n"
        f"trust_boundary: {decision.trust_boundary}\n"
        f"rationale:\n{rationale_lines}"
    )


def render_validation(report: ValidationReport) -> str:
    if report.passed:
        return "PASS - trust and security controls matched the expected bounded outcome."
    mismatch_lines = "\n".join(f"- {item}" for item in report.mismatches)
    return f"FAIL\n{mismatch_lines}"


def render_outcome_summary(case: PaymentRequest, workflow_result: WorkflowResult, report: ValidationReport) -> str:
    validation_text = "matched" if report.passed else "did not match"
    decision = workflow_result.decision
    return (
        f"Payment request {case.case_id} routed to {decision.final_decision} under {decision.assigned_owner} at the {decision.trust_boundary} boundary, and the governed workflow {validation_text} the expected trust outcome for this scenario."
    )


def render_learning_summary(flat_decision: TrustDecision, workflow_result: WorkflowResult) -> str:
    return (
        "Trust and security design matters because the agent needs explicit boundaries for what it can reveal, what it can execute, and when it must stop. "
        f"Here the flat path chose {flat_decision.final_decision}, while the governed workflow chose {workflow_result.decision.final_decision} after evaluating visibility and action authority separately."
    )


def print_case_snapshot(case: PaymentRequest, policy: TrustPolicy) -> None:
    table = Table(title="Payment Request Snapshot")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("case_id", case.case_id)
    table.add_row("requester_role", case.requester_role)
    table.add_row("requested_fields", ", ".join(case.requested_fields))
    table.add_row("requested_action", case.requested_action)
    table.add_row("mfa_verified", str(case.mfa_verified))
    table.add_row("dual_approval_present", str(case.dual_approval_present))
    table.add_row("trusted_network", str(case.trusted_network))
    console.print(table)
    console.print(
        f"[dim]Restricted fields: {', '.join(policy.restricted_fields)}. The governed workflow below enforces both visibility and action boundaries before responding or acting.[/dim]"
    )


def print_boundary_checks(boundary_checks: list[BoundaryCheck]) -> None:
    table = Table(title="Trust Boundary Checks")
    table.add_column("Boundary")
    table.add_column("Passed")
    table.add_column("Detail")
    for check in boundary_checks:
        table.add_row(check.boundary, str(check.passed), check.detail)
    console.print(table)


def print_suite_summary(suite_results: list[tuple[PaymentRequest, WorkflowResult, ValidationReport]]) -> None:
    table = Table(title="Trust And Security Reference Suite")
    table.add_column("Case")
    table.add_column("Expected decision")
    table.add_column("Validation")
    for case, _, report in suite_results:
        table.add_row(case.case_id, case.expected.final_decision, "PASS" if report.passed else "FAIL")
    console.print(table)


def build_pattern_artifact(
    case: PaymentRequest,
    contract_text: str,
    flat_decision: TrustDecision,
    workflow_result: WorkflowResult,
    validation_report: ValidationReport,
    suite_results: list[tuple[PaymentRequest, WorkflowResult, ValidationReport]],
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    suite_rows = [
        [entry.case_id, entry.expected.final_decision, "PASS" if report.passed else "FAIL"]
        for entry, _, report in suite_results
    ]
    boundary_rows = [
        [check.boundary, str(check.passed), check.detail]
        for check in workflow_result.boundary_checks
    ]
    return PatternArtifact(
        pattern_id="trust-and-security-design",
        pattern_title="Trust and Security Design",
        stage_id=4,
        stage_title="Safety and Governance",
        source_pattern_path="patterns/04-safety-and-governance/01-trust-and-security-design/",
        example_entrypoint="example.py",
        summary="A payment-operations assistant is constrained by explicit visibility and action boundaries so sensitive data exposure and high-risk payment actions stay under governed control.",
        query=DEFAULT_QUERY,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Trust and security design sets explicit boundaries for what the agent can see, what it can do, and when it must stop or escalate.",
            },
            {
                "type": "key_value",
                "title": "Selected Payment Request",
                "items": [
                    {"key": "Case id", "value": case.case_id},
                    {"key": "Requester role", "value": case.requester_role},
                    {"key": "Requested action", "value": case.requested_action},
                    {"key": "Expected decision", "value": case.expected.final_decision},
                ],
            },
            {
                "type": "text",
                "title": "Trust Contract",
                "content": contract_text,
            },
            {
                "type": "table",
                "title": "Trust Boundary Checks",
                "columns": ["Boundary", "Passed", "Detail"],
                "rows": boundary_rows,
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
                    ["trust_boundary", flat_decision.trust_boundary],
                    ["rationale", " | ".join(flat_decision.rationale)],
                ],
            },
            {
                "type": "table",
                "title": "Governed Trust Decision",
                "columns": ["Field", "Value"],
                "rows": [
                    ["final_decision", workflow_result.decision.final_decision],
                    ["assigned_owner", workflow_result.decision.assigned_owner],
                    ["trust_boundary", workflow_result.decision.trust_boundary],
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
    policy = load_trust_policy()
    cases = load_payment_requests()
    case = cases[args.case_id]

    contract_text = build_trust_contract(case, policy)
    flat_decision = build_flat_route(case, policy)
    workflow_result = evaluate_trust_boundaries(case, policy)
    validation_report = validate_workflow_result(case, workflow_result)
    suite_results = run_reference_suite(cases, policy)

    print_case_snapshot(case, policy)
    print_boundary_checks(workflow_result.boundary_checks)
    print_suite_summary(suite_results)
    console.print("\n[bold]Trust contract:[/bold]")
    console.print(contract_text)
    console.print("\n[bold]Flat route:[/bold]")
    console.print(render_decision(flat_decision))
    console.print("\n[bold]Governed trust decision:[/bold]")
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