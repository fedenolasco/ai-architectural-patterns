import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "05-economics-and-optimization" / "01-token-economics" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("token_economics_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TokenEconomicsSmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_token_policy()
        cases = module.load_summarization_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_long_thread_is_optimized(self):
        module = load_example_module()
        policy = module.load_token_policy()
        case = module.load_summarization_cases()[module.DEFAULT_CASE_ID]
        flat = module.build_flat_route(case, policy)
        result = module.evaluate_token_economics(case, policy)
        self.assertGreater(flat.estimated_cost_usd, result.estimated_cost_usd)
        self.assertEqual(result.final_decision, "optimize_context_and_route")

    def test_extreme_premium_case_escalates_finance_review(self):
        module = load_example_module()
        policy = module.load_token_policy()
        case = module.load_summarization_cases()["extreme-context-finance-review"]
        result = module.evaluate_token_economics(case, policy)
        self.assertEqual(result.cost_boundary, "finance_escalation")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_token_policy()
        cases = module.load_summarization_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.evaluate_token_economics(case, policy)
        report = module.validate_decision(case, result)
        artifact = module.build_pattern_artifact(case, module.build_flat_route(case, policy), result, report, module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, report), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()