import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "03-knowledge-graphs" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("knowledge_graphs_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class KnowledgeGraphsSmokeTest(unittest.TestCase):
    def test_traversal_returns_expected_vendor_and_system(self):
        module = load_example_module()
        graph = module.build_demo_graph()

        traversal = module.traverse_alert_response(graph, "turbine-t100")

        self.assertEqual(traversal.vendor_id, "vendor-apex")
        self.assertEqual(traversal.system_id, "system-cmms")
        self.assertEqual(traversal.path[0], ("turbine-t100", "has_alert", "alert-vibration-repeat"))

    def test_local_fallback_uses_traversed_graph_facts(self):
        module = load_example_module()
        graph = module.build_demo_graph()
        traversal = module.traverse_alert_response(graph, "turbine-t100")

        answer = module.answer_with_local_logic(
            graph,
            traversal,
            "Which vendor should handle the repeated vibration alert for turbine T-100, and where is the work order recorded?",
        )

        self.assertIn("Apex Field Services", answer)
        self.assertIn("Field Service CMMS", answer)
        self.assertIn("WO-2041", answer)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        graph = module.build_demo_graph()
        query = "Which vendor should handle the repeated vibration alert for turbine T-100, and where is the work order recorded?"
        traversal = module.traverse_alert_response(graph, "turbine-t100")
        context = module.format_graph_context(graph, traversal)
        answer_label = "Grounded answer (local fallback, using the traversed graph path):"
        answer = module.answer_with_local_logic(graph, traversal, query)
        outcome = module.render_outcome_summary(graph, query, traversal, answer_label)
        learning = module.render_learning_summary(graph, traversal)

        artifact = module.build_pattern_artifact(
            graph,
            query,
            traversal,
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