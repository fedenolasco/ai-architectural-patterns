import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "02-functional-correctness" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("functional_correctness_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class FunctionalCorrectnessSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_claim_policy()
        cases = module.load_claim_cases()
        reports = module.run_reference_suite(cases, policy)

        self.assertTrue(all(report.passed for _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_high_loss_claim_routes_to_manual_review(self):
        module = load_example_module()
        policy = module.load_claim_policy()
        case = module.load_claim_cases()[module.DEFAULT_CLAIM_ID]
        result = module.evaluate_claim(case, policy)

        self.assertEqual(result.decision, "manual_review")
        self.assertEqual(result.next_step, "assign_senior_adjuster")
        self.assertEqual(result.reason_code, "high_loss")

    def test_excluded_cause_is_rejected(self):
        module = load_example_module()
        policy = module.load_claim_policy()
        case = module.load_claim_cases()["claim-harbor-earthquake"]
        result = module.evaluate_claim(case, policy)

        self.assertEqual(result.decision, "reject")
        self.assertEqual(result.next_step, "deny_claim")
        self.assertEqual(result.reason_code, "excluded_cause")

    def test_faulty_candidate_fails_validation(self):
        module = load_example_module()
        policy = module.load_claim_policy()
        case = module.load_claim_cases()[module.DEFAULT_CLAIM_ID]
        candidate = module.build_faulty_candidate(case, policy)
        report = module.validate_candidate_decision(case, candidate)

        self.assertFalse(report.passed)
        self.assertIn("decision expected manual_review but got approve", report.mismatches)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_claim_policy()
        cases = module.load_claim_cases()
        case = cases[module.DEFAULT_CLAIM_ID]
        contract_text = module.build_correctness_contract(case, policy)
        suite_results = module.run_reference_suite(cases, policy)
        faulty_result = module.build_faulty_candidate(case, policy)
        faulty_report = module.validate_candidate_decision(case, faulty_result)
        oracle_result = module.evaluate_claim(case, policy)
        oracle_report = module.validate_candidate_decision(case, oracle_result)
        outcome = module.render_outcome_summary(case, oracle_result, oracle_report)
        learning = module.render_learning_summary(faulty_report, oracle_report)

        artifact = module.build_pattern_artifact(
            case,
            contract_text,
            faulty_result,
            faulty_report,
            oracle_result,
            oracle_report,
            suite_results,
            outcome,
            learning,
        )

        section_titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", section_titles)
        self.assertIn("Learning", section_titles)


if __name__ == "__main__":
    unittest.main()