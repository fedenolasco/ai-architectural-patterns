# Pattern 26 - EU AI Act Risk Classification

## What this pattern is

EU AI Act Risk Classification is the governance pattern of classifying a system by regulatory risk before deployment so the required controls are known up front. It sets the strictness level for the rest of the architecture rather than waiting until implementation is already committed.

## Domain

Enterprise workplace applications and decision-support tools.

## What the example demonstrates

1. A risk policy defines unacceptable, high, limited, and minimal examples.
2. Candidate AI use cases are classified before deployment.
3. The workflow sets required control packages based on the classification.
4. Unacceptable uses are rejected immediately.

## Running the example

```bash
python patterns/04-safety-and-governance/05-eu-ai-act-risk-classification/example.py
```

## Updated May 2026