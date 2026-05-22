"""Semantic enrichment example.

This script demonstrates a minimal enrichment flow for the pattern library. It
compares retrieval over raw source text with retrieval over enriched business
meaning, then uses the enriched top matches for grounded answer generation.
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

from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.table import Table

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_architectural_patterns.artifact_export import PatternArtifact, export_pattern_artifact

# These initial values keep the teaching surface visible: the embedding size is
# small and deterministic, the default query uses business language rather than
# source-system jargon, and the data file keeps the example corpus outside code.
EMBEDDING_DIMENSIONS = 64
DEFAULT_QUERY = "Which system is the system of record for maintenance work orders?"
DATA_FILE = Path(__file__).with_name("data") / "demo_corpus.json"
console = Console()


# The chunk model keeps both the raw source phrasing and the enrichment payload
# visible so readers can see exactly what the enrichment step is adding.
@dataclass(frozen=True)
class SemanticChunk:
    chunk_id: str
    system: str
    raw_text: str
    business_concepts: list[str]
    synonyms: list[str]
    business_definition: str


# The CLI stays intentionally small so the comparison stays on the pattern
# itself: one query and one retrieval depth setting.
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default=DEFAULT_QUERY, help="Business-language question to test against the demo corpus.")
    parser.add_argument(
        "--top-k",
        type=int,
        default=2,
        help="How many chunks to include in the enriched grounded context.",
    )
    return parser.parse_args()


# The example uses a very small enterprise-shaped corpus so readers can inspect
# both the raw source wording and the added semantic fields.
def build_demo_corpus() -> list[SemanticChunk]:
    with DATA_FILE.open("r", encoding="utf-8") as handle:
        return [SemanticChunk(**item) for item in json.load(handle)]


# The tokenizer keeps the representation stage lightweight and explicit.
def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


# The local vector surrogate is intentionally simple and deterministic so the
# example can stay focused on enrichment rather than on live embedding services.
def embed_text(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    vector = [0.0] * dimensions
    for token in tokenize(text):
        digest = blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    return vector


# Cosine similarity is sufficient here because the lesson is not a better ranker;
# it is how enrichment changes what the ranker has available to compare.
def cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(left_item * right_item for left_item, right_item in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


# Raw retrieval shows what happens when we search only the original system text
# without adding canonical business meaning.
def raw_search_text(chunk: SemanticChunk) -> str:
    return chunk.raw_text


# Enriched retrieval appends the semantic payload that harmonizes acronyms and
# source-native wording into business language users are more likely to ask for.
def enriched_search_text(chunk: SemanticChunk) -> str:
    return " ".join(
        [
            chunk.raw_text,
            " ".join(chunk.business_concepts),
            " ".join(chunk.synonyms),
            chunk.business_definition,
        ]
    )


# The retrieval loop is shared so the comparison isolates the effect of the text
# representation rather than changing the ranking algorithm at the same time.
def retrieve_context(
    query: str,
    corpus: list[SemanticChunk],
    top_k: int,
    text_builder,
) -> list[tuple[SemanticChunk, float]]:
    query_embedding = embed_text(query)
    return sorted(
        ((chunk, cosine_similarity(query_embedding, embed_text(text_builder(chunk)))) for chunk in corpus),
        key=lambda item: item[1],
        reverse=True,
    )[:top_k]


# The grounded answer stage uses the enriched view because the pattern goal is
# to feed business meaning forward into later reasoning and synthesis.
def format_context(retrieved_chunks: list[tuple[SemanticChunk, float]]) -> str:
    return "\n\n".join(
        (
            f"[{chunk.chunk_id}] {chunk.system} (score={score:.3f})\n"
            f"Raw text: {chunk.raw_text}\n"
            f"Business concepts: {', '.join(chunk.business_concepts)}\n"
            f"Synonyms: {', '.join(chunk.synonyms)}\n"
            f"Business definition: {chunk.business_definition}"
        )
        for chunk, score in retrieved_chunks
    )


# The comparison table makes the pattern visible by showing how the same query
# behaves before and after semantic enrichment is added.
def print_retrieval_comparison(
    raw_retrieved_chunks: list[tuple[SemanticChunk, float]],
    enriched_retrieved_chunks: list[tuple[SemanticChunk, float]],
) -> None:
    console.print(
        "[dim]Note: these example embeddings are intentionally simple deterministic local vectors. "
        "The lesson here is how enrichment changes retrieval inputs, not how to build production embeddings.[/dim]"
    )
    table = Table(title="Raw vs Enriched Retrieval")
    table.add_column("Rank", justify="right")
    table.add_column("Raw Retrieval")
    table.add_column("Raw Score", justify="right")
    table.add_column("Enriched Retrieval")
    table.add_column("Enriched Score", justify="right")

    rows = max(len(raw_retrieved_chunks), len(enriched_retrieved_chunks))
    for index in range(rows):
        raw_chunk, raw_score = raw_retrieved_chunks[index]
        enriched_chunk, enriched_score = enriched_retrieved_chunks[index]
        table.add_row(
            str(index + 1),
            f"{raw_chunk.chunk_id} ({raw_chunk.system})",
            f"{raw_score:.3f}",
            f"{enriched_chunk.chunk_id} ({enriched_chunk.system})",
            f"{enriched_score:.3f}",
        )

    console.print(table)


# This second table keeps the enrichment payload visible so users can see the
# specific concepts and synonyms that changed the retrieval surface.
def print_enrichment_table(retrieved_chunks: list[tuple[SemanticChunk, float]]) -> None:
    table = Table(title="Top Enriched Matches")
    table.add_column("Chunk")
    table.add_column("Business Concepts")
    table.add_column("Synonyms")
    table.add_column("Definition")

    for chunk, _ in retrieved_chunks:
        table.add_row(
            chunk.chunk_id,
            ", ".join(chunk.business_concepts),
            ", ".join(chunk.synonyms),
            chunk.business_definition,
        )

    console.print(table)


# The live-model path mirrors the later RAG stage: use the query plus enriched
# retrieved context, then ask for an answer grounded only in that material.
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
                            "Answer strictly from the provided enriched retrieved context. If the context "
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
                        "text": f"Question: {query}\n\nEnriched retrieved context:\n{context}",
                    }
                ],
            },
        ],
    )
    return response.output_text


# The local fallback keeps the example runnable without secrets and makes the
# enriched top match explicit for deterministic tests.
def answer_with_local_logic(query: str, retrieved_chunks: list[tuple[SemanticChunk, float]]) -> str:
    if not retrieved_chunks:
        return "No enriched context was retrieved, so no grounded local answer is available."

    top_chunk, top_score = retrieved_chunks[0]
    return (
        f"Local fallback answer for '{query}': the enriched top match is {top_chunk.system} "
        f"(score={top_score:.3f}). Its business meaning says: {top_chunk.business_definition}"
    )


def render_outcome_summary(
    query: str,
    raw_retrieved_chunks: list[tuple[SemanticChunk, float]],
    enriched_retrieved_chunks: list[tuple[SemanticChunk, float]],
    answer_label: str,
) -> str:
    if not enriched_retrieved_chunks:
        return f"The query '{query}' did not retrieve enriched grounding context, so no grounded answer could be produced."

    raw_top = raw_retrieved_chunks[0][0].system if raw_retrieved_chunks else "no raw match"
    enriched_top, enriched_score = enriched_retrieved_chunks[0]
    answer_mode = "OpenAI synthesis" if "OpenAI" in answer_label else "local fallback synthesis"
    return (
        f"The query '{query}' ranked {raw_top} first on raw text, but enrichment ranked "
        f"{enriched_top.system} first at score={enriched_score:.3f}; the final answer was produced with {answer_mode}."
    )


def render_learning_summary(
    raw_retrieved_chunks: list[tuple[SemanticChunk, float]],
    enriched_retrieved_chunks: list[tuple[SemanticChunk, float]],
) -> str:
    if not enriched_retrieved_chunks:
        return (
            "Semantic enrichment only helps when enriched business concepts can still retrieve usable grounding context."
        )

    raw_top_id = raw_retrieved_chunks[0][0].chunk_id if raw_retrieved_chunks else "none"
    enriched_top = enriched_retrieved_chunks[0][0]
    if raw_top_id != enriched_top.chunk_id:
        shift_text = f"the top match changed from {raw_top_id} to {enriched_top.chunk_id}"
    else:
        shift_text = f"the top match stayed on {enriched_top.chunk_id} but with enriched business meaning attached"

    return (
        "Semantic enrichment improves retrieval when users ask in business language rather than source-native wording. "
        f"Here {shift_text}, which shows that concepts, synonyms, and business definitions can change what the same ranker sees as relevant."
    )


def build_pattern_artifact(
    query: str,
    raw_retrieved_chunks: list[tuple[SemanticChunk, float]],
    enriched_retrieved_chunks: list[tuple[SemanticChunk, float]],
    context: str,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    comparison_rows = []
    rows = max(len(raw_retrieved_chunks), len(enriched_retrieved_chunks))
    for index in range(rows):
        raw_chunk, raw_score = raw_retrieved_chunks[index]
        enriched_chunk, enriched_score = enriched_retrieved_chunks[index]
        comparison_rows.append([
            index + 1,
            f"{raw_chunk.chunk_id} ({raw_chunk.system})",
            f"{raw_score:.3f}",
            f"{enriched_chunk.chunk_id} ({enriched_chunk.system})",
            f"{enriched_score:.3f}",
        ])

    enrichment_rows = [
        [
            chunk.chunk_id,
            ", ".join(chunk.business_concepts),
            ", ".join(chunk.synonyms),
            chunk.business_definition,
        ]
        for chunk, _ in enriched_retrieved_chunks
    ]

    return PatternArtifact(
        pattern_id="semantic-enrichment",
        pattern_title="Semantic Enrichment",
        stage_id=1,
        stage_title="Knowledge Foundation",
        source_pattern_path="patterns/01-knowledge-foundation/02-semantic-enrichment/",
        example_entrypoint="example.py",
        summary="Raw system text is augmented with business concepts, synonyms, and definitions so retrieval better matches business-language questions.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "The same ranker is run twice: once on raw source text and once on enriched business meaning, making the effect of semantic enrichment visible.",
            },
            {
                "type": "table",
                "title": "Raw vs Enriched Retrieval",
                "columns": ["Rank", "Raw Retrieval", "Raw Score", "Enriched Retrieval", "Enriched Score"],
                "rows": comparison_rows,
            },
            {
                "type": "table",
                "title": "Top Enriched Matches",
                "columns": ["Chunk", "Business Concepts", "Synonyms", "Definition"],
                "rows": enrichment_rows,
            },
            {
                "type": "text",
                "title": "Enriched Context Preview",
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


# The main function walks the learner through the pattern in order: compare raw
# retrieval to enriched retrieval, inspect what enrichment added, then answer
# from the enriched top matches.
def main() -> int:
    load_dotenv()
    args = parse_args()

    corpus = build_demo_corpus()
    top_k = max(1, args.top_k)
    raw_retrieved_chunks = retrieve_context(args.query, corpus, top_k, raw_search_text)
    enriched_retrieved_chunks = retrieve_context(args.query, corpus, top_k, enriched_search_text)
    context = format_context(enriched_retrieved_chunks)

    console.print(f"[bold]Query:[/bold] {args.query}")
    print_retrieval_comparison(raw_retrieved_chunks, enriched_retrieved_chunks)
    print_enrichment_table(enriched_retrieved_chunks)
    console.print(
        "\n[dim]Answer stage: the question is sent together with the enriched top matches above. "
        "Those matches were selected after adding canonical concepts, synonyms, and business definitions to the raw source text.[/dim]"
    )

    has_openai_key = bool(os.getenv("OPENAI_API_KEY"))

    answer_label = "Grounded answer (local fallback, using the enriched top matches):"
    if has_openai_key:
        try:
            answer = answer_with_openai(args.query, context)
            answer_label = "Grounded answer (OpenAI, using the enriched top matches):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, falling back to local logic:[/bold yellow] {exc}")
            answer = answer_with_local_logic(args.query, enriched_retrieved_chunks)
    else:
        console.print(
            "\n[bold yellow]OPENAI_API_KEY is not set in this process, so the example is using local fallback logic.[/bold yellow]"
        )
        answer = answer_with_local_logic(args.query, enriched_retrieved_chunks)

    if answer_label.startswith("Grounded answer (local fallback"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(args.query, raw_retrieved_chunks, enriched_retrieved_chunks, answer_label)
    learning_summary = render_learning_summary(raw_retrieved_chunks, enriched_retrieved_chunks)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        args.query,
        raw_retrieved_chunks,
        enriched_retrieved_chunks,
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