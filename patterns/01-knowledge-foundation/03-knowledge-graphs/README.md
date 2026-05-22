# Knowledge Graphs

Knowledge Graphs are the structural pattern for representing enterprise entities and their relationships as navigable connected knowledge.

This pattern matters when the answer depends on how assets, alerts, policies, work orders, systems, and vendors relate to one another. In those cases, document similarity is not enough because the system needs an explicit path it can traverse and explain.

## When to use it

- The question depends on connected entities rather than on one relevant passage.
- The answer requires a multi-hop explanation across systems, policies, assets, or obligations.
- You need deterministic traversal, dependency analysis, or lineage-style reasoning.
- Auditable relationship paths matter more than loose semantic similarity.

## What this example demonstrates

This folder contains one short canonical script-based example.

- The example models a small enterprise maintenance graph with assets, alerts, policies, work orders, systems, and vendors.
- The script answers a relationship-dependent question by traversing an explicit multi-hop path.
- The output shows the exact chain used for the answer so the reasoning basis stays inspectable.
- The answer stage uses the traversed graph path as grounded context for OpenAI when `OPENAI_API_KEY` is available.

The example uses a local `networkx` graph rather than a graph database because the lesson here is the graph pattern itself. The platform footprint stays small so the repository can teach deterministic traversal without introducing database setup before it is necessary.

## Design choices for this pattern slice

- Format choice: this example uses `example.py` because the learning path is linear and easiest to understand in one runnable script.
- Data shape choice: the dataset is hybrid because the pattern needs structured entities and relationships plus short descriptive text on those entities.
- Storage platform choice: the example uses a local in-memory graph built from JSON because the graph structure is the lesson, not database operations.
- Implementation scope: the repo includes one canonical implementation because the main comparison is relationship traversal versus flatter retrieval approaches, not framework choice.

## Run it

From the repo root:

```bash
python patterns/01-knowledge-foundation/03-knowledge-graphs/example.py --query "Which vendor should handle the repeated vibration alert for turbine T-100, and where is the work order recorded?"
```

If you want to call the virtual environment interpreter explicitly:

- Windows PowerShell: `\.venv\Scripts\python.exe`
- Linux or macOS: `./.venv/bin/python`

Run behavior:

- if `OPENAI_API_KEY` is present, the example uses OpenAI for grounded answer synthesis over the traversed graph path
- if the key is missing, the example falls back to a deterministic local answer path

## Run it from VS Code

The existing workspace settings support running this script from VS Code once the workspace `.venv` is selected as the interpreter.

## Secure API key setup

Use the same repo guidance as other patterns:

1. Store the real `OPENAI_API_KEY` in an OS-level user environment variable.
2. Keep `.env` for non-secret local defaults such as `DEFAULT_OPENAI_MODEL`.
3. Leave `.env.example` as the tracked template with blank secret values.