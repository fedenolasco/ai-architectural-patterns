import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "04-hybrid-context-architecture" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("hybrid_context_architecture_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class HybridContextArchitectureSmokeTest(unittest.TestCase):
    def test_vector_path_surfaces_credit_risk_policy(self):
        module = load_example_module()
        corpus = module.load_policy_corpus()
        results = module.vector_retrieve(
            "which policy governs high-risk loan approvals",
            corpus,
            top_k=2,
        )
        self.assertGreaterEqual(len(results), 1)
        top_chunk, score = results[0]
        self.assertEqual(top_chunk.chunk_id, "credit-risk-policy")
        self.assertGreater(score, 0.0)

    def test_graph_path_surfaces_required_approvers(self):
        module = load_example_module()
        graph = module.load_entity_graph()
        path = module.graph_traverse(graph, "applicant-a200")
        relations = [rel for _, rel, _ in path]
        self.assertIn("assigned_to_officer", relations)
        self.assertIn("requires_risk_director", relations)
        self.assertIn("escalated_to_committee", relations)

    def test_hybrid_context_contains_both_policy_and_graph_facts(self):
        module = load_example_module()
        corpus = module.load_policy_corpus()
        graph = module.load_entity_graph()
        vector_results = module.vector_retrieve(
            "which policy governs high-risk loan approvals", corpus, top_k=2
        )
        graph_path = module.graph_traverse(graph, "applicant-a200")
        context = module.assemble_hybrid_context(graph, vector_results, graph_path)
        self.assertIn("Policy Evidence", context)
        self.assertIn("Applicant Risk Relationships", context)
        self.assertIn("credit-risk-policy", context)
        self.assertIn("assigned_to_officer", context)

    def test_local_fallback_mentions_both_policy_source_and_approvers(self):
        module = load_example_module()
        corpus = module.load_policy_corpus()
        graph = module.load_entity_graph()
        vector_results = module.vector_retrieve(
            "which policy governs high-risk loan approvals", corpus, top_k=2
        )
        graph_path = module.graph_traverse(graph, "applicant-a200")
        answer = module.answer_with_local_logic(
            graph, vector_results, graph_path,
            "What is the credit risk exposure for applicant A-200 and which policy governs high-risk loan approvals?",
        )
        self.assertIn("Credit Risk Policy Manual", answer)
        self.assertIn("Senior Credit Officer Chen", answer)
        self.assertIn("Regional Risk Director Patel", answer)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        query = "What is the credit risk exposure for applicant A-200 and which policy governs high-risk loan approvals?"
        corpus = module.load_policy_corpus()
        graph = module.load_entity_graph()
        vector_results = module.vector_retrieve(query, corpus, top_k=2)
        graph_path = module.graph_traverse(graph, "applicant-a200")
        context = module.assemble_hybrid_context(graph, vector_results, graph_path)
        answer_label = "Grounded answer (local fallback, hybrid context):"
        answer = module.answer_with_local_logic(graph, vector_results, graph_path, query)
        outcome = module.render_outcome_summary(graph, query, vector_results, graph_path, answer_label)
        learning = module.render_learning_summary(vector_results, graph_path)

        artifact = module.build_pattern_artifact(
            graph,
            query,
            vector_results,
            graph_path,
            context,
            answer_label,
            answer,
            outcome,
            learning,
        )

        section_titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", section_titles)
        self.assertIn("Learning", section_titles)


if __name__ == "__main__":
    unittest.main()
