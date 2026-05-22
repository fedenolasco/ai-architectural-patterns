import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "04-safety-and-governance" / "02-agent-identity" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("agent_identity_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class AgentIdentitySmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_identity_policy()
        cases = module.load_submission_cases()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_unauthorized_agent_tool_call_is_denied(self):
        module = load_example_module()
        policy = module.load_identity_policy()
        case = module.load_submission_cases()[module.DEFAULT_CASE_ID]
        flat_decision = module.build_flat_route(case, policy)
        workflow_result = module.evaluate_agent_identity(case, policy)

        self.assertEqual(flat_decision.final_decision, "execute_with_audit")
        self.assertEqual(workflow_result.decision.final_decision, "deny_and_escalate")
        self.assertEqual(workflow_result.decision.identity_boundary, "tool_permission")

    def test_unauthenticated_agent_is_blocked(self):
        module = load_example_module()
        policy = module.load_identity_policy()
        case = module.load_submission_cases()["submission-anonymous-agent"]
        workflow_result = module.evaluate_agent_identity(case, policy)

        self.assertEqual(workflow_result.decision.final_decision, "block")
        self.assertEqual(workflow_result.decision.assigned_owner, "platform identity administration")
        self.assertEqual(workflow_result.decision.identity_boundary, "authentication")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_identity_policy()
        cases = module.load_submission_cases()
        case = cases[module.DEFAULT_CASE_ID]
        contract_text = module.build_identity_contract(case, policy)
        flat_decision = module.build_flat_route(case, policy)
        workflow_result = module.evaluate_agent_identity(case, policy)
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