import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "10-error-recovery-and-resilience" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("error_recovery_and_resilience_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ErrorRecoveryAndResilienceSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_recovery_policy()
        cases = module.load_recovery_cases()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_catalog_contains_dependency_rule(self):
        module = load_example_module()
        policy = module.load_recovery_policy()
        rules = module.build_recovery_catalog(policy)
        error_codes = [rule.error_code for rule in rules]

        self.assertIn("dependency_unavailable", error_codes)

    def test_upstream_outage_trips_circuit_breaker_and_fallback(self):
        module = load_example_module()
        policy = module.load_recovery_policy()
        case = module.load_recovery_cases()[module.DEFAULT_CASE_ID]
        workflow_result = module.execute_recovery_workflow(case, policy)
        flat_decision = module.build_flat_executor_decision(case)

        self.assertEqual(workflow_result.recovery_decision.final_decision, "recovered_via_fallback")
        self.assertEqual(workflow_result.recovery_decision.recovery_path, "circuit_breaker_then_fallback")
        self.assertEqual(flat_decision.final_decision, "workflow_failed")
        self.assertIn("circuit breaker opened", workflow_result.recovery_decision.rationale[1])

    def test_validation_error_escalates_without_retry(self):
        module = load_example_module()
        policy = module.load_recovery_policy()
        case = module.load_recovery_cases()["maintenance-invalid-request-escalation"]
        workflow_result = module.execute_recovery_workflow(case, policy)

        self.assertEqual(workflow_result.recovery_decision.final_decision, "escalated_to_human")
        self.assertEqual(workflow_result.recovery_decision.assigned_owner, "maintenance planning")
        self.assertIn("no retry was attempted", workflow_result.recovery_decision.rationale[1])

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_recovery_policy()
        cases = module.load_recovery_cases()
        case = cases[module.DEFAULT_CASE_ID]
        contract_text = module.build_recovery_contract(case, policy)
        flat_decision = module.build_flat_executor_decision(case)
        workflow_result = module.execute_recovery_workflow(case, policy)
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