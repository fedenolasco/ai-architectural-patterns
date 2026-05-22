# Pattern 25 - GDPR and Regulatory Compliance

## What this pattern is

GDPR and Regulatory Compliance treats legal obligations as primary architecture inputs that shape what data may be processed, retained, or surfaced. The system should decide against these obligations before it continues, not after it has already handled restricted data.

## Domain

EU employee-experience analytics for a multinational employer.

## What the example demonstrates

1. A compliance policy defines legal basis, retention, and cross-border requirements.
2. Analytics cases are checked before processing.
3. The workflow blocks expired or unsupported processing.
4. Compliant requests proceed with the correct owner.
5. Outcome and Learning are exported with the artifact.

## Running the example

```bash
python patterns/04-safety-and-governance/04-gdpr-and-regulatory-compliance/example.py
```

## Updated May 2026