import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "07-zero-etl-retrieval" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("zero_etl_retrieval_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ZeroEtlRetrievalSmokeTest(unittest.TestCase):
    def test_federated_retrieve_returns_hits_for_each_source(self):
        module = load_example_module()
        results = module.federated_retrieve(
            "What signals show the Northwind renewal is at risk and what should the rep do next?",
            top_k_per_source=2,
        )
        self.assertIn("crm", results)
        self.assertIn("customer_success", results)
        self.assertGreaterEqual(len(results["crm"]), 1)
        self.assertGreaterEqual(len(results["customer_success"]), 1)

    def test_crm_and_customer_success_keep_source_local_hits(self):
        module = load_example_module()
        results = module.federated_retrieve(
            "What signals show the Northwind renewal is at risk and what should the rep do next?",
            top_k_per_source=2,
        )
        self.assertTrue(all(hit.system == "crm" for hit in results["crm"]))
        self.assertTrue(all(hit.system == "customer_success" for hit in results["customer_success"]))
        crm_ids = {hit.record_id for hit in results["crm"]}
        cs_ids = {hit.record_id for hit in results["customer_success"]}
        self.assertIn("crm-northwind-renewal", crm_ids)
        self.assertIn("cs-northwind-support", cs_ids)

    def test_federated_context_contains_both_source_sections(self):
        module = load_example_module()
        results = module.federated_retrieve(
            "What signals show the Northwind renewal is at risk and what should the rep do next?",
            top_k_per_source=2,
        )
        context = module.assemble_federated_context(results)
        self.assertIn("No centralized copied index was used", context)
        self.assertIn("=== CRM Results ===", context)
        self.assertIn("=== Customer Success Results ===", context)

    def test_local_fallback_mentions_evidence_from_both_sources(self):
        module = load_example_module()
        results = module.federated_retrieve(
            "What signals show the Northwind renewal is at risk and what should the rep do next?",
            top_k_per_source=2,
        )
        answer = module.answer_with_local_logic(
            "What signals show the Northwind renewal is at risk and what should the rep do next?",
            results,
        )
        self.assertIn("Northwind Q3 renewal opportunity", answer)
        self.assertIn("Northwind open escalation summary", answer)
        self.assertIn("executive business review", answer)
        self.assertIn("P1 support escalation", answer)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        query = "What signals show the Northwind renewal is at risk and what should the rep do next?"
        results = module.federated_retrieve(query, top_k_per_source=2)
        context = module.assemble_federated_context(results)
        answer_label = "Grounded answer (local fallback, zero-ETL federated context):"
        answer = module.answer_with_local_logic(query, results)
        outcome = module.render_outcome_summary(query, results, answer_label)
        learning = module.render_learning_summary(results)

        artifact = module.build_pattern_artifact(
            query,
            results,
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
