import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "03-evaluate-and-observe" / "02-agentic-observability" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("agentic_observability_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class AgenticObservabilitySmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_observability_policy()
        cases = module.load_dispute_cases()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_missing_contract_routes_to_manual_review_with_trace(self):
        module = load_example_module()
        policy = module.load_observability_policy()
        case = module.load_dispute_cases()[module.DEFAULT_CASE_ID]
        flat_decision = module.build_flat_route(case, policy)
        workflow_result = module.execute_observable_workflow(case, policy)

        self.assertEqual(flat_decision.final_decision, "auto_resolve")
        self.assertEqual(workflow_result.decision.final_decision, "manual_review")
        self.assertEqual(workflow_result.summary.total_tool_calls, 1)
        self.assertEqual(workflow_result.trace_spans[1].tool_name, "contract_lookup")

    def test_tax_mismatch_triggers_tax_policy_lookup(self):
        module = load_example_module()
        policy = module.load_observability_policy()
        case = module.load_dispute_cases()["dispute-tax-mismatch"]
        workflow_result = module.execute_observable_workflow(case, policy)

        self.assertEqual(workflow_result.decision.final_decision, "tax_review")
        self.assertEqual(workflow_result.decision.assigned_owner, "revenue accounting")
        self.assertTrue(any(span.tool_name == "tax_policy_lookup" for span in workflow_result.trace_spans))

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_observability_policy()
        cases = module.load_dispute_cases()
        case = cases[module.DEFAULT_CASE_ID]
        contract_text = module.build_observability_contract(case, policy)
        flat_decision = module.build_flat_route(case, policy)
        workflow_result = module.execute_observable_workflow(case, policy)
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