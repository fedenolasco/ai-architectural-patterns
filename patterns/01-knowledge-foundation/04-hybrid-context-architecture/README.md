# Hybrid Context Architecture

Hybrid Context Architecture combines vector retrieval and knowledge graph traversal so that simple semantic questions use the fast similarity path while complex relationship-dependent questions are grounded in structured connected knowledge.

This pattern matters because real enterprise questions rarely fit neatly into one retrieval mode. A loan risk assessment may need a policy passage from a document store (vector) and the approval hierarchy of the applicant (graph). Neither path alone answers the full question.

## When to use it

- Some questions need relevant passages while others need explicit relationship chains.
- You want to avoid two separate retrieval pipelines by combining them in one context assembly step.
- The answer quality of vector-only and graph-only approaches is measurably worse than combining both.
- The downstream model needs both semantically similar evidence and auditable connected facts.

## What this example demonstrates

This folder contains one short canonical script-based example set in a financial services context.

- A loan risk assessment question is answered three ways: vector only, graph only, and hybrid.
- Vector retrieval finds the most relevant policy passages from an unstructured document corpus.
- Graph traversal follows the applicant-to-entity-to-risk relationship chain.
- The hybrid path combines both and produces context that neither standalone path provides alone.
- The output shows all three retrieval paths so the learner can see the quality difference.

The example uses a local deterministic embedding surrogate and a local `networkx` graph. Neither a vector database nor a graph database is introduced because the lesson is context assembly strategy, not platform operations.

## Domain choice

Finance (loan risk assessment) was chosen because it requires both unstructured policy documents and structured approval/risk relationships, which makes the hybrid advantage concrete and clearly different from the previous manufacturing-domain examples.

## Design choices for this pattern slice

- Format choice: `example.py` because the three-path comparison is clearest as a single linear script.
- Data shape choice: hybrid — unstructured policy text for vector retrieval and structured entities with relationships for graph traversal.
- Storage platform choice: local stand-ins for both because the pattern lesson is context assembly strategy, not database operations.
- Implementation scope: one canonical implementation comparing three retrieval paths.

## Run it

From the repo root:

```bash
python patterns/01-knowledge-foundation/04-hybrid-context-architecture/example.py --query "What is the credit risk exposure for applicant A-200 and which policy governs high-risk loan approvals?"
```

- Windows PowerShell: `\.venv\Scripts\python.exe`
- Linux or macOS: `./.venv/bin/python`

Run behavior: uses OpenAI for grounded synthesis when `OPENAI_API_KEY` is available, otherwise falls back to local deterministic logic.

## Run it from VS Code

Select the `Hybrid Context Architecture Example` launch configuration from the Run and Debug panel.

## Secure API key setup

Use the same repo guidance as other patterns: prefer an OS-level user environment variable for `OPENAI_API_KEY`.
