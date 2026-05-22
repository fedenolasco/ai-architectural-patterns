# Pattern 09 - Failure Pattern Recognition

## What this pattern is

Failure Pattern Recognition is the reliability pattern of classifying recurring agent breakdowns into known failure modes such as hallucination, context loss, goal drift, and tool misuse. Instead of treating each bad output as an isolated surprise, teams define a failure taxonomy, map observed signals into that taxonomy, and attach the right mitigation playbook to each class of failure.

This matters because reliable agents fail in repeatable ways. If the architecture can recognize those patterns early, operators can respond systematically with better prompts, stronger validation, narrower tool permissions, or escalation rules instead of debugging each incident from scratch.

## Domain

**Supply chain operations.** The example uses incident triage for a warehouse replenishment agent that plans stock transfers, queries inventory systems, and prepares execution requests for planners.

## Format choice

This pattern uses a Python script because the main teaching value is a linear classification flow from raw incident evidence to recognized failure pattern, mitigation, and ownership. A notebook would add inspection overhead without improving the core lesson, and a UI would distract from the deterministic mapping logic that this pattern is meant to teach.

## Data choice

This example uses structured incident records because the lesson is about deterministic classification from observed symptoms, validation findings, and execution traces. Unstructured documents would add narrative noise, while hybrid data would add integration complexity that is not necessary to explain the recognition pattern itself.

## What the example demonstrates

1. A failure taxonomy is loaded from `data/failure_policy.json`.
2. Incident reports are loaded from `data/incident_reports.json`.
3. The workflow recognizes recurring failure modes from explicit signals.
4. Each recognized pattern produces a mitigation playbook and owning team.
5. A flat triage path is contrasted to show what is lost when failures are handled only as generic incidents.

## Key learning outcomes

- See why recurring agent incidents should be grouped into stable failure classes.
- Understand how observable signals support deterministic failure recognition.
- Learn that mitigations should attach to failure patterns, not just to individual incidents.
- Treat failure recognition as part of runtime architecture, not postmortem cleanup.

## Running the example

```bash
python patterns/02-building-reliable-agents/09-failure-pattern-recognition/example.py
```

Or run a specific incident:

```bash
python patterns/02-building-reliable-agents/09-failure-pattern-recognition/example.py \
  --incident-id replenishment-tool-write-without-approval
```

## Files

```text
09-failure-pattern-recognition/
  README.md                  - this file
  example.py                 - canonical runnable example
  data/
    failure_policy.json      - failure taxonomy and mitigation playbooks
    incident_reports.json    - sample warehouse agent incidents
```

## Related patterns

- Tool Use Architecture
- Error Recovery and Resilience

## Updated May 2026