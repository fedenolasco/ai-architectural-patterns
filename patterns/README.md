# Pattern Library Structure

The `patterns/` directory mirrors the staged taxonomy defined in `docs/enterprise-architectural-patterns-toc.md`.

Each stage folder contains the directories for the patterns in that stage. As the repository matures, each pattern directory should gain its own `README.md`, references, diagrams, and public examples where useful.

The default lightweight pattern template is:

- `README.md`
- `example.py` when a minimal script is the clearest executable slice
- optional public assets or sample data only when the example genuinely needs them

Pattern implementation conventions:

- prefer the smallest existing SDK abstraction that demonstrates the pattern clearly instead of rebuilding common framework behavior
- prefer pattern-scoped `data/` or sample-data folders over large hard-coded datasets when external data improves readability or reuse
- keep hard-coded values only when a fully self-contained example is the clearest teaching device
- include a module-level header and progressive-learning comments before each initialization block and main function, with extra comments for pattern-critical logic
- use comments to explain both what happens at a given stage and why that stage matters for learning the pattern
- choose the delivery format deliberately: `.py` for linear runnable learning, notebooks for stepwise inspection, and Streamlit for interactive exploration
- document the chosen format and rationale in the pattern README so future contributors can see why that platform was selected
- choose the teaching data shape deliberately: structured for table- and query-driven learning, unstructured for document and semantic learning, hybrid when both are needed to teach the pattern well
- document the chosen data shape and rationale in the pattern README so future contributors can see why that data model was selected
- choose the storage platform deliberately: vector DB for semantic retrieval patterns, graph DB for relationship and traversal patterns, hybrid platforms only when both vector and source-data behavior are essential to the lesson
- document the chosen storage platform and rationale in the pattern README so future contributors can see why that platform surface was selected
- prefer the smallest platform footprint that still demonstrates the pattern truthfully; use local stand-ins when the database product itself is not the lesson
- prefer one short canonical implementation for each pattern unless a second implementation teaches a meaningful comparison across SDKs, orchestration styles, or platform choices
- include offline fallback logic only when it materially improves learning, portability, or testability enough to justify the added code
- when multiple implementations exist, document what the learner should compare and why both versions are included

Keep the template sparse so the repository fills with implemented patterns rather than placeholders.
