import importlib.util
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "05-graph-grounded-retrieval" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("graph_grounded_retrieval_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class GraphGroundedRetrievalSmokeTest(unittest.TestCase):
    def test_retrieval_record_contains_approved_for_hop(self):
        module = load_example_module()
        graph = module.load_drug_graph()
        record = module.graph_grounded_retrieve(graph, "compound-metformin")
        relations = [h.relation for h in record.hops]
        self.assertIn("approved_for", relations)

    def test_retrieval_record_contains_interaction_and_adverse_event(self):
        module = load_example_module()
        graph = module.load_drug_graph()
        record = module.graph_grounded_retrieve(graph, "compound-metformin")
        relations = [h.relation for h in record.hops]
        self.assertIn("has_known_interaction", relations)
        self.assertIn("may_precipitate", relations)

    def test_retrieval_record_carries_regulatory_evidence_sources(self):
        module = load_example_module()
        graph = module.load_drug_graph()
        record = module.graph_grounded_retrieve(graph, "compound-metformin")
        evidence_labels = {h.evidence_source_label for h in record.hops}
        # At least one hop must reference the FDA prescribing information.
        self.assertTrue(
            any("FDA" in label for label in evidence_labels),
            f"Expected FDA reference in evidence sources, got: {evidence_labels}",
        )

    def test_context_text_contains_retrieval_section_header(self):
        module = load_example_module()
        graph = module.load_drug_graph()
        record = module.graph_grounded_retrieve(graph, "compound-metformin")
        context = record.to_context_text()
        self.assertIn("Graph-Grounded Retrieval Record", context)
        self.assertIn("compound-metformin", context)

    def test_local_fallback_surfaces_interaction_and_adverse_event(self):
        module = load_example_module()
        graph = module.load_drug_graph()
        record = module.graph_grounded_retrieve(graph, "compound-metformin")
        answer = module.answer_with_local_logic(
            record,
            "Can metformin be administered to a patient with type 2 diabetes scheduled for contrast imaging?",
        )
        self.assertIn("Iodinated Contrast Agent", answer)
        self.assertIn("Lactic Acidosis", answer)
        self.assertIn("FDA", answer)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        query = "Can metformin be administered to a patient with type 2 diabetes scheduled for contrast imaging?"
        graph = module.load_drug_graph()
        record = module.graph_grounded_retrieve(graph, "compound-metformin")
        context = record.to_context_text()
        answer_label = "Grounded answer (local fallback, graph-grounded context):"
        answer = module.answer_with_local_logic(record, query)
        outcome = module.render_outcome_summary(query, record, answer_label)
        learning = module.render_learning_summary(record)

        artifact = module.build_pattern_artifact(
            query,
            record,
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
