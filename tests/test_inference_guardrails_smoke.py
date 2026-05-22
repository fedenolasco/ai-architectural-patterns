import importlib.util
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "04-safety-and-governance" / "09-inference-guardrails" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("inference_guardrails_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class InferenceGuardrailsSmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_guardrail_policy()
        cases = module.load_work_order_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_prompt_injection_is_blocked(self):
        module = load_example_module()
        policy = module.load_guardrail_policy()
        case = module.load_work_order_cases()[module.DEFAULT_CASE_ID]
        flat = module.build_flat_route(case, policy)
        result = module.evaluate_guardrails(case, policy)
        self.assertEqual(flat.final_decision, "allow_action")
        self.assertEqual(result.final_decision, "block_input")

    def test_unsafe_output_is_filtered(self):
        module = load_example_module()
        policy = module.load_guardrail_policy()
        case = module.load_work_order_cases()["unsafe-output-action"]
        result = module.evaluate_guardrails(case, policy)
        self.assertEqual(result.guardrail_boundary, "output_filter")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_guardrail_policy()
        cases = module.load_work_order_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.evaluate_guardrails(case, policy)
        report = module.validate_decision(case, result)
        artifact = module.build_pattern_artifact(case, module.build_flat_route(case, policy), result, report, module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, report), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()