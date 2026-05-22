# Pattern 06 — Context Engineering

## What this pattern is

Context Engineering is the pattern of deliberately designing how retrieved information, prompt structure, ranking logic, and grounding controls are assembled before the model responds. The enterprise value is not just finding relevant text, but shaping the final context so the model sees the right facts, in the right order, with the right constraints.

This matters because a model can still answer poorly even when retrieval technically returned relevant passages. If the context bundle mixes conflicting policies, omits the user-specific facts, or lacks clear grounding instructions, the final answer can drift or become ambiguous.

## Domain

**Human Resources.** The example answers an employee leave eligibility question. The same policy corpus contains passages for full-time employees, contractors, and manager approvals. A naive context bundle pulls them together too loosely; the engineered bundle filters by employee type, separates employee facts from policy evidence, and makes the grounding rules explicit.

## What the example demonstrates

1. A small HR policy corpus is loaded from `data/policy_corpus.json`.
2. An employee profile is loaded from `data/employee_profiles.json`.
3. The same deterministic ranker is used for both paths.
4. The **naive path** sends the top retrieved policy passages with minimal structure.
5. The **engineered path** adds employee facts, filters out policy chunks that do not apply to the employee's employment type, and assembles a labeled context with explicit grounding instructions.
6. The answer stage uses the engineered context so the model is grounded in the right facts rather than a noisy mixture.

## Key learning outcomes

- See that retrieval quality alone does not guarantee answer quality.
- Understand context assembly as a controllable architectural step.
- Observe how profile-aware filtering reduces contamination from conflicting policy passages.
- Treat prompt structure and grounding controls as part of the design, not as an afterthought.

## How this relates to embeddings and Zero-ETL retrieval

These concepts operate at different layers of a RAG system and are complementary rather than competing.

| Concept | Main question it answers | Role in RAG | Typical mechanism |
|---|---|---|---|
| Embeddings | How do we measure semantic similarity? | Representation and ranking input | Vectorizing queries and chunks, then scoring by similarity |
| Zero-ETL Retrieval | Where does retrieval run and where does indexed data live? | Retrieval architecture choice | Source-local vector search or source-native search, federated at query time |
| Context Engineering | How do we assemble the final grounded context before the model responds? | Pre-response orchestration layer | Filtering, ordering, labeling, grounding rules, prompt structure |

In practice, a single enterprise RAG pipeline may use all three. For example, source-local systems may use embeddings for retrieval, Zero-ETL may keep that retrieval inside the source platforms, and context engineering may then decide which returned facts to keep, how to label them, and what grounding rules to apply before the answer stage.

## Running the example

```bash
python patterns/01-knowledge-foundation/06-context-engineering/example.py
```

Or with a different employee and question:

```bash
python patterns/01-knowledge-foundation/06-context-engineering/example.py \
  --employee-id employee-e104 \
  --query "Is employee E-104 eligible for paid parental leave and what approval is required?"
```

## Files

```
06-context-engineering/
  README.md               — this file
  example.py              — canonical runnable example
  data/
    policy_corpus.json    — HR policy chunks with applicability metadata
    employee_profiles.json — employee facts used as grounding controls
```

## Updated May 2026
