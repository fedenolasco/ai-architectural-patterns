import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "02-semantic-enrichment" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("semantic_enrichment_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SemanticEnrichmentSmokeTest(unittest.TestCase):
    def test_enrichment_changes_top_rank_for_business_query(self):
        module = load_example_module()
        corpus = module.build_demo_corpus()
        query = "Which system is the system of record for maintenance work orders?"

        raw_retrieved = module.retrieve_context(query, corpus, top_k=2, text_builder=module.raw_search_text)
        enriched_retrieved = module.retrieve_context(query, corpus, top_k=2, text_builder=module.enriched_search_text)

        self.assertEqual(raw_retrieved[0][0].chunk_id, "erp-finance")
        self.assertEqual(enriched_retrieved[0][0].chunk_id, "maintenance-record")
        self.assertGreater(enriched_retrieved[0][1], raw_retrieved[0][1])

    def test_local_fallback_uses_enriched_top_match(self):
        module = load_example_module()
        corpus = module.build_demo_corpus()
        query = "Which system is the system of record for maintenance work orders?"

        enriched_retrieved = module.retrieve_context(query, corpus, top_k=2, text_builder=module.enriched_search_text)
        answer = module.answer_with_local_logic(query, enriched_retrieved)

        self.assertIn("Field Service CMMS", answer)
        self.assertIn("authoritative record for maintenance work", answer)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        corpus = module.build_demo_corpus()
        query = "Which system is the system of record for maintenance work orders?"

        raw_retrieved = module.retrieve_context(query, corpus, top_k=2, text_builder=module.raw_search_text)
        enriched_retrieved = module.retrieve_context(query, corpus, top_k=2, text_builder=module.enriched_search_text)
        context = module.format_context(enriched_retrieved)
        answer_label = "Grounded answer (local fallback, using the enriched top matches):"
        answer = module.answer_with_local_logic(query, enriched_retrieved)
        outcome = module.render_outcome_summary(query, raw_retrieved, enriched_retrieved, answer_label)
        learning = module.render_learning_summary(raw_retrieved, enriched_retrieved)

        artifact = module.build_pattern_artifact(
            query,
            raw_retrieved,
            enriched_retrieved,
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