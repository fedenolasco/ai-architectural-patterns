import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "01-specification-precision" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("specification_precision_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SpecificationPrecisionSmokeTest(unittest.TestCase):
    def test_precise_spec_contains_explicit_constraints(self):
        module = load_example_module()
        vendor = module.load_vendor_requests()[module.DEFAULT_VENDOR_ID]
        policy = module.load_approval_policy()
        precise_spec = module.build_precise_spec(module.DEFAULT_QUERY, vendor, policy)

        self.assertIn("Allowed decisions: approve, approve_with_controls, reject.", precise_spec)
        self.assertIn("Blocking conditions:", precise_spec)
        self.assertIn("Return exactly these fields: decision, rationale, required_actions, escalation_owner, target_completion_hours.", precise_spec)

    def test_controlled_approval_is_determined_from_precise_policy(self):
        module = load_example_module()
        vendor = module.load_vendor_requests()[module.DEFAULT_VENDOR_ID]
        policy = module.load_approval_policy()
        result = module.evaluate_vendor_request(vendor, policy)

        self.assertEqual(result.decision, "approve_with_controls")
        self.assertEqual(result.escalation_owner, "security architecture")
        self.assertIn("Complete security architecture review before production access", result.required_actions)
        self.assertIn(
            f"request is inside the expedited window of {policy.expedited_days_threshold} days",
            result.rationale,
        )

    def test_blocking_condition_rejects_pending_sanctions_screen(self):
        module = load_example_module()
        vendor = module.load_vendor_requests()["vendor-orbit-logistics"]
        policy = module.load_approval_policy()
        result = module.evaluate_vendor_request(vendor, policy)

        self.assertEqual(result.decision, "reject")
        self.assertEqual(result.escalation_owner, "trade compliance")
        self.assertIn("sanctions screen is not clear", result.rationale[0])

    def test_rendered_output_matches_required_fields(self):
        module = load_example_module()
        vendor = module.load_vendor_requests()[module.DEFAULT_VENDOR_ID]
        policy = module.load_approval_policy()
        rendered = module.render_structured_decision(module.evaluate_vendor_request(vendor, policy))

        self.assertIn("decision: approve_with_controls", rendered)
        self.assertIn("rationale:", rendered)
        self.assertIn("required_actions:", rendered)
        self.assertIn("escalation_owner: security architecture", rendered)
        self.assertIn("target_completion_hours: 24", rendered)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        vendor = module.load_vendor_requests()[module.DEFAULT_VENDOR_ID]
        policy = module.load_approval_policy()
        ambiguous_request = module.build_ambiguous_request(module.DEFAULT_QUERY, vendor)
        precise_spec = module.build_precise_spec(module.DEFAULT_QUERY, vendor, policy)
        result = module.evaluate_vendor_request(vendor, policy)
        answer_label = "Decision output (local deterministic evaluator):"
        answer = module.render_structured_decision(result)
        outcome = module.render_outcome_summary(vendor, result, answer_label)
        learning = module.render_learning_summary(result, ambiguous_request, precise_spec)

        artifact = module.build_pattern_artifact(
            module.DEFAULT_QUERY,
            vendor,
            ambiguous_request,
            precise_spec,
            result,
            answer_label,
            answer,
            outcome,
            learning,
        )

        section_titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", section_titles)
        self.assertIn("Learning", section_titles)


if __name__ == "__main__":
    unittest.main()