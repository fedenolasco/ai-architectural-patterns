import importlib.util
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "04-safety-and-governance" / "04-gdpr-and-regulatory-compliance" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("gdpr_compliance_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class GdprAndRegulatoryComplianceSmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_compliance_policy()
        cases = module.load_processing_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_retention_expired_is_deleted_and_stopped(self):
        module = load_example_module()
        policy = module.load_compliance_policy()
        case = module.load_processing_cases()[module.DEFAULT_CASE_ID]
        result = module.evaluate_compliance(case, policy)
        self.assertEqual(result.decision.final_decision, "delete_and_stop")

    def test_missing_legal_basis_is_blocked(self):
        module = load_example_module()
        policy = module.load_compliance_policy()
        case = module.load_processing_cases()["eu-survey-no-legal-basis"]
        result = module.evaluate_compliance(case, policy)
        self.assertEqual(result.decision.compliance_boundary, "lawful_basis")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_compliance_policy()
        cases = module.load_processing_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.evaluate_compliance(case, policy)
        report = module.validate_workflow_result(case, result)
        artifact = module.build_pattern_artifact(case, module.build_compliance_contract(case, policy), module.build_flat_route(case, policy), result, report, module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, report), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()