import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "05-economics-and-optimization" / "04-cloud-cost-optimisation" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("cloud_cost_optimisation_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class CloudCostOptimisationSmokeTest(unittest.TestCase):
    def test_reference_suite_passes(self):
        module = load_example_module()
        policy = module.load_cloud_policy()
        cases = module.load_pipeline_cases()
        reports = module.run_reference_suite(cases, policy)
        self.assertTrue(all(report.passed for _, _, report in reports))

    def test_batch_case_reduces_cost(self):
        module = load_example_module()
        policy = module.load_cloud_policy()
        case = module.load_pipeline_cases()[module.DEFAULT_CASE_ID]
        flat = module.build_flat_route(case, policy)
        result = module.evaluate_cloud_cost(case, policy)
        self.assertGreater(flat.estimated_unit_cost_usd, result.estimated_unit_cost_usd)
        self.assertEqual(result.final_decision, "use_batch_and_async")

    def test_no_optimization_path_escalates(self):
        module = load_example_module()
        policy = module.load_cloud_policy()
        case = module.load_pipeline_cases()["catalog-no-optimization-path"]
        result = module.evaluate_cloud_cost(case, policy)
        self.assertEqual(result.cloud_boundary, "cost_ceiling")

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_cloud_policy()
        cases = module.load_pipeline_cases()
        case = cases[module.DEFAULT_CASE_ID]
        result = module.evaluate_cloud_cost(case, policy)
        report = module.validate_decision(case, result)
        artifact = module.build_pattern_artifact(case, module.build_flat_route(case, policy), result, report, module.run_reference_suite(cases, policy), module.render_outcome_summary(case, result, report), module.render_learning_summary(module.build_flat_route(case, policy), result))
        titles = [section["title"] for section in artifact.sections]
        self.assertIn("Outcome", titles)
        self.assertIn("Learning", titles)


if __name__ == "__main__":
    unittest.main()