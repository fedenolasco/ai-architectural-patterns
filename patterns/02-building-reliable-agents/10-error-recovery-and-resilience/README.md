# Pattern 10 - Error Recovery and Resilience

## What this pattern is

Error Recovery and Resilience is the pattern that defines what an agentic system does after something goes wrong. Instead of letting one failed tool call, unavailable dependency, or invalid action abort the whole workflow, the architecture applies bounded retries, safe fallbacks, circuit-breaker rules, and escalation paths so one local fault does not become a wider operational failure.

This matters because production agents operate inside real enterprise workflows where dependencies degrade, writes fail, and upstream systems disappear temporarily. Reliable systems need explicit recovery policy after failure, not just a happy-path planner.

## Domain

**Manufacturing maintenance operations.** The example uses a plant-maintenance agent that coordinates emergency spare-part dispatches across planning, inventory, and execution systems.

## Format choice

This pattern uses a Python script because the lesson is a stepwise recovery decision: inspect failure type, apply the bounded recovery rule, and observe the final route. A notebook would slow the teaching flow, and a UI would add presentation complexity without improving the core resilience logic.

## Data choice

This example uses structured recovery cases because the behavior depends on explicit error codes, attempt counts, fallback availability, and expected routing decisions. Unstructured incidents would make the recovery mechanism less clear, and hybrid data would add integration overhead that is not required for the pattern.

## What the example demonstrates

1. A recovery policy is loaded from `data/recovery_policy.json`.
2. Maintenance dispatch failure cases are loaded from `data/recovery_cases.json`.
3. Transient failures use bounded retries.
4. Repeated dependency failures can trip a circuit breaker and switch to fallback mode.
5. Non-recoverable failures escalate to the owning human team.
6. A flat executor is shown to contrast what happens without explicit recovery policy.

## Key learning outcomes

- See why resilience depends on explicit post-failure behavior, not only good initial planning.
- Understand when retries, fallbacks, and escalation should be applied differently.
- Learn that circuit breakers are containment tools that stop repeated failures from cascading.
- Treat recovery policy as part of the agent architecture rather than exception-handling boilerplate.

## Running the example

```bash
python patterns/02-building-reliable-agents/10-error-recovery-and-resilience/example.py
```

Or run a specific failure case:

```bash
python patterns/02-building-reliable-agents/10-error-recovery-and-resilience/example.py \
  --case-id maintenance-upstream-outage-fallback
```

## Files

```text
10-error-recovery-and-resilience/
  README.md              - this file
  example.py             - canonical runnable example
  data/
    recovery_policy.json - recovery rules, retry bounds, and circuit-breaker settings
    recovery_cases.json  - sample maintenance dispatch failure cases
```

## Related patterns

- Failure Pattern Recognition
- Context Drift

## Updated May 2026