import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "08-tool-use-architecture" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("tool_use_architecture_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class ToolUseArchitectureSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_tool_policy()
        requests = module.load_close_requests()
        reports = module.run_reference_suite(requests, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_tool_catalog_contains_write_tool(self):
        module = load_example_module()
        policy = module.load_tool_policy()
        catalog = module.build_tool_catalog(policy)
        tool_names = [card.tool_name for card in catalog]

        self.assertIn("post_journal_entry", tool_names)

    def test_under_scoped_write_tool_is_rejected(self):
        module = load_example_module()
        policy = module.load_tool_policy()
        request = module.load_close_requests()[module.DEFAULT_REQUEST_ID]
        workflow_result = module.execute_tool_workflow(request, policy)
        flat_executor = module.build_flat_executor_decision(request, policy)

        self.assertEqual(workflow_result.tool_decision.final_decision, "tool_rejected")
        self.assertEqual(flat_executor.final_decision, "journal_posted")
        self.assertIn("required scope ledger.write", workflow_result.tool_decision.rationale[2])

    def test_missing_ticket_fails_schema_validation(self):
        module = load_example_module()
        policy = module.load_tool_policy()
        request = module.load_close_requests()["close-missing-ticket"]
        workflow_result = module.execute_tool_workflow(request, policy)

        self.assertEqual(workflow_result.tool_decision.final_decision, "validation_failed")
        self.assertEqual(workflow_result.tool_decision.assigned_owner, "controllership")
        self.assertIn("missing required field support_ticket", workflow_result.tool_decision.rationale[1])

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_tool_policy()
        requests = module.load_close_requests()
        request = requests[module.DEFAULT_REQUEST_ID]
        contract_text = module.build_tool_contract(request, policy)
        flat_executor = module.build_flat_executor_decision(request, policy)
        workflow_result = module.execute_tool_workflow(request, policy)
        validation_report = module.validate_workflow_result(request, workflow_result)
        suite_results = module.run_reference_suite(requests, policy)
        outcome = module.render_outcome_summary(request, workflow_result, validation_report)
        learning = module.render_learning_summary(flat_executor, workflow_result)

        artifact = module.build_pattern_artifact(
            request,
            contract_text,
            flat_executor,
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