"""Zero-ETL retrieval pattern example.

This script demonstrates federated retrieval across source-owned systems. The
application does not build a central copied corpus. Instead, it sends the query
into each source-local retriever, collects the top matches, and assembles a
single grounded context from those native results.
"""

from __future__ import annotations

import argparse
import json
import os
import re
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

CRM_FILE = Path(__file__).with_name("data") / "crm_records.json"
CS_FILE = Path(__file__).with_name("data") / "customer_success_records.json"
DEFAULT_QUERY = "What signals show the Northwind renewal is at risk and what should the rep do next?"
console = Console()


@dataclass(frozen=True)
class SourceRecord:
    record_id: str
    account_name: str
    system: str
    title: str
    text: str
    owner: str


@dataclass(frozen=True)
class FederatedHit:
    system: str
    record_id: str
    title: str
    account_name: str
    owner: str
    score: int
    text: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--top-k-per-source", type=int, default=2)
    return parser.parse_args()


def load_crm_records() -> list[SourceRecord]:
    with CRM_FILE.open("r", encoding="utf-8") as handle:
        return [SourceRecord(**item) for item in json.load(handle)]


def load_customer_success_records() -> list[SourceRecord]:
    with CS_FILE.open("r", encoding="utf-8") as handle:
        return [SourceRecord(**item) for item in json.load(handle)]


# Retrieval stays local to each system. The application never merges the raw
# records into a central store before ranking them.
def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def score_record(query: str, record: SourceRecord) -> int:
    query_terms = tokenize(query)
    title_terms = tokenize(record.title)
    text_terms = tokenize(record.text)
    account_terms = tokenize(record.account_name)
    base_overlap = len(query_terms & (title_terms | text_terms | account_terms))

    # Keep retrieval local to each source, but bias toward the requested account
    # and explicit renewal-risk signals so unrelated records do not crowd out
    # the source's most relevant evidence.
    account_boost = 6 * len(query_terms & account_terms)
    signal_terms = {"renewal", "risk", "price", "pricing", "discount", "escalation", "adoption", "procurement"}
    signal_boost = 2 * len((query_terms & signal_terms) & (title_terms | text_terms))
    return base_overlap + account_boost + signal_boost


def source_local_retrieve(query: str, records: list[SourceRecord], top_k: int) -> list[FederatedHit]:
    query_terms = tokenize(query)
    matched_account_terms = {
        term
        for record in records
        for term in tokenize(record.account_name)
        if term in query_terms
    }
    scoped_records = [
        record for record in records
        if not matched_account_terms or tokenize(record.account_name) & matched_account_terms
    ]

    ranked = sorted(
        (
            FederatedHit(
                system=record.system,
                record_id=record.record_id,
                title=record.title,
                account_name=record.account_name,
                owner=record.owner,
                score=score_record(query, record),
                text=record.text,
            )
            for record in scoped_records
        ),
        key=lambda hit: (hit.score, hit.record_id),
        reverse=True,
    )
    return ranked[:top_k]


# The federated retriever is the core behavior: invoke the local retriever for
# each source independently, then combine the returned hits without building a
# persistent central retrieval index.
def federated_retrieve(query: str, top_k_per_source: int) -> dict[str, list[FederatedHit]]:
    crm_hits = source_local_retrieve(query, load_crm_records(), top_k_per_source)
    customer_success_hits = source_local_retrieve(query, load_customer_success_records(), top_k_per_source)
    return {
        "crm": crm_hits,
        "customer_success": customer_success_hits,
    }


def assemble_federated_context(results: dict[str, list[FederatedHit]]) -> str:
    lines = [
        "Grounding rule: answer only from the source-local retrieval results below.",
        "No centralized copied index was used; each section comes from a source-owned retriever.",
        "",
    ]
    for system_name, hits in results.items():
        header = "CRM Results" if system_name == "crm" else "Customer Success Results"
        lines.append(f"=== {header} ===")
        for hit in hits:
            lines.append(f"[{hit.record_id}] {hit.title} (score={hit.score}, owner={hit.owner})")
            lines.append(hit.text)
            lines.append("")
    return "\n".join(lines).strip()


def print_results(results: dict[str, list[FederatedHit]]) -> None:
    console.print(
        "[dim]Zero-ETL retrieval: the query is executed inside each source-local retriever. "
        "The application federates the returned hits but does not maintain a merged copied index.[/dim]"
    )
    for system_name, hits in results.items():
        title = "CRM Local Retrieval" if system_name == "crm" else "Customer Success Local Retrieval"
        table = Table(title=title)
        table.add_column("Record")
        table.add_column("Account")
        table.add_column("Score", justify="right")
        table.add_column("Owner")
        table.add_column("Excerpt")
        for hit in hits:
            excerpt = hit.text if len(hit.text) <= 110 else hit.text[:107] + "..."
            table.add_row(hit.record_id, hit.account_name, str(hit.score), hit.owner, excerpt)
        console.print(table)


def answer_with_openai(query: str, context: str) -> str:
    model = os.getenv("DEFAULT_OPENAI_MODEL", "gpt-4.1-mini")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [{"type": "input_text", "text": (
                    "Answer strictly from the federated source-local retrieval results. "
                    "Do not imply there is a centralized copied index. If the evidence is insufficient, say so."
                )}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": f"Question: {query}\n\nFederated context:\n{context}"}],
            },
        ],
    )
    return response.output_text


# The local fallback surfaces what came from each source system so the zero-ETL
# boundary remains visible even without an API call.
def answer_with_local_logic(query: str, results: dict[str, list[FederatedHit]]) -> str:
    crm_titles = [hit.title for hit in results.get("crm", []) if hit.score > 0]
    cs_titles = [hit.title for hit in results.get("customer_success", []) if hit.score > 0]
    actions: list[str] = []

    if any("pricing exception" in title.lower() for title in crm_titles):
        actions.append("prepare adoption and escalation evidence before requesting a discount")
    if any("renewal opportunity" in title.lower() for title in crm_titles):
        actions.append("run an executive business review before the renewal date")
    if any("open escalation" in title.lower() for title in cs_titles):
        actions.append("resolve the P1 support escalation before renewal negotiation")
    if any("adoption health" in title.lower() for title in cs_titles):
        actions.append("address the recent product-usage decline with a customer enablement plan")

    crm_summary = "; ".join(crm_titles) if crm_titles else "no CRM evidence"
    cs_summary = "; ".join(cs_titles) if cs_titles else "no customer success evidence"
    next_steps = "; ".join(actions) if actions else "no clear next step found"

    return (
        f"Local fallback answer for '{query}': CRM evidence: {crm_summary}. "
        f"Customer success evidence: {cs_summary}. Recommended next steps: {next_steps}."
    )


def render_outcome_summary(
    query: str,
    results: dict[str, list[FederatedHit]],
    answer_label: str,
) -> str:
    crm_count = len(results.get("crm", []))
    cs_count = len(results.get("customer_success", []))
    answer_mode = "OpenAI synthesis" if "OpenAI" in answer_label else "local fallback synthesis"
    return (
        f"The query '{query}' returned {crm_count} CRM hit(s) and {cs_count} customer-success hit(s) from source-local retrievers, "
        f"and the federated answer was produced with {answer_mode}."
    )


def render_learning_summary(results: dict[str, list[FederatedHit]]) -> str:
    crm_owners = ", ".join(dict.fromkeys(hit.owner for hit in results.get("crm", []))) or "none"
    cs_owners = ", ".join(dict.fromkeys(hit.owner for hit in results.get("customer_success", []))) or "none"
    return (
        "Zero-ETL retrieval preserves source ownership by querying each system in place and then federating only the returned hits. "
        f"Here the CRM owners were {crm_owners}, while the customer-success owners were {cs_owners}, which shows the answer was assembled across systems without a central copied index."
    )


def build_pattern_artifact(
    query: str,
    results: dict[str, list[FederatedHit]],
    context: str,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    crm_rows = [
        [hit.record_id, hit.account_name, hit.score, hit.owner, hit.text[:110] + ("..." if len(hit.text) > 110 else "")]
        for hit in results.get("crm", [])
    ]
    customer_success_rows = [
        [hit.record_id, hit.account_name, hit.score, hit.owner, hit.text[:110] + ("..." if len(hit.text) > 110 else "")]
        for hit in results.get("customer_success", [])
    ]
    return PatternArtifact(
        pattern_id="zero-etl-retrieval",
        pattern_title="Zero-ETL Retrieval",
        stage_id=1,
        stage_title="Knowledge Foundation",
        source_pattern_path="patterns/01-knowledge-foundation/07-zero-etl-retrieval/",
        example_entrypoint="example.py",
        summary="Federated retrieval across source-owned systems without a centralized copied index.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "The query is executed independently in each source-local retriever, then combined without building a centralized copied index.",
            },
            {
                "type": "table",
                "title": "CRM Local Retrieval",
                "columns": ["Record", "Account", "Score", "Owner", "Excerpt"],
                "rows": crm_rows,
            },
            {
                "type": "table",
                "title": "Customer Success Local Retrieval",
                "columns": ["Record", "Account", "Score", "Owner", "Excerpt"],
                "rows": customer_success_rows,
            },
            {
                "type": "text",
                "title": "Federated Context Preview",
                "content": context,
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

    top_k_per_source = max(1, args.top_k_per_source)
    results = federated_retrieve(args.query, top_k_per_source)
    context = assemble_federated_context(results)

    console.print(f"[bold]Query:[/bold] {args.query}")
    print_results(results)
    console.print("\n[bold]Federated context preview:[/bold]")
    console.print(context)
    console.print(
        "\n[dim]Answer stage: the answer is grounded in the federated source-local results above, "
        "not in a centralized copied retrieval store.[/dim]"
    )

    answer_label = "Grounded answer (local fallback, zero-ETL federated context):"
    if os.getenv("OPENAI_API_KEY"):
        try:
            answer = answer_with_openai(args.query, context)
            answer_label = "Grounded answer (OpenAI, zero-ETL federated context):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, falling back to local logic:[/bold yellow] {exc}")
            answer = answer_with_local_logic(args.query, results)
    else:
        console.print("\n[bold yellow]OPENAI_API_KEY is not set — using local fallback logic.[/bold yellow]")
        answer = answer_with_local_logic(args.query, results)

    if answer_label.startswith("Grounded answer (local fallback"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(args.query, results, answer_label)
    learning_summary = render_learning_summary(results)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        args.query,
        results,
        context,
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
