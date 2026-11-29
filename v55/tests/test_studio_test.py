from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v55.tools import studio_test


class ConfigTests(unittest.TestCase):
    def test_default_config_is_valid(self):
        config = studio_test.validate_config(studio_test.default_config())
        self.assertEqual(config["version"], "55.0.0")
        self.assertEqual(config["default_clients"], 2)

    def test_rejects_unsafe_paths_and_invalid_client_counts(self):
        for path in ("../outside", "/tmp/outside", r"C:\outside", r"\\server\share"):
            with self.assertRaises(studio_test.StudioTestError):
                studio_test.validate_relative_path(path, "source_root")
        for count in (0, 9, True, "2"):
            value = studio_test.default_config()
            value["default_clients"] = count
            with self.assertRaises(studio_test.StudioTestError):
                studio_test.validate_config(value)

    def test_rejects_wrong_versions_and_timeouts(self):
        value = studio_test.default_config()
        value["version"] = "54.0.0"
        with self.assertRaisesRegex(studio_test.StudioTestError, "version"):
            studio_test.validate_config(value)
        value = studio_test.default_config()
        value["client_wait_seconds"] = 181
        with self.assertRaisesRegex(studio_test.StudioTestError, "client_wait_seconds"):
            studio_test.validate_config(value)

    def test_rejects_symlink_path(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as outside:
            root = Path(temp)
            link = root / "link"
            try:
                link.symlink_to(Path(outside), target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation unavailable.")
            with self.assertRaisesRegex(studio_test.StudioTestError, "symlinks"):
                studio_test.resolve_project_path(root, "link/child")


class ScaffoldTests(unittest.TestCase):
    def test_scaffold_dry_run_lists_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = studio_test.scaffold(root, studio_test.default_config(), dry_run=True)
            self.assertEqual(len(paths), 5)
            self.assertTrue(all(not p.exists() for p in paths))

    def test_scaffold_writes_five_files_and_validate_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = studio_test.default_config()
            config_dir = root / ".roblox-codex"
            config_dir.mkdir()
            studio_test.write_json_new(config_dir / "studio-tests.json", config)
            paths = studio_test.scaffold(root, config)
            self.assertEqual(len(paths), 5)
            result = studio_test.validate_project(root, config)
            self.assertEqual(result["status"], "passed")
            self.assertEqual(len(result["files_checked"]), 5)

    def test_scaffold_refuses_partial_overwrite_without_writing_other_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            existing = root / "src/ServerScriptService/RobloxCodexServerTestRunner.server.lua"
            existing.parent.mkdir(parents=True)
            existing.write_text("user-owned", encoding="utf-8")
            with self.assertRaisesRegex(studio_test.StudioTestError, "overwrite"):
                studio_test.scaffold(root, studio_test.default_config())
            self.assertEqual(existing.read_text(encoding="utf-8"), "user-owned")
            self.assertFalse((root / "src/StarterPlayer").exists())

    def test_custom_source_root_is_respected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = studio_test.default_config()
            config["source_root"] = "game"
            paths = studio_test.scaffold(root, config)
            self.assertTrue(any("/game/" in p.as_posix() for p in paths))


class ReportTests(unittest.TestCase):
    def report(self):
        group = {
            "status": "passed",
            "total": 1,
            "passed": 1,
            "failed": 0,
            "skipped": 0,
            "tests": [{"test_id": "Smoke::alive", "test_name": "alive", "status": "Pass"}],
        }
        return {
            "version": "55.0.0",
            "run_id": "test-run-123",
            "status": "passed",
            "expected_clients": 2,
            "received_client_reports": 2,
            "server": json.loads(json.dumps(group)),
            "clients": [json.loads(json.dumps(group)), json.loads(json.dumps(group))],
            "leave_requested": False,
            "leave_observed": False,
        }

    def test_accepts_complete_passing_report(self):
        self.assertEqual(studio_test.validate_report(self.report())["status"], "passed")

    def test_rejects_non_boolean_lifecycle_evidence(self):
        value = self.report()
        value["leave_requested"] = "false"
        with self.assertRaisesRegex(studio_test.StudioTestError, "must be a boolean"):
            studio_test.validate_report(value)

    def test_rejects_counts_that_do_not_match_detailed_results(self):
        value = self.report()
        value["server"]["passed"] = 0
        with self.assertRaisesRegex(studio_test.StudioTestError, "summary counts"):
            studio_test.validate_report(value)

    def test_rejects_a_pass_containing_unknown_test_status(self):
        value = self.report()
        value["server"]["tests"][0]["status"] = "Unknown"
        with self.assertRaisesRegex(studio_test.StudioTestError, "cannot be passed"):
            studio_test.validate_report(value)

    def test_rejects_false_pass_when_a_client_report_is_missing(self):
        value = self.report()
        value["received_client_reports"] = 1
        value["clients"] = value["clients"][:1]
        with self.assertRaisesRegex(studio_test.StudioTestError, "missing client evidence"):
            studio_test.validate_report(value)

    def test_rejects_pass_if_one_group_failed(self):
        value = self.report()
        value["clients"][1]["status"] = "failed"
        value["clients"][1]["failed"] = 1
        value["clients"][1]["passed"] = 0
        value["clients"][1]["tests"][0]["status"] = "Fail"
        with self.assertRaisesRegex(studio_test.StudioTestError, "not passed"):
            studio_test.validate_report(value)

    def test_rejects_pass_if_requested_leave_is_not_observed(self):
        value = self.report()
        value["leave_requested"] = True
        with self.assertRaisesRegex(studio_test.StudioTestError, "leave was not observed"):
            studio_test.validate_report(value)

    def test_rejects_leave_without_matching_target_player_evidence(self):
        value = self.report()
        value["leave_requested"] = True
        value["leave_observed"] = True
        value["leave_target_observed"] = False
        with self.assertRaisesRegex(studio_test.StudioTestError, "matching target-player"):
            studio_test.validate_report(value)

    def test_accepts_leave_only_with_matching_target_player_evidence(self):
        value = self.report()
        value["leave_requested"] = True
        value["leave_observed"] = True
        value["leave_target_observed"] = True
        self.assertEqual(studio_test.validate_report(value)["status"], "passed")

    def test_rejects_no_test_pass(self):
        value = self.report()
        value["server"]["total"] = 0
        value["server"]["passed"] = 0
        value["server"]["tests"] = []
        with self.assertRaisesRegex(studio_test.StudioTestError, "at least one passing test"):
            studio_test.validate_report(value)


class RegressionTests(unittest.TestCase):
    def test_generates_intentionally_skipped_regression_scaffold(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config = studio_test.default_config()
            report = {
                "version": "55.0.0",
                "run_id": "failed-run",
                "status": "failed",
                "expected_clients": 1,
                "received_client_reports": 1,
                "server": {
                    "status": "failed", "total": 1, "passed": 0, "failed": 1, "skipped": 0,
                    "tests": [{
                        "test_id": "Door::opens",
                        "test_name": "door opens",
                        "status": "Fail",
                        "uncaught_error": "expected false, got true",
                        "failures": [],
                    }],
                },
                "clients": [{
                    "status": "passed", "total": 1, "passed": 1, "failed": 0, "skipped": 0,
                    "tests": [{"test_id": "Client::alive", "test_name": "alive", "status": "Pass"}],
                }],
                "leave_requested": False,
                "leave_observed": False,
            }
            path = studio_test.write_regression(root, config, report, "Door::opens", "server")
            content = path.read_text(encoding="utf-8")
            self.assertIn("Regression: door opens", content)
            self.assertIn("context:Skip", content)
            self.assertIn("Arrange", content)
            self.assertIn("Door::opens", content)
            with self.assertRaisesRegex(studio_test.StudioTestError, "overwrite"):
                studio_test.write_regression(root, config, report, "Door::opens", "server")

    def test_does_not_generate_from_a_passing_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            report = self.report_fixture()
            report["status"] = "passed"
            with self.assertRaisesRegex(studio_test.StudioTestError, "failed report"):
                studio_test.write_regression(root, studio_test.default_config(), report, "case", "client")

    def test_regression_scaffold_redacts_common_secret_patterns(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            report = self.report_fixture()
            report["server"]["tests"][0]["uncaught_error"] = "token=private-value ghp_abcdefgh1234567890"
            path = studio_test.write_regression(root, studio_test.default_config(), report, "case", "server")
            content = path.read_text(encoding="utf-8")
            self.assertNotIn("private-value", content)
            self.assertNotIn("ghp_abcdefgh1234567890", content)
            self.assertIn("[REDACTED]", content)

    @staticmethod
    def report_fixture():
        return {
            "version": "55.0.0", "run_id": "run", "status": "failed",
            "expected_clients": 1, "received_client_reports": 1,
            "server": {"status": "failed", "total": 1, "passed": 0, "failed": 1, "skipped": 0,
                       "tests": [{"test_id": "case", "test_name": "case", "status": "Fail"}]},
            "clients": [{"status": "passed", "total": 1, "passed": 1, "failed": 0, "skipped": 0,
                         "tests": [{"test_id": "client", "test_name": "client", "status": "Pass"}]}],
            "leave_requested": False, "leave_observed": False,
        }


class ConfigFileTests(unittest.TestCase):
    def test_init_style_write_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = studio_test.config_path(root)
            studio_test.write_json_new(path, studio_test.default_config())
            with self.assertRaisesRegex(studio_test.StudioTestError, "overwrite"):
                studio_test.write_json_new(path, studio_test.default_config())


class StudioSourceRegressionTests(unittest.TestCase):
    @staticmethod
    def source(relative: str) -> str:
        path = Path(__file__).resolve().parents[1] / "examples" / relative
        return path.read_text(encoding="utf-8")

    def test_server_waits_for_initial_and_late_joiner_readiness(self):
        source = self.source(
            "project/src/ServerScriptService/RobloxCodexServerTestRunner.server.lua"
        )
        self.assertIn('if action == "ready" then', source)
        self.assertIn("readyPlayers[player] = true", source)
        self.assertIn("waitForReadyPlayers(initialClients", source)
        self.assertIn("waitForReadyPlayers(expectedClients", source)
        self.assertIn('bridge:FireAllClients("run", runId', source)

    def test_server_only_counts_the_requested_players_departure(self):
        source = self.source(
            "project/src/ServerScriptService/RobloxCodexServerTestRunner.server.lua"
        )
        self.assertIn("Players.PlayerRemoving:Connect(function(player)", source)
        self.assertIn("leaveTargetPlayer = player", source)
        self.assertIn("player == leaveTargetPlayer", source)
        self.assertIn("leaveRemovingObserved = true", source)
        self.assertIn("Players.ChildRemoved:Connect(function(child)", source)
        self.assertIn("child == leaveTargetPlayer", source)

    def test_client_checks_can_leave_test_before_calling_leave_test(self):
        source = self.source(
            "project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientTestRunner.client.lua"
        )
        check = source.index("StudioTestService:CanLeaveTest()")
        leave = source.index("StudioTestService:LeaveTest()")
        self.assertLess(check, leave)
        self.assertIn("CanLeaveTest did not permit departure", source)

    def test_server_and_client_do_not_pass_skipped_only_suites(self):
        server = self.source(
            "project/src/ServerScriptService/RobloxCodexServerTestRunner.server.lua"
        )
        client = self.source(
            "project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientTestRunner.client.lua"
        )
        for source in (server, client):
            self.assertIn("result.Passed > 0", source)
            self.assertIn("result.Failed == 0", source)



if __name__ == "__main__":
    unittest.main()
