# Pattern 22 - Trust and Security Design

## What this pattern is

Trust and Security Design is the boundary-setting pattern that determines what an AI-enabled system can see, what it is allowed to do, and when it must stop or escalate instead of continuing autonomously. It gives the enterprise a concrete way to align automation with security policy, risk tolerance, and accountable operating control.

This matters because many unsafe outcomes do not come from bad reasoning alone. They come from a system having too much visibility, too much action authority, or no explicit stop condition when the request crosses a trust boundary.

## Domain

**Accounts payable operations.** The example uses a payment-operations assistant that handles invoice and vendor-payment requests while enforcing restrictions on sensitive data exposure and high-risk payment actions.

## Format choice

This pattern uses a Python script because the key lesson is a deterministic boundary-evaluation workflow with explicit policy checks, masked-data rules, and escalation conditions. A notebook would add exploration overhead without clarifying the architectural control surface.

## Data choice

This example uses structured payment-operation cases and a trust policy because the lesson depends on explicit visibility rules, action authority, and stop conditions. Free-form text would blur the difference between safe reads, restricted disclosures, and blocked write actions.

## What the example demonstrates

1. A trust and security policy is loaded from `data/trust_policy.json`.
2. Payment-operation cases are loaded from `data/payment_requests.json`.
3. A flat assistant path is shown that trusts coarse authentication too much.
4. The governed workflow checks network trust, sensitive-field access, and high-risk action requirements.
5. Sensitive requests are masked, blocked, or escalated according to policy.
6. A reference suite validates both the routing decision and the boundary used.

## Key learning outcomes

- See why safe agent design starts with visibility and action boundaries, not only better prompts.
- Understand how masking, blocking, and escalation are different security outcomes.
- Learn that high-risk actions need explicit prerequisites before the agent is allowed to continue.
- Treat trust boundaries as first-class architecture, not as a late wrapper around an otherwise unconstrained workflow.

## Running the example

```bash
python patterns/04-safety-and-governance/01-trust-and-security-design/example.py
```

Or run a specific payment-operation case:

```bash
python patterns/04-safety-and-governance/01-trust-and-security-design/example.py \
  --case-id payment-bank-change-unverified
```

## Files

```text
01-trust-and-security-design/
  README.md              - this file
  example.py             - canonical runnable example
  data/
    trust_policy.json    - visibility, action, and escalation policy
    payment_requests.json - sample accounts-payable request cases
```

## Related patterns

- Agent Identity
- Inference Guardrails

## Updated May 2026