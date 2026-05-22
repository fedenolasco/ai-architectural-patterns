import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "11-context-drift" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("context_drift_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ContextDriftSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_drift_policy()
        cases = module.load_drift_cases()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_anchor_loss_routes_to_review(self):
        module = load_example_module()
        policy = module.load_drift_policy()
        case = module.load_drift_cases()[module.DEFAULT_CASE_ID]
        workflow_result = module.evaluate_context_drift(case, policy)
        flat_decision = module.build_flat_executor_decision(case, policy)

        self.assertEqual(workflow_result.drift_decision.final_decision, "drift_detected")
        self.assertEqual(workflow_result.drift_decision.assigned_owner, "legal operations")
        self.assertEqual(flat_decision.final_decision, "continue_without_refresh")
        self.assertIn("data_residency", workflow_result.missing_anchors)

    def test_oversized_chain_triggers_refresh(self):
        module = load_example_module()
        policy = module.load_drift_policy()
        case = module.load_drift_cases()["contract-renewal-needs-refresh"]
        workflow_result = module.evaluate_context_drift(case, policy)

        self.assertEqual(workflow_result.drift_decision.final_decision, "refresh_required")
        self.assertEqual(workflow_result.drift_decision.assigned_owner, "workflow architecture")
        self.assertIn("chain growth exceeded policy bounds", workflow_result.drift_decision.rationale[0])

    def test_stable_chain_continues(self):
        module = load_example_module()
        policy = module.load_drift_policy()
        case = module.load_drift_cases()["contract-renewal-stable-chain"]
        workflow_result = module.evaluate_context_drift(case, policy)

        self.assertEqual(workflow_result.drift_decision.final_decision, "context_stable")
        self.assertEqual(workflow_result.drift_decision.assigned_owner, "workflow architecture")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_drift_policy()
        cases = module.load_drift_cases()
        case = cases[module.DEFAULT_CASE_ID]
        contract_text = module.build_drift_contract(case, policy)
        flat_decision = module.build_flat_executor_decision(case, policy)
        workflow_result = module.evaluate_context_drift(case, policy)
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