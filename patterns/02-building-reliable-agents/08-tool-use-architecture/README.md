# Pattern 08 - Tool Use Architecture

## What this pattern is

Tool Use Architecture is the pattern that governs how an agent invokes external capabilities such as APIs, databases, file systems, and execution environments. Instead of letting a model improvise calls directly, the architecture defines explicit tool cards, validates arguments against schemas, and checks permission scopes before execution.

For enterprise AI systems, this matters because tool invocation is where reasoning turns into action. Unsafe tool use can change records, move money, or expose data. A good tool-use architecture makes those actions inspectable, bounded, and testable before any external side effect happens.

## Domain

**Finance operations.** The example uses a month-end close workflow where an agent can read ledger balances, validate a proposed accrual, and post a journal entry only when the tool schema and permission scope allow it.

## What the example demonstrates

1. Tool policy is loaded from `data/tool_policy.json`.
2. Sample close requests are loaded from `data/close_requests.json`.
3. The agent selects from explicit tool cards instead of ad hoc function calls.
4. Tool arguments are validated against required schemas before execution.
5. Permission scope is checked before any write tool can run.
6. A flat executor is shown to illustrate how direct calls can bypass tool-use safeguards.

## Key learning outcomes

- See why tool capabilities should be described explicitly instead of invoked implicitly.
- Understand how schema validation catches malformed action requests before execution.
- Observe that permission scope is part of tool design, not an afterthought.
- Treat tool invocation as a governed interface between reasoning and action.

## Running the example

```bash
python patterns/02-building-reliable-agents/08-tool-use-architecture/example.py
```

Or run a specific close request:

```bash
python patterns/02-building-reliable-agents/08-tool-use-architecture/example.py \
  --request-id close-accrual-under-scoped
```

## Files

```text
08-tool-use-architecture/
  README.md             - this file
  example.py            - canonical runnable example
  data/
    tool_policy.json    - tool cards, scopes, and validation rules
    close_requests.json - sample finance close requests
```

## Updated May 2026