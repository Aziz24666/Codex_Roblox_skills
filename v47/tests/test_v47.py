from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import jsonschema
except ImportError:  # pragma: no cover - CI installs the declared test dependency
    jsonschema = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import v47  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "onboarding-plan.example.json"
SCHEMA = ROOT / "schemas" / "onboarding-plan.schema.json"


class OnboardingPlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_example_is_valid(self):
        self.assertEqual([], v47.validate_plan(self.plan))

    def test_schema_accepts_example(self):
        if jsonschema is None:
            self.skipTest("jsonschema test dependency is not installed.")
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(self.plan, schema)

    def test_rejects_unknown_top_level_field(self):
        self.plan["unexpected"] = True
        self.assertTrue(any("unsupported fields" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_boolean_schema_version(self):
        self.plan["schema_version"] = True
        self.assertTrue(any("schema_version" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_duplicate_step_ids(self):
        self.plan["steps"][1]["step_id"] = self.plan["steps"][0]["step_id"]
        self.assertTrue(any("Duplicate step ID" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_duplicate_completion_signals(self):
        self.plan["steps"][1]["completion_signal"] = self.plan["steps"][0]["completion_signal"]
        self.assertTrue(any("Duplicate completion signal" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_noncontiguous_tutorial_sequence(self):
        self.plan["steps"][1]["sequence"] = 4
        self.assertTrue(any("sequence must be contiguous" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_noncontiguous_analytics_steps(self):
        self.plan["steps"][1]["analytics_step"] = 4
        self.assertTrue(any("analytics_step must be contiguous" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_unverified_completion_signal(self):
        self.plan["steps"][0]["server_verified"] = False
        self.assertTrue(any("server_verified must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_unskippable_guidance(self):
        self.plan["steps"][0]["skip_allowed"] = False
        self.assertTrue(any("skip_allowed must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_nonreplayable_guidance(self):
        self.plan["steps"][0]["replay_allowed"] = False
        self.assertTrue(any("replay_allowed must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_missing_input_hint(self):
        del self.plan["steps"][0]["input_hints"]["gamepad"]
        self.assertTrue(any("missing supported input" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_hint_for_unsupported_input(self):
        self.plan["steps"][0]["input_hints"]["vr"] = "Use the headset controls."
        self.assertTrue(any("unsupported input" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_duplicate_supported_inputs(self):
        self.plan["supported_inputs"][1] = "touch"
        self.assertTrue(any("Duplicate supported input" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_missing_device_test(self):
        self.plan["test_plan"]["gamepad_test"] = False
        self.assertTrue(any("gamepad_test must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_test_for_unsupported_device(self):
        self.plan["supported_inputs"].remove("gamepad")
        self.plan["test_plan"]["gamepad_test"] = True
        self.assertTrue(any("gamepad_test must be false" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_color_only_guidance(self):
        self.plan["accessibility"]["non_color_only_signals"] = False
        self.assertTrue(any("non_color_only_signals must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_disabled_reduced_motion_option(self):
        self.plan["accessibility"]["reduced_motion_option"] = False
        self.assertTrue(any("reduced_motion_option must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_client_authoritative_persistence(self):
        self.plan["persistence"]["server_authoritative"] = False
        self.assertTrue(any("server_authoritative must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_unresumable_progress(self):
        self.plan["persistence"]["resume_after_rejoin"] = False
        self.assertTrue(any("resume_after_rejoin must be true" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_wrong_analytics_api(self):
        self.plan["analytics"]["method"] = "SomeOtherEvent"
        self.assertTrue(any("analytics.method" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_client_side_analytics(self):
        self.plan["analytics"]["server_only"] = False
        self.assertTrue(any("analytics.server_only" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_studio_analytics_assumption(self):
        self.plan["analytics"]["published_experience_required"] = False
        self.assertTrue(any("published_experience_required" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_custom_fields_by_default(self):
        self.plan["analytics"]["custom_fields_enabled"] = True
        self.assertTrue(any("custom_fields_enabled must be false" in item for item in v47.validate_plan(self.plan)))

    def test_rejects_personal_data_collection(self):
        self.plan["analytics"]["no_personal_data"] = False
        self.assertTrue(any("no_personal_data must be true" in item for item in v47.validate_plan(self.plan)))

    def test_audit_never_claims_runtime_or_analytics_verification(self):
        report = v47.audit_plan(self.plan)
        self.assertEqual("ready_for_studio_review", report["status"])
        self.assertFalse(report["runtime_ui_verified"])
        self.assertFalse(report["analytics_delivery_verified"])
        self.assertFalse(report["retention_verified"])

    def test_fingerprint_is_stable_across_key_order(self):
        reordered = json.loads(json.dumps(self.plan, sort_keys=True))
        self.assertEqual(v47.plan_fingerprint(self.plan), v47.plan_fingerprint(reordered))

    def test_test_plan_changes_do_not_change_design_fingerprint(self):
        changed = copy.deepcopy(self.plan)
        changed["test_plan"]["new_player_sessions"] += 1
        self.assertEqual(v47.plan_fingerprint(self.plan), v47.plan_fingerprint(changed))

    def test_core_guidance_change_changes_fingerprint(self):
        changed = copy.deepcopy(self.plan)
        changed["steps"][0]["objective"] = "Find the safe starting point."
        self.assertNotEqual(v47.plan_fingerprint(self.plan), v47.plan_fingerprint(changed))

    def test_compare_reports_precise_fields(self):
        changed = copy.deepcopy(self.plan)
        changed["steps"][0]["title"] = "Welcome"
        report = v47.compare_plans(self.plan, changed)
        self.assertEqual("compared", report["status"])
        self.assertFalse(report["same_declared_plan"])
        self.assertIn("steps[0].title", report["changed_fields"])

    def test_compare_blocks_invalid_plan(self):
        changed = copy.deepcopy(self.plan)
        changed["steps"][0]["analytics_step"] = 7
        self.assertEqual("blocked", v47.compare_plans(self.plan, changed)["status"])

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for value in ("../secret.json", "a/../../secret", "C:/secret.json", "folder\\secret.json"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    v47.safe_path(root, value)

    def test_duplicate_json_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "duplicate.json").write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                v47.load_json(root, "duplicate.json")

    def test_nonstandard_json_constants_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "constant.json").write_text('{"value": NaN}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Non-standard JSON constant"):
                v47.load_json(root, "constant.json")

    def test_input_size_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "large.json").write_text(" " * (v47.MAX_INPUT_BYTES + 1), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "size limit"):
                v47.load_json(root, "large.json")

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
            with self.assertRaisesRegex(ValueError, "Symlink"):
                v47.safe_path(root, "link.json")


    def test_cumulative_auditor_patch_upgrades_v46_audit_idempotently(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import patch_cumulative_package
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "repository_audit.py"
            source = (
                "EXPECTED_SKILLS_V46 = 288\\n"
                "for newer_version in range(46, 35, -1):\\n"
                "    pass\\n"
                '    is_v46 = (root / "v46" / "VERSION").is_file()\\n'
                "    if is_v46:\\n"
                "        expected_skills = EXPECTED_SKILLS_V46\\n"
                "    for item in required:\\n"
            )
            path.write_text(source, encoding="utf-8")
            patch_cumulative_package.patch_repository_audit(path)
            upgraded = path.read_text(encoding="utf-8")
            self.assertIn("EXPECTED_SKILLS_V47 = 292", upgraded)
            self.assertIn("range(47, 35, -1)", upgraded)
            self.assertIn('is_v47 = (root / "v47" / "VERSION").is_file()', upgraded)
            self.assertIn("    if is_v47:", upgraded)
            self.assertIn('"v47/tools/v47.py"', upgraded)
            patch_cumulative_package.patch_repository_audit(path)
            self.assertEqual(upgraded, path.read_text(encoding="utf-8"))

    def test_report_is_written_atomically(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            v47.write_report(root, "reports/onboarding.json", {"status": "ok"})
            actual = json.loads((root / "reports" / "onboarding.json").read_text(encoding="utf-8"))
            self.assertEqual({"status": "ok"}, actual)


if __name__ == "__main__":
    unittest.main()
