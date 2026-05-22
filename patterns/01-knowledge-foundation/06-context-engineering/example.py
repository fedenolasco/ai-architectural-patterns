"""Context engineering pattern example.

This script shows that answer quality depends not only on retrieval but also on
how retrieved snippets, user-specific facts, and grounding instructions are
assembled before the model responds.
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

POLICY_FILE = Path(__file__).with_name("data") / "policy_corpus.json"
PROFILE_FILE = Path(__file__).with_name("data") / "employee_profiles.json"
DEFAULT_EMPLOYEE_ID = "employee-e104"
DEFAULT_QUERY = "Is employee E-104 eligible for paid parental leave and what approval is required?"
console = Console()


@dataclass(frozen=True)
class PolicyChunk:
    chunk_id: str
    title: str
    text: str
    employment_types: list[str]
    topics: list[str]


@dataclass(frozen=True)
class EmployeeProfile:
    employee_id: str
    name: str
    employment_type: str
    tenure_months: int
    department: str
    location: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--employee-id", default=DEFAULT_EMPLOYEE_ID)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--top-k", type=int, default=3)
    return parser.parse_args()


def load_policy_corpus() -> list[PolicyChunk]:
    with POLICY_FILE.open("r", encoding="utf-8") as handle:
        return [PolicyChunk(**item) for item in json.load(handle)]


def load_employee_profiles() -> dict[str, EmployeeProfile]:
    with PROFILE_FILE.open("r", encoding="utf-8") as handle:
        profiles = [EmployeeProfile(**item) for item in json.load(handle)]
    return {profile.employee_id: profile for profile in profiles}


# The ranker is intentionally simple and deterministic. The pattern focus is not
# advanced retrieval quality; it is how the final answer context is assembled.
def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def keyword_score(query: str, chunk: PolicyChunk) -> int:
    query_terms = tokenize(query)
    chunk_terms = tokenize(chunk.text) | tokenize(chunk.title) | set(chunk.topics)
    return len(query_terms & chunk_terms)


def rank_policy_chunks(query: str, corpus: list[PolicyChunk]) -> list[tuple[PolicyChunk, int]]:
    return sorted(
        ((chunk, keyword_score(query, chunk)) for chunk in corpus),
        key=lambda item: (item[1], item[0].chunk_id),
        reverse=True,
    )


# The naive path forwards the top retrieved snippets with almost no structure.
# This is exactly where conflicting or weakly related passages can contaminate
# the answer even if retrieval returned something broadly relevant.
def assemble_naive_context(query: str, ranked_chunks: list[tuple[PolicyChunk, int]], top_k: int) -> str:
    lines = [f"Question: {query}", "", "Retrieved policy snippets:"]
    for chunk, score in ranked_chunks[:top_k]:
        lines.append(f"- {chunk.title} (score={score}): {chunk.text}")
    return "\n".join(lines)


# The engineered path adds grounding controls: include the employee facts,
# filter out chunks that do not apply to the employee's employment type, and
# label the sections so the model can distinguish facts from policy evidence.
def assemble_engineered_context(
    query: str,
    employee: EmployeeProfile,
    ranked_chunks: list[tuple[PolicyChunk, int]],
    top_k: int,
) -> tuple[str, list[tuple[PolicyChunk, int]], list[tuple[PolicyChunk, int]]]:
    selected: list[tuple[PolicyChunk, int]] = []
    excluded: list[tuple[PolicyChunk, int]] = []

    for chunk, score in ranked_chunks:
        if employee.employment_type in chunk.employment_types:
            selected.append((chunk, score))
        else:
            excluded.append((chunk, score))
        if len(selected) >= top_k:
            break

    lines = [
        "Grounding rule: answer only from the employee facts and applicable policy evidence below.",
        f"Question: {query}",
        "",
        "=== Employee Facts ===",
        f"Employee ID: {employee.employee_id}",
        f"Name: {employee.name}",
        f"Employment type: {employee.employment_type}",
        f"Tenure months: {employee.tenure_months}",
        f"Department: {employee.department}",
        f"Location: {employee.location}",
        "",
        "=== Applicable Policy Evidence ===",
    ]
    for chunk, score in selected:
        lines.append(f"[{chunk.chunk_id}] {chunk.title} (score={score})")
        lines.append(chunk.text)
        lines.append("")

    lines.append("=== Excluded Because Not Applicable ===")
    for chunk, score in excluded[:top_k]:
        lines.append(f"[{chunk.chunk_id}] {chunk.title} (score={score})")

    return "\n".join(lines).strip(), selected, excluded


def print_context_comparison(
    ranked_chunks: list[tuple[PolicyChunk, int]],
    selected: list[tuple[PolicyChunk, int]],
    excluded: list[tuple[PolicyChunk, int]],
) -> None:
    console.print(
        "[dim]Note: retrieval is the same for both paths. The difference is how the final context is assembled before answering.[/dim]"
    )

    ranking_table = Table(title="Raw Ranked Policy Chunks")
    ranking_table.add_column("Chunk")
    ranking_table.add_column("Title")
    ranking_table.add_column("Score", justify="right")
    ranking_table.add_column("Employment Types")
    for chunk, score in ranked_chunks:
        ranking_table.add_row(chunk.chunk_id, chunk.title, str(score), ", ".join(chunk.employment_types))
    console.print(ranking_table)

    selected_table = Table(title="Engineered Context Selection")
    selected_table.add_column("Disposition")
    selected_table.add_column("Chunk")
    selected_table.add_column("Reason")
    for chunk, _ in selected:
        selected_table.add_row("included", chunk.chunk_id, "matches employee employment type")
    for chunk, _ in excluded:
        selected_table.add_row("excluded", chunk.chunk_id, "not applicable to this employee type")
    console.print(selected_table)


def answer_with_openai(query: str, context: str) -> str:
    model = os.getenv("DEFAULT_OPENAI_MODEL", "gpt-4.1-mini")
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [{"type": "input_text", "text": (
                    "Answer strictly from the engineered context. Use the employee facts and the applicable "
                    "policy evidence. Ignore excluded chunks. If the context is insufficient, say so."
                )}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": f"Question: {query}\n\nEngineered context:\n{context}"}],
            },
        ],
    )
    return response.output_text


# The fallback makes the pattern mechanically visible in tests: eligibility is
# derived only from the engineered, applicable policy set plus employee facts.
def answer_with_local_logic(
    employee: EmployeeProfile,
    selected_chunks: list[tuple[PolicyChunk, int]],
    query: str,
) -> str:
    selected_ids = {chunk.chunk_id for chunk, _ in selected_chunks}
    eligible = (
        employee.employment_type == "full_time"
        and employee.tenure_months >= 12
        and "parental-leave-full-time" in selected_ids
    )
    requires_manager_approval = "leave-approval-workflow" in selected_ids or "parental-leave-full-time" in selected_ids

    eligibility_text = "eligible" if eligible else "not eligible"
    approval_text = "direct manager approval and HR case logging are required" if requires_manager_approval else "approval requirements were not found"
    return (
        f"Local fallback answer for '{query}': employee {employee.employee_id} is {eligibility_text} for paid parental leave; "
        f"{approval_text}."
    )


def render_outcome_summary(
    employee: EmployeeProfile,
    selected: list[tuple[PolicyChunk, int]],
    excluded: list[tuple[PolicyChunk, int]],
    answer_label: str,
) -> str:
    selected_ids = [chunk.chunk_id for chunk, _ in selected]
    eligible = (
        employee.employment_type == "full_time"
        and employee.tenure_months >= 12
        and "parental-leave-full-time" in selected_ids
    )
    answer_mode = "OpenAI synthesis" if "OpenAI" in answer_label else "local fallback synthesis"
    eligibility_text = "eligible" if eligible else "not eligible"
    return (
        f"For {employee.name} ({employee.employee_id}), the engineered context kept {len(selected)} applicable chunk(s) and excluded {len(excluded)} non-applicable chunk(s); "
        f"the resulting grounded answer classified the employee as {eligibility_text} and was produced with {answer_mode}."
    )


def render_learning_summary(
    employee: EmployeeProfile,
    ranked_chunks: list[tuple[PolicyChunk, int]],
    selected: list[tuple[PolicyChunk, int]],
    excluded: list[tuple[PolicyChunk, int]],
) -> str:
    top_ranked = ranked_chunks[0][0].chunk_id if ranked_chunks else "none"
    excluded_ids = ", ".join(chunk.chunk_id for chunk, _ in excluded) if excluded else "none"
    return (
        "Context engineering changes answer quality even when retrieval stays fixed, because the final prompt determines which evidence is treated as applicable. "
        f"Here the raw ranking started with {top_ranked}, but the engineered context filtered policy to {employee.employment_type} evidence and excluded {excluded_ids}."
    )


def build_pattern_artifact(
    query: str,
    employee: EmployeeProfile,
    ranked_chunks: list[tuple[PolicyChunk, int]],
    selected: list[tuple[PolicyChunk, int]],
    excluded: list[tuple[PolicyChunk, int]],
    naive_context: str,
    engineered_context: str,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    ranked_rows = [
        [chunk.chunk_id, chunk.title, score, ", ".join(chunk.employment_types)]
        for chunk, score in ranked_chunks
    ]
    selection_rows = (
        [["included", chunk.chunk_id, "matches employee employment type"] for chunk, _ in selected]
        + [["excluded", chunk.chunk_id, "not applicable to this employee type"] for chunk, _ in excluded]
    )
    return PatternArtifact(
        pattern_id="context-engineering",
        pattern_title="Context Engineering",
        stage_id=1,
        stage_title="Knowledge Foundation",
        source_pattern_path="patterns/01-knowledge-foundation/06-context-engineering/",
        example_entrypoint="example.py",
        summary=f"Retrieved policy snippets are filtered and structured with employee facts so the answer uses applicable context for {employee.name}.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "Retrieval stays the same, but the final answer quality changes because the engineered context adds employee facts, applicability filtering, and grounding instructions.",
            },
            {
                "type": "table",
                "title": "Raw Ranked Policy Chunks",
                "columns": ["Chunk", "Title", "Score", "Employment Types"],
                "rows": ranked_rows,
            },
            {
                "type": "table",
                "title": "Engineered Context Selection",
                "columns": ["Disposition", "Chunk", "Reason"],
                "rows": selection_rows,
            },
            {
                "type": "text",
                "title": "Naive Context Preview",
                "content": naive_context,
            },
            {
                "type": "text",
                "title": "Engineered Context Preview",
                "content": engineered_context,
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

    corpus = load_policy_corpus()
    profiles = load_employee_profiles()
    employee = profiles[args.employee_id]
    top_k = max(1, args.top_k)

    ranked_chunks = rank_policy_chunks(args.query, corpus)
    naive_context = assemble_naive_context(args.query, ranked_chunks, top_k)
    engineered_context, selected, excluded = assemble_engineered_context(args.query, employee, ranked_chunks, top_k)

    console.print(f"[bold]Query:[/bold] {args.query}")
    console.print(f"[bold]Employee:[/bold] {employee.name} ({employee.employee_id})")
    print_context_comparison(ranked_chunks, selected, excluded)
    console.print("\n[bold]Naive context preview:[/bold]")
    console.print(naive_context)
    console.print("\n[bold]Engineered context preview:[/bold]")
    console.print(engineered_context)
    console.print(
        "\n[dim]Answer stage: only the engineered context should be used because it includes employee facts, "
        "applicable policy evidence, and explicit grounding controls.[/dim]"
    )

    answer_label = "Grounded answer (local fallback, engineered context):"
    if os.getenv("OPENAI_API_KEY"):
        try:
            answer = answer_with_openai(args.query, engineered_context)
            answer_label = "Grounded answer (OpenAI, engineered context):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, falling back to local logic:[/bold yellow] {exc}")
            answer = answer_with_local_logic(employee, selected, args.query)
    else:
        console.print("\n[bold yellow]OPENAI_API_KEY is not set — using local fallback logic.[/bold yellow]")
        answer = answer_with_local_logic(employee, selected, args.query)

    if answer_label.startswith("Grounded answer (local fallback"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(employee, selected, excluded, answer_label)
    learning_summary = render_learning_summary(employee, ranked_chunks, selected, excluded)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        args.query,
        employee,
        ranked_chunks,
        selected,
        excluded,
        naive_context,
        engineered_context,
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
