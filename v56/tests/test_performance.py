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
                sample["clients"].append({
                    "client_slot": f"client-{n}", "fresh": True, "memory_mb": 300,
                    "frame_time": frame_fixture(30),
                    "network": {"rtt_p50_ms": 10, "rtt_p95_ms": 20, "jitter_p95_ms": 1, "probe_sent_count": 10, "probe_timeout_count": 0},
                    "device": {"touch_enabled": False, "keyboard_enabled": True, "gamepad_enabled": False, "viewport_x": 1920, "viewport_y": 1080},
                })
            sample["server"]["player_count"] = 10
        performance.validate_capture(capture)
        capture["run"]["allowed_test_place_id"] = 99999
        with self.assertRaisesRegex(performance.PerformanceError, "exact explicitly allowed"):
            performance.validate_capture(capture)

    def test_constrained_network_requires_operator_attestation(self):
        capture = sample_capture()
        capture["run"]["network_inbound_latency_ms"] = 80
        capture["run"]["network_simulator_applied"] = False
        self.assertEqual(performance.assess_quality(capture)["status"], "incomplete")

    def test_memory_and_frame_metrics_are_extracted(self):
        metrics = performance.session_metrics(sample_capture())
        self.assertGreater(metrics["server_memory_peak_mb"], 100)
        self.assertGreater(metrics["client_memory_peak_mb"], 100)
        self.assertGreater(metrics["server_frame_p95_ms"], 0)
        self.assertGreater(metrics["client_frame_p95_ms"], 0)
        self.assertGreater(metrics["client_render_cpu_p95_native"], 0)
        self.assertGreater(metrics["client_render_gpu_p95_native"], 0)
        self.assertIsNotNone(metrics["server_heartbeat_work_p95_ms"])

    def test_cumulative_ping_counters_are_not_double_counted(self):
        capture = sample_capture()
        totals = [(10, 0), (20, 0), (30, 1), (40, 2), (50, 5)]
        for sample, (sent, timed_out) in zip(capture["samples"], totals):
            sample["clients"][0]["network"]["probe_sent_count"] = sent
            for client in sample["clients"]:
                client["network"]["probe_timeout_count"] = timed_out
        rate = performance.session_metrics(capture)["ping_timeout_rate_percent"]
        self.assertAlmostEqual(rate, 10.0)

    def test_rejects_negative_frame_time_and_invalid_payload(self):
        capture = sample_capture()
        capture["samples"][0]["server"]["frame_time"]["p95_ms"] = -1
        with self.assertRaises(performance.PerformanceError):
            performance.validate_capture(capture)


class EvidenceIntegrityTests(unittest.TestCase):
    def test_capture_rejects_sample_with_a_different_run_id(self):
        capture = sample_capture()
        capture["samples"][0]["run_id"] = "other-run"
        with self.assertRaisesRegex(performance.PerformanceError, "does not match run metadata"):
            performance.validate_capture(capture)

    def test_capture_requires_run_end_and_observed_client_evidence(self):
        capture = sample_capture()
        del capture["summary"]
        with self.assertRaisesRegex(performance.PerformanceError, "summary is required"):
            performance.validate_capture(capture)
        capture = sample_capture()
        capture["summary"]["observed_clients"] = 1
        quality = performance.assess_quality(capture)
        self.assertEqual(quality["status"], "incomplete")
        self.assertTrue(any("final observed player count" in issue for issue in quality["issues"]))

    def test_client_probe_sends_first_window_before_second_sample_boundary(self):
        source = (Path(__file__).resolve().parents[1] / "examples" / "RobloxCodexPerformance.client.lua").read_text(encoding="utf-8")
        self.assertIn("if collecting then sendSample() end", source)
        self.assertIn("task.wait(math.max(1, config.sample_interval_seconds - 1))", source)
        self.assertNotIn("task.wait(config.sample_interval_seconds)\n    if not collecting then break end\n    local snapshot", source)


class ComparisonTests(unittest.TestCase):
    def test_matched_repetitions_detect_clear_improvement(self):
        config = performance.default_config()
        baseline = [sample_capture(rep=i, frame_ms=30, memory_mb=500, ping_ms=80) for i in (1, 2, 3)]
        candidate = [sample_capture(rep=i, frame_ms=22, memory_mb=440, ping_ms=55, fingerprint="candidate-build") for i in (1, 2, 3)]
        report = performance.compare_captures(baseline, candidate, config)
        self.assertEqual(report["status"], "improvement")
        self.assertEqual(report["comparison"]["paired_repetitions"], [1, 2, 3])
        self.assertEqual(report["metrics"]["client_frame_p95_ms"]["status"], "improvement")

    def test_gpu_and_cpu_render_metrics_are_compared_as_paired_metrics(self):
        config = performance.default_config()
        baseline = [sample_capture(rep=i, frame_ms=25) for i in (1, 2, 3)]
        candidate = [sample_capture(rep=i, frame_ms=25, fingerprint="new") for i in (1, 2, 3)]
        for capture in candidate:
            for sample in capture["samples"]:
                for client in sample["clients"]:
                    client["frame_time"]["render_gpu_p95_native"] *= 1.6
        report = performance.compare_captures(baseline, candidate, config)
        self.assertEqual(report["metrics"]["client_render_gpu_p95_native"]["status"], "regression")
        self.assertIn("client_render_cpu_p95_native", report["metrics"])

    def test_detects_clear_regression(self):
        config = performance.default_config()
        baseline = [sample_capture(rep=i, frame_ms=20) for i in (1, 2, 3)]
        candidate = [sample_capture(rep=i, frame_ms=30, fingerprint="candidate-build") for i in (1, 2, 3)]
        report = performance.compare_captures(baseline, candidate, config)
        self.assertEqual(report["status"], "regression")

    def test_rejects_unmatched_repetition_ids(self):
        config = performance.default_config()
        baseline = [sample_capture(rep=i) for i in (1, 2, 3)]
        candidate = [sample_capture(rep=i, fingerprint="new") for i in (2, 3, 4)]
        report = performance.compare_captures(baseline, candidate, config)
        self.assertEqual(report["status"], "incomplete")
        self.assertIn("match exactly", report["issues"][0])

    def test_rejects_different_device_or_network_profiles(self):
        config = performance.default_config()
        baseline = [sample_capture(rep=i) for i in (1, 2, 3)]
        candidate = [sample_capture(rep=i, fingerprint="new", device_id="mobile-entry") for i in (1, 2, 3)]
        report = performance.compare_captures(baseline, candidate, config)
        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(any("same scenario" in issue for issue in report["issues"]))

    def test_noise_floor_prevents_small_change_from_claiming_improvement(self):
        config = performance.default_config()
        baseline = [sample_capture(rep=i, frame_ms=30) for i in (1, 2, 3)]
        candidate = [sample_capture(rep=i, frame_ms=29.5, fingerprint="new") for i in (1, 2, 3)]
        report = performance.compare_captures(baseline, candidate, config)
        self.assertIn(report["status"], ("no_material_change", "inconclusive"))
        self.assertEqual(report["metrics"]["client_frame_p95_ms"]["status"], "within_noise_or_threshold")

    def test_compare_recomputes_evidence_instead_of_trusting_forged_quality_flag(self):
        config = performance.default_config()
        baseline = [sample_capture(rep=i) for i in (1, 2, 3)]
        candidate = [sample_capture(rep=i, fingerprint="new") for i in (1, 2, 3)]
        candidate[0]["samples"][0]["clients"][0]["fresh"] = False
        candidate[0]["quality"] = {"status": "complete", "issues": []}
        report = performance.compare_captures(baseline, candidate, config)
        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(any("stale" in issue for issue in report["issues"]))

    def test_requires_three_repetitions_by_default(self):
        config = performance.default_config()
        report = performance.compare_captures([sample_capture(rep=1)], [sample_capture(rep=1, fingerprint="new")], config)
        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(any("At least 3" in issue for issue in report["issues"]))


class CliTests(unittest.TestCase):
    def test_init_scaffold_validate_doctor_flow(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertEqual(performance.main(["--project-root", str(root), "init"]), 0)
            self.assertEqual(performance.main(["--project-root", str(root), "validate"]), 2)
            self.assertEqual(performance.main(["--project-root", str(root), "scaffold"]), 0)
            self.assertEqual(performance.main(["--project-root", str(root), "doctor"]), 0)
            config_path = root / performance.CONFIG_REL
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["project"].update({"revision": "abc123", "build_fingerprint": "sha256:abc123"})
            config["benchmark"]["run_id"] = "run-001"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            self.assertEqual(performance.main(["--project-root", str(root), "validate"]), 0)
            self.assertEqual(performance.main(["--project-root", str(root), "render-config"]), 2)
            self.assertEqual(performance.main(["--project-root", str(root), "render-config", "--overwrite"]), 0)
            module = root / "src/ReplicatedStorage/RobloxCodexPerformanceConfig.lua"
            self.assertIn('run_id = "run-001"', module.read_text(encoding="utf-8"))


# Fixture builders intentionally use anonymous client slots; no account identifiers are recorded.
def sample_capture(*, rep=1, frame_ms=30.0, memory_mb=500.0, ping_ms=80.0,
                   fingerprint="baseline-build", device_id="desktop-reference", expected_clients=2):
    run = {
        "run_id": f"run-{rep}-{fingerprint}",
        "project_name": "Fixture game",
        "project_revision": "commit-abc",
        "build_fingerprint": fingerprint,
        "scenario": "spawn-loop",
        "repetition": rep,
        "device_profile_id": device_id,
        "device_target": "desktop" if device_id.startswith("desktop") else "mobile",
        "capture_mode": "desktop-reference" if device_id.startswith("desktop") else "real-hardware",
        "network_profile_id": "wired",
        "network_latency_ms": 0.0,
        "network_jitter_ms": 0.0,
        "network_packet_loss_percent": 0.0,
        "network_inbound_latency_ms": 0.0,
        "network_inbound_jitter_ms": 0.0,
        "network_inbound_packet_loss_percent": 0.0,
        "network_outbound_latency_ms": 0.0,
        "network_outbound_jitter_ms": 0.0,
        "network_outbound_packet_loss_percent": 0.0,
        "network_simulator_applied": False,
        "expected_clients": expected_clients,
        "allow_non_studio": False,
        "place_id": 12345,
        "allowed_test_place_id": 0,
        "duration_seconds": 300,
        "sample_interval_seconds": 5,
        "engine_version": "0.746.0",
        "started_at": "2026-11-29T12:00:00Z",
    }
    samples = []
    for sequence in range(1, 6):
        clients = []
        for slot in range(expected_clients):
            clients.append({
                "client_slot": f"client-{slot + 1}",
                "fresh": True,
                "memory_mb": memory_mb * 0.8,
                "frame_time": frame_fixture(frame_ms),
                "network": {
                    "rtt_p50_ms": ping_ms * 0.8,
                    "rtt_p95_ms": ping_ms,
                    "jitter_p95_ms": 3.0,
                    "probe_sent_count": sequence * 10,
                    "probe_timeout_count": 0,
                },
                "device": {"touch_enabled": False, "keyboard_enabled": True, "gamepad_enabled": False, "viewport_x": 1920, "viewport_y": 1080},
            })
        samples.append({
            "record_type": "sample",
            "run_id": run["run_id"],
            "sequence": sequence,
            "elapsed_seconds": sequence * 5,
            "server": {"memory_mb": memory_mb, "heartbeat_work_ms": 4.0, "frame_time": frame_fixture(frame_ms), "player_count": expected_clients},
            "clients": clients,
        })
    return {
        "schema_version": 1,
        "toolkit_version": "56.0.0",
        "run": run,
        "summary": {"completed": True, "sample_count": 5, "duration_seconds": 300,
                    "expected_clients": expected_clients, "observed_clients": expected_clients},
        "samples": samples,
        "import": {"markers_seen": 7, "malformed_markers": 0},
    }


def frame_fixture(value):
    return {
        "p50_ms": value * 0.8,
        "p95_ms": value,
        "render_cpu_p50_native": value * 0.2,
        "render_cpu_p95_native": value * 0.25,
        "render_gpu_p50_native": value * 0.1,
        "render_gpu_p95_native": value * 0.15,
        "p99_ms": value * 1.1,
        "max_ms": value * 1.2,
        "over_16_7ms_pct": 50.0,
        "over_33_3ms_pct": 10.0,
    }


def output_log():
    capture = sample_capture()
    records = [{"record_type": "run_start", "run": capture["run"]}, *capture["samples"],
               {"record_type": "run_end", "run_id": capture["run"]["run_id"], "completed": True,
                "sample_count": len(capture["samples"]), "duration_seconds": 300,
                "observed_clients": 2, "expected_clients": 2, "max_observed_clients": 2}]
    return "\n".join("2026-11-29T12:00:00Z " + performance.MARKER + json.dumps(record) for record in records)


if __name__ == "__main__":
    unittest.main()
