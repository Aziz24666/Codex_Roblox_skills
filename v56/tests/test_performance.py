from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

from v56.tools import performance


class ConfigTests(unittest.TestCase):
    def test_default_config_is_valid(self):
        value = performance.validate_config(performance.default_config())
        self.assertEqual(value["version"], "56.0.0")
        self.assertEqual(value["duration_seconds"], 180)

    def test_rejects_unsafe_paths(self):
        for raw in ("../outside", "/tmp/x", r"C:\outside", r"\\server\share"):
            with self.assertRaises(performance.PerformanceError):
                performance.validate_relative_path(raw, "source_root")

    def test_rejects_invalid_config_ranges_and_boolean_integer(self):
        for field, bad in (("player_count", True), ("player_count", 101),
                           ("duration_seconds", 29), ("warmup_seconds", 601),
                           ("sample_interval_seconds", 0.001)):
            config = performance.default_config()
            config[field] = bad
            with self.assertRaises(performance.PerformanceError):
                performance.validate_config(config)

    def test_rejects_invalid_network_metadata(self):
        config = performance.default_config()
        config["network_profile"]["packet_loss_pct"] = 101
        with self.assertRaisesRegex(performance.PerformanceError, "packet_loss_pct"):
            performance.validate_config(config)

    def test_rejects_symlink_traversal(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
            link = Path(root) / "link"
            try:
                link.symlink_to(Path(outside), target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation unavailable")
            with self.assertRaises(performance.PerformanceError):
                performance.resolve_project_path(Path(root), "link/file")


class ScaffoldTests(unittest.TestCase):
    def test_scaffold_and_validate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            performance.write_json_new(performance.resolve_project_path(root, performance.CONFIG_REL),
                                       performance.default_config())
            code = performance.main
            self.assertTrue(callable(code))
            import subprocess, sys
            script = Path(performance.__file__).resolve()
            subprocess.run([sys.executable, str(script), "--project-root", str(root), "scaffold"], check=True)
            result = subprocess.run([sys.executable, str(script), "--project-root", str(root), "validate"],
                                    check=True, capture_output=True, text=True)
            self.assertIn('"status": "passed"', result.stdout)
            self.assertTrue((root / "src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua").is_file())
            self.assertTrue((root / "src/ServerScriptService/RobloxCodexPerformanceServer.server.lua").is_file())

    def test_scaffold_preflights_all_destinations(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cfg_path = performance.resolve_project_path(root, performance.CONFIG_REL)
            performance.write_json_new(cfg_path, performance.default_config())
            existing = root / "src/ServerScriptService/RobloxCodexPerformanceServer.server.lua"
            existing.parent.mkdir(parents=True)
            existing.write_text("owned", encoding="utf-8")
            import subprocess, sys
            result = subprocess.run([sys.executable, str(Path(performance.__file__).resolve()),
                                     "--project-root", str(root), "scaffold"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((root / "src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua").exists())
            self.assertEqual(existing.read_text(encoding="utf-8"), "owned")


class CaptureTests(unittest.TestCase):
    def make_capture(self, build="base", run=1, role="client", metric_names=None, value=10.0, stable=True):
        names = metric_names or (["client_frame_ms", "network_ping_ms"] if role == "client" else ["server_heartbeat_ms"])
        metrics = {name: {"unit": performance.METRICS[name], "samples": [value + i * 0.001 for i in range(20)]}
                   for name in names}
        return {
            "schema_version": 1, "version": "56.0.0", "run_id": f"run-{run}",
            "build_id": build, "scenario_id": "scenario-a", "role": role,
            "started_at_utc": "2026-11-29T12:00:00Z", "duration_seconds": 180, "warmup_seconds": 30,
            "environment": {
                "device_class": "mobile-low-end" if role == "client" else "server",
                "device_label": "same-device" if role == "client" else "managed-server",
                "os": "test-os", "input_capabilities": ["touch"] if role == "client" else [],
                "network_profile": {"label": "profile-a", "latency_ms": 80, "jitter_ms": 5, "packet_loss_pct": 0},
                "player_count": 4, "session_stable": stable,
            },
            "metrics": metrics,
        }

    def test_accepts_well_formed_capture(self):
        self.assertEqual(performance.validate_capture(self.make_capture())["role"], "client")

    def test_rejects_bad_version_role_timestamp_unit_and_nonfinite(self):
        cases = []
        x = self.make_capture(); x["version"] = "55.0.0"; cases.append(x)
        x = self.make_capture(); x["role"] = "mixed"; cases.append(x)
        x = self.make_capture(); x["started_at_utc"] = "not-a-date"; cases.append(x)
        x = self.make_capture(); x["metrics"]["client_frame_ms"]["unit"] = "seconds"; cases.append(x)
        x = self.make_capture(); x["metrics"]["client_frame_ms"]["samples"][0] = math.inf; cases.append(x)
        for capture in cases:
            with self.subTest(capture=capture):
                with self.assertRaises(performance.PerformanceError):
                    performance.validate_capture(capture)

    def test_rejects_too_few_samples(self):
        value = self.make_capture()
        value["metrics"]["client_frame_ms"]["samples"] = [1.0] * 9
        with self.assertRaisesRegex(performance.PerformanceError, "at least 10 samples"):
            performance.validate_capture(value)

    def test_rejects_invalid_player_count(self):
        value = self.make_capture()
        value["environment"]["player_count"] = 0
        with self.assertRaises(performance.PerformanceError):
            performance.validate_capture(value)

    def test_rejects_unstable_player_load_for_comparison(self):
        before = [self.make_capture("base", i, stable=False) for i in range(3)]
        after = [self.make_capture("candidate", i + 3) for i in range(3)]
        self.assertEqual(performance.compare_runs(before, after)["status"], "incomplete")


class ComparisonTests(unittest.TestCase):
    def group(self, build, value, role="client", names=None):
        return [CaptureTests().make_capture(build, i, role, names, value) for i in range(1, 4)]

    def test_detects_clear_improvement_and_regression(self):
        before = self.group("base", 20)
        after = self.group("candidate", 10)
        result = performance.compare_runs(before, after)
        self.assertEqual(result["status"], "improved")
        self.assertEqual(result["metrics"]["client_frame_ms"]["status"], "improvement")
        regressed = performance.compare_runs(before, self.group("candidate-2", 30))
        self.assertEqual(regressed["metrics"]["client_frame_ms"]["status"], "regression")
        self.assertIsNotNone(regressed["metrics"]["client_frame_ms"]["recommendation"])

    def test_classifies_small_change_as_within_noise(self):
        before = self.group("base", 20)
        after = self.group("candidate", 20.05)
        result = performance.compare_runs(before, after)
        self.assertEqual(result["metrics"]["client_frame_ms"]["status"], "within_noise")

    def test_requires_three_runs_each_side(self):
        result = performance.compare_runs(self.group("base", 10)[:2], self.group("candidate", 9))
        self.assertEqual(result["status"], "incomplete")

    def test_requires_single_distinct_build_per_side(self):
        before = self.group("base", 10)
        before[0]["build_id"] = "other"
        self.assertEqual(performance.compare_runs(before, self.group("candidate", 9))["status"], "incomplete")
        same = self.group("base", 9)
        self.assertEqual(performance.compare_runs(self.group("base", 10), same)["status"], "incomplete")

    def test_rejects_mismatched_device_network_scenario_or_player_load_as_incomplete(self):
        for key, value in (("device_label", "different"), ("player_count", 5), ("os", "other")):
            before = self.group("base", 10)
            after = self.group("candidate", 9)
            after[0]["environment"][key] = value
            self.assertEqual(performance.compare_runs(before, after)["status"], "incomplete")
        before = self.group("base", 10)
        after = self.group("candidate", 9)
        after[0]["environment"]["network_profile"]["jitter_ms"] = 7
        self.assertEqual(performance.compare_runs(before, after)["status"], "incomplete")

    def test_rejects_different_metric_coverage(self):
        before = self.group("base", 10)
        after = self.group("candidate", 9)
        after[0]["metrics"].pop("network_ping_ms")
        self.assertEqual(performance.compare_runs(before, after)["status"], "incomplete")

    def test_client_and_server_captures_cannot_be_mixed(self):
        before = self.group("base", 10)
        after = self.group("candidate", 9, role="server", names=["server_heartbeat_ms"])
        self.assertEqual(performance.compare_runs(before, after)["status"], "incomplete")

    def test_server_role_comparison_supported(self):
        before = self.group("base", 20, role="server", names=["server_heartbeat_ms"])
        after = self.group("candidate", 10, role="server", names=["server_heartbeat_ms"])
        self.assertEqual(performance.compare_runs(before, after)["status"], "improved")

    def test_luau_collectors_are_opt_in_by_default(self):
        base = Path(performance.__file__).resolve().parents[1] / "examples/project"
        for relative in (
            "src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua",
            "src/ServerScriptService/RobloxCodexPerformanceServer.server.lua",
        ):
            source = (base / relative).read_text(encoding="utf-8")
            self.assertIn("enabled = false", source)
            guard = source.index("if not SETTINGS.enabled then")
            collector = source.index("RunService.PreRender:Connect") if "PreRender:Connect" in source else source.index("RunService.Heartbeat:Connect")
            self.assertLess(guard, collector)


if __name__ == "__main__":
    unittest.main()
