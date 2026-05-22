# Pattern 03 - Task Decomposition

## What this pattern is

Task Decomposition is the pattern of turning a complex objective into smaller steps that can each be executed and verified independently. Instead of asking a system to make one large judgment in a single pass, the architecture breaks the work into atomic checks with explicit outputs.

For enterprise AI systems, this matters because large combined tasks hide failure causes. When the workflow is decomposed, teams can see which step failed, rerun only the affected slice, and keep the final decision tied to auditable intermediate results.

## Domain

**IT change management.** The example routes production change requests for standard approval, CAB review, or rejection by decomposing the decision into artifact validation, blast-radius assessment, schedule safety, and final routing.

## What the example demonstrates

1. Change-routing policy is loaded from `data/change_policy.json`.
2. Sample production changes are loaded from `data/change_requests.json`.
3. The workflow builds a four-step execution plan instead of relying on one-shot judgment.
4. Each step returns a bounded, inspectable result.
5. The final route is derived from those step outputs, not from a single opaque decision.
6. A shortcut decision path is shown to illustrate how undecomposed logic can miss a dependency-risk escalation.

## Key learning outcomes

- See why multi-factor operational decisions should be split into independently checkable steps.
- Understand how decomposition reduces drift by narrowing what each step must decide.
- Observe that intermediate results make failures easier to diagnose and retest.
- Treat planning and execution boundaries as part of the architecture, not prompt choreography.

## Running the example

```bash
python patterns/02-building-reliable-agents/03-task-decomposition/example.py
```

Or run a specific change request:

```bash
python patterns/02-building-reliable-agents/03-task-decomposition/example.py \
  --change-id change-erp-batch
```

## Files

```text
03-task-decomposition/
  README.md                - this file
  example.py               - canonical runnable example
  data/
    change_policy.json     - approval thresholds and required artifacts
    change_requests.json   - sample production change requests
```

## Updated May 2026