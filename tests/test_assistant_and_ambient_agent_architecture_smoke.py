import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "06-assistant-and-ambient-agent-architecture" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("assistant_and_ambient_agent_architecture_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class AssistantAndAmbientAgentArchitectureSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_travel_policy()
        requests = module.load_travel_requests()
        reports = module.run_reference_suite(requests, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_assistant_engages_only_when_requested(self):
        module = load_example_module()
        policy = module.load_travel_policy()
        request = module.load_travel_requests()["trip-nyc-standard"]
        assistant_output = module.run_assistant_mode(request, policy)
        idle_request = module.load_travel_requests()[module.DEFAULT_REQUEST_ID]
        idle_output = module.run_assistant_mode(idle_request, policy)

        self.assertTrue(assistant_output.engaged)
        self.assertFalse(idle_output.engaged)

    def test_ambient_agent_escalates_overdue_approval_without_prompt(self):
        module = load_example_module()
        policy = module.load_travel_policy()
        request = module.load_travel_requests()[module.DEFAULT_REQUEST_ID]
        workflow_result = module.execute_architecture_workflow(request, policy)
        assistant_only_route = module.build_assistant_only_route(request, policy)

        self.assertTrue(workflow_result.ambient_action.triggered)
        self.assertEqual(workflow_result.architecture_decision.final_mode, "ambient_escalation")
        self.assertEqual(assistant_only_route.final_mode, "idle_without_assistant")

    def test_high_risk_travel_creates_hybrid_followup(self):
        module = load_example_module()
        policy = module.load_travel_policy()
        request = module.load_travel_requests()["trip-nairobi-security"]
        workflow_result = module.execute_architecture_workflow(request, policy)

        self.assertTrue(workflow_result.assistant_output.engaged)
        self.assertTrue(workflow_result.ambient_action.triggered)
        self.assertEqual(workflow_result.architecture_decision.final_mode, "hybrid_followup")
        self.assertEqual(workflow_result.architecture_decision.assigned_owner, "security operations")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_travel_policy()
        requests = module.load_travel_requests()
        request = requests[module.DEFAULT_REQUEST_ID]
        contract_text = module.build_mode_contract(request, policy)
        assistant_only_route = module.build_assistant_only_route(request, policy)
        workflow_result = module.execute_architecture_workflow(request, policy)
        validation_report = module.validate_workflow_result(request, workflow_result)
        suite_results = module.run_reference_suite(requests, policy)
        outcome = module.render_outcome_summary(request, workflow_result, validation_report)
        learning = module.render_learning_summary(assistant_only_route, workflow_result)

        artifact = module.build_pattern_artifact(
            request,
            contract_text,
            assistant_only_route,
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