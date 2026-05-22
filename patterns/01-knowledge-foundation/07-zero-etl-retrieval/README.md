# Pattern 07 — Zero-ETL Retrieval

## What this pattern is

Zero-ETL Retrieval is the pattern of keeping embeddings and vector-capable search close to the systems where data already lives instead of copying content into a separate centralized retrieval store. The architectural goal is to reduce duplication, avoid synchronization drift, preserve source-system security boundaries, and query each platform through its native retrieval surface.

In practice, this means the application sends the same business query to multiple source-owned retrieval endpoints, gathers the top matches from each, and assembles a grounded answer from those federated results.

Zero-ETL retrieval can still use embeddings. The difference is not whether vector search exists, but where it runs and where the indexed data lives. If you want the layer-by-layer comparison between embeddings, retrieval architecture, and final prompt assembly, see the comparison table in Pattern 06 on context engineering.

## Domain

**Sales.** The example answers an account-renewal question by querying two independent systems in place:

- a CRM dataset that holds account opportunity and renewal notes
- a customer success dataset that holds support-risk and adoption facts

The example deliberately avoids building a merged central corpus. Instead, each source performs its own local scoring and returns the results for federation.

## What the example demonstrates

1. CRM opportunity records are loaded from `data/crm_records.json`.
2. Customer success records are loaded from `data/customer_success_records.json`.
3. The same query is sent to both source-local retrievers.
4. Each source ranks its own records independently.
5. The application assembles a federated context from those source-owned results.
6. The answer stage uses that federated context, showing how retrieval can stay close to the systems of record.

## Key learning outcomes

- See the difference between federated source-local retrieval and a centralized copied index.
- Understand why zero-ETL retrieval is an architectural choice about boundaries and duplication.
- Observe that the application still gets cross-system context without merging all data into one store.
- Treat source ownership and retrieval locality as part of the enterprise design.

## Running the example

```bash
python patterns/01-knowledge-foundation/07-zero-etl-retrieval/example.py
```

Or with a custom query:

```bash
python patterns/01-knowledge-foundation/07-zero-etl-retrieval/example.py \
  --query "What signals show the Northwind renewal is at risk and what should the rep do next?"
```

## Files

```
07-zero-etl-retrieval/
  README.md                       — this file
  example.py                      — canonical runnable example
  data/
    crm_records.json              — CRM-native opportunity and renewal records
    customer_success_records.json — customer-success-native account health records
```

## Updated May 2026
