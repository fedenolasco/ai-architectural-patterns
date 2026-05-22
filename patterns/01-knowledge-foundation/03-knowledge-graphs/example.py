"""Knowledge graphs example.

This script demonstrates a minimal knowledge graph flow for the pattern
library. It loads a small enterprise graph, traverses an explicit relationship
path, and uses that path as grounded context for the final answer.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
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

# These initial values keep the learning surface small and deterministic: the
# graph stays local, the default query is explicitly relationship-dependent, and
# the data file keeps the graph definition outside the code.
DEFAULT_QUERY = "Which vendor should handle the repeated vibration alert for turbine T-100, and where is the work order recorded?"
DEFAULT_TURBINE_ID = "turbine-t100"
DATA_FILE = Path(__file__).with_name("data") / "demo_graph.json"
console = Console()


# The traversal result keeps the key business answer plus the exact path used to
# derive it so readers can inspect the connected reasoning basis directly.
@dataclass(frozen=True)
class TraversalResult:
    turbine_id: str
    alert_id: str
    policy_id: str
    work_order_id: str
    system_id: str
    vendor_id: str
    path: list[tuple[str, str, str]]


# The CLI stays intentionally small: the canonical question plus an optional
# asset identifier for experimentation and tests.
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default=DEFAULT_QUERY, help="Relationship-dependent question for the graph example.")
    parser.add_argument("--turbine-id", default=DEFAULT_TURBINE_ID, help="Graph node id of the turbine to traverse from.")
    return parser.parse_args()


# The graph definition is stored in JSON so users can inspect the entity and
# relationship model without reading traversal code first.
def load_graph_data() -> dict:
    with DATA_FILE.open("r", encoding="utf-8") as handle:
        return json.load(handle)


# Building the graph keeps node and edge metadata explicit so the downstream
# traversal can remain small and readable.
def build_demo_graph() -> nx.DiGraph:
    graph = nx.DiGraph()
    data = load_graph_data()

    for node in data["nodes"]:
        graph.add_node(node["id"], **node)

    for edge in data["edges"]:
        graph.add_edge(edge["source"], edge["target"], **edge)

    return graph


# This helper keeps the deterministic traversal rule visible: move from a node
# along one named relationship and require that exactly one next hop exists.
def next_node_by_relation(graph: nx.DiGraph, node_id: str, relation: str) -> str:
    matches = [target for _, target, data in graph.out_edges(node_id, data=True) if data.get("relation") == relation]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one '{relation}' edge from '{node_id}', found {len(matches)}.")
    return matches[0]


# This is the core pattern stage: traverse the connected entities in order so
# the answer comes from explicit relationship structure rather than text ranking.
def traverse_alert_response(graph: nx.DiGraph, turbine_id: str) -> TraversalResult:
    alert_id = next_node_by_relation(graph, turbine_id, "has_alert")
    policy_id = next_node_by_relation(graph, alert_id, "governed_by")
    work_order_id = next_node_by_relation(graph, policy_id, "requires_work_order")
    system_id = next_node_by_relation(graph, work_order_id, "recorded_in")
    vendor_id = next_node_by_relation(graph, work_order_id, "assigned_to")

    return TraversalResult(
        turbine_id=turbine_id,
        alert_id=alert_id,
        policy_id=policy_id,
        work_order_id=work_order_id,
        system_id=system_id,
        vendor_id=vendor_id,
        path=[
            (turbine_id, "has_alert", alert_id),
            (alert_id, "governed_by", policy_id),
            (policy_id, "requires_work_order", work_order_id),
            (work_order_id, "recorded_in", system_id),
            (work_order_id, "assigned_to", vendor_id),
        ],
    )


# The graph answer becomes inspectable when the path is flattened into explicit
# context with node labels and edge explanations.
def format_graph_context(graph: nx.DiGraph, traversal: TraversalResult) -> str:
    lines = []
    for source, relation, target in traversal.path:
        edge_data = graph.edges[source, target]
        lines.append(
            f"{graph.nodes[source]['label']} --{relation}--> {graph.nodes[target]['label']}\n"
            f"Explanation: {edge_data['explanation']}"
        )
    return "\n\n".join(lines)


# The path table keeps the traversal observable so users can see the exact graph
# chain that grounds the final answer.
def print_graph_path(graph: nx.DiGraph, traversal: TraversalResult) -> None:
    console.print(
        "[dim]Note: this example uses explicit entities and relationships in a local graph. "
        "The lesson is deterministic traversal over connected business facts, not similarity ranking.[/dim]"
    )
    table = Table(title="Traversed Knowledge Graph Path")
    table.add_column("From")
    table.add_column("Relation")
    table.add_column("To")
    table.add_column("Why It Matters")

    for source, relation, target in traversal.path:
        table.add_row(
            graph.nodes[source]["label"],
            relation,
            graph.nodes[target]["label"],
            graph.edges[source, target]["explanation"],
        )

    console.print(table)


# The live-model path mirrors the graph-grounded answer flow: send the user
# question together with the exact traversed path, and require the answer to
# stay within that connected evidence.
def answer_with_openai(query: str, context: str) -> str:
    model = os.getenv("DEFAULT_OPENAI_MODEL", "gpt-4.1-mini")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            "Answer strictly from the provided graph traversal context. If the context "
                            "is insufficient, say so explicitly."
                        ),
                    }
                ],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": f"Question: {query}\n\nTraversed graph context:\n{context}",
                    }
                ],
            },
        ],
    )
    return response.output_text


# The local fallback keeps the example runnable without secrets and makes the
# deterministic graph answer available to tests.
def answer_with_local_logic(graph: nx.DiGraph, traversal: TraversalResult, query: str) -> str:
    vendor_label = graph.nodes[traversal.vendor_id]["label"]
    system_label = graph.nodes[traversal.system_id]["label"]
    work_order_label = graph.nodes[traversal.work_order_id]["label"]
    return (
        f"Local fallback answer for '{query}': {vendor_label} should handle the repeated vibration alert. "
        f"The graph shows that {work_order_label} is required by policy for the alert and is recorded in {system_label}."
    )


def render_outcome_summary(
    graph: nx.DiGraph,
    query: str,
    traversal: TraversalResult,
    answer_label: str,
) -> str:
    vendor_label = graph.nodes[traversal.vendor_id]["label"]
    system_label = graph.nodes[traversal.system_id]["label"]
    answer_mode = "OpenAI synthesis" if "OpenAI" in answer_label else "local fallback synthesis"
    return (
        f"The query '{query}' was grounded in a {len(traversal.path)}-hop graph path; it resolved to vendor {vendor_label} "
        f"and recording system {system_label}, and the final answer was produced with {answer_mode}."
    )


def render_learning_summary(graph: nx.DiGraph, traversal: TraversalResult) -> str:
    first_source, _, first_target = traversal.path[0]
    last_recording_source, _, _ = traversal.path[3]
    return (
        "Knowledge graphs help when the answer depends on explicit connected business facts rather than passage similarity. "
        f"Here the traversal moved from {graph.nodes[first_source]['label']} to {graph.nodes[first_target]['label']} and onward to "
        f"{graph.nodes[last_recording_source]['label']}, making the vendor and recording-system answer auditable hop by hop."
    )


def build_pattern_artifact(
    graph: nx.DiGraph,
    query: str,
    traversal: TraversalResult,
    context: str,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    path_rows = [
        [
            graph.nodes[source]["label"],
            relation,
            graph.nodes[target]["label"],
            graph.edges[source, target]["explanation"],
        ]
        for source, relation, target in traversal.path
    ]
    return PatternArtifact(
        pattern_id="knowledge-graphs",
        pattern_title="Knowledge Graphs",
        stage_id=1,
        stage_title="Knowledge Foundation",
        source_pattern_path="patterns/01-knowledge-foundation/03-knowledge-graphs/",
        example_entrypoint="example.py",
        summary="A deterministic traversal follows explicit entity relationships to ground the answer in a connected path of business facts.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "The answer is grounded in an explicit graph path that connects the turbine alert to policy, work order, recording system, and assigned vendor.",
            },
            {
                "type": "table",
                "title": "Traversed Knowledge Graph Path",
                "columns": ["From", "Relation", "To", "Why It Matters"],
                "rows": path_rows,
            },
            {
                "type": "text",
                "title": "Graph Context Preview",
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


# The main function walks the pattern in order: load the graph, traverse the
# relationship path, inspect the connected evidence, then answer from that path.
def main() -> int:
    load_dotenv()
    args = parse_args()

    graph = build_demo_graph()
    traversal = traverse_alert_response(graph, args.turbine_id)
    context = format_graph_context(graph, traversal)

    console.print(f"[bold]Query:[/bold] {args.query}")
    print_graph_path(graph, traversal)
    console.print(
        "\n[dim]Answer stage: the question is sent together with the traversed graph path above. "
        "That path was built by following explicit entity relationships rather than ranking text passages.[/dim]"
    )

    has_openai_key = bool(os.getenv("OPENAI_API_KEY"))
    answer_label = "Grounded answer (local fallback, using the traversed graph path):"
    if has_openai_key:
        try:
            answer = answer_with_openai(args.query, context)
            answer_label = "Grounded answer (OpenAI, using the traversed graph path):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, falling back to local logic:[/bold yellow] {exc}")
            answer = answer_with_local_logic(graph, traversal, args.query)
    else:
        console.print(
            "\n[bold yellow]OPENAI_API_KEY is not set in this process, so the example is using local fallback logic.[/bold yellow]"
        )
        answer = answer_with_local_logic(graph, traversal, args.query)

    if answer_label.startswith("Grounded answer (local fallback"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(graph, args.query, traversal, answer_label)
    learning_summary = render_learning_summary(graph, traversal)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        graph,
        args.query,
        traversal,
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