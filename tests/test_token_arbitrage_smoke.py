import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "05-economics-and-optimization" / "03-token-arbitrage" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("token_arbitrage_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TokenArbitrageSmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_routing_policy()
        cases = module.load_qualification_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_moderate_case_uses_balanced_model(self):
        module = load_example_module()
        policy = module.load_routing_policy()
        case = module.load_qualification_cases()[module.DEFAULT_CASE_ID]
        flat = module.build_flat_route(case, policy)
        result = module.evaluate_arbitrage(case, policy)
        self.assertEqual(flat.selected_model, "premium_reasoner")
        self.assertEqual(result.selected_model, "balanced_reasoner")

    def test_unsupported_case_escalates(self):
        module = load_example_module()
        policy = module.load_routing_policy()
        case = module.load_qualification_cases()["unsupported-ultra-complex-case"]
        result = module.evaluate_arbitrage(case, policy)
        self.assertEqual(result.routing_boundary, "coverage_gap")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_routing_policy()
        cases = module.load_qualification_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.evaluate_arbitrage(case, policy)
        report = module.validate_decision(case, result)
        artifact = module.build_pattern_artifact(case, module.build_flat_route(case, policy), result, report, module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, report), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()