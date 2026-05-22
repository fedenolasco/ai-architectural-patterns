import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "01-vector-rag-baseline" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("vector_rag_baseline_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class VectorRagBaselineSmokeTest(unittest.TestCase):
    def test_retrieval_surfaces_maintenance_chunk(self):
        module = load_example_module()
        corpus = module.build_demo_corpus()

        retrieved = module.retrieve_context(
            "Which system records maintenance work orders for turbines?",
            corpus,
            top_k=2,
        )

        self.assertGreaterEqual(len(retrieved), 1)
        top_chunk, score = retrieved[0]
        self.assertEqual(top_chunk.chunk_id, "asset-operations")
        self.assertGreater(score, 0.0)

    def test_local_fallback_uses_top_chunk_text(self):
        module = load_example_module()
        corpus = module.build_demo_corpus()

        retrieved = module.retrieve_context(
            "Which system records maintenance work orders for turbines?",
            corpus,
            top_k=2,
        )

        answer = module.answer_with_local_logic(
            "Which system records maintenance work orders for turbines?",
            retrieved,
        )

        self.assertIn("Asset Operations Manual", answer)
        self.assertIn("maintenance management system", answer)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        corpus = module.build_demo_corpus()

        retrieved = module.retrieve_context(
            "Which system records maintenance work orders for turbines?",
            corpus,
            top_k=2,
        )
        context = module.format_context(retrieved)
        answer_label = "Grounded answer (local fallback, using the retrieved top matches):"
        answer = module.answer_with_local_logic(
            "Which system records maintenance work orders for turbines?",
            retrieved,
        )
        outcome = module.render_outcome_summary(
            "Which system records maintenance work orders for turbines?",
            retrieved,
            answer_label,
        )
        learning = module.render_learning_summary(retrieved)

        artifact = module.build_pattern_artifact(
            "Which system records maintenance work orders for turbines?",
            retrieved,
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