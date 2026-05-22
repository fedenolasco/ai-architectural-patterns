# Pattern 12 - Memory and State Management

## What this pattern is

Memory and State Management is the pattern of deciding how working, episodic, semantic, and shared state are stored, retrieved, compressed, and handed across steps or sessions. It gives an enterprise agent the continuity needed to behave coherently over time instead of treating every turn or workflow step as an isolated event.

This matters because long-lived agents do not fail only from bad reasoning. They also fail when they forget prior events, ignore durable business rules, overwrite team handoffs, or cannot reconstruct enough local state to make the next decision safely.

## Domain

**Field service operations.** The example uses an equipment-repair dispatch workflow where the agent must combine the current service request with prior visit history, service policy, and shared handoff state before assigning the next action.

## Format choice

This pattern uses a Python script because the main teaching value is a stepwise composition of multiple state layers into one governed dispatch decision. A notebook would add inspection overhead without clarifying the architecture, and a UI would distract from the state-handling logic itself.

## Data choice

This example uses structured service cases because the lesson depends on explicit state layers and deterministic routing rules. Unstructured text would blur which decision came from which memory layer, while hybrid data would introduce complexity that is not necessary to explain the pattern.

## What the example demonstrates

1. A state policy is loaded from `data/state_policy.json`.
2. Field-service cases are loaded from `data/service_cases.json`.
3. Working state captures the current request and dispatch need.
4. Episodic state contributes prior visit history.
5. Semantic state contributes durable service rules.
6. Shared state preserves team ownership and handoff continuity.
7. A flat executor is shown to contrast what happens when only current request state is considered.

## Key learning outcomes

- See why agent continuity depends on multiple state layers, not only a running prompt.
- Understand how episodic, semantic, and shared state change the correct next action.
- Learn that preserving ownership and prior context is part of operational correctness.
- Treat memory design as a first-class architectural control, not a storage afterthought.

## Running the example

```bash
python patterns/02-building-reliable-agents/12-memory-and-state-management/example.py
```

Or run a specific service case:

```bash
python patterns/02-building-reliable-agents/12-memory-and-state-management/example.py \
  --case-id service-active-handoff
```

## Files

```text
12-memory-and-state-management/
  README.md           - this file
  example.py          - canonical runnable example
  data/
    state_policy.json - state-layer policy and routing thresholds
    service_cases.json - sample field-service dispatch cases
```

## Related patterns

- Context Drift
- Agentic Observability

## Updated May 2026