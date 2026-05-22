# Semantic Enrichment

Semantic Enrichment is the pattern of mapping raw enterprise data to shared business meaning before downstream retrieval, graph construction, or agent reasoning depends on it.

This pattern matters when source systems describe the same thing with local acronyms, terse operational phrases, or inconsistent labels. Enrichment adds canonical concepts, harmonized synonyms, and short business definitions so retrieval can align to what users mean rather than only to what the source system happened to say.

## When to use it

- Source systems use local jargon, abbreviations, or product-specific labels.
- Users ask questions in business language rather than system-native terminology.
- You want a simple step between raw source text and later graph or retrieval patterns.
- A baseline vector search over raw text is missing relevant records because the wording does not line up.

## What this example demonstrates

This folder contains one short canonical script-based example.

- The raw corpus uses terse enterprise system language such as `CMMS` and `service tickets`.
- The enrichment layer adds canonical business concepts such as `maintenance work orders` and `system of record`.
- The script compares raw retrieval against enriched retrieval for the same query.
- The answer stage uses the top-ranked enriched matches for grounded synthesis.

The local scoring path is intentionally simple and deterministic. It uses a small hashed vector surrogate so the example stays portable and testable without requiring a live embedding API or vector database.

## Design choices for this pattern slice

- Format choice: this example uses `example.py` because the learning path is linear and easiest to understand in one runnable script.
- Data shape choice: the dataset is hybrid because the pattern needs both raw source text and structured enrichment fields such as concepts, synonyms, and business definitions.
- Storage platform choice: the example keeps everything in local files because the lesson is the enrichment step itself, not a database product.
- Implementation scope: the repo includes one canonical implementation because the main comparison is raw retrieval versus enriched retrieval, not framework choice.

## Run it

From the repo root:

```bash
python patterns/01-knowledge-foundation/02-semantic-enrichment/example.py --query "Which system is the system of record for maintenance work orders?"
```

If you want to call the virtual environment interpreter explicitly:

- Windows PowerShell: `\.venv\Scripts\python.exe`
- Linux or macOS: `./.venv/bin/python`

Run behavior:

- if `OPENAI_API_KEY` is present, the example uses OpenAI for grounded answer synthesis over the enriched top matches
- if the key is missing, the example falls back to a deterministic local answer path

## Run it from VS Code

The existing workspace settings support running this script from VS Code once the workspace `.venv` is selected as the interpreter.

## Secure API key setup

Use the same repo guidance as other patterns:

1. Store the real `OPENAI_API_KEY` in an OS-level user environment variable.
2. Keep `.env` for non-secret local defaults such as `DEFAULT_OPENAI_MODEL`.
3. Leave `.env.example` as the tracked template with blank secret values.