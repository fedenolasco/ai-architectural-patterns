"""Vector RAG baseline example.

This script demonstrates a minimal retrieval-augmented generation flow for the
pattern library. It retrieves context from a small in-memory corpus, defaults to
OpenAI-backed synthesis when an API key is available, and falls back to local
deterministic answer logic when it is not.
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

# These initial values frame the learning environment for the example: the
# embedding size keeps the local vector logic small, the default query gives the
# reader a ready-made retrieval question, the data path keeps the corpus outside
# the code, and the console handles observable output during each stage.
EMBEDDING_DIMENSIONS = 64
DEFAULT_QUERY = "Which system records maintenance work orders for turbines?"
DATA_FILE = Path(__file__).with_name("data") / "demo_corpus.json"
console = Console()


# The chunk model keeps retrieval inputs explicit so readers can see exactly
# what metadata and text the baseline pattern is ranking.
@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: str
    system: str
    text: str


# The CLI stays intentionally small: one query and one retrieval depth setting.
# The example now follows the repo default of one short canonical query, but the arguments 
# are still available for experimentation and testing.
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default=DEFAULT_QUERY, help="Question to retrieve against the demo corpus.")
    parser.add_argument(
        "--top-k",
        type=int,
        default=3,
        help="How many chunks to include in the retrieved context.",
    )
    return parser.parse_args()


# The first stage in learning the pattern is seeing the retrieval corpus
# clearly. The example loads a very small enterprise-shaped dataset so the user
# can inspect the source material without a vector store or extra setup.
def build_demo_corpus() -> list[DocumentChunk]:
    with DATA_FILE.open("r", encoding="utf-8") as handle:
        return [DocumentChunk(**item) for item in json.load(handle)]


# Before we can rank content, we need a simple representation of text. The
# tokenizer keeps that step visible and lightweight for learning purposes.
def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


# The next stage is turning text into a comparable numeric form. This local
# embedding surrogate is deliberately simple so readers can focus on the RAG
# flow without depending on remote embeddings or a vector database.
def embed_text(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    vector = [0.0] * dimensions
    for token in tokenize(text):
        digest = blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    return vector


# Once the query and chunks are in vector form, we need a ranking rule. Cosine
# similarity is the key retrieval idea here: measure closeness, then rank by it.
def cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(left_item * right_item for left_item, right_item in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


# This is the core pattern stage: encode the query, compare it against every
# chunk, and keep only the strongest matches. That is the baseline Vector RAG
# retrieval loop in its simplest form.
def retrieve_context(query: str, corpus: list[DocumentChunk], top_k: int) -> list[tuple[DocumentChunk, float]]:
    query_embedding = embed_text(query)
    return sorted(
        ((chunk, cosine_similarity(query_embedding, embed_text(chunk.text))) for chunk in corpus),
        key=lambda item: item[1],
        reverse=True,
    )[:top_k]


# After retrieval, the next learning step is context assembly. We flatten the
# top-ranked chunks into a prompt-ready string so the answer stage can stay
# grounded in visible evidence.
def format_context(retrieved_chunks: list[tuple[DocumentChunk, float]]) -> str:
    return "\n\n".join(
        f"[{chunk.chunk_id}] {chunk.system} (score={score:.3f})\n{chunk.text}"
        for chunk, score in retrieved_chunks
    )


# This preview helps learners see that the query and chunk text have been turned
# into numeric vectors before ranking. We only show the first few dimensions so
# the output stays readable.
def print_embedding_preview(query: str, retrieved_chunks: list[tuple[DocumentChunk, float]]) -> None:
    console.print(
        "[dim]Note: these example embeddings are intentionally simple deterministic local vectors, "
        "shown for learning purposes rather than as production model embeddings.[/dim]"
    )
    table = Table(title=f"Embedding Preview (First 5 of {EMBEDDING_DIMENSIONS} Dimensions)")
    table.add_column("Item")
    table.add_column("Total Dimensions", justify="right")
    table.add_column("Preview")

    query_preview = ", ".join(f"{value:.1f}" for value in embed_text(query)[:5])
    table.add_row("query", str(EMBEDDING_DIMENSIONS), query_preview)

    for chunk, _ in retrieved_chunks:
        chunk_preview = ", ".join(f"{value:.1f}" for value in embed_text(chunk.text)[:5])
        table.add_row(chunk.chunk_id, str(EMBEDDING_DIMENSIONS), chunk_preview)

    console.print(table)


# The table makes the retrieval stage observable. Seeing the ranked evidence is
# important because users can connect the final answer back to the source chunks.
def print_retrieval_table(retrieved_chunks: list[tuple[DocumentChunk, float]]) -> None:
    table = Table(title="Retrieved Context")
    table.add_column("Chunk")
    table.add_column("System")
    table.add_column("Score", justify="right")
    table.add_column("Excerpt")

    for chunk, score in retrieved_chunks:
        table.add_row(chunk.chunk_id, chunk.system, f"{score:.3f}", chunk.text)

    console.print(table)


# Once context is assembled, the live-model path shows the final RAG stage:
# grounded synthesis from retrieved evidence rather than answering from an empty
# prompt. This mirrors the production-facing flow in the smallest useful form.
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
                            "Answer strictly from the provided retrieved context. If the context "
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
                        "text": f"Question: {query}\n\nRetrieved context:\n{context}",
                    }
                ],
            },
        ],
    )
    return response.output_text


# The local fallback exists for two reasons: it keeps the example runnable when
# no API key is available, and it gives tests a deterministic answer path that
# still teaches how retrieval evidence is turned into a response.
def answer_with_local_logic(query: str, retrieved_chunks: list[tuple[DocumentChunk, float]]) -> str:
    if not retrieved_chunks:
        return "No matching context was retrieved, so no grounded local answer is available."

    top_chunk, top_score = retrieved_chunks[0]
    supporting_systems = ", ".join(chunk.system for chunk, _ in retrieved_chunks[1:]) or "none"
    return (
        f"Local fallback answer for '{query}': the strongest evidence comes from "
        f"{top_chunk.system} (score={top_score:.3f}), which states that {top_chunk.text.lower()} "
        f"Additional supporting systems in the retrieved context: {supporting_systems}."
    )


def render_outcome_summary(
    query: str,
    retrieved_chunks: list[tuple[DocumentChunk, float]],
    answer_label: str,
) -> str:
    if not retrieved_chunks:
        return f"The query '{query}' did not retrieve any grounding context, so the example could not produce a grounded answer."

    top_chunk, top_score = retrieved_chunks[0]
    answer_mode = "OpenAI synthesis" if "OpenAI" in answer_label else "local fallback synthesis"
    return (
        f"The query '{query}' retrieved {len(retrieved_chunks)} grounding chunk(s); "
        f"{top_chunk.system} ranked first at score={top_score:.3f}, and the final answer was produced with {answer_mode}."
    )


def render_learning_summary(retrieved_chunks: list[tuple[DocumentChunk, float]]) -> str:
    if not retrieved_chunks:
        return (
            "Vector RAG depends on retrieval before generation. When no relevant chunks are found, there is no reliable "
            "grounding for the answer stage."
        )

    top_chunk, top_score = retrieved_chunks[0]
    second_score = retrieved_chunks[1][1] if len(retrieved_chunks) > 1 else None
    if second_score is None:
        separation_text = "there was no second retrieved chunk to compare against"
    else:
        separation_text = f"the top score beat the next chunk by {top_score - second_score:.3f}"

    return (
        "Baseline Vector RAG works well for single-hop document questions because the answer can be grounded in the "
        f"highest-ranked passage. Here {top_chunk.system} won the ranking and {separation_text}, which makes the "
        "retrieval decision inspectable but also shows that answer quality still depends on similarity ranking alone."
    )


def build_pattern_artifact(
    query: str,
    retrieved_chunks: list[tuple[DocumentChunk, float]],
    context: str,
    answer_label: str,
    answer_text: str,
    outcome_summary: str,
    learning_summary: str,
) -> PatternArtifact:
    preview_rows = []
    query_preview = ", ".join(f"{value:.1f}" for value in embed_text(query)[:5])
    preview_rows.append(["query", EMBEDDING_DIMENSIONS, query_preview])
    for chunk, _ in retrieved_chunks:
        chunk_preview = ", ".join(f"{value:.1f}" for value in embed_text(chunk.text)[:5])
        preview_rows.append([chunk.chunk_id, EMBEDDING_DIMENSIONS, chunk_preview])

    retrieved_rows = [
        [chunk.chunk_id, chunk.system, f"{score:.3f}", chunk.text]
        for chunk, score in retrieved_chunks
    ]

    return PatternArtifact(
        pattern_id="vector-rag-baseline",
        pattern_title="Vector RAG (Baseline)",
        stage_id=1,
        stage_title="Knowledge Foundation",
        source_pattern_path="patterns/01-knowledge-foundation/01-vector-rag-baseline/",
        example_entrypoint="example.py",
        summary="Embedding similarity retrieves the top matching chunks from a small enterprise corpus before grounded answer generation.",
        query=query,
        sections=[
            {
                "type": "callout",
                "title": "What this artifact shows",
                "content": "The query and chunk text are turned into deterministic local vectors, ranked by cosine similarity, and then assembled into a grounded answer context.",
            },
            {
                "type": "table",
                "title": f"Embedding Preview (First 5 of {EMBEDDING_DIMENSIONS} Dimensions)",
                "columns": ["Item", "Total Dimensions", "Preview"],
                "rows": preview_rows,
            },
            {
                "type": "table",
                "title": "Retrieved Context",
                "columns": ["Chunk", "System", "Score", "Excerpt"],
                "rows": retrieved_rows,
            },
            {
                "type": "text",
                "title": "Retrieved Context Preview",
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


# The main function walks through the full learning sequence of the pattern:
# load configuration, retrieve evidence, inspect the ranked context, then choose
# a synthesis path. That progression is the simplest complete Vector RAG story.
def main() -> int:
    load_dotenv()
    args = parse_args()

    corpus = build_demo_corpus()
    retrieved_chunks = retrieve_context(args.query, corpus, max(1, args.top_k))
    context = format_context(retrieved_chunks)

    console.print(f"[bold]Query:[/bold] {args.query}")
    print_embedding_preview(args.query, retrieved_chunks)
    print_retrieval_table(retrieved_chunks)
    console.print(
        "\n[dim]Answer stage: the question is sent together with the top-ranked retrieved chunks above. "
        "Those chunks were selected by comparing the query vector against each chunk vector and keeping the best matches.[/dim]"
    )

    # After retrieval is visible, the final stage is answer generation. The
    # canonical path is OpenAI-backed synthesis, while the retained local
    # fallback keeps the example runnable without secrets and keeps tests simple.
    has_openai_key = bool(os.getenv("OPENAI_API_KEY"))

    answer_label = "Grounded answer (local fallback, using the retrieved top matches):"
    if has_openai_key:
        try:
            answer = answer_with_openai(args.query, context)
            answer_label = "Grounded answer (OpenAI, using the retrieved top matches):"
            console.print(f"\n[bold]{answer_label}[/bold]")
            console.print(answer)
        except Exception as exc:
            console.print(f"\n[bold yellow]OpenAI call failed, falling back to local logic:[/bold yellow] {exc}")
            answer = answer_with_local_logic(args.query, retrieved_chunks)
    else:
        console.print(
            "\n[bold yellow]OPENAI_API_KEY is not set in this process, so the example is using local fallback logic.[/bold yellow]"
        )
        answer = answer_with_local_logic(args.query, retrieved_chunks)

    if answer_label.startswith("Grounded answer (local fallback"):
        console.print(f"\n[bold]{answer_label}[/bold]")
        console.print(answer)

    outcome_summary = render_outcome_summary(args.query, retrieved_chunks, answer_label)
    learning_summary = render_learning_summary(retrieved_chunks)
    console.print(f"\n[bold]Outcome:[/bold] {outcome_summary}")
    console.print(f"\n[bold]Learning:[/bold] {learning_summary}")

    artifact = build_pattern_artifact(
        args.query,
        retrieved_chunks,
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