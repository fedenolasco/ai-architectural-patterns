"""Graph-grounded retrieval pattern example.

This script demonstrates graph-grounded retrieval in a pharmaceutical safety
context. Rather than using vector similarity over free text, the retrieval
mechanism traverses verified relationship paths in a drug knowledge graph and
produces an auditable hop-by-hop record before passing it to the LLM.

The key learnable distinction: each retrieved fact is a confirmed relationship
edge that carries an evidence source, not a passage scored by semantic proximity.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import networkx as nx
from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.table import Table

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_architectural_patterns.artifact_export import PatternArtifact, export_pattern_artifact

GRAPH_FILE = Path(__file__).with_name("data") / "drug_graph.json"
DEFAULT_COMPOUND_ID = "compound-metformin"
DEFAULT_QUERY = (
    "Can metformin be administered to a patient with type 2 diabetes scheduled for contrast imaging?"
)
console = Console()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compound", default=DEFAULT_COMPOUND_ID)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    return parser.parse_args()


# ── Data model ───────────────────────────────────────────────────────────────

# Each retrieval hop records the from-node, the relationship type, the to-node,
# the explanation of why the edge exists, and the regulatory evidence source
# that backs it up. This is what makes the retrieval auditable.
@dataclass(frozen=True)
class RetrievedHop:
    from_id: str
    from_label: str
    relation: str
    to_id: str
    to_label: str
    explanation: str
    evidence_source_id: str
    evidence_source_label: str


# The full retrieval record for one query. Collecting hops into a typed record
# lets tests assert on the structure without parsing output strings.
@dataclass
class RetrievalRecord:
    compound_id: str
    hops: list[RetrievedHop] = field(default_factory=list)

    def to_context_text(self) -> str:
        lines = [f"=== Graph-Grounded Retrieval Record for '{self.compound_id}' ==="]
        for i, hop in enumerate(self.hops, start=1):
            lines.append(
                f"Hop {i}: {hop.from_label} --[{hop.relation}]--> {hop.to_label}\n"
                f"  Explanation : {hop.explanation}\n"
                f"  Evidence    : {hop.evidence_source_label}"
            )
        return "\n\n".join(lines)


# ── Graph loading ────────────────────────────────────────────────────────────

def load_drug_graph() -> nx.DiGraph:
    with GRAPH_FILE.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    graph = nx.DiGraph()
    for node in data["nodes"]:
        graph.add_node(node["id"], **node)
    for edge in data["edges"]:
        graph.add_edge(edge["source"], edge["target"], **edge)
    return graph


# ── Graph-grounded retrieval ─────────────────────────────────────────────────

# The retrieval function walks outgoing edges from the starting compound and
# follows one more level for interaction and adverse-event chains.
# Every edge visited becomes a RetrievedHop in the audit record.
def graph_grounded_retrieve(graph: nx.DiGraph, compound_id: str) -> RetrievalRecord:
    record = RetrievalRecord(compound_id=compound_id)

    def add_hop(source: str, target: str) -> RetrievedHop:
        edge = graph.edges[source, target]
        evidence_id = edge.get("evidence_source", "")
        evidence_label = graph.nodes[evidence_id]["label"] if evidence_id in graph.nodes else evidence_id
        hop = RetrievedHop(
            from_id=source,
            from_label=graph.nodes[source]["label"],
            relation=edge["relation"],
            to_id=target,
            to_label=graph.nodes[target]["label"],
            explanation=edge["explanation"],
            evidence_source_id=evidence_id,
            evidence_source_label=evidence_label,
        )
        record.hops.append(hop)
        return hop

    # First-level hops: all direct relationships from the compound.
    for _, target in graph.out_edges(compound_id):
        hop = add_hop(compound_id, target)
        # Follow interaction edges one level deeper to capture adverse events
        # and regulatory references linked to the interaction target.
        if hop.relation == "has_known_interaction":
            for _, target2 in graph.out_edges(target):
                inner_hop = add_hop(target, target2)
                # Follow adverse event documentation edges one level further.
                if inner_hop.relation == "documented_in":
                    pass  # leaf node reached; stop traversal here
                elif inner_hop.relation == "may_precipitate":
                    for _, target3 in graph.out_edges(target2):
                        add_hop(target2, target3)

    return record


# ── Output helpers ───────────────────────────────────────────────────────────

def print_retrieval_record(record: RetrievalRecord) -> None:
    console.print(
        "\n[dim]Graph-grounded retrieval: each row below is a verified relationship edge "
        "with its regulatory evidence source. The LLM answer is grounded only in these "
        "confirmed facts, not in free-text similarity scores.[/dim]"
    )
    table = Table(title=f"Retrieval Record for '{record.compound_id}'", show_lines=True)
    table.add_column("Hop", width=4, justify="right")
    table.add_column("From")
    table.add_column("Relation")
    table.add_column("To")
    table.add_column("Explanation")
    table.add_column("Evidence Source")

    for i, hop in enumerate(record.hops, start=1):
        table.add_row(
            str(i),
            hop.from_label,
            hop.relation,
            hop.to_label,
            hop.explanation,
            hop.evidence_source_label,
        )
    console.print(table)


# ── Answer stage ─────────────────────────────────────────────────────────────

def answer_with_openai(query: str, context: str) -> str:
    model = os.getenv("DEFAULT_OPENAI_MODEL", "gpt-4.1-mini")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [{"type": "input_text", "text": (
                    "You are a pharmaceutical safety assistant. Answer strictly from the "
                    "provided graph-grounded retrieval record. Each fact in the record is a "
                    "verified relationship edge with a regulatory evidence source. "
                    "Do not introduce information not present in the retrieval record."
                )}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": f"Question: {query}\n\nRetrieval record:\n{context}"}],
            },
        ],
    )
    return response.output_text


# The local fallback shows which safety-relevant hops were retrieved without
# needing an API call, making the retrieval logic inspectable in isolation.
def answer_with_local_logic(record: RetrievalRecord, query: str) -> str:
    approved_for = [h.to_label for h in record.hops if h.relation == "approved_for"]
    contraindications = [h.to_label for h in record.hops if h.relation == "contraindicated_with"]
    interactions = [h.to_label for h in record.hops if h.relation == "has_known_interaction"]
    adverse_events = [h.to_label for h in record.hops if h.relation == "may_precipitate"]
    evidence_sources = list({h.evidence_source_label for h in record.hops if h.evidence_source_label})

    parts = [f"Local fallback answer for: '{query}'"]
    if approved_for:
        parts.append(f"Approved for: {', '.join(approved_for)}.")
    if contraindications:
        parts.append(f"Contraindicated with: {', '.join(contraindications)}.")
    if interactions:
        parts.append(f"Known interactions: {', '.join(interactions)}.")
    if adverse_events:
        parts.append(f"Adverse events in retrieval path: {', '.join(adverse_events)}.")
    if evidence_sources:
        parts.append(f"Regulatory evidence sources: {'; '.join(evidence_sources)}.")
    return " ".join(parts)


def render_outcome_summary(query: str, record: RetrievalRecord, answer_label: str) -> str:
    answer_mode = "OpenAI synthesis" if "OpenAI" in answer_label else "local fallback synthesis"
    interaction_count = sum(1 for hop in record.hops if hop.relation == "has_known_interaction")
    evidence_count = len({hop.evidence_source_label for hop in record.hops if hop.evidence_source_label})
    return (
        f"The query '{query}' produced a graph-grounded retrieval record with {len(record.hops)} verified hop(s), including "
        f"{interaction_count} interaction hop(s) and {evidence_count} distinct evidence source(s); the final answer was produced with {answer_mode}."
    )


def render_learning_summary(record: RetrievalRecord) -> str:
    relations = sorted({hop.relation for hop in record.hops})
    return (
        "Graph-grounded retrieval makes the retrieval layer auditable because each returned fact is an explicit relationship edge with evidence, not just a similar passage. "
        f"Here the record exposed relation types such as {', '.join(relations)}, which keeps the safety answer tied to inspectable source-backed hops."
    )


def build_pattern_artifact(
    query: str,
    record: RetrievalRecord,
    context: str,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    hop_rows = [
        [
            index,
            hop.from_label,
            hop.relation,
            hop.to_label,
            hop.explanation,
            hop.evidence_source_label,
        ]
        for index, hop in enumerate(record.hops, start=1)
    ]
    return PatternArtifact(
        pattern_id="graph-grounded-retrieval",
        pattern_title="Graph-Grounded Retrieval",
        stage_id=1,
        stage_title="Knowledge Foundation",
        source_pattern_path="patterns/01-knowledge-foundation/05-graph-grounded-retrieval/",
        example_entrypoint="example.py",
        summary="Retrieval traverses verified relationship hops with evidence sources, producing an auditable record before the answer stage.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Each retrieval record row is a verified graph edge with a regulatory evidence source rather than a free-text similarity match.",
            },
            {
                "type": "table",
                "title": f"Retrieval Record for '{record.compound_id}'",
                "columns": ["Hop", "From", "Relation", "To", "Explanation", "Evidence Source"],
                "rows": hop_rows,
            },
            {
                "type": "text",
                "title": "Graph-Grounded Retrieval Context",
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


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> int:
    load_dotenv()
    args = parse_args()

    graph = load_drug_graph()
    record = graph_grounded_retrieve(graph, args.compound)

    console.print(f"[bold]Query:[/bold] {args.query}")
    print_retrieval_record(record)

    context = record.to_context_text()
    console.print(
        "\n[dim]Answer stage: the LLM (or local fallback) is given only the "
        "graph-grounded retrieval record above as its context.[/dim]"
    )

    has_openai_key = bool(os.getenv("OPENAI_API_KEY"))
    answer_label = "Grounded answer (local fallback, graph-grounded context):"
    if has_openai_key:
        try:
            answer = answer_with_openai(args.query, context)
            answer_label = "Grounded answer (OpenAI, graph-grounded context):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, using local fallback:[/bold yellow] {exc}")
            answer = answer_with_local_logic(record, args.query)
    else:
        console.print("\n[bold yellow]OPENAI_API_KEY not set — using local fallback logic.[/bold yellow]")
        answer = answer_with_local_logic(record, args.query)

    if answer_label.startswith("Grounded answer (local fallback"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(args.query, record, answer_label)
    learning_summary = render_learning_summary(record)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        args.query,
        record,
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
