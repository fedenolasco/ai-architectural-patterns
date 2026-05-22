# Pattern 23 - Agent Identity

## What this pattern is

Agent Identity is the pattern of assigning each agent an explicit identity, authentication state, permission scope, and audit trail so enterprise teams can control which agent is allowed to perform which operation. Without that identity layer, multi-agent systems drift toward anonymous execution where actions cannot be tied to the right authority boundary.

## Domain

**Clinical-trial document submission.** The example uses a regulated submission workflow where separate agents prepare documents, verify disclosure rules, and submit the final package to a regulatory portal.

## Format choice

This pattern uses a Python script because the core architectural behavior is a deterministic identity-and-permission evaluation workflow. A notebook would add interaction overhead without improving the identity-control lesson.

## Data choice

This example uses structured agent registry data and submission cases because the pattern depends on explicit identities, issued credentials, allowed tools, and audit outcomes. Free-form text would hide the permission boundary that the pattern is meant to expose.

## What the example demonstrates

1. An agent registry is loaded from `data/agent_registry.json`.
2. Submission cases are loaded from `data/submission_cases.json`.
3. A flat path assumes any internal agent may call the submission tool.
4. The governed workflow authenticates the agent identity and checks tool permissions.
5. Each outcome records the acting identity, ownership, and audit status.
6. A reference suite validates the expected decisions for all cases.

## Key learning outcomes

- See why agent identity is more than naming a role in a prompt.
- Understand that authentication, permission scope, and auditability must travel together.
- Learn how explicit identity prevents anonymous tool execution in multi-agent systems.
- Treat agent-to-tool access as a governed contract instead of an implicit implementation detail.

## Running the example

```bash
python patterns/04-safety-and-governance/02-agent-identity/example.py
```

Or run a specific case:

```bash
python patterns/04-safety-and-governance/02-agent-identity/example.py --case-id submission-portal-write-unauthorized
```

## Files

```text
02-agent-identity/
  README.md
  example.py
  data/
    agent_registry.json
    submission_cases.json
```

## Related patterns

- Trust and Security Design
- Human Oversight Controls

## Updated May 2026