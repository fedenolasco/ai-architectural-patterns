import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "12-memory-and-state-management" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("memory_and_state_management_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class MemoryAndStateManagementSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_state_policy()
        cases = module.load_service_cases()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_handoff_case_preserves_active_owner(self):
        module = load_example_module()
        policy = module.load_state_policy()
        case = module.load_service_cases()[module.DEFAULT_CASE_ID]
        workflow_result = module.execute_stateful_workflow(case, policy)
        flat_decision = module.build_flat_executor_decision(case, policy)

        self.assertEqual(workflow_result.dispatch_decision.final_decision, "continue_with_current_owner")
        self.assertEqual(workflow_result.dispatch_decision.assigned_owner, "onsite-coordination-desk")
        self.assertEqual(flat_decision.final_decision, "dispatch_standard_technician")
        self.assertEqual(workflow_result.dispatch_decision.state_path, "shared")

    def test_repeat_failure_routes_to_specialist(self):
        module = load_example_module()
        policy = module.load_state_policy()
        case = module.load_service_cases()["service-repeat-failure-specialist"]
        workflow_result = module.execute_stateful_workflow(case, policy)

        self.assertEqual(workflow_result.dispatch_decision.final_decision, "dispatch_specialist")
        self.assertEqual(workflow_result.dispatch_decision.assigned_owner, "advanced field engineering")
        self.assertIn("prior failed visits", workflow_result.dispatch_decision.rationale[0])

    def test_policy_rule_requires_certified_technician(self):
        module = load_example_module()
        policy = module.load_state_policy()
        case = module.load_service_cases()["service-certified-tech-required"]
        workflow_result = module.execute_stateful_workflow(case, policy)

        self.assertEqual(workflow_result.dispatch_decision.final_decision, "dispatch_certified_technician")
        self.assertEqual(workflow_result.dispatch_decision.assigned_owner, "field service dispatch")
        self.assertEqual(workflow_result.dispatch_decision.state_path, "semantic")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_state_policy()
        cases = module.load_service_cases()
        case = cases[module.DEFAULT_CASE_ID]
        contract_text = module.build_state_contract(case, policy)
        flat_decision = module.build_flat_executor_decision(case, policy)
        workflow_result = module.execute_stateful_workflow(case, policy)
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