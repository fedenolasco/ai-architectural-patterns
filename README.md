# AI Architectural Patterns

A public-facing pattern library for enterprise AI architecture. This repository organizes architectural patterns across knowledge grounding, reliable agent design, evaluation, governance, and economic optimization.

## What this repo is for

This repository is the public source of truth for a structured set of enterprise AI architectural patterns.

It is intended to do three things well:

- explain each pattern in a way that is useful to architects, engineers, and technical leaders
- provide runnable examples when code materially improves understanding of the pattern
- keep shared utilities, tests, and generated artifacts aligned with the documented pattern taxonomy

This is not a private research notebook, a client delivery repository, or a production application. The repo is designed to be safe to share publicly and useful as a reference library.

## Repository goals

- Publish a clean, structured library of enterprise AI architectural patterns.
- Keep conceptual documentation separate from private study notes.
- Add runnable examples only where code materially improves understanding.
- Keep runnable examples aligned to a reviewed Python 3.11 dependency baseline.
- Provide a stable public home for the master table of contents and future implementations.

## Repository structure

- `artifacts/` for canonical generated JSON and HTML pattern artifact snapshots
- `docs/` for the canonical table of contents, contribution guidance, and publishing notes
- `patterns/` for stage-based pattern folders aligned to the master taxonomy
- `examples/` for optional public Python, notebook, and Streamlit examples
- `src/` for shared utilities if reusable code emerges
- `tests/` for lightweight validation as the repository grows
- `scripts/` for maintenance tasks such as syncing the canonical TOC

## How to use this repo

Use the repository in one of three ways:

1. Read the pattern library: start with `docs/enterprise-architectural-patterns-toc.md`, then open the relevant folder under `patterns/`.
2. Run examples locally: follow `USAGE.md`, then execute a specific pattern example or smoke test.
3. Reuse the implementation structure: use `src/` for shared helpers, `tests/` for smoke coverage, and `artifacts/` only for generated outputs.

If you are new to the repository, the simplest first run is the vector RAG baseline pattern under `patterns/01-knowledge-foundation/01-vector-rag-baseline/`.

## Stages

1. Knowledge Foundation
2. Building Reliable Agents
3. Evaluate and Observe
4. Safety and Governance
5. Economics and Optimization

## Getting started

See `USAGE.md` for local setup instructions.

The first implemented example under `patterns/01-knowledge-foundation/01-vector-rag-baseline/` is configured to run from VS Code with the workspace `.venv`. It defaults to OpenAI-backed answering when `OPENAI_API_KEY` is available and falls back to local deterministic logic when it is not.

Most patterns are designed to remain useful even without a live API key by providing local deterministic fallback logic, fixture data, or smoke-testable outputs.

Examples in this repository are intended to target the latest package versions
that have been reviewed for compatibility with Python 3.11, with the current
baseline pinned in `requirements.txt`.

When examples export curated pattern artifacts, the canonical local output is
written under `artifacts/<pattern-id>/`.

## Typical workflow

1. Read the pattern description and example folder.
2. Create and activate `.venv`.
3. Install `requirements.txt`.
4. Copy `.env.example` to `.env` for local non-secret defaults.
5. Run one example or smoke test.
6. Inspect generated artifacts only if the pattern exports them.

## Source of truth

The canonical pattern taxonomy is stored in `docs/enterprise-architectural-patterns-toc.md`.

## Scope boundary

This repository is intentionally separate from private portfolio and study workspaces. Only publish material here that is appropriate for public or selectively shared use.

That means:

- no real secrets in repo files
- no private client content or internal notes
- no machine-specific local paths as required defaults
- no generated output that can be reproduced locally unless it is intentionally part of the public artifact set
