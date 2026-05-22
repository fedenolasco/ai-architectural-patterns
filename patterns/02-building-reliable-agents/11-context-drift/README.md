# Pattern 11 - Context Drift

## What this pattern is

Context Drift is the degradation pattern in which output quality weakens as an agent chain grows longer and accumulates more context than it can keep aligned. Important facts get dropped, stale summaries survive too long, and the workflow can keep moving even after it has silently lost the constraints that should still govern the task.

This matters because long-running enterprise workflows often span several steps, reviewers, and intermediate summaries. Without explicit drift controls, the system can appear coherent while operating on incomplete or outdated context.

## Domain

**Legal operations.** The example uses a contract review workflow where an agent processes a multi-step redlining request across several passes while preserving critical negotiation anchors such as jurisdiction, liability cap, and data residency.

## Format choice

This pattern uses a Python script because the teaching value is a linear check of chain length, context volume, and anchor preservation before deciding whether the workflow can continue safely. A notebook would add inspection overhead without improving the architectural lesson, and a UI would distract from the deterministic drift controls.

## Data choice

This example uses structured workflow cases because the lesson depends on explicit counts, anchor fields, and drift thresholds. Unstructured documents would obscure the control logic, while hybrid data would add integration detail that is not necessary to explain context drift itself.

## What the example demonstrates

1. A drift policy is loaded from `data/drift_policy.json`.
2. Contract-review workflow cases are loaded from `data/drift_cases.json`.
3. The workflow checks whether critical anchor facts are still present.
4. Long chains and oversized context trigger a deliberate refresh instead of silent continuation.
5. Missing anchors trigger drift detection and legal review.
6. A flat executor is shown to contrast what happens when chains keep running without drift checks.

## Key learning outcomes

- See why long agent chains need explicit drift controls instead of assuming context remains stable.
- Understand that missing anchor facts are a stronger drift signal than generic verbosity.
- Learn that refresh is different from escalation: some chains can be repaired, while others need review.
- Treat context quality as a runtime architecture concern rather than a prompt-formatting detail.

## Running the example

```bash
python patterns/02-building-reliable-agents/11-context-drift/example.py
```

Or run a specific workflow case:

```bash
python patterns/02-building-reliable-agents/11-context-drift/example.py \
  --case-id contract-renewal-anchor-loss
```

## Files

```text
11-context-drift/
  README.md          - this file
  example.py         - canonical runnable example
  data/
    drift_policy.json - drift thresholds and anchor rules
    drift_cases.json  - sample contract-review workflow cases
```

## Related patterns

- Error Recovery and Resilience
- Memory and State Management

## Updated May 2026