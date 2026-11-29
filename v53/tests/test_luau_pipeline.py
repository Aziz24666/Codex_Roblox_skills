from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import luau_pipeline as pipeline


class ConfigTests(unittest.TestCase):
    def test_default_config_is_valid(self):
        config = pipeline.validate_config(pipeline.default_config())
        self.assertEqual(config["version"], "53.0.0")
        self.assertEqual(config["source_paths"], ["src"])

    def test_rejects_unknown_schema_version_and_invalid_timeout(self):
        config = pipeline.default_config()
        config["schema_version"] = 99
        with self.assertRaisesRegex(pipeline.PipelineError, "schema_version"):
            pipeline.validate_config(config)
        config = pipeline.default_config()
        config["timeouts"]["build_seconds"] = 0
        with self.assertRaisesRegex(pipeline.PipelineError, "build_seconds"):
            pipeline.validate_config(config)

    def test_config_round_trip_and_malformed_config_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config, path = pipeline.load_config(root, allow_missing=True)
            pipeline.write_json_atomic(path, config)
            loaded, loaded_path = pipeline.load_config(root)
            self.assertEqual(path, loaded_path)
            self.assertEqual(loaded["version"], "53.0.0")
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaisesRegex(pipeline.PipelineError, "JSON config"):
                pipeline.load_config(root)


class ProjectPathTests(unittest.TestCase):
    def test_rejects_absolute_and_parent_traversal_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for value in ("../outside", str(root / "absolute")):
                with self.assertRaises(pipeline.PipelineError):
                    pipeline.resolve_project_path(root, value)

    def test_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root = Path(temp).resolve()
            link = root / "external"
            try:
                link.symlink_to(Path(outside).resolve(), target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation is unavailable.")
            with self.assertRaises(pipeline.PipelineError):
                pipeline.resolve_project_path(root, "external/secret.lua")

    def test_discovers_luau_sources_and_honors_excludes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src/sub").mkdir(parents=True)
            (root / "src/generated").mkdir()
            (root / "src/main.luau").write_text("return 1\n", encoding="utf-8")
            (root / "src/sub/helper.lua").write_text("return 2\n", encoding="utf-8")
            (root / "src/readme.md").write_text("not code", encoding="utf-8")
            (root / "src/generated/auto.luau").write_text("return 3\n", encoding="utf-8")
            config = pipeline.default_config()
            config["exclude_paths"] = ["src/generated"]
            files = pipeline.discover_luau_files(root, config)
            self.assertEqual([p.name for p in files], ["main.luau", "helper.lua"])


class ToolRunnerTests(unittest.TestCase):
    def _project(self, root: Path):
        (root / "src").mkdir()
        (root / "src/main.luau").write_text("local x: number = 1\nreturn x\n", encoding="utf-8")
        return pipeline.default_config()

    def _fake(self, root: Path, body: str = "print('tool-ok')"):
        path = root / "fake_tool.py"
        path.write_text(body + "\n", encoding="utf-8")
        return [sys.executable, str(path)]

    def test_quality_gate_invokes_configured_tools(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = self._project(root)
            command = self._fake(root)
            for tool in config["tools"].values():
                tool["command"] = command
            result = pipeline.run_quality(root, config)
            self.assertEqual(result["status"], "passed")
            self.assertEqual(len(result["results"]), 3)
            self.assertTrue(all(item["status"] == "passed" for item in result["results"]))

    def test_missing_tools_are_blocked_not_reported_as_passed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = self._project(root)
            for tool in config["tools"].values():
                tool["command"] = ["v53-tool-that-does-not-exist"]
            result = pipeline.run_quality(root, config)
            self.assertEqual(result["status"], "blocked")
            self.assertTrue(all(item["status"] == "blocked" for item in result["results"]))

    def test_nonzero_tool_exit_fails_quality_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = self._project(root)
            command = self._fake(root, "import sys; sys.exit(7)")
            for tool in config["tools"].values():
                tool["command"] = command
            result = pipeline.run_quality(root, config)
            self.assertEqual(result["status"], "failed")
            self.assertTrue(all(item["exit_code"] == 7 for item in result["results"]))

    def test_empty_source_directory_is_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").mkdir()
            result = pipeline.run_quality(root, pipeline.default_config())
            self.assertEqual(result["status"], "blocked")
            self.assertIn("No .lua", result["results"][0]["stderr"])


class RojoBuildTests(unittest.TestCase):
    def _project(self, root: Path, fake_body: str):
        (root / "src").mkdir()
        (root / "default.project.json").write_text(
            '{"name":"Test","tree":{"$className":"DataModel"}}', encoding="utf-8")
        fake = root / "fake_rojo.py"
        fake.write_text(fake_body + "\n", encoding="utf-8")
        config = pipeline.default_config()
        config["tools"]["rojo"]["command"] = [sys.executable, str(fake)]
        return config

    def test_build_creates_and_verifies_nonempty_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            body = ("import pathlib,sys; "
                    "p=pathlib.Path(sys.argv[sys.argv.index('--output')+1]); "
                    "p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b'RBXLX-test')")
            config = self._project(root, body)
            result = pipeline.run_rojo_build(root, config)
            self.assertEqual(result["status"], "passed")
            self.assertEqual(result["artifact_bytes"], 10)

    def test_build_refuses_overwrite_without_explicit_flag(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = self._project(root, "pass")
            output = root / config["build_output"]
            output.parent.mkdir(parents=True)
            output.write_text("keep", encoding="utf-8")
            with self.assertRaisesRegex(pipeline.PipelineError, "already exists"):
                pipeline.run_rojo_build(root, config, overwrite=False)
            self.assertEqual(output.read_text(encoding="utf-8"), "keep")

    def test_zero_exit_without_artifact_is_not_a_build_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = self._project(root, "pass")
            result = pipeline.run_rojo_build(root, config)
            self.assertEqual(result["status"], "failed")
            self.assertIn("did not create", result["stderr"])

    def test_build_rejects_invalid_project_json(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = self._project(root, "pass")
            (root / "default.project.json").write_text("{invalid", encoding="utf-8")
            with self.assertRaisesRegex(pipeline.PipelineError, "valid JSON"):
                pipeline.run_rojo_build(root, config)


if __name__ == "__main__":
    unittest.main()
