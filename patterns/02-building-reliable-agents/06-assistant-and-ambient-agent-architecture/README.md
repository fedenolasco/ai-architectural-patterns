# Pattern 06 - Assistant and Ambient Agent Architecture

## What this pattern is

Assistant and Ambient Agent Architecture is the deployment pattern that distinguishes foreground copilots from background autonomous agents. The assistant works directly with a human in an interactive flow, while the ambient agent listens for events and takes bounded action without waiting for another prompt.

For enterprise AI systems, this matters because not every task should happen in the same mode. Some work needs explicit human interaction and confirmation. Other work is safer and more useful when the system watches for operational conditions and acts in the background. The architecture becomes clearer when those two roles are separated instead of blended into one vague agent.

## Domain

**Corporate travel operations.** The example uses a travel-exception workflow where a foreground assistant helps an employee prepare a request, while an ambient agent monitors pending approvals and policy-trigger events in the background.

## What the example demonstrates

1. Travel policy is loaded from `data/travel_policy.json`.
2. Sample travel requests are loaded from `data/travel_requests.json`.
3. The assistant engages only when the employee explicitly asks for help.
4. The assistant prepares a structured travel request and next-step guidance.
5. The ambient agent monitors overdue approvals and high-risk travel events in the background.
6. A flat assistant-only path is shown to illustrate what gets missed when no ambient monitoring exists.

## Key learning outcomes

- See why interactive help and background automation should be treated as different operating modes.
- Understand when a foreground assistant should augment the human instead of acting autonomously.
- Observe that ambient agents add value by responding to events and delays without another prompt.
- Treat deployment mode as an architectural decision, not a UI detail.

## Running the example

```bash
python patterns/02-building-reliable-agents/06-assistant-and-ambient-agent-architecture/example.py
```

Or run a specific travel request:

```bash
python patterns/02-building-reliable-agents/06-assistant-and-ambient-agent-architecture/example.py \
  --request-id trip-berlin-approval
```

## Files

```text
06-assistant-and-ambient-agent-architecture/
  README.md               - this file
  example.py              - canonical runnable example
  data/
    travel_policy.json    - assistant and ambient operating thresholds
    travel_requests.json  - sample travel-exception requests
```

## Updated May 2026