import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "06-context-engineering" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("context_engineering_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ContextEngineeringSmokeTest(unittest.TestCase):
    def test_naive_context_includes_contractor_policy_for_parental_leave_query(self):
        module = load_example_module()
        corpus = module.load_policy_corpus()
        ranked = module.rank_policy_chunks(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            corpus,
        )
        naive_context = module.assemble_naive_context(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            ranked,
            top_k=3,
        )
        self.assertIn("Contractor Leave Guidance", naive_context)

    def test_engineered_context_excludes_contractor_policy_for_full_time_employee(self):
        module = load_example_module()
        corpus = module.load_policy_corpus()
        profiles = module.load_employee_profiles()
        employee = profiles["employee-e104"]
        ranked = module.rank_policy_chunks(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            corpus,
        )
        engineered_context, selected, excluded = module.assemble_engineered_context(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            employee,
            ranked,
            top_k=3,
        )
        selected_ids = {chunk.chunk_id for chunk, _ in selected}
        excluded_ids = {chunk.chunk_id for chunk, _ in excluded}
        self.assertIn("parental-leave-full-time", selected_ids)
        self.assertIn("leave-approval-workflow", selected_ids)
        self.assertIn("parental-leave-contractors", excluded_ids)
        self.assertNotIn("Contractor Leave Guidance", engineered_context.split("=== Applicable Policy Evidence ===", 1)[1].split("=== Excluded Because Not Applicable ===", 1)[0])

    def test_engineered_context_contains_employee_facts_and_grounding_rule(self):
        module = load_example_module()
        corpus = module.load_policy_corpus()
        profiles = module.load_employee_profiles()
        employee = profiles["employee-e104"]
        ranked = module.rank_policy_chunks(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            corpus,
        )
        engineered_context, _, _ = module.assemble_engineered_context(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            employee,
            ranked,
            top_k=3,
        )
        self.assertIn("Grounding rule", engineered_context)
        self.assertIn("Employment type: full_time", engineered_context)
        self.assertIn("Tenure months: 18", engineered_context)

    def test_local_fallback_uses_engineered_selection(self):
        module = load_example_module()
        corpus = module.load_policy_corpus()
        profiles = module.load_employee_profiles()
        employee = profiles["employee-e104"]
        ranked = module.rank_policy_chunks(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            corpus,
        )
        _, selected, _ = module.assemble_engineered_context(
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
            employee,
            ranked,
            top_k=3,
        )
        answer = module.answer_with_local_logic(
            employee,
            selected,
            "Is employee E-104 eligible for paid parental leave and what approval is required?",
        )
        self.assertIn("employee-e104 is eligible", answer)
        self.assertIn("direct manager approval", answer)
        self.assertNotIn("not eligible", answer)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        query = "Is employee E-104 eligible for paid parental leave and what approval is required?"
        corpus = module.load_policy_corpus()
        profiles = module.load_employee_profiles()
        employee = profiles["employee-e104"]
        ranked = module.rank_policy_chunks(query, corpus)
        naive_context = module.assemble_naive_context(query, ranked, top_k=3)
        engineered_context, selected, excluded = module.assemble_engineered_context(query, employee, ranked, top_k=3)
        answer_label = "Grounded answer (local fallback, engineered context):"
        answer = module.answer_with_local_logic(employee, selected, query)
        outcome = module.render_outcome_summary(employee, selected, excluded, answer_label)
        learning = module.render_learning_summary(employee, ranked, selected, excluded)

        artifact = module.build_pattern_artifact(
            query,
            employee,
            ranked,
            selected,
            excluded,
            naive_context,
            engineered_context,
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
