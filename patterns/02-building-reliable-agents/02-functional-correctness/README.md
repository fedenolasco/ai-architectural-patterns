# Pattern 02 - Functional Correctness

## What this pattern is

Functional Correctness is the pattern of defining what the right answer is under explicit constraints, then checking candidate outputs against that reference instead of accepting responses that only sound plausible.

For enterprise AI systems, this matters because a polished answer can still be operationally wrong. The architecture needs a correctness contract, a reference output, and a validation step that can detect when the system picked the wrong decision, wrong routing action, or wrong structured field.

## Domain

**Insurance claims operations.** The example validates whether a home insurance claim-routing assistant produces the correct structured outcome for approval, manual review, or rejection.

## What the example demonstrates

1. Claim routing policy is loaded from `data/claim_policy.json`.
2. Reference claim cases are loaded from `data/claim_cases.json`.
3. A deterministic oracle computes the correct structured output for each case.
4. A validator compares a candidate answer to the reference output field by field.
5. The script shows how a plausible but incorrect candidate fails validation.
6. The same validator confirms when the oracle output is functionally correct.

## Key learning outcomes

- See why believable output is not the same as correct output.
- Understand how reference cases make correctness testable before wider orchestration.
- Observe that structured outputs are easier to validate than free-form prose.
- Treat correctness checks as part of the architecture, not a late QA add-on.

## Running the example

```bash
python patterns/02-building-reliable-agents/02-functional-correctness/example.py
```

Or run a specific claim case:

```bash
python patterns/02-building-reliable-agents/02-functional-correctness/example.py \
  --claim-id claim-harbor-earthquake
```

## Files

```text
02-functional-correctness/
  README.md               - this file
  example.py              - canonical runnable example
  data/
    claim_policy.json     - routing rules and required output fields
    claim_cases.json      - reference cases with expected outputs
```

## Updated May 2026