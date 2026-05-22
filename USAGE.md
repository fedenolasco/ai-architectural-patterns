# Usage Guide

This document explains how to set up the repository locally, run the examples, and understand the expected workflow.

## What you can do here

Use this repository to:

- read architecture patterns and their supporting docs
- run pattern examples locally with deterministic fallback behavior
- execute smoke tests for implemented patterns
- generate local pattern artifacts when a pattern exports JSON or HTML snapshots

The repository is not intended to be a deployed application. Treat it as a public pattern library with runnable examples.

## Quickstart

If you want the fastest path to a successful first run:

1. Create and activate `.venv`.
2. Install `requirements.txt`.
3. Copy `.env.example` to `.env`.
4. Run `python -m unittest tests.test_vector_rag_baseline_smoke`.
5. Run `python patterns/01-knowledge-foundation/01-vector-rag-baseline/example.py`.

The example will use OpenAI when `OPENAI_API_KEY` is available and otherwise fall back to local deterministic logic.

## Local Setup

## 1. Create a virtual environment

Windows PowerShell:

```powershell
Set-Location path\to\ai-architectural-patterns
py -3.11 -m venv .venv
```

Linux or macOS:

```bash
cd /path/to/ai-architectural-patterns
python3.11 -m venv .venv
```

## 2. Activate the environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux or macOS:

```bash
source .venv/bin/activate
```

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

The repository pins a reviewed dependency baseline for Python 3.11. Write and
validate examples against the versions in `requirements.txt`, then update that
file deliberately when you choose to refresh the example baseline.

The baseline includes `pytest` for convenience, although the repository smoke
tests also run with Python's built-in `unittest` module and do not require a
separate `unittest` package install.

## 4. Create local environment variables

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Linux or macOS:

```bash
cp .env.example .env
```

Use `.env` for local non-secret defaults such as `DEFAULT_OPENAI_MODEL`.
Leave `PATTERN_ARTIFACTS_PORTFOLIO_DIR` empty unless you explicitly want to mirror generated artifacts into a separate local target.

For a real API key, prefer an OS-level user environment variable instead of storing the secret in the workspace.

Windows PowerShell:

```powershell
[Environment]::SetEnvironmentVariable("OPENAI_API_KEY", "your_real_key_here", "User")
```

Linux or macOS shell profile:

```bash
export OPENAI_API_KEY="your_real_key_here"
```

Add that export to your shell profile, for example `~/.zshrc` or `~/.bashrc`, if you want it to persist.

Restart VS Code after setting the user environment variable so new terminals and launch configurations inherit it.

If you still choose to use `.env`, keep it local only and never commit a real key.

## 5. Register a Jupyter kernel

```bash
python -m ipykernel install --user --name ai-architectural-patterns --display-name "Python (.venv) - AI Architectural Patterns"
```

## 6. Start JupyterLab

```bash
jupyter lab
```

## 7. Start Streamlit later if needed

```bash
streamlit run examples/streamlit/home.py
```

## 8. Run the first pattern example in VS Code

The repository includes workspace settings and launch configurations under `.vscode/`.

- `Vector RAG Example` runs the first implemented pattern from the Run and Debug panel.
- `Vector RAG Smoke Test` runs the local unit test.
- In VS Code, select the `.venv` interpreter if it is not auto-detected.

Typical interpreter paths are:

- Windows: `.venv\Scripts\python.exe`
- Linux or macOS: `.venv/bin/python`

The example defaults to OpenAI when `OPENAI_API_KEY` is available and falls back to local deterministic logic otherwise.

You can run tests either way:

```bash
python -m pytest tests/test_vector_rag_baseline_smoke.py -q
python -m unittest tests.test_vector_rag_baseline_smoke
```

When artifact export is enabled, generated JSON and HTML snapshots are written
to `artifacts/<pattern-id>/` in this repository.

## Running patterns directly

Most implemented patterns follow the same basic structure:

- `patterns/.../<pattern>/README.md` explains the pattern
- `patterns/.../<pattern>/example.py` runs the example
- `tests/test_<pattern>_smoke.py` validates the core behavior

Typical commands:

```bash
python patterns/01-knowledge-foundation/01-vector-rag-baseline/example.py
python -m pytest tests/test_vector_rag_baseline_smoke.py -q
```

If a pattern includes local fixture data, keep those files in place. They are part of the runnable example, not disposable local output.

## How artifact export works

Some examples export curated pattern snapshots.

- Local generated output goes to `artifacts/<pattern-id>/`
- JSON is the canonical machine-readable export
- HTML is the embeddable presentation export
- mirroring to another local target happens only when you explicitly configure it

Leave `PATTERN_ARTIFACTS_PORTFOLIO_DIR` unset unless you intentionally want to copy artifacts into another repository or site directory.

## How to navigate the repo

- `docs/enterprise-architectural-patterns-toc.md` is the taxonomy entry point
- `patterns/` contains the stage-by-stage pattern implementations
- `src/ai_architectural_patterns/` contains shared support code
- `tests/` contains smoke tests and shared validation coverage
- `examples/` contains optional broader examples beyond a single pattern folder

## Notes

- Keep private notes and experiments outside this repository.
- Add runnable examples only when they are appropriate for public sharing.
- Keep examples compatible with Python 3.11 and aligned with the pinned package set in `requirements.txt`.
- Treat `docs/enterprise-architectural-patterns-toc.md` as the canonical taxonomy for this repository.
- Prefer OS-level user environment variables for real secrets instead of storing them in workspace files.
