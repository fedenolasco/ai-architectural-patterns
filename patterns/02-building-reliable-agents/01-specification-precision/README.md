# Pattern 01 - Specification Precision

## What this pattern is

Specification Precision is the pattern of expressing an AI task in a way that removes operational ambiguity before execution. Instead of asking a system to "review this vendor" or "make a recommendation," the architecture defines the exact inputs, allowed decisions, blocking conditions, required output fields, and escalation path.

The goal is not better wording for its own sake. The goal is controllable system behavior. When the specification is precise, the same task can be evaluated deterministically, tested mechanically, and handed across tools or models with less drift.

## Domain

**Procurement and third-party risk.** The example reviews supplier onboarding requests for a manufacturing enterprise. It contrasts a vague expedited-onboarding ask with a precise specification that makes the approval policy executable.

## What the example demonstrates

1. Vendor onboarding requests are loaded from `data/vendor_requests.json`.
2. Approval policy constraints are loaded from `data/approval_policy.json`.
3. The script renders an ambiguous request that lacks explicit success criteria.
4. The script renders a precise specification with allowed decisions, blocking conditions, and required output fields.
5. Local evaluation logic applies the precise specification deterministically.
6. The final answer is structured so downstream systems can inspect or route it without guessing.

## Key learning outcomes

- See why a vague automation request is hard to validate or govern.
- Understand how explicit constraints reduce ambiguity before orchestration begins.
- Observe that precise specifications make output format and escalation behavior testable.
- Treat goal clarity, decision boundaries, and output contracts as architecture, not prompt polish.

## Running the example

```bash
python patterns/02-building-reliable-agents/01-specification-precision/example.py
```

Or with a different supplier:

```bash
python patterns/02-building-reliable-agents/01-specification-precision/example.py \
  --vendor-id vendor-orbit-logistics \
  --query "Can Orbit Logistics be approved for urgent onboarding this week?"
```

## Files

```text
01-specification-precision/
  README.md                - this file
  example.py               - canonical runnable example
  data/
    approval_policy.json   - explicit decision constraints and output contract
    vendor_requests.json   - sample supplier onboarding requests
```

## Updated May 2026