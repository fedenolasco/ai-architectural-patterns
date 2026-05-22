"""Hybrid context architecture example.

This script demonstrates a minimal hybrid context assembly flow for the pattern
library. It compares vector-only retrieval, graph-only traversal, and a hybrid
path that combines both, using a financial services loan risk scenario.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import dataclass
from hashlib import blake2b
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

# These initial values frame the learning environment: the embedding size is
# small and deterministic, the default query requires both semantic policy
# evidence and structured relationship facts, and data files keep the corpus
# and graph outside the code.
EMBEDDING_DIMENSIONS = 64
DEFAULT_QUERY = "What is the credit risk exposure for applicant A-200 and which policy governs high-risk loan approvals?"
DEFAULT_APPLICANT_ID = "applicant-a200"
POLICY_FILE = Path(__file__).with_name("data") / "policy_corpus.json"
GRAPH_FILE = Path(__file__).with_name("data") / "entity_graph.json"
console = Console()


# The policy chunk model keeps the unstructured retrieval surface explicit so
# readers can see what the vector path is ranking.
@dataclass(frozen=True)
class PolicyChunk:
    chunk_id: str
    source: str
    text: str


# The CLI stays small: one query and one applicant identifier for experiments.
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--applicant-id", default=DEFAULT_APPLICANT_ID)
    parser.add_argument("--top-k", type=int, default=2)
    return parser.parse_args()


# ── Vector retrieval helpers ─────────────────────────────────────────────────

# The local vector surrogate is intentionally deterministic so the pattern
# comparison stays reproducible without a live embedding API.
def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def embed_text(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    vector = [0.0] * dimensions
    for token in tokenize(text):
        digest = blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    return vector


def cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(l * r for l, r in zip(left, right))
    left_norm = math.sqrt(sum(v * v for v in left))
    right_norm = math.sqrt(sum(v * v for v in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def load_policy_corpus() -> list[PolicyChunk]:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return [PolicyChunk(**item) for item in json.load(handle)]


# The vector path retrieves the most semantically similar policy passages.
# It cannot tell you who specifically is assigned to applicant A-200 because
# that fact lives in structured entity relationships, not in document text.
def vector_retrieve(query: str, corpus: list[PolicyChunk], top_k: int) -> list[tuple[PolicyChunk, float]]:
    query_vec = embed_text(query)
    return sorted(
        ((chunk, cosine_similarity(query_vec, embed_text(chunk.text))) for chunk in corpus),
        key=lambda item: item[1],
        reverse=True,
    )[:top_k]


# ── Graph traversal helpers ──────────────────────────────────────────────────

def load_entity_graph() -> nx.DiGraph:
    with GRAPH_FILE.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    graph = nx.DiGraph()
    for node in data["nodes"]:
        graph.add_node(node["id"], **node)
    for edge in data["edges"]:
        graph.add_edge(edge["source"], edge["target"], **edge)
    return graph


# The graph path traverses the applicant's risk relationships to find who must
# approve and where the case is escalated. It cannot surface the policy text
# that explains *why* this approval chain exists.
def graph_traverse(graph: nx.DiGraph, applicant_id: str) -> list[tuple[str, str, str]]:
    path = []
    for _, target, edge_data in graph.out_edges(applicant_id, data=True):
        path.append((applicant_id, edge_data["relation"], target))
        for _, target2, edge_data2 in graph.out_edges(target, data=True):
            path.append((target, edge_data2["relation"], target2))
    return path


# ── Context assembly ─────────────────────────────────────────────────────────

# The hybrid assembler is the core pattern step: merge policy evidence from
# the vector path with relationship facts from the graph path into one
# grounding context. Neither path alone provides the full picture.
def assemble_hybrid_context(
    graph: nx.DiGraph,
    vector_results: list[tuple[PolicyChunk, float]],
    graph_path: list[tuple[str, str, str]],
) -> str:
    sections = ["=== Policy Evidence (vector retrieval) ==="]
    for chunk, score in vector_results:
        sections.append(f"[{chunk.chunk_id}] {chunk.source} (score={score:.3f})\n{chunk.text}")

    sections.append("\n=== Applicant Risk Relationships (graph traversal) ===")
    for source, relation, target in graph_path:
        edge_data = graph.edges[source, target]
        sections.append(
            f"{graph.nodes[source]['label']} --{relation}--> {graph.nodes[target]['label']}\n"
            f"Explanation: {edge_data['explanation']}"
        )
    return "\n\n".join(sections)


# ── Output helpers ───────────────────────────────────────────────────────────

def print_comparison_tables(
    graph: nx.DiGraph,
    vector_results: list[tuple[PolicyChunk, float]],
    graph_path: list[tuple[str, str, str]],
) -> None:
    console.print(
        "[dim]Note: the vector path uses simple deterministic local vectors. "
        "The lesson is context assembly strategy, not production embedding or graph platform choice.[/dim]"
    )

    # Vector retrieval table shows what semantic similarity alone provides.
    vtable = Table(title="Vector Path: Top Policy Matches")
    vtable.add_column("Chunk")
    vtable.add_column("Source")
    vtable.add_column("Score", justify="right")
    vtable.add_column("Excerpt")
    for chunk, score in vector_results:
        vtable.add_row(chunk.chunk_id, chunk.source, f"{score:.3f}", chunk.text[:120] + "…")
    console.print(vtable)

    # Graph traversal table shows what relationship structure alone provides.
    gtable = Table(title="Graph Path: Applicant Risk Relationships")
    gtable.add_column("From")
    gtable.add_column("Relation")
    gtable.add_column("To")
    gtable.add_column("Why It Matters")
    for source, relation, target in graph_path:
        gtable.add_row(
            graph.nodes[source]["label"],
            relation,
            graph.nodes[target]["label"],
            graph.edges[source, target]["explanation"],
        )
    console.print(gtable)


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
                    "Answer strictly from the provided hybrid context which combines policy evidence "
                    "and entity relationship facts. If the context is insufficient, say so explicitly."
                )}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": f"Question: {query}\n\nHybrid context:\n{context}"}],
            },
        ],
    )
    return response.output_text


# The local fallback makes the hybrid advantage visible without an API key:
# it surfaces facts from both the policy and the graph paths together.
def answer_with_local_logic(
    graph: nx.DiGraph,
    vector_results: list[tuple[PolicyChunk, float]],
    graph_path: list[tuple[str, str, str]],
    query: str,
) -> str:
    top_policy = vector_results[0][0] if vector_results else None
    approvers = [
        graph.nodes[target]["label"]
        for _, relation, target in graph_path
        if relation in ("assigned_to_officer", "requires_risk_director")
    ]
    committee = next(
        (graph.nodes[target]["label"] for _, relation, target in graph_path if relation == "escalated_to_committee"),
        None,
    )
    policy_note = f"Policy source: {top_policy.source}." if top_policy else ""
    approver_note = f"Required approvers: {', '.join(approvers)}." if approvers else ""
    committee_note = f"Escalated to: {committee}." if committee else ""
    return (f"Local fallback answer for '{query}': {policy_note} {approver_note} {committee_note}").strip()


def render_outcome_summary(
    graph: nx.DiGraph,
    query: str,
    vector_results: list[tuple[PolicyChunk, float]],
    graph_path: list[tuple[str, str, str]],
    answer_label: str,
) -> str:
    top_policy = vector_results[0][0].source if vector_results else "no policy source"
    approvers = [
        graph.nodes[target]["label"]
        for _, relation, target in graph_path
        if relation in ("assigned_to_officer", "requires_risk_director")
    ]
    answer_mode = "OpenAI synthesis" if "OpenAI" in answer_label else "local fallback synthesis"
    approver_text = ", ".join(approvers) if approvers else "no approvers found"
    return (
        f"The query '{query}' combined policy evidence from {top_policy} with {len(graph_path)} graph relationship hop(s); "
        f"the hybrid answer identified {approver_text} and was produced with {answer_mode}."
    )


def render_learning_summary(
    vector_results: list[tuple[PolicyChunk, float]],
    graph_path: list[tuple[str, str, str]],
) -> str:
    top_policy = vector_results[0][0].chunk_id if vector_results else "no-policy"
    relation_set = sorted({relation for _, relation, _ in graph_path})
    return (
        "Hybrid context architecture matters when no single retrieval mode carries the whole answer. "
        f"Here vector retrieval surfaced {top_policy}, while graph traversal contributed relationships such as {', '.join(relation_set)}, "
        "so the final context could explain both governing policy and applicant-specific approval structure."
    )


def build_pattern_artifact(
    graph: nx.DiGraph,
    query: str,
    vector_results: list[tuple[PolicyChunk, float]],
    graph_path: list[tuple[str, str, str]],
    hybrid_context: str,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    vector_rows = [
        [chunk.chunk_id, chunk.source, f"{score:.3f}", chunk.text[:120] + ("..." if len(chunk.text) > 120 else "")]
        for chunk, score in vector_results
    ]
    graph_rows = [
        [
            graph.nodes[source]["label"],
            relation,
            graph.nodes[target]["label"],
            graph.edges[source, target]["explanation"],
        ]
        for source, relation, target in graph_path
    ]
    return PatternArtifact(
        pattern_id="hybrid-context-architecture",
        pattern_title="Hybrid Context Architecture",
        stage_id=1,
        stage_title="Knowledge Foundation",
        source_pattern_path="patterns/01-knowledge-foundation/04-hybrid-context-architecture/",
        example_entrypoint="example.py",
        summary="Vector policy evidence and graph relationship facts are assembled together so the answer can explain both governing policy and applicant-specific risk structure.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Hybrid context combines semantic policy retrieval with explicit graph traversal so the answer is grounded in both unstructured and structured evidence.",
            },
            {
                "type": "table",
                "title": "Vector Path: Top Policy Matches",
                "columns": ["Chunk", "Source", "Score", "Excerpt"],
                "rows": vector_rows,
            },
            {
                "type": "table",
                "title": "Graph Path: Applicant Risk Relationships",
                "columns": ["From", "Relation", "To", "Why It Matters"],
                "rows": graph_rows,
            },
            {
                "type": "text",
                "title": "Hybrid Context Preview",
                "content": hybrid_context,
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

# The main function walks the pattern in order: run vector retrieval, run graph
# traversal, show both paths, assemble hybrid context, then answer from it.
def main() -> int:
    load_dotenv()
    args = parse_args()

    corpus = load_policy_corpus()
    graph = load_entity_graph()
    top_k = max(1, args.top_k)

    vector_results = vector_retrieve(args.query, corpus, top_k)
    graph_path = graph_traverse(graph, args.applicant_id)
    hybrid_context = assemble_hybrid_context(graph, vector_results, graph_path)

    console.print(f"[bold]Query:[/bold] {args.query}")
    print_comparison_tables(graph, vector_results, graph_path)
    console.print(
        "\n[dim]Answer stage: hybrid context combines the top policy passages from vector retrieval "
        "with the applicant risk relationships from graph traversal.[/dim]"
    )

    has_openai_key = bool(os.getenv("OPENAI_API_KEY"))
    answer_label = "Grounded answer (local fallback, hybrid context):"
    if has_openai_key:
        try:
            answer = answer_with_openai(args.query, hybrid_context)
            answer_label = "Grounded answer (OpenAI, hybrid context):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, falling back to local logic:[/bold yellow] {exc}")
            answer = answer_with_local_logic(graph, vector_results, graph_path, args.query)
    else:
        console.print(
            "\n[bold yellow]OPENAI_API_KEY is not set — using local fallback logic.[/bold yellow]"
        )
        answer = answer_with_local_logic(graph, vector_results, graph_path, args.query)

    if answer_label.startswith("Grounded answer (local fallback"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(graph, args.query, vector_results, graph_path, answer_label)
    learning_summary = render_learning_summary(vector_results, graph_path)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        graph,
        args.query,
        vector_results,
        graph_path,
        hybrid_context,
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
