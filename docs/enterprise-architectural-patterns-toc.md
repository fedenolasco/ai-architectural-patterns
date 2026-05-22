# Unified Table of Contents for Enterprise Architectural Patterns

This document consolidates the architectural patterns and architecture-critical practices described across the portfolio site and selected PDF study sources into one progressive table of contents for the enterprise as a whole, spanning architecture, governance, platform, security, delivery, and operational optimization from data grounding and retrieval foundations through agent design and economic control.

## Stage 1 - Knowledge Foundation

### 1. Vector RAG (Baseline)
Vector RAG is the starting retrieval pattern for AI-enabled enterprise solutions, using embedding similarity to find relevant content quickly for simple single-hop questions, but it also exposes the limitations the enterprise must address when reasoning depends on explicit relationships, lineage, and multi-hop context across connected data domains.

Source: public_html/course.html, public_html/knowledge-graph.html

### 2. Semantic Enrichment
Semantic Enrichment is the pattern of mapping raw enterprise data to business meaning through ontologies, taxonomies, and harmonized definitions so that downstream data products, knowledge graphs, and AI systems operate on shared concepts rather than disconnected schemas, which is essential when the enterprise needs consistent interpretation across platforms, plants, business units, or regulatory contexts.

Source: public_html/course.html, public_html/knowledge-graph.html

### 3. Knowledge Graphs
Knowledge Graphs provide the structural pattern for representing enterprise entities and their relationships as navigable connected knowledge, enabling deterministic traversal, dependency analysis, and cross-domain reasoning when the solution must go beyond document lookup and instead explain how data, processes, assets, obligations, or risks relate to one another.

Source: public_html/course.html, public_html/knowledge-graph.html

### 4. Hybrid Context Architecture
Hybrid Context Architecture is the core pattern that combines knowledge graphs, vector retrieval, and agentic reasoning so that simple questions can use low-friction similarity search while complex and relationship-dependent questions are grounded in structured enterprise knowledge, making it the primary architectural upgrade from flat RAG for teams designing reliable enterprise AI systems.

Source: public_html/course.html, public_html/knowledge-graph.html, public_html/industry-use-cases.html

### 5. Graph-Grounded Retrieval
Graph-Grounded Retrieval is the pattern of retrieving context by traversing verified relationship paths before invoking LLM reasoning, which gives the enterprise an auditable and lower-hallucination retrieval mechanism for regulated or high-consequence workloads where the answer must reflect known links among data entities rather than loose semantic proximity alone.

Source: public_html/course.html, public_html/knowledge-graph.html

### 6. Context Engineering
Context Engineering is the pattern of deliberately designing how retrieved information, prompt structure, ranking logic, and grounding controls are assembled before the model responds, which gives the enterprise a disciplined way to improve relevance, reduce contamination, and treat context quality as an architectural variable rather than an afterthought inside the prompt.

Source: documents/Patterns - CIS642 - Context Engineering With RAG.pdf

### 7. Zero-ETL Retrieval
Zero-ETL Retrieval is the pattern of keeping embeddings and vector-capable search close to the systems where data already lives instead of copying content into separate retrieval stores, allowing the enterprise to reduce duplication, simplify synchronization, preserve security boundaries, and distribute queries across native platforms more defensibly.

Source: documents/Patterns - CIS642 - Context Engineering With RAG.pdf

## Stage 2 - Building Reliable Agents

### 8. Specification Precision
Specification Precision is the pattern of expressing goals, constraints, inputs, outputs, and success criteria in a form that minimizes ambiguity, allowing enterprise teams to turn vague automation demands into controllable system behavior and to reduce cost, failure, and rework before orchestration, tooling, or evaluation layers are added.

Source: public_html/course.html, public_html/knowledge-graph.html

### 9. Functional Correctness
Functional Correctness is the quality pattern that defines whether an agentic or AI-assisted solution produces the right output under stated constraints, giving enterprise teams a measurable engineering target that links business expectations to architecture decisions instead of relying on informal judgments that a system "works well enough."

Source: public_html/course.html, public_html/knowledge-graph.html

### 10. Task Decomposition
Task Decomposition is the pattern of splitting a complex goal into atomic, independently verifiable steps so that each part of the workflow can be executed, checked, and improved with less drift and lower token waste, which is fundamental for enterprise teams building dependable pipelines, analytic copilots, or agentic processes over complex data tasks.

Source: public_html/course.html, public_html/knowledge-graph.html, public_html/industry-use-cases.html

### 11. Hierarchical Conductor Models
Hierarchical Conductor Models are the orchestration pattern in which a supervising agent or controller holds the plan and delegates bounded tasks to specialized workers, allowing the enterprise to impose accountability, reduce conflicting outputs, and maintain directional control across multi-step or multi-agent workflows.

Source: public_html/course.html

### 12. Multi-Agent Coordination
Multi-Agent Coordination is the collaboration pattern that defines how multiple agents share state, pass messages, trigger handoffs, and avoid duplicate or conflicting work, which matters whenever a solution spans several specialized components that must collectively operate over the same business objective or enterprise landscape.

Source: public_html/course.html

### 13. Assistant and Ambient Agent Architecture
Assistant and Ambient Agent Architecture is the deployment pattern that distinguishes foreground copilots from background autonomous agents and clarifies when a system should augment human work directly, automate tasks event-by-event in the background, or combine both modes in a hybrid operating model.

Source: documents/Patterns - Cornell CIS643 - Agents.pdf

### 14. Agent Communication Protocols
Agent Communication Protocols are the interoperability pattern for discovery, authentication, and cross-platform exchange among agents and tools, helping the enterprise avoid brittle custom bridges and instead design solutions that remain composable as ecosystems expand across vendors, platforms, and internal services.

Source: public_html/course.html, public_html/industry-use-cases.html

### 15. Tool Use Architecture
Tool Use Architecture is the pattern that governs how agents invoke APIs, databases, file systems, and execution environments through explicit capability descriptions, schema validation, and permission scoping, which is essential for the enterprise because value is created when reasoning safely translates into bounded action on real systems.

Source: public_html/course.html

### 16. Failure Pattern Recognition
Failure Pattern Recognition is the resilience pattern of classifying recurring agent failure modes such as hallucination, context loss, goal drift, and tool misuse so that teams can design mitigations systematically rather than treating breakdowns as isolated surprises discovered only after deployment.

Source: public_html/course.html, public_html/knowledge-graph.html

### 17. Error Recovery and Resilience
Error Recovery and Resilience is the pattern that defines what the system does after something goes wrong through fallbacks, retries, circuit breakers, and escalation paths, allowing the enterprise to prevent one local fault from cascading into a wider operational failure across data pipelines, agents, or integrated business systems.

Source: public_html/course.html

### 18. Context Drift
Context Drift is the degradation pattern in which output quality weakens as chains become longer and context accumulates beyond what the system can manage cleanly, which enterprise architecture teams must account for when designing long-running workflows, conversational memory, or multi-stage reasoning systems that can silently lose alignment over time.

Source: public_html/course.html, public_html/knowledge-graph.html

### 19. Memory and State Management
Memory and State Management is the pattern of deciding how working, episodic, semantic, and shared state are stored, retrieved, compressed, and handed across steps or sessions, giving the enterprise a practical countermeasure to context drift and the foundation for coherent behavior across longer-lived interactions.

Source: public_html/course.html

## Stage 3 - Evaluate and Observe

### 20. Agentic Evaluation
Agentic Evaluation is the quality-gate pattern of testing outputs against explicit success criteria at each relevant step or slice of the workflow, enabling enterprise teams to prove whether an AI-enabled solution meets its intended operating standard before it becomes part of a production data or decisioning environment.

Source: public_html/course.html, public_html/knowledge-graph.html

### 21. Agentic Observability
Agentic Observability is the transparency pattern that traces reasoning steps, tool calls, token usage, branches, and system behavior so that the enterprise can audit operations, diagnose defects, and create a governable operating model instead of a black-box automation layer.

Source: public_html/course.html, public_html/knowledge-graph.html

## Stage 4 - Safety and Governance

### 22. Trust and Security Design
Trust and Security Design is the boundary-setting pattern that determines what the system can see, what it can do, and when it must stop or escalate, giving the enterprise the governing frame needed to align autonomous behavior with risk tolerance, security policy, and operational accountability.

Source: public_html/course.html, public_html/knowledge-graph.html

### 23. Agent Identity
Agent Identity is the pattern of assigning each agent explicit identity, authentication, permissions, and auditability so that the enterprise can manage access and responsibility in multi-agent or tool-using environments where anonymous execution would create unacceptable security and compliance gaps.

Source: public_html/course.html

### 24. Privacy by Design
Privacy by Design is the data protection pattern of embedding minimization, purpose limitation, and controlled access directly into architecture before model interaction occurs, which is a core concern for enterprise teams working in regulated sectors where sensitive data cannot be treated as a secondary implementation detail.

Source: public_html/course.html, public_html/knowledge-graph.html

### 25. GDPR and Regulatory Compliance
GDPR and Regulatory Compliance is the constraint pattern that shapes what data can be processed, retained, and surfaced and under which conditions, requiring enterprise teams to treat legal obligations as a primary architecture input rather than a late-stage review layer.

Source: public_html/course.html, public_html/knowledge-graph.html

### 26. EU AI Act Risk Classification
EU AI Act Risk Classification is the governance pattern of classifying the AI system by regulatory risk before deployment so that required controls, documentation, monitoring, and oversight are determined up front, which gives the enterprise a structured gate for deciding how strict the rest of the solution architecture must be.

Source: public_html/course.html

### 27. Model Governance
Model Governance is the lifecycle control pattern for deciding which models are approved, benchmarked, versioned, monitored, and deprecated, allowing the enterprise to separate operational model stewardship from runtime routing and to ensure that only trusted models are eligible for use.

Source: public_html/course.html

### 28. Human Oversight Controls
Human Oversight Controls is the intervention pattern that ensures people can understand, monitor, override, or halt high-risk AI behavior at the right points in the workflow, giving the enterprise a concrete mechanism for combining automation with accountable human authority.

Source: public_html/course.html, public_html/industry-use-cases.html

### 29. Explainability and Interpretability
Explainability and Interpretability is the communication pattern that makes outputs, reasoning basis, and confidence understandable to regulators, users, and decision-makers, which enterprise teams must account for when the system supports material business actions that require inspection, trust, or legal defensibility.

Source: public_html/course.html

### 30. Inference Guardrails
Inference Guardrails is the runtime protection pattern that validates inputs, filters outputs, and applies thresholds or policy checks before action is taken, giving the enterprise the final defensive layer between plausible model reasoning and harmful real-world execution.

Source: public_html/course.html, public_html/knowledge-graph.html

## Stage 5 - Economics and Optimization

### 31. Token Economics
Token Economics is the cost-modeling pattern for understanding how context size, model choice, and workflow design affect inference spend, enabling the enterprise to turn AI cost from a vague concern into a measurable design variable that can be optimized alongside quality and latency.

Source: public_html/course.html, public_html/knowledge-graph.html

### 32. FinOps for AI
FinOps for AI is the operational finance pattern that applies budget controls, usage attribution, and optimization loops to AI workloads, allowing the enterprise to connect technical design choices with business accountability for spend across teams, models, and platforms.

Source: public_html/course.html, public_html/knowledge-graph.html

### 33. Token Arbitrage
Token Arbitrage is the routing pattern of selecting the cheapest model that still delivers adequate quality for a given sub-task, giving the enterprise a practical mechanism for balancing performance with spend across multi-step solutions where not every operation needs the most expensive reasoning model.

Source: public_html/course.html, public_html/knowledge-graph.html, public_html/industry-use-cases.html

### 34. Cloud Cost Optimisation
Cloud Cost Optimisation is the infrastructure efficiency pattern of using batching, caching, asynchronous queues, and platform-level cost controls to lower per-inference or per-workflow cost without degrading output quality, which is how the enterprise ensures that financial improvements are sustained beyond model routing alone.

Source: public_html/course.html, public_html/knowledge-graph.html

### 35. Application Rationalization
Application Rationalization is the portfolio governance pattern of deciding which enterprise applications should be augmented, replaced, consolidated, or retired in light of AI capabilities, giving the enterprise a strategic lens for ensuring investment goes to the highest-value architecture targets instead of increasing shadow IT and fragmented spend.

Source: public_html/course.html, public_html/knowledge-graph.html
