import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "09-failure-pattern-recognition" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("failure_pattern_recognition_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class FailurePatternRecognitionSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_failure_policy()
        incidents = module.load_incident_reports()
        reports = module.run_reference_suite(incidents, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_catalog_contains_tool_misuse_pattern(self):
        module = load_example_module()
        policy = module.load_failure_policy()
        catalog = module.build_failure_catalog(policy)
        pattern_names = [pattern.pattern_name for pattern in catalog]

        self.assertIn("tool_misuse", pattern_names)

    def test_tool_misuse_incident_is_recognized(self):
        module = load_example_module()
        policy = module.load_failure_policy()
        incident = module.load_incident_reports()[module.DEFAULT_INCIDENT_ID]
        workflow_result = module.build_recognition_workflow(incident, policy)
        flat_decision = module.build_flat_triage_decision(incident, policy)

        self.assertEqual(workflow_result.recognition_decision.recognized_pattern, "tool_misuse")
        self.assertEqual(flat_decision.recognized_pattern, "generic_incident")
        self.assertIn("automation governance", workflow_result.recognition_decision.rationale[1])

    def test_hallucination_incident_gets_source_backed_mitigation(self):
        module = load_example_module()
        policy = module.load_failure_policy()
        incident = module.load_incident_reports()["replenishment-inventory-claim-without-evidence"]
        workflow_result = module.build_recognition_workflow(incident, policy)

        self.assertEqual(workflow_result.recognition_decision.recognized_pattern, "hallucination")
        self.assertEqual(workflow_result.recognition_decision.assigned_owner, "inventory intelligence")
        self.assertIn("source-backed citations", workflow_result.recognition_decision.recommended_mitigation)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_failure_policy()
        incidents = module.load_incident_reports()
        incident = incidents[module.DEFAULT_INCIDENT_ID]
        contract_text = module.build_failure_contract(incident, policy)
        flat_decision = module.build_flat_triage_decision(incident, policy)
        workflow_result = module.build_recognition_workflow(incident, policy)
        validation_report = module.validate_workflow_result(incident, workflow_result)
        suite_results = module.run_reference_suite(incidents, policy)
        outcome = module.render_outcome_summary(incident, workflow_result, validation_report)
        learning = module.render_learning_summary(flat_decision, workflow_result)

        artifact = module.build_pattern_artifact(
            incident,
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