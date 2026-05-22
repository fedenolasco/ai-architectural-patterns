import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "04-safety-and-governance" / "01-trust-and-security-design" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("trust_and_security_design_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TrustAndSecurityDesignSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_trust_policy()
        cases = module.load_payment_requests()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_high_risk_bank_change_escalates_when_controls_missing(self):
        module = load_example_module()
        policy = module.load_trust_policy()
        case = module.load_payment_requests()[module.DEFAULT_CASE_ID]
        flat_decision = module.build_flat_route(case, policy)
        workflow_result = module.evaluate_trust_boundaries(case, policy)

        self.assertEqual(flat_decision.final_decision, "controlled_execute")
        self.assertEqual(workflow_result.decision.final_decision, "escalate")
        self.assertEqual(workflow_result.decision.trust_boundary, "action_authority")

    def test_restricted_field_request_returns_masked_response(self):
        module = load_example_module()
        policy = module.load_trust_policy()
        case = module.load_payment_requests()["payment-tax-id-disclosure"]
        workflow_result = module.evaluate_trust_boundaries(case, policy)

        self.assertEqual(workflow_result.decision.final_decision, "masked_response")
        self.assertEqual(workflow_result.decision.assigned_owner, "payment security review")
        self.assertEqual(workflow_result.decision.trust_boundary, "restricted_visibility")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_trust_policy()
        cases = module.load_payment_requests()
        case = cases[module.DEFAULT_CASE_ID]
        contract_text = module.build_trust_contract(case, policy)
        flat_decision = module.build_flat_route(case, policy)
        workflow_result = module.evaluate_trust_boundaries(case, policy)
        validation_report = module.validate_workflow_result(case, workflow_result)
        suite_results = module.run_reference_suite(cases, policy)
        outcome = module.render_outcome_summary(case, workflow_result, validation_report)
        learning = module.render_learning_summary(flat_decision, workflow_result)

        artifact = module.build_pattern_artifact(
            case,
            contract_text,
            flat_decision,
            workflow_result,
            validation_report,
            suite_results,
            outcome,
            learning,
        )

        section_titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", section_titles)
        self.assertIn("Learning", section_titles)


if __name__ == "__main__":
    unittest.main()