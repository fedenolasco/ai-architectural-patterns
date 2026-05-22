import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "04-hierarchical-conductor-models" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("hierarchical_conductor_models_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class HierarchicalConductorModelsSmokeTest(unittest.TestCase):
    def test_conductor_plan_contains_specialist_workers(self):
        module = load_example_module()
        policy = module.load_campaign_policy()
        request = module.load_campaign_requests()[module.DEFAULT_CAMPAIGN_ID]
        worker_names = [task.worker_name for task in module.build_conductor_plan(request, policy)]

        self.assertEqual(worker_names, ["brand_safety_worker", "privacy_worker", "finance_worker"])

    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_campaign_policy()
        requests = module.load_campaign_requests()
        reports = module.run_reference_suite(requests, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_privacy_blocker_routes_to_reject(self):
        module = load_example_module()
        policy = module.load_campaign_policy()
        request = module.load_campaign_requests()[module.DEFAULT_CAMPAIGN_ID]
        workflow_result = module.execute_conductor_workflow(request, policy)

        self.assertEqual(workflow_result.conductor_decision.final_decision, "reject")
        self.assertEqual(workflow_result.conductor_decision.assigned_owner, "privacy office")
        self.assertIn(
            "personal data would be shared with a new vendor without a completed DPIA",
            workflow_result.conductor_decision.rationale,
        )

    def test_flat_route_misses_privacy_specialist_blocker(self):
        module = load_example_module()
        policy = module.load_campaign_policy()
        request = module.load_campaign_requests()[module.DEFAULT_CAMPAIGN_ID]
        flat_route = module.build_flat_route(request, policy)
        workflow_result = module.execute_conductor_workflow(request, policy)

        self.assertEqual(flat_route.final_decision, "approve_launch")
        self.assertEqual(workflow_result.conductor_decision.final_decision, "reject")
        privacy_assessment = next(
            assessment for assessment in workflow_result.worker_assessments if assessment.worker_name == "privacy_worker"
        )
        self.assertEqual(privacy_assessment.status, "block")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_campaign_policy()
        requests = module.load_campaign_requests()
        request = requests[module.DEFAULT_CAMPAIGN_ID]
        contract_text = module.build_conductor_contract(request, policy)
        flat_route = module.build_flat_route(request, policy)
        workflow_result = module.execute_conductor_workflow(request, policy)
        validation_report = module.validate_workflow_result(request, workflow_result)
        suite_results = module.run_reference_suite(requests, policy)
        outcome = module.render_outcome_summary(request, workflow_result, validation_report)
        learning = module.render_learning_summary(flat_route, workflow_result)

        artifact = module.build_pattern_artifact(
            request,
            contract_text,
            flat_route,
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