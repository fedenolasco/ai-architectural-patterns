# Contribution Guide

## Publishing standard

This repository is documentation-first. New content should improve the public pattern library rather than mirror private study material.

## Add a new pattern or expand an existing one

1. Update the canonical TOC if the taxonomy changes.
2. Add or expand the matching folder under `patterns/`.
3. Add runnable examples only when they make the pattern more concrete.
4. Keep examples free of private data, proprietary assets, or course-copyrighted source content.

## Pattern folder expectation

Each pattern folder should eventually contain at least:

- `README.md`
- `example.py` when a script materially improves understanding
- optional example assets or links only when they are required by the example
- references to related patterns

Keep the folder minimal. Avoid placeholder `assets/`, `notes.md`, or fixture files unless the pattern needs them for a public, runnable example.

When sample data improves the example, prefer a local pattern-scoped data folder over large hard-coded values inside the script. Keep hard-coded demo data only when it makes the learning path clearer and materially simpler.

Choose the data shape deliberately:

- use structured data when the pattern is primarily about tables, SQL-style retrieval, deterministic joins, filters, metrics, or operational reporting logic
- use unstructured data when the pattern is primarily about documents, passages, free text, semantic retrieval, summarization, or narrative context
- use hybrid data when the enterprise behavior being taught depends on both structured system facts and unstructured explanatory or policy context

Document the choice in the pattern README, including why that data shape is the best teaching fit for the pattern and why the obvious alternatives were not selected when the tradeoff matters.

## Implementation standard

- Prefer existing reviewed SDK abstractions over rebuilding the same behavior in custom repo code.
- Use the OpenAI SDK for direct model and simple tool-use examples.
- Use OpenAI Agents SDK when the pattern being demonstrated is explicitly agentic and the SDK reduces orchestration boilerplate.
- Use LangChain for standard prompt, retrieval, or document composition when it clarifies the example.
- Use LangGraph for explicit graph/stateful orchestration patterns.
- Write custom repo code only when it is the clearest way to expose the architectural mechanism being taught.

If the same pattern is worth showing through two different SDKs or orchestration styles, include multiple versions only when the comparison itself teaches something important. For example, an OpenAI Agents SDK version and a LangGraph version can coexist when the learner benefits from seeing the tradeoff.

The goal is to minimize code and maximize clarity of the pattern, not to recreate framework features.

Default to one short, user-friendly implementation. Do not add an offline fallback path unless it materially improves learning, portability, or testability enough to justify the extra code.

## Format selection standard

- Choose the teaching format before implementation: Python script, notebook, Streamlit, or another justified format.
- Use a Python script when the pattern is best learned as a linear, runnable, diff-friendly flow.
- Use a notebook when staged inspection, intermediate outputs, or exploratory progression are part of the learning value.
- Use Streamlit when the pattern is best learned through interactive controls, parameter changes, or visual comparison.
- Use another format only when script, notebook, and Streamlit would all teach the pattern poorly.

Document the choice in the pattern README, including why that format was selected for progressive learning and why other obvious options were not selected when the tradeoff matters.

If more than one implementation format or SDK variant is included for the same pattern, document why the extra version exists and what the learner should compare between them.

## Data selection standard

- Choose the teaching data shape before implementation: structured, unstructured, or hybrid.
- Use structured data when the pattern is best learned through rows, fields, filters, joins, or deterministic calculations.
- Use unstructured data when the pattern is best learned through documents, chunks, semantic retrieval, or narrative grounding.
- Use hybrid data when the pattern depends on both system-of-record facts and document-style context.

Document the choice in the pattern README, including why that data shape was selected for progressive learning and why other obvious options were not selected when the tradeoff matters.

## Storage platform selection standard

- Choose the storage platform before implementation: vector database, graph database, hybrid platform, or a simpler local stand-in.
- Use a vector database when the pattern is mainly about embeddings, semantic retrieval, similarity ranking, or vector-first grounding.
- Use a graph database when the pattern is mainly about relationships, traversal, lineage, dependency analysis, or multi-hop context.
- Use a hybrid platform when the pattern truly depends on both vector retrieval and direct access to structured or source records in one teaching flow.
- Use a simpler local or in-memory stand-in when the storage engine is not the lesson and would add more platform complexity than learning value.

Document the choice in the pattern README, including why that platform was selected for progressive learning and why other obvious options were not selected when the tradeoff matters.

The goal is to minimize platform components and keep the example focused on the actual architectural pattern.

## Code documentation standard

- Include a clear module-level header in each example file.
- Add concise comments before each main function and before important initialization blocks.
- Add extra comments before pattern-critical logic groups when the architectural intent would otherwise be easy to miss.
- Use a progressive-learning comment style: explain what the code is doing at that stage and why the stage matters to the pattern.
- Avoid routine line-by-line comments that restate obvious code.

## Final output standard

- When an example produces a final reader-facing output, end with a short outcome paragraph that states what happened in the scenario.
- Follow it with a short learning paragraph that explains what the reader should take away about the architectural pattern.
- Keep both paragraphs concise and specific to the executed example; do not drift into generic AI advice.
- If the example already shows structured tables or fields, treat these paragraphs as interpretation, not duplication.
- Keep labels in one layer only: either the print/output wrapper adds `Outcome:` and `Learning:` or the helper text does, but never both.

## Writing standard

- Prioritize enterprise architectural relevance over generic AI commentary.
- Keep definitions precise and implementation-oriented.
- Separate concept explanation from tool-specific examples.
