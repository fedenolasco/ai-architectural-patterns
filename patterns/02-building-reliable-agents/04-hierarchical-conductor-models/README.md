# Pattern 04 - Hierarchical Conductor Models

## What this pattern is

Hierarchical Conductor Models are the orchestration pattern in which a supervising agent holds the plan, delegates bounded tasks to specialized workers, and then integrates their outputs into a final decision. Instead of letting several agents act independently or ask one large model to do everything, the architecture keeps control concentrated in the conductor.

For enterprise AI systems, this matters because accountability depends on who owns the plan and how specialist findings are combined. A conductor model reduces conflicting outputs, keeps delegation bounded, and makes it clear why a final decision followed from worker results.

## Domain

**Marketing campaign governance.** The example routes campaign launch requests by having a conductor assign brand, privacy, and finance checks before deciding whether the campaign can launch, needs controls, requires executive review, or must be rejected.

## What the example demonstrates

1. Campaign-governance policy is loaded from `data/campaign_policy.json`.
2. Sample campaign launch requests are loaded from `data/campaign_requests.json`.
3. The conductor creates a worker plan and decides which specialists must review the request.
4. Each worker returns a bounded assessment with a status, owner, and findings.
5. The conductor synthesizes those worker outputs into the final routed decision.
6. A flat route is shown to illustrate how a non-hierarchical shortcut can miss a specialist blocker.

## Key learning outcomes

- See why the supervising layer should own the plan in multi-step agent workflows.
- Understand how bounded worker roles reduce overlap and conflicting outputs.
- Observe that the conductor can preserve accountability by synthesizing specialist findings explicitly.
- Treat delegation boundaries and synthesis logic as architecture, not incidental orchestration code.

## Running the example

```bash
python patterns/02-building-reliable-agents/04-hierarchical-conductor-models/example.py
```

Or run a specific campaign request:

```bash
python patterns/02-building-reliable-agents/04-hierarchical-conductor-models/example.py \
  --campaign-id campaign-eu-lead-share
```

## Files

```text
04-hierarchical-conductor-models/
  README.md                  - this file
  example.py                 - canonical runnable example
  data/
    campaign_policy.json     - conductor thresholds and worker requirements
    campaign_requests.json   - sample campaign launch requests
```

## Updated May 2026