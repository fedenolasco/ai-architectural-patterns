# Pattern 07 - Agent Communication Protocols

## What this pattern is

Agent Communication Protocols are the interoperability pattern for discovery, authentication, and structured exchange among agents and tools. Instead of wiring one agent to another through brittle custom calls, the architecture defines how agents advertise capabilities, authenticate requests, and exchange typed messages that can be validated before work begins.

For enterprise AI systems, this matters because agent ecosystems rarely stay inside one runtime or one vendor surface. Without a protocol, every new integration becomes a special case. With a protocol, agents can discover one another, validate scope, and exchange work through a predictable envelope that remains composable as the environment grows.

## Domain

**Enterprise access provisioning.** The example coordinates access-request processing across a service desk agent, identity agent, SaaS administration agent, and governance agent using a shared communication protocol.

## What the example demonstrates

1. Communication policy is loaded from `data/protocol_policy.json`.
2. Sample access requests are loaded from `data/access_requests.json`.
3. An agent registry advertises which agent owns each capability.
4. The coordinator builds typed protocol envelopes instead of direct custom calls.
5. Recipients validate protocol version, capability ownership, and auth scope before acting.
6. A flat bridge is shown to illustrate how a custom integration can bypass protocol safeguards.

## Key learning outcomes

- See why capability discovery and message validation matter in multi-agent ecosystems.
- Understand how protocol-level auth scope prevents unsafe cross-agent actions.
- Observe that structured envelopes make cross-platform exchange inspectable and testable.
- Treat interoperability as architecture, not glue code.

## Running the example

```bash
python patterns/02-building-reliable-agents/07-agent-communication-protocols/example.py
```

Or run a specific access request:

```bash
python patterns/02-building-reliable-agents/07-agent-communication-protocols/example.py \
  --request-id req-bi-license-under-scoped
```

## Files

```text
07-agent-communication-protocols/
  README.md                - this file
  example.py               - canonical runnable example
  data/
    protocol_policy.json   - protocol version, scope rules, and owners
    access_requests.json   - sample access provisioning requests
```

## Updated May 2026