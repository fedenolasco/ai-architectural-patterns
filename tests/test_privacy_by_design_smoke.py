import importlib.util
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "04-safety-and-governance" / "03-privacy-by-design" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("privacy_by_design_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class PrivacyByDesignSmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_privacy_policy()
        cases = module.load_outreach_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_restricted_field_is_minimized(self):
        module = load_example_module()
        policy = module.load_privacy_policy()
        case = module.load_outreach_cases()[module.DEFAULT_CASE_ID]
        flat_decision = module.build_flat_route(case, policy)
        result = module.evaluate_privacy_controls(case, policy)
        self.assertIn("ssn", flat_decision.permitted_fields)
        self.assertEqual(result.decision.final_decision, "minimize_and_continue")

    def test_unsupported_purpose_is_blocked(self):
        module = load_example_module()
        policy = module.load_privacy_policy()
        case = module.load_outreach_cases()["cross-sell-purpose-blocked"]
        result = module.evaluate_privacy_controls(case, policy)
        self.assertEqual(result.decision.final_decision, "block")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_privacy_policy()
        cases = module.load_outreach_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.evaluate_privacy_controls(case, policy)
        artifact = module.build_pattern_artifact(case, module.build_privacy_contract(case, policy), module.build_flat_route(case, policy), result, module.validate_workflow_result(case, result), module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, module.validate_workflow_result(case, result)), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()