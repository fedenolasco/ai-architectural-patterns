# Pattern 05 — Graph-Grounded Retrieval

## What this pattern is

Graph-Grounded Retrieval is the pattern of retrieving context by traversing **verified relationship paths** before invoking LLM reasoning. Unlike vector retrieval — which ranks content by semantic proximity but cannot guarantee factual accuracy — this pattern walks an authoritative knowledge graph and records every hop taken, producing an auditable retrieval trail the enterprise can inspect, test, and defend.

The key enterprise benefit in regulated or high-consequence workloads is that the grounding context is not "text that looks similar"; it is a chain of confirmed facts where each link carries its evidence source.

## How it differs from Knowledge Graphs (pattern 03) and Hybrid Context (pattern 04)

| Aspect | Knowledge Graphs (03) | Hybrid Context (04) | **Graph-Grounded Retrieval (05)** |
|---|---|---|---|
| Primary output | Traversal result used as context | Combined vector + graph context | **Auditable hop-by-hop retrieval record** |
| Emphasis | Relationship discovery | Combining retrieval signals | **Every hop logged with its evidence source** |
| Use case driver | Complex multi-hop questions | Mixed simple/complex questions | **Regulated or high-consequence queries** |

## Domain

**Pharmaceutical / drug safety.** The example checks whether a drug compound can be administered safely for a specific clinical scenario. Each relationship hop (approved-for, contraindicated-with, known-interaction, may-cause) carries a regulatory evidence reference so the retrieval trail is inspectable.

## What the example demonstrates

1. A compound–condition–interaction–adverse-event knowledge graph is loaded from `data/drug_graph.json`.
2. A query is issued: *"Can metformin be administered to a patient with type 2 diabetes scheduled for contrast imaging?"*
3. Graph-grounded retrieval walks relationship paths from the compound node and records every hop it takes along with its evidence source.
4. The auditable retrieval record is printed as a table before the LLM (or local fallback) answers from it.
5. The answer is grounded only in the retrieved graph facts — not in free-text similarity.

## Key learning outcomes

- Understand when auditable retrieval matters more than semantic recall.
- See how each relationship hop in a regulated context should carry a traceable evidence reference.
- Observe the retrieval record as a first-class artifact that precedes and constrains the answer.

## Running the example

```bash
python patterns/01-knowledge-foundation/05-graph-grounded-retrieval/example.py
```

Or with a custom query:

```bash
python patterns/01-knowledge-foundation/05-graph-grounded-retrieval/example.py \
  --compound compound-metformin \
  --query "Can metformin be given to a patient with type 2 diabetes scheduled for contrast imaging?"
```

## Files

```
05-graph-grounded-retrieval/
  README.md           — this file
  example.py          — canonical runnable example
  data/
    drug_graph.json   — compound, condition, adverse-event, and reference nodes with relationship edges
```

## Updated May 2026
