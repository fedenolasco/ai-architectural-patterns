# Vector RAG (Baseline)

Vector RAG is the entry-level retrieval architecture for enterprise AI systems. The pattern embeds source content into vectors, ranks content by semantic similarity to the user query, and passes the top matches into a model prompt.

This baseline is useful because it is simple to explain, fast to prototype, and adequate for single-hop questions over document-like content. It also makes the pattern's weaknesses visible early: similarity alone does not preserve relationship paths, lineage, policy constraints, or deterministic multi-hop reasoning.

## When to use it

- You need a first retrieval layer for document-centric questions.
- The source material is mostly unstructured text.
- The question can usually be answered from a small set of directly relevant passages.
- You want a low-friction baseline before moving to hybrid or graph-grounded retrieval.

## When it starts to break down

- The answer depends on explicit relationships across systems or entities.
- The user needs auditable reasoning over lineage or dependencies.
- The query requires multi-hop traversal rather than nearest-neighbour similarity.
- Similar-but-incorrect passages create high hallucination risk.

## Minimal implementation in this repo

This folder contains a small script-based example that demonstrates the pattern without introducing a vector database yet.

- `example.py` loads a tiny enterprise corpus from `data/demo_corpus.json`.
- The script ranks chunks with a deterministic local embedding surrogate so it can run without network access.
- The script uses one short canonical flow: retrieve context, then answer with OpenAI when `OPENAI_API_KEY` is available.
- A small local fallback answer path remains only to keep the example runnable without secrets and to support deterministic tests.

The local scoring path is intentionally simple. It is not a production embedding strategy; it exists so the repository can validate the retrieval flow without requiring live API calls during tests.

## Run it

From the repo root:

```bash
python patterns/01-knowledge-foundation/01-vector-rag-baseline/example.py --query "Which system records maintenance work orders?"
```

If you want to call the virtual environment interpreter explicitly:

- Windows PowerShell: `.\.venv\Scripts\python.exe`
- Linux or macOS: `./.venv/bin/python`

The run behavior is intentionally simple:

- if `OPENAI_API_KEY` is present, the example uses OpenAI for grounded answer synthesis
- if the key is missing, the example falls back to a deterministic local answer path

That keeps the public example short while still preserving portability and testability.

## Run it from VS Code

This repo includes workspace settings and launch configurations so the example can be run directly from VS Code.

- Select the `Vector RAG Example` launch configuration and run it from the Run and Debug panel.
- Select `Vector RAG Smoke Test` to run the local validation path from VS Code.
- Select the workspace `.venv` as your Python interpreter in VS Code if it is not auto-detected.

Typical interpreter paths are:

- Windows: `.venv\Scripts\python.exe`
- Linux or macOS: `.venv/bin/python`

If you keep `OPENAI_API_KEY` in an OS-level user environment variable, restart VS Code before launching so the integrated terminal inherits the updated value.

## Secure API key setup

Use this order of preference for local development:

1. Store the real `OPENAI_API_KEY` in an OS-level user environment variable.
2. Keep `.env` for non-secret local defaults such as `DEFAULT_OPENAI_MODEL`.
3. Leave `.env.example` as the tracked template with blank secret values.

This repository ignores `.env`, but Git ignore rules do not prevent editor tooling from reading files inside the workspace. A user-level environment variable is the safer default for real API keys.

## Design choices for the first pattern slice

- The example stays in one file so the repo standard remains easy to copy.
- There is no shared utility yet because only one pattern uses this logic.
- The smoke test avoids network calls and validates retrieval behaviour only.
- The example intentionally keeps one canonical implementation instead of separate SDK or offline variants because the baseline lesson is the retrieval flow itself, not framework comparison.

## Code documentation standard

Pattern example files in this repository should include:

- a clear module-level header describing the pattern slice being demonstrated
- concise comments before pattern-critical functions or grouped logic blocks
- comments that explain why a code path matters to the pattern, not routine line-by-line narration

This example follows that standard so future pattern folders can use the same approach.

## Related next patterns

- Semantic Enrichment adds business meaning and harmonized definitions.
- Knowledge Graphs add explicit relationship structure.
- Hybrid Context Architecture combines vector retrieval with stronger structured grounding.