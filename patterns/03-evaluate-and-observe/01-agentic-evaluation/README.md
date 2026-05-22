# Pattern 20 - Agentic Evaluation

## What this pattern is

Agentic Evaluation is the pattern of checking workflow outputs against explicit success criteria before those outputs are allowed to proceed. It gives teams a practical quality gate so each relevant slice of an AI-enabled workflow is assessed against defined operating standards instead of being trusted because it sounds plausible.

This matters because production workflows often fail at the handoff between generation and action. A response can appear well-formed while still missing required evidence, omitting a next step, or introducing unsupported claims that should have been blocked before release.

## Domain

**Clinical prior authorization operations.** The example evaluates draft authorization responses before they can be published to clinicians, using a deterministic rubric that checks grounded decision language, required evidence coverage, next-step completeness, and unsupported claims.

## Format choice

This pattern uses a Python script because the core lesson is a governed evaluation loop over deterministic rubric checks and release decisions. A notebook would add inspection overhead without clarifying the architecture, and a UI would distract from the evaluation gate itself.

## Data choice

This example uses structured prior-authorization cases and a small evaluation policy because the pattern is about explicit success criteria and release gating. Free-form text alone would make the rubric boundaries harder to inspect and test.

## What the example demonstrates

1. An evaluation policy is loaded from `data/evaluation_policy.json`.
2. Prior-authorization review cases are loaded from `data/review_cases.json`.
3. A flat publisher path is shown that skips the full evaluation rubric.
4. The governed evaluation workflow scores each draft on required dimensions.
5. Release is allowed only when the draft passes the rubric threshold and all critical checks.
6. A reference suite validates the evaluation workflow across multiple cases.

## Key learning outcomes

- See why high-consequence AI workflows need an explicit quality gate before publication.
- Understand how rubric dimensions expose missing evidence and unsupported claims.
- Learn that evaluation policy is an operational control, not a retrospective reporting step.
- Treat pass/fail release decisions as part of workflow architecture, not only model tuning.

## Running the example

```bash
python patterns/03-evaluate-and-observe/01-agentic-evaluation/example.py
```

Or run a specific case:

```bash
python patterns/03-evaluate-and-observe/01-agentic-evaluation/example.py \
  --case-id pa-biologic-missing-evidence
```

## Files

```text
01-agentic-evaluation/
  README.md                - this file
  example.py               - canonical runnable example
  data/
    evaluation_policy.json - rubric policy and release thresholds
    review_cases.json      - sample prior-authorization review cases
```

## Related patterns

- Functional Correctness
- Agentic Observability

## Updated May 2026