import importlib.util
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "04-safety-and-governance" / "08-explainability-and-interpretability" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("explainability_and_interpretability_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ExplainabilityAndInterpretabilitySmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_explainability_policy()
        cases = module.load_advisory_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_missing_explanation_is_held(self):
        module = load_example_module()
        policy = module.load_explainability_policy()
        case = module.load_advisory_cases()[module.DEFAULT_CASE_ID]
        flat = module.build_flat_route(case, policy)
        result = module.evaluate_explainability(case, policy)
        self.assertEqual(flat.final_decision, "release_decision")
        self.assertEqual(result.final_decision, "hold_for_explanation")

    def test_low_confidence_escalates(self):
        module = load_example_module()
        policy = module.load_explainability_policy()
        case = module.load_advisory_cases()["loan-advice-low-confidence"]
        result = module.evaluate_explainability(case, policy)
        self.assertEqual(result.explanation_boundary, "confidence_threshold")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_explainability_policy()
        cases = module.load_advisory_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.evaluate_explainability(case, policy)
        report = module.validate_decision(case, result)
        artifact = module.build_pattern_artifact(case, module.build_flat_route(case, policy), result, report, module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, report), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()