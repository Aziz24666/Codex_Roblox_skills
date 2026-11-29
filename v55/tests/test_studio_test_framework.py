from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v55.tools import studio_test_framework as framework


class ManifestTests(unittest.TestCase):
    def test_default_manifest_valid(self):
        parsed = framework.validate_manifest(framework.DEFAULT_MANIFEST)
        self.assertEqual(parsed["version"], "55.0.0")
        self.assertEqual(parsed["max_clients"], 8)

    def test_rejects_unknown_missing_and_unsafe_paths(self):
        with self.assertRaisesRegex(framework.FrameworkError, "Unknown"):
            framework.validate_manifest({**framework.DEFAULT_MANIFEST, "extra": True})
        with self.assertRaisesRegex(framework.FrameworkError, "Missing"):
            framework.validate_manifest({"version": "55.0.0"})
        for path in ("../outside", "/absolute", r"C:\\outside", r"\\server\\share"):
            with self.assertRaises(framework.FrameworkError):
                framework.validate_relative_path(path)

    def test_rejects_invalid_limits_and_bool_as_integer(self):
        for key, value in (("max_clients", 9), ("max_clients", True), ("join_timeout_sec", 4),
                           ("output_limit", 513), ("allow_skipped", 1)):
            with self.subTest(key=key, value=value):
                with self.assertRaises(framework.FrameworkError):
                    framework.validate_manifest({**framework.DEFAULT_MANIFEST, key: value})

    def test_config_init_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = framework.config_path(root)
            framework.atomic_write_json(path, framework.DEFAULT_MANIFEST)
            self.assertTrue(path.is_file())
            with self.assertRaisesRegex(framework.FrameworkError, "Refusing to overwrite"):
                framework.atomic_write_json(path, framework.DEFAULT_MANIFEST)

    def test_manifest_path_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as other:
            root = Path(temp)
            (root / ".roblox-codex").symlink_to(Path(other), target_is_directory=True)
            with self.assertRaisesRegex(framework.FrameworkError, "symlink"):
                framework.config_path(root)


def good_report():
    return {
        "schema_version": 1, "version": "55.0.0", "run_id": "run-1",
        "mode": "multiplayer", "run_complete": True,
        "requested_clients": 2, "observed_clients": 2,
        "test_run": {
            "status": "Pass", "total": 2, "passed": 2, "failed": 0, "skipped": 0,
            "tests": [
                {"test_id": "opaque-A", "test_name": "smoke A", "status": "Pass"},
                {"test_id": "opaque-B", "test_name": "smoke B", "status": "Pass"},
            ],
        },
        "output_log": {"available": True, "scope": "Studio-visible", "entries": []},
    }


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.manifest = framework.validate_manifest(framework.DEFAULT_MANIFEST)

    def test_pass_requires_all_evidence(self):
        report = framework.classify_report(good_report(), self.manifest)
        self.assertEqual(report["status"], "passed")
        self.assertTrue(report["evidence_validation"]["valid"])

    def test_failure_and_timeout_are_never_passed(self):
        for status in ("Fail", "TimedOut"):
            item = good_report()
            item["test_run"]["status"] = "Fail"
            item["test_run"]["failed"] = 1
            item["test_run"]["passed"] = 1
            item["test_run"]["tests"][0]["status"] = status
            self.assertEqual(framework.classify_report(item, self.manifest)["status"], "failed")

    def test_no_tests_is_blocked(self):
        item = good_report()
        item["test_run"] = {"status": "NoTests", "total": 0, "passed": 0, "failed": 0, "skipped": 0, "tests": []}
        self.assertEqual(framework.classify_report(item, self.manifest)["status"], "blocked")

    def test_missing_output_or_client_makes_run_incomplete(self):
        item = good_report()
        item["output_log"]["available"] = False
        self.assertEqual(framework.classify_report(item, self.manifest)["status"], "incomplete")
        item = good_report()
        item["observed_clients"] = 1
        self.assertEqual(framework.classify_report(item, self.manifest)["status"], "incomplete")

    def test_inconsistent_count_and_missing_test_id_are_incomplete(self):
        item = good_report()
        item["test_run"]["passed"] = 1
        self.assertEqual(framework.classify_report(item, self.manifest)["status"], "incomplete")
        item = good_report()
        item["test_run"]["tests"][0].pop("test_id")
        self.assertEqual(framework.classify_report(item, self.manifest)["status"], "incomplete")

    def test_skips_need_explicit_manifest_permission(self):
        item = good_report()
        item["test_run"]["total"] = 2
        item["test_run"]["passed"] = 1
        item["test_run"]["skipped"] = 1
        item["test_run"]["tests"][1]["status"] = "Skipped"
        self.assertEqual(framework.classify_report(item, self.manifest)["status"], "incomplete")
        permitted = {**self.manifest, "allow_skipped": True}
        self.assertEqual(framework.classify_report(item, permitted)["status"], "passed")

    def test_blocked_reason_overrides_partial_result(self):
        item = good_report()
        item["blocked_reason"] = "TestService disabled"
        self.assertEqual(framework.classify_report(item, self.manifest)["status"], "blocked")

    def test_replay_uses_exact_opaque_test_id(self):
        item = good_report()
        item["test_run"]["status"] = "Fail"
        item["test_run"]["failed"] = 1
        item["test_run"]["passed"] = 1
        item["test_run"]["tests"][0]["status"] = "TimedOut"
        plan = framework.build_replay_plan(item)
        self.assertEqual(plan["replay_filters"][0]["filter"], {"TestId": "opaque-A"})

    def test_read_json_rejects_symlink_and_oversize(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as other:
            root = Path(temp)
            target = Path(other) / "report.json"
            target.write_text(json.dumps(good_report()), encoding="utf-8")
            link = root / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink unavailable on this platform.")
            with self.assertRaises(framework.FrameworkError):
                framework.read_json(link, 100000)
            with self.assertRaisesRegex(framework.FrameworkError, "exceeds"):
                framework.read_json(target, 8)


class ScaffoldTests(unittest.TestCase):
    def test_scaffold_preview_and_apply_are_non_overwriting(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            toolkit = Path(__file__).resolve().parents[2]
            manifest = framework.validate_manifest(framework.DEFAULT_MANIFEST)
            preview = framework.scaffold(project, toolkit, manifest, apply=False)
            self.assertEqual(len(preview), len(framework.SCAFFOLD_MAP))
            self.assertFalse((project / "roblox-codex-tests").exists())
            framework.scaffold(project, toolkit, manifest, apply=True)
            self.assertTrue((project / "roblox-codex-tests/default.project.json").is_file())
            with self.assertRaisesRegex(framework.FrameworkError, "Refusing to overwrite"):
                framework.scaffold(project, toolkit, manifest, apply=True)

    def test_doctor_does_not_claim_studio_connection_or_runtime_tests(self):
        with tempfile.TemporaryDirectory() as temp:
            result = framework.doctor(Path(temp), framework.DEFAULT_MANIFEST, configured=True)
            self.assertEqual(result["studio_connection"], "not_checked")
            self.assertEqual(result["runtime_tests"], "not_run")
            self.assertEqual(result["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
