import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "07-zero-etl-retrieval" / "example.py"
VECTOR_RAG_EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "01-vector-rag-baseline" / "example.py"
SEMANTIC_ENRICHMENT_EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "02-semantic-enrichment" / "example.py"
KNOWLEDGE_GRAPHS_EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "03-knowledge-graphs" / "example.py"
HYBRID_CONTEXT_EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "04-hybrid-context-architecture" / "example.py"
GRAPH_RETRIEVAL_EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "05-graph-grounded-retrieval" / "example.py"
CONTEXT_ENGINEERING_EXAMPLE_PATH = REPO_ROOT / "patterns" / "01-knowledge-foundation" / "06-context-engineering" / "example.py"
SPECIFICATION_PRECISION_EXAMPLE_PATH = REPO_ROOT / "patterns" / "02-building-reliable-agents" / "01-specification-precision" / "example.py"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_architectural_patterns.artifact_export import (
    PatternArtifact,
    canonical_pattern_id_from_source_path,
    export_pattern_artifact,
)


def load_example_module(module_name: str, example_path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(module_name, example_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class PatternArtifactExportSmokeTest(unittest.TestCase):
    def run_example_artifact_export(self, module_name: str, example_path: pathlib.Path, pattern_id: str, html_snippet: str):
        module = load_example_module(module_name, example_path)
        with tempfile.TemporaryDirectory() as local_dir, tempfile.TemporaryDirectory() as portfolio_dir:
            env = {
                "PATTERN_ARTIFACTS_LOCAL_DIR": local_dir,
                "PATTERN_ARTIFACTS_PORTFOLIO_DIR": portfolio_dir,
                "PATTERN_ARTIFACTS_COPY_TO_PORTFOLIO": "1",
                "PATTERN_ARTIFACTS_VERSION": "2026.05.21",
                "PATTERN_ARTIFACTS_ENABLED": "1",
                "DEFAULT_OPENAI_MODEL": "gpt-4.1-mini",
            }
            with mock.patch.dict(os.environ, env, clear=False):
                os.environ.pop("OPENAI_API_KEY", None)
                with mock.patch.object(module, "load_dotenv", lambda: None):
                    with mock.patch.object(sys, "argv", [str(example_path)]):
                        exit_code = module.main()

            self.assertEqual(exit_code, 0)
            local_json = pathlib.Path(local_dir) / pattern_id / "latest.json"
            local_html = pathlib.Path(local_dir) / pattern_id / "latest.html"
            mirror_json = pathlib.Path(portfolio_dir) / pattern_id / "latest.json"
            self.assertTrue(local_json.exists())
            self.assertTrue(local_html.exists())
            self.assertTrue(mirror_json.exists())

            payload = json.loads(local_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["pattern_id"], pattern_id)
            self.assertIn(html_snippet, local_html.read_text(encoding="utf-8"))

    def test_exporter_writes_local_and_mirror_artifacts(self):
        with tempfile.TemporaryDirectory() as local_dir, tempfile.TemporaryDirectory() as portfolio_dir:
            artifact = PatternArtifact(
                pattern_id="demo-pattern",
                pattern_title="Demo Pattern",
                stage_id=1,
                stage_title="Knowledge Foundation",
                source_pattern_path="patterns/demo-pattern/",
                example_entrypoint="example.py",
                summary="Demo artifact for smoke coverage.",
                query="demo query",
                sections=[{"type": "text", "title": "Demo", "content": "hello world"}],
            )
            with mock.patch.dict(
                os.environ,
                {
                    "PATTERN_ARTIFACTS_LOCAL_DIR": local_dir,
                    "PATTERN_ARTIFACTS_PORTFOLIO_DIR": portfolio_dir,
                    "PATTERN_ARTIFACTS_COPY_TO_PORTFOLIO": "1",
                    "PATTERN_ARTIFACTS_VERSION": "2026.05.21",
                },
                clear=False,
            ):
                output = export_pattern_artifact(artifact)

            local_json = pathlib.Path(output["local_json"])
            local_html = pathlib.Path(output["local_html"])
            portfolio_json = pathlib.Path(output["portfolio_json"])
            portfolio_html = pathlib.Path(output["portfolio_html"])

            self.assertTrue(local_json.exists())
            self.assertTrue(local_html.exists())
            self.assertTrue(portfolio_json.exists())
            self.assertTrue(portfolio_html.exists())

            payload = json.loads(local_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["visible_version_label"], "Pattern Artifact v2026.05.21")
            self.assertIn("Demo", local_html.read_text(encoding="utf-8"))

    def test_exporter_removes_stale_portfolio_alias_directories(self):
        with tempfile.TemporaryDirectory() as local_dir, tempfile.TemporaryDirectory() as portfolio_dir:
            stale_alias = pathlib.Path(portfolio_dir) / "vector-rag"
            stale_alias.mkdir(parents=True)
            (stale_alias / "latest.json").write_text("{}\n", encoding="utf-8")

            artifact = PatternArtifact(
                pattern_id="vector-rag-baseline",
                pattern_title="Vector RAG (Baseline)",
                stage_id=1,
                stage_title="Knowledge Foundation",
                source_pattern_path="patterns/01-knowledge-foundation/01-vector-rag-baseline/",
                example_entrypoint="example.py",
                summary="Canonical export cleanup coverage.",
                query="cleanup query",
                sections=[{"type": "text", "title": "Demo", "content": "hello world"}],
            )
            with mock.patch.dict(
                os.environ,
                {
                    "PATTERN_ARTIFACTS_LOCAL_DIR": local_dir,
                    "PATTERN_ARTIFACTS_PORTFOLIO_DIR": portfolio_dir,
                    "PATTERN_ARTIFACTS_COPY_TO_PORTFOLIO": "1",
                    "PATTERN_ARTIFACTS_VERSION": "2026.05.21",
                },
                clear=False,
            ):
                output = export_pattern_artifact(artifact)

            self.assertTrue(pathlib.Path(output["portfolio_json"]).exists())
            self.assertFalse(stale_alias.exists())

    def test_exporter_uses_default_local_dir_when_env_is_blank(self):
        with tempfile.TemporaryDirectory() as local_dir, tempfile.TemporaryDirectory() as portfolio_dir:
            artifact = PatternArtifact(
                pattern_id="demo-pattern",
                pattern_title="Demo Pattern",
                stage_id=1,
                stage_title="Knowledge Foundation",
                source_pattern_path="patterns/demo-pattern/",
                example_entrypoint="example.py",
                summary="Blank env fallback coverage.",
                query="demo query",
                sections=[{"type": "text", "title": "Demo", "content": "hello world"}],
            )
            with mock.patch("ai_architectural_patterns.artifact_export.DEFAULT_LOCAL_DIR", pathlib.Path(local_dir)):
                with mock.patch.dict(
                    os.environ,
                    {
                        "PATTERN_ARTIFACTS_LOCAL_DIR": "",
                        "PATTERN_ARTIFACTS_PORTFOLIO_DIR": portfolio_dir,
                        "PATTERN_ARTIFACTS_COPY_TO_PORTFOLIO": "1",
                        "PATTERN_ARTIFACTS_VERSION": "2026.05.21",
                    },
                    clear=False,
                ):
                    output = export_pattern_artifact(artifact)

            self.assertTrue((pathlib.Path(local_dir) / "demo-pattern" / "latest.json").exists())
            self.assertTrue(pathlib.Path(output["portfolio_json"]).exists())

    def test_exporter_rejects_noncanonical_pattern_id(self):
        artifact = PatternArtifact(
            pattern_id="vector-rag",
            pattern_title="Vector RAG (Baseline)",
            stage_id=1,
            stage_title="Knowledge Foundation",
            source_pattern_path="patterns/01-knowledge-foundation/01-vector-rag-baseline/",
            example_entrypoint="example.py",
            summary="Mismatch coverage.",
            query="demo query",
            sections=[{"type": "text", "title": "Demo", "content": "hello world"}],
        )

        with self.assertRaisesRegex(ValueError, "expected 'vector-rag-baseline', got 'vector-rag'"):
            export_pattern_artifact(artifact, copy_to_portfolio=False)

    def test_canonical_pattern_id_is_derived_from_source_path(self):
        self.assertEqual(
            canonical_pattern_id_from_source_path("patterns/01-knowledge-foundation/04-hybrid-context-architecture/"),
            "hybrid-context-architecture",
        )
        self.assertEqual(
            canonical_pattern_id_from_source_path("patterns/02-building-reliable-agents/01-specification-precision/"),
            "specification-precision",
        )

    def test_zero_etl_example_main_exports_artifacts(self):
        self.run_example_artifact_export(
            "zero_etl_retrieval_example",
            EXAMPLE_PATH,
            "zero-etl-retrieval",
            "CRM Local Retrieval",
        )

    def test_vector_rag_example_main_exports_artifacts(self):
        self.run_example_artifact_export(
            "vector_rag_example",
            VECTOR_RAG_EXAMPLE_PATH,
            "vector-rag-baseline",
            "Retrieved Context",
        )

    def test_existing_knowledge_foundation_examples_export_artifacts(self):
        cases = [
            ("semantic_enrichment_example", SEMANTIC_ENRICHMENT_EXAMPLE_PATH, "semantic-enrichment", "Top Enriched Matches"),
            ("knowledge_graphs_example", KNOWLEDGE_GRAPHS_EXAMPLE_PATH, "knowledge-graphs", "Traversed Knowledge Graph Path"),
            (
                "hybrid_context_example",
                HYBRID_CONTEXT_EXAMPLE_PATH,
                "hybrid-context-architecture",
                "Graph Path: Applicant Risk Relationships",
            ),
            (
                "graph_retrieval_example",
                GRAPH_RETRIEVAL_EXAMPLE_PATH,
                "graph-grounded-retrieval",
                "Evidence Source",
            ),
            ("context_engineering_example", CONTEXT_ENGINEERING_EXAMPLE_PATH, "context-engineering", "Engineered Context Selection"),
        ]
        for module_name, example_path, pattern_id, html_snippet in cases:
            with self.subTest(pattern_id=pattern_id):
                self.run_example_artifact_export(module_name, example_path, pattern_id, html_snippet)

    def test_specification_precision_example_main_exports_artifacts(self):
        self.run_example_artifact_export(
            "specification_precision_example",
            SPECIFICATION_PRECISION_EXAMPLE_PATH,
            "specification-precision",
            "Precise Specification",
        )


if __name__ == "__main__":
    unittest.main()