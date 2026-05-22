# Pattern 05 - Multi-Agent Coordination

## What this pattern is

Multi-Agent Coordination is the collaboration pattern that defines how multiple agents share state, pass messages, trigger handoffs, and avoid duplicate or conflicting work while pursuing the same business objective. Instead of treating each specialist as an isolated responder, the architecture gives them a shared operating context.

For enterprise AI systems, this matters because specialist agents often touch the same case, customer, or process. Without coordination, they can duplicate outreach, miss dependencies, or produce conflicting actions. Coordinated agents use shared state and explicit handoffs so the system behaves like one coherent workflow instead of several competing automations.

## Domain

**Customer support operations.** The example coordinates triage, billing, and platform agents on enterprise support cases so they can share findings, hand work off cleanly, and avoid duplicate customer updates.

## What the example demonstrates

1. Support-coordination policy is loaded from `data/support_policy.json`.
2. Sample enterprise support cases are loaded from `data/support_cases.json`.
3. Agents work from a shared coordination state instead of isolated local views.
4. Triage messages trigger specialist handoffs only when the case needs them.
5. A shared communication lock prevents duplicate customer updates.
6. A flat, uncoordinated path is shown to illustrate how duplicate outreach appears without shared state.

## Key learning outcomes

- See why multiple agents need shared state and explicit handoffs when working on the same case.
- Understand how coordination reduces duplicate or conflicting work across specialists.
- Observe that communication ownership is part of architecture, not a minor implementation detail.
- Treat message flow, work claiming, and state sharing as first-class design decisions for agent systems.

## Running the example

```bash
python patterns/02-building-reliable-agents/05-multi-agent-coordination/example.py
```

Or run a specific case:

```bash
python patterns/02-building-reliable-agents/05-multi-agent-coordination/example.py \
  --case-id case-merchant-sync
```

## Files

```text
05-multi-agent-coordination/
  README.md               - this file
  example.py              - canonical runnable example
  data/
    support_policy.json   - coordination policy and ownership rules
    support_cases.json    - sample support cases for coordinated handling
```

## Updated May 2026