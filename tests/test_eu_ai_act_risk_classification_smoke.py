import importlib.util
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "04-safety-and-governance" / "05-eu-ai-act-risk-classification" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("eu_ai_act_risk_classification_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class EuAiActRiskClassificationSmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_risk_policy()
        cases = module.load_use_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_unacceptable_use_case_is_rejected(self):
        module = load_example_module()
        policy = module.load_risk_policy()
        case = module.load_use_cases()["hr-emotion-inference"]
        result = module.classify_use_case(case, policy)
        self.assertEqual(result.final_decision, "reject_deployment")

    def test_high_risk_use_case_requires_high_risk_controls(self):
        module = load_example_module()
        policy = module.load_risk_policy()
        case = module.load_use_cases()[module.DEFAULT_CASE_ID]
        flat = module.build_flat_route(case, policy)
        result = module.classify_use_case(case, policy)
        self.assertEqual(flat.final_decision, "allow_standard_controls")
        self.assertEqual(result.risk_boundary, "high_risk")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_risk_policy()
        cases = module.load_use_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.classify_use_case(case, policy)
        report = module.validate_classification(case, result)
        artifact = module.build_pattern_artifact(case, module.build_flat_route(case, policy), result, report, module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, report), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()