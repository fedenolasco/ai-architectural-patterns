# Pattern 21 - Agentic Observability

## What this pattern is

Agentic Observability is the pattern of tracing workflow behavior so operators can see what the system did, which branch it followed, which tools it called, and how much execution cost and latency accumulated along the way. It turns a workflow from a black box into an inspectable operating surface.

This matters because production issues are rarely visible in the final answer alone. Teams need enough execution evidence to diagnose why a branch was taken, whether a tool call was slow, and which step pushed the workflow toward escalation or delay.

## Domain

**Revenue operations dispute handling.** The example traces a billing dispute workflow that inspects contract availability, payment history, and tax policy before choosing the next action.

## Format choice

This pattern uses a Python script because the main lesson is a deterministic workflow trace made of explicit spans, summary metrics, and governed decision output. A UI would distract from the trace model, and a notebook would add exploration overhead without clarifying the observability architecture.

## Data choice

This example uses structured dispute cases and a small observability policy because the pattern depends on named workflow steps, tool-call traces, and explicit branch conditions. Free-form logs would be harder to validate and less useful for teaching the contract.

## What the example demonstrates

1. An observability policy is loaded from `data/observability_policy.json`.
2. Dispute workflow cases are loaded from `data/dispute_cases.json`.
3. A flat route is shown that makes a decision without a trace.
4. The observable workflow records spans for input handling, tool calls, and final synthesis.
5. Trace summary metrics show tool counts, tokens, slow spans, and branches taken.
6. A reference suite validates both routing correctness and expected tool-call counts.

## Key learning outcomes

- See why operational visibility requires more than the final decision string.
- Understand how span traces expose branches, tool usage, and latency hotspots.
- Learn that observability data is part of runtime governance, not just debugging convenience.
- Treat trace quality as a design decision when building long-running or tool-using agents.

## Running the example

```bash
python patterns/03-evaluate-and-observe/02-agentic-observability/example.py
```

Or run a specific dispute case:

```bash
python patterns/03-evaluate-and-observe/02-agentic-observability/example.py \
  --case-id dispute-missing-contract
```

## Files

```text
02-agentic-observability/
  README.md                   - this file
  example.py                  - canonical runnable example
  data/
    observability_policy.json - trace thresholds and required fields
    dispute_cases.json        - sample revenue-operations dispute cases
```

## Related patterns

- Agentic Evaluation
- Inference Guardrails

## Updated May 2026