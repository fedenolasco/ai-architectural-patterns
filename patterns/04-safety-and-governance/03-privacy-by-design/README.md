# Pattern 24 - Privacy by Design

## What this pattern is

Privacy by Design embeds minimization, purpose limitation, and controlled access into the architecture before model interaction happens. The point is not to clean up privacy risk after the fact, but to prevent unnecessary sensitive data from entering the workflow in the first place.

## Domain

Customer-retention outreach for a telecom provider.

## What the example demonstrates

1. A privacy policy defines allowed fields by purpose.
2. Customer outreach cases arrive with sensitive profile data.
3. A flat path would send the full profile to the model.
4. The governed workflow minimizes the payload or blocks disallowed purposes.
5. Outcome and Learning are exported with the artifact.

## Running the example

```bash
python patterns/04-safety-and-governance/03-privacy-by-design/example.py
```

## Updated May 2026