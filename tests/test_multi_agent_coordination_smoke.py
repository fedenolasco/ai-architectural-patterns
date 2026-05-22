import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "05-multi-agent-coordination" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("multi_agent_coordination_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class MultiAgentCoordinationSmokeTest(unittest.TestCase):
    def test_agent_roster_contains_required_specialists(self):
        module = load_example_module()
        policy = module.load_support_policy()

        self.assertEqual(module.build_agent_roster(policy), ["triage_agent", "billing_agent", "platform_agent"])

    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_support_policy()
        cases = module.load_support_cases()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_coordination_prevents_duplicate_customer_updates(self):
        module = load_example_module()
        policy = module.load_support_policy()
        case = module.load_support_cases()[module.DEFAULT_CASE_ID]
        workflow_result = module.execute_coordinated_workflow(case, policy)
        flat_updates = module.build_flat_updates(case)

        self.assertGreater(len(flat_updates), 1)
        self.assertEqual(len(workflow_result.coordination_state.outbound_updates), 1)
        self.assertEqual(workflow_result.coordination_state.customer_update_owner, "triage_agent")

    def test_platform_outage_routes_to_incident_command(self):
        module = load_example_module()
        policy = module.load_support_policy()
        case = module.load_support_cases()["case-platform-outage"]
        workflow_result = module.execute_coordinated_workflow(case, policy)

        self.assertEqual(workflow_result.resolution_decision.final_decision, "incident_escalation")
        self.assertEqual(workflow_result.resolution_decision.assigned_owner, "incident command")
        self.assertIn(
            "platform review correlated the case with an active high-severity incident",
            workflow_result.resolution_decision.rationale,
        )

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_support_policy()
        cases = module.load_support_cases()
        case = cases[module.DEFAULT_CASE_ID]
        contract_text = module.build_coordination_contract(case, policy)
        flat_updates = module.build_flat_updates(case)
        workflow_result = module.execute_coordinated_workflow(case, policy)
        validation_report = module.validate_workflow_result(case, workflow_result)
        suite_results = module.run_reference_suite(cases, policy)
        outcome = module.render_outcome_summary(case, workflow_result, validation_report)
        learning = module.render_learning_summary(flat_updates, workflow_result)

        artifact = module.build_pattern_artifact(
            case,
            contract_text,
            flat_updates,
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