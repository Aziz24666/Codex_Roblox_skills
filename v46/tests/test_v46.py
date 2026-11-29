from __future__ import annotations

import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SPEC = importlib.util.spec_from_file_location("v46", ROOT / "tools" / "v46.py")
v46 = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(v46)
EXAMPLE = json.loads((ROOT / "examples" / "world-generation-manifest.example.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((ROOT / "schemas" / "world-generation-manifest.schema.json").read_text(encoding="utf-8"))


class ManifestValidationTests(unittest.TestCase):
    def setUp(self):
        self.manifest = copy.deepcopy(EXAMPLE)

    def test_example_is_valid(self):
        self.assertEqual([], v46.validate_manifest(self.manifest))

    def test_schema_accepts_example(self):
        Draft202012Validator.check_schema(SCHEMA)
        self.assertEqual([], list(Draft202012Validator(SCHEMA, format_checker=FormatChecker()).iter_errors(EXAMPLE)))

    def test_boolean_seed_is_not_integer(self):
        self.manifest["world"]["seed"] = True
        self.assertTrue(any("world.seed" in error for error in v46.validate_manifest(self.manifest)))

    def test_boolean_schema_version_is_rejected(self):
        self.manifest["schema_version"] = True
        self.assertTrue(v46.validate_manifest(self.manifest))

    def test_unknown_field_is_rejected(self):
        self.manifest["world"]["hidden_option"] = 1
        self.assertTrue(any("unsupported fields" in error for error in v46.validate_manifest(self.manifest)))

    def test_nondeterministic_configuration_is_rejected(self):
        self.manifest["world"]["deterministic"] = False
        self.assertTrue(any("deterministic must be true" in error for error in v46.validate_manifest(self.manifest)))

    def test_unstable_iteration_is_rejected(self):
        self.manifest["world"]["stable_iteration_order"] = False
        self.assertTrue(any("stable_iteration_order" in error for error in v46.validate_manifest(self.manifest)))

    def test_test_seeds_must_include_world_seed(self):
        self.manifest["test_seeds"] = [1, 2]
        self.assertTrue(any("include world.seed" in error for error in v46.validate_manifest(self.manifest)))

    def test_duplicate_test_seed_is_rejected(self):
        self.manifest["test_seeds"].append(9001)
        self.assertTrue(any("Duplicate test seed" in error for error in v46.validate_manifest(self.manifest)))

    def test_duplicate_content_pool_id_is_rejected(self):
        self.manifest["content_pools"].append(copy.deepcopy(self.manifest["content_pools"][0]))
        self.assertTrue(any("Duplicate content pool ID" in error for error in v46.validate_manifest(self.manifest)))

    def test_invalid_content_tier_range_is_rejected(self):
        self.manifest["content_pools"][0]["minimum_tier"] = "high"
        self.manifest["content_pools"][0]["maximum_tier"] = "low"
        self.assertTrue(any("minimum_tier must not exceed" in error for error in v46.validate_manifest(self.manifest)))

    def test_unhashable_content_tier_is_reported(self):
        self.manifest["content_pools"][0]["minimum_tier"] = []
        self.assertTrue(v46.validate_manifest(self.manifest))

    def test_stream_out_behavior_uses_roblox_enum_values(self):
        self.manifest["streaming"]["stream_out_behavior"] = "not-a-roblox-enum"
        self.assertTrue(any("stream_out_behavior" in error for error in v46.validate_manifest(self.manifest)))

    def test_streaming_radius_buffer_is_required(self):
        self.manifest["streaming"]["streaming_target_radius"] = 64
        self.assertTrue(any("must be greater than streaming_min_radius" in error for error in v46.validate_manifest(self.manifest)))

    def test_unload_radius_must_exceed_load_radius(self):
        self.manifest["streaming"]["unload_radius_chunks"] = 3
        self.assertTrue(any("unload_radius_chunks must exceed" in error for error in v46.validate_manifest(self.manifest)))

    def test_prefetch_must_not_exceed_load_radius(self):
        self.manifest["streaming"]["prefetch_radius_chunks"] = 4
        self.assertTrue(any("prefetch_radius_chunks must not exceed" in error for error in v46.validate_manifest(self.manifest)))

    def test_gameplay_generation_must_be_server_authoritative(self):
        self.manifest["authority"]["gameplay_generation"] = "client"
        self.assertTrue(any("gameplay_generation must be server" in error for error in v46.validate_manifest(self.manifest)))

    def test_critical_spawn_placement_must_be_server_authoritative(self):
        self.manifest["authority"]["critical_spawn_placement"] = "client"
        self.assertTrue(any("critical_spawn_placement must be server" in error for error in v46.validate_manifest(self.manifest)))

    def test_all_device_tiers_are_required(self):
        self.manifest["budgets"].pop()
        self.assertTrue(any("exactly one low, medium, and high" in error for error in v46.validate_manifest(self.manifest)))

    def test_duplicate_device_tier_is_rejected(self):
        self.manifest["budgets"][2]["device_tier"] = "medium"
        self.assertTrue(any("Duplicate device budget tier" in error for error in v46.validate_manifest(self.manifest)))

    def test_device_budgets_must_be_monotonic(self):
        self.manifest["budgets"][0]["max_active_chunks"] = 20
        self.assertTrue(any("max_active_chunks must be non-decreasing" in error for error in v46.validate_manifest(self.manifest)))

    def test_required_world_invariants_are_enforced(self):
        self.manifest["invariants"] = ["chunk-edge-continuity", "idempotent-chunk-cleanup",
                                       "deterministic-pool-order", "stable-chunk-identifiers"]
        self.assertTrue(any("Missing required invariants" in error for error in v46.validate_manifest(self.manifest)))

    def test_unhashable_invariant_is_reported(self):
        self.manifest["invariants"][0] = {"unknown": "value"}
        self.assertTrue(v46.validate_manifest(self.manifest))

    def test_non_finite_noise_is_rejected(self):
        self.manifest["world"]["noise"]["scale"] = float("inf")
        self.assertTrue(v46.validate_manifest(self.manifest))


class ReproducibilityTests(unittest.TestCase):
    def setUp(self):
        self.baseline = copy.deepcopy(EXAMPLE)

    def test_same_recipe_has_same_fingerprint(self):
        self.assertEqual(v46.recipe_fingerprint(self.baseline),
                         v46.recipe_fingerprint(copy.deepcopy(self.baseline)))

    def test_device_budget_changes_do_not_change_recipe_fingerprint(self):
        changed = copy.deepcopy(self.baseline)
        changed["budgets"][0]["max_instances_per_chunk"] -= 10
        self.assertEqual(v46.recipe_fingerprint(self.baseline), v46.recipe_fingerprint(changed))

    def test_streaming_changes_do_not_change_recipe_fingerprint(self):
        changed = copy.deepcopy(self.baseline)
        changed["streaming"]["streaming_target_radius"] += 128
        self.assertEqual(v46.recipe_fingerprint(self.baseline), v46.recipe_fingerprint(changed))

    def test_seed_change_changes_recipe_fingerprint(self):
        changed = copy.deepcopy(self.baseline)
        changed["world"]["seed"] += 1
        changed["test_seeds"][0] = changed["world"]["seed"]
        report = v46.compare_manifests(self.baseline, changed)
        self.assertEqual("compared", report["status"])
        self.assertFalse(report["same_declared_recipe"])
        self.assertIn("world.seed", report["changed_recipe_fields"])

    def test_content_pool_order_is_part_of_recipe(self):
        changed = copy.deepcopy(self.baseline)
        changed["content_pools"].reverse()
        self.assertFalse(v46.compare_manifests(self.baseline, changed)["same_declared_recipe"])

    def test_invalid_manifest_blocks_compare(self):
        changed = copy.deepcopy(self.baseline)
        changed["world"]["chunk_size"] = 1
        report = v46.compare_manifests(self.baseline, changed)
        self.assertEqual("blocked", report["status"])
        self.assertFalse(report["runtime_output_verified"])

    def test_audit_requires_human_review(self):
        report = v46.audit_manifest(self.baseline)
        self.assertEqual("ready_for_studio_validation", report["status"])
        self.assertTrue(report["human_review_required"])
        self.assertIsNotNone(report["recipe_fingerprint"])


class InputSafetyTests(unittest.TestCase):
    def test_duplicate_json_key_is_rejected(self):
        with self.assertRaises(ValueError):
            v46._pairs_no_duplicates([("seed", 1), ("seed", 2)])

    def test_nonstandard_json_constant_is_rejected(self):
        with self.assertRaises(ValueError):
            v46._reject_constant("NaN")

    def test_unsafe_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for value in ("../outside.json", "/etc/passwd", r"nested\\input.json"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    v46.safe_path(root, value)

    def test_symlink_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "target.json"
            target.write_text("{}", encoding="utf-8")
            link = root / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation is unavailable.")
            with self.assertRaises(ValueError):
                v46.safe_path(root, "link.json")

    def test_input_size_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "large.json").write_text(" " * (v46.MAX_INPUT_BYTES + 1), encoding="utf-8")
            with self.assertRaises(ValueError):
                v46.load_json(root, "large.json")

    def test_report_is_written_atomically(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            v46.write_report(root, "reports/audit.json", {"status": "ok"})
            self.assertEqual({"status": "ok"},
                             json.loads((root / "reports" / "audit.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
