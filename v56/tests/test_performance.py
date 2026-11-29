from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import performance


class ConfigTests(unittest.TestCase):
    def test_default_config_is_valid_but_not_run_ready(self):
        config = performance.validate_config(performance.default_config())
        self.assertEqual(config["version"], "56.0.0")
        self.assertEqual(config["analysis"]["minimum_repetitions"], 3)

    def test_rejects_absolute_and_parent_paths(self):
        for path in ("/tmp/game", "../game", "src/../../outside", r"C:\\game", r"..\\project"):
            with self.subTest(path=path), self.assertRaises(performance.PerformanceError):
                performance.validate_relative_path(path, "source_root")

    def test_rejects_more_than_eight_clients_in_studio_mode(self):
        config = performance.default_config()
        config["benchmark"]["expected_clients"] = 9
        with self.assertRaisesRegex(performance.PerformanceError, "eight"):
            performance.validate_config(config)

    def test_allows_larger_test_place_only_with_explicit_place_id(self):
        config = performance.default_config()
        config["benchmark"].update({"allow_non_studio": True, "expected_clients": 100, "allowed_test_place_id": 12345})
        self.assertIs(performance.validate_config(config), config)
        config["benchmark"]["allowed_test_place_id"] = 0
        with self.assertRaisesRegex(performance.PerformanceError, "non-zero"):
            performance.validate_config(config)

    def test_rejects_duration_that_cannot_satisfy_minimum_samples(self):
        config = performance.default_config()
        config["benchmark"].update({"duration_seconds": 30, "sample_interval_seconds": 10})
        with self.assertRaisesRegex(performance.PerformanceError, "minimum_samples"):
            performance.validate_config(config)

    def test_rejects_nonfinite_network_values(self):
        config = performance.default_config()
        config["network_profile"]["inbound"]["jitter_ms"] = float("nan")
        with self.assertRaises(performance.PerformanceError):
            performance.validate_config(config)

    def test_rejects_invalid_network_simulator_attestation_type(self):
        config = performance.default_config()
        config["network_profile"]["simulator_applied"] = "yes"
        with self.assertRaisesRegex(performance.PerformanceError, "boolean"):
            performance.validate_config(config)

    def test_rendered_lua_config_uses_directional_profiles_and_source_revision(self):
        config = performance.default_config()
        config["project"].update({"revision": "abc123", "build_fingerprint": "sha256:0123"})
        config["benchmark"].update({"run_id": "bench-001", "scenario": "spawn-loop"})
        config["network_profile"]["inbound"].update({"latency_ms": 40, "jitter_ms": 8, "packet_loss_percent": 0.4})
        rendered = performance.render_lua_config(config)
        self.assertIn('run_id = "bench-001"', rendered)
        self.assertIn('project_revision = "abc123"', rendered)
        self.assertIn("network_inbound_latency_ms = 40", rendered)
        self.assertIn("network_inbound_packet_loss_percent = 0.4", rendered)
        self.assertIn("minimum_samples = 5", rendered)


class ProjectSafetyTests(unittest.TestCase):
    def test_scaffold_generates_three_probe_scripts_and_synced_config(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            files = performance.scaffold(root, performance.default_config())
            self.assertEqual(len(files), 3)
            module = root / "src/ReplicatedStorage/RobloxCodexPerformanceConfig.lua"
            self.assertTrue(module.is_file())
            self.assertIn("replace-before-each-run", module.read_text(encoding="utf-8"))
            self.assertTrue((root / "src/ServerScriptService/RobloxCodexPerformance.server.lua").is_file())
            self.assertTrue((root / "src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformance.client.lua").is_file())

    def test_scaffold_refuses_to_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "src/ReplicatedStorage/RobloxCodexPerformanceConfig.lua"
            target.parent.mkdir(parents=True)
            target.write_text("user code", encoding="utf-8")
            with self.assertRaisesRegex(performance.PerformanceError, "existing scaffold"):
                performance.scaffold(root, performance.default_config())
            self.assertEqual(target.read_text(encoding="utf-8"), "user code")

    def test_scaffold_dry_run_does_not_write(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = performance.scaffold(root, performance.default_config(), dry_run=True)
            self.assertEqual(len(paths), 3)
            self.assertFalse((root / "src").exists())

    def test_rejects_symlinked_project_subdirectory(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as external:
            root = Path(temp)
            (root / "src").symlink_to(Path(external), target_is_directory=True)
            with self.assertRaises(performance.PerformanceError):
                performance.resolve_project_path(root, "src/ReplicatedStorage/config.lua")

    def test_atomic_write_requires_explicit_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "report.json"
            performance._atomic_write(target, "first")
            with self.assertRaises(performance.PerformanceError):
                performance._atomic_write(target, "second")
            performance._atomic_write(target, "second", overwrite=True)
            self.assertEqual(target.read_text(encoding="utf-8"), "second")


class CaptureTests(unittest.TestCase):
    def test_complete_capture_imports_with_complete_evidence(self):
        capture = performance.import_output_text(output_log())
        self.assertEqual(capture["quality"]["status"], "complete")
        self.assertEqual(capture["quality"]["sample_count"], 5)

    def test_missing_end_marker_is_incomplete(self):
        text = output_log().splitlines()
        text = [line for line in text if '"record_type": "run_end"' not in line]
        capture = performance.import_output_text("\n".join(text))
        self.assertEqual(capture["quality"]["status"], "incomplete")
        self.assertTrue(any("completed run_end" in issue for issue in capture["quality"]["issues"]))

    def test_rejects_mixed_run_ids(self):
        lines = output_log().splitlines()
        record_line = next(i for i, line in enumerate(lines) if '"record_type": "sample"' in line)
        record = json.loads(lines[record_line].split(performance.MARKER, 1)[1])
        record["run_id"] = "different-run"
        lines[record_line] = performance.MARKER + json.dumps(record)
        with self.assertRaisesRegex(performance.PerformanceError, "mixed run IDs"):
            performance.import_output_text("\n".join(lines))

    def test_rejects_duplicate_sample_sequence(self):
        capture = sample_capture()
        capture["samples"][1]["sequence"] = 1
        with self.assertRaisesRegex(performance.PerformanceError, "strictly increasing"):
            performance.validate_capture(capture)

    def test_rejects_inconsistent_run_end_sample_count(self):
        capture = sample_capture()
        capture["summary"]["sample_count"] = 4
        quality = performance.assess_quality(capture)
        self.assertEqual(quality["status"], "incomplete")
        self.assertTrue(any("sample_count" in item for item in quality["issues"]))

    def test_incomplete_when_expected_client_slots_are_missing(self):
        capture = sample_capture(expected_clients=3)
        for sample in capture["samples"]:
            sample["clients"] = sample["clients"][:2]
        quality = performance.assess_quality(capture, minimum_samples=5)
        self.assertEqual(quality["status"], "incomplete")
        self.assertTrue(any("distinct client slot" in item for item in quality["issues"]))

    def test_incomplete_when_a_client_sample_is_stale(self):
        capture = sample_capture()
        capture["samples"][2]["clients"][0]["fresh"] = False
        quality = performance.assess_quality(capture)
        self.assertEqual(quality["status"], "incomplete")
        self.assertTrue(any("stale" in item for item in quality["issues"]))

    def test_client_cohort_must_remain_stable_for_every_sample(self):
        capture = sample_capture()
        capture["samples"][3]["clients"][1]["client_slot"] = "client-replacement"
        quality = performance.assess_quality(capture)
        self.assertEqual(quality["status"], "incomplete")
        self.assertTrue(any("cohort changed" in issue for issue in quality["issues"]))

    def test_non_studio_capture_must_match_the_exact_allowed_place(self):
        capture = sample_capture()
        capture["run"].update({"allow_non_studio": True, "expected_clients": 10, "allowed_test_place_id": 12345})
        capture["summary"].update({"expected_clients": 10, "observed_clients": 10})
        for sample in capture["samples"]:
            for n in range(3, 11):
