import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "03-task-decomposition" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("task_decomposition_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TaskDecompositionSmokeTest(unittest.TestCase):
    def test_task_plan_contains_atomic_steps(self):
        module = load_example_module()
        plan = module.build_task_plan()

        self.assertEqual(
            plan,
            [
                "validate_required_artifacts",
                "assess_blast_radius",
                "assess_schedule_safety",
                "determine_final_route",
            ],
        )

    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_change_policy()
        requests = module.load_change_requests()
        reports = module.run_reference_suite(requests, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_missing_rollback_plan_causes_reject(self):
        module = load_example_module()
        policy = module.load_change_policy()
        request = module.load_change_requests()["change-payroll-hotfix"]
        workflow = module.execute_decomposed_plan(request, policy)

        self.assertEqual(workflow.route_decision.final_route, "reject")
        self.assertEqual(workflow.route_decision.assigned_owner, "release manager")
        self.assertIn("rollback_plan", workflow.artifact_check.missing_items)

    def test_decomposition_catches_dependency_risk_shortcut_misses(self):
        module = load_example_module()
        policy = module.load_change_policy()
        request = module.load_change_requests()[module.DEFAULT_CHANGE_ID]
        shortcut = module.build_shortcut_route(request, policy)
        workflow = module.execute_decomposed_plan(request, policy)

        self.assertEqual(shortcut.final_route, "standard_approve")
        self.assertEqual(workflow.route_decision.final_route, "cab_review")
        self.assertIn("dependency count exceeds standard threshold", workflow.risk_assessment.reasons)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_change_policy()
        requests = module.load_change_requests()
        request = requests[module.DEFAULT_CHANGE_ID]
        contract_text = module.build_decomposition_contract(request, policy)
        shortcut_route = module.build_shortcut_route(request, policy)
        workflow_result = module.execute_decomposed_plan(request, policy)
        validation_report = module.validate_workflow_result(request, workflow_result)
        suite_results = module.run_reference_suite(requests, policy)
        outcome = module.render_outcome_summary(request, workflow_result, validation_report)
        learning = module.render_learning_summary(shortcut_route, workflow_result)

        artifact = module.build_pattern_artifact(
            request,
            contract_text,
            shortcut_route,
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