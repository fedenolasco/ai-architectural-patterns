import importlib.util
import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "07-agent-communication-protocols" / "example.py"


def load_example_module():
    spec = importlib.util.spec_from_file_location("agent_communication_protocols_example", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class AgentCommunicationProtocolsSmokeTest(unittest.TestCase):
    def test_reference_suite_passes_for_all_cases(self):
        module = load_example_module()
        policy = module.load_protocol_policy()
        requests = module.load_access_requests()
        reports = module.run_reference_suite(requests, policy)

        self.assertTrue(all(report.passed for _, _, report in reports))
        self.assertEqual(len(reports), 4)

    def test_registry_discovers_capability_owner(self):
        module = load_example_module()
        policy = module.load_protocol_policy()
        registry = module.build_agent_registry(policy)
        owner = module.discover_agent_for_capability("saas_license_assignment", registry)

        self.assertEqual(owner.agent_name, "saas_admin_agent")

    def test_under_scoped_message_is_rejected_by_protocol(self):
        module = load_example_module()
        policy = module.load_protocol_policy()
        request = module.load_access_requests()[module.DEFAULT_REQUEST_ID]
        workflow_result = module.execute_protocol_workflow(request, policy)
        flat_bridge = module.build_flat_bridge_decision(request, policy)

        self.assertEqual(workflow_result.protocol_decision.final_decision, "protocol_rejected")
        self.assertEqual(flat_bridge.final_decision, "provision_access")
        self.assertIn("auth scope set access.read is not sufficient", workflow_result.protocol_decision.rationale[1])

    def test_privileged_access_routes_to_governance_review(self):
        module = load_example_module()
        policy = module.load_protocol_policy()
        request = module.load_access_requests()["req-admin-console-privileged"]
        workflow_result = module.execute_protocol_workflow(request, policy)

        self.assertEqual(workflow_result.protocol_decision.final_decision, "governance_review")
        self.assertEqual(workflow_result.protocol_decision.assigned_owner, "security governance")
        self.assertIn("privileged access requires governance review", workflow_result.protocol_decision.rationale)

    def test_artifact_includes_outcome_and_learning_sections(self):
        module = load_example_module()
        policy = module.load_protocol_policy()
        requests = module.load_access_requests()
        request = requests[module.DEFAULT_REQUEST_ID]
        contract_text = module.build_protocol_contract(request, policy)
        flat_bridge = module.build_flat_bridge_decision(request, policy)
        workflow_result = module.execute_protocol_workflow(request, policy)
        validation_report = module.validate_workflow_result(request, workflow_result)
        suite_results = module.run_reference_suite(requests, policy)
        outcome = module.render_outcome_summary(request, workflow_result, validation_report)
        learning = module.render_learning_summary(flat_bridge, workflow_result)

        artifact = module.build_pattern_artifact(
            request,
            contract_text,
            flat_bridge,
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