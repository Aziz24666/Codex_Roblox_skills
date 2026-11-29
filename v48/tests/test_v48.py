from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import jsonschema
except ImportError:  # pragma: no cover - CI installs the declared dependency
    jsonschema = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import v48  # noqa: E402


class CommercePlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((ROOT / "examples" / "commerce-plan.example.json").read_text(encoding="utf-8"))

    def test_example_is_valid(self):
        self.assertEqual([], v48.validate_plan(self.plan))

    def test_schema_accepts_example(self):
        if jsonschema is None:
            self.skipTest("jsonschema test dependency is not installed.")
        schema = json.loads((ROOT / "schemas" / "commerce-plan.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(self.plan, schema)

    def test_rejects_unknown_top_level_field(self):
        self.plan["extra"] = True
        self.assertTrue(any("unsupported fields" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_boolean_schema_version(self):
        self.plan["schema_version"] = True
        self.assertTrue(any("schema_version" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_non_robux_currency(self):
        self.plan["currency"] = "USD"
        self.assertTrue(any("currency must be Robux" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_duplicate_product_keys(self):
        self.plan["products"][1]["product_key"] = self.plan["products"][0]["product_key"]
        self.assertTrue(any("Duplicate product_key" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_duplicate_marketplace_ids(self):
        self.plan["products"][1]["marketplace_id"] = self.plan["products"][0]["marketplace_id"]
        self.assertTrue(any("Duplicate marketplace_id" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_duplicate_subscription_ids(self):
        self.plan["products"].append(copy.deepcopy(self.plan["products"][2]))
        self.plan["products"][3]["product_key"] = "another-subscription"
        self.assertTrue(any("Duplicate subscription_id" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_gamepass_repeatability(self):
        self.plan["products"][0]["repeatable"] = True
        self.assertTrue(any("repeatable must be false for a game pass" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_nonrepeatable_developer_product(self):
        self.plan["products"][1]["repeatable"] = False
        self.assertTrue(any("repeatable must be true for a developer product" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_subscription_with_marketplace_id(self):
        self.plan["products"][2]["marketplace_id"] = 987654321
        self.assertTrue(any("subscription must not define marketplace_id" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_subscription_without_subscription_id(self):
        self.plan["products"][2].pop("subscription_id")
        self.assertTrue(any("subscription_id must contain 3-100 characters" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_gamepass_without_marketplace_id(self):
        self.plan["products"][0].pop("marketplace_id")
        self.assertTrue(any("marketplace_id must be a positive integer for a game pass" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_missing_benefit(self):
        self.plan["products"][0]["benefits"] = []
        self.assertTrue(any("benefits must contain" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_competitive_advantage(self):
        self.plan["products"][0]["competitive_advantage"] = True
        self.assertTrue(any("competitive_advantage must be false" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_paid_random_rewards(self):
        self.plan["products"][1]["paid_random_reward"] = True
        self.assertTrue(any("paid_random_reward must be false" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_wrong_receipt_success_enum(self):
        self.plan["receipt_fulfillment"]["success_decision"] = "PurchaseGranted"
        self.assertTrue(any("success_decision must be Processed" in error for error in v48.validate_plan(self.plan)))

    def test_process_receipt_uses_legacy_success_enum(self):
        self.plan["receipt_fulfillment"]["api"] = "ProcessReceipt"
        self.plan["receipt_fulfillment"]["success_decision"] = "PurchaseGranted"
        self.assertEqual([], v48.validate_plan(self.plan))

    def test_rejects_client_authoritative_grant(self):
        self.plan["receipt_fulfillment"]["client_authoritative_grants"] = True
        self.assertTrue(any("client_authoritative_grants must be false" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_non_idempotent_receipts(self):
        self.plan["receipt_fulfillment"]["idempotency_key"] = "UserId"
        self.assertTrue(any("idempotency_key must be PurchaseId" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_missing_durable_commit_coupling(self):
        self.plan["receipt_fulfillment"]["grant_and_receipt_state_coupled"] = False
        self.assertTrue(any("grant_and_receipt_state_coupled must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_prompt_finish_as_receipt(self):
        self.plan["receipt_fulfillment"]["prompt_finish_used_as_receipt"] = True
        self.assertTrue(any("prompt_finish_used_as_receipt must be false" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_missing_player_retry(self):
        self.plan["receipt_fulfillment"]["retry_on_missing_player"] = False
        self.assertTrue(any("retry_on_missing_player must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_client_side_gamepass_ownership(self):
        self.plan["entitlements"]["game_pass_ownership_server_checked"] = False
        self.assertTrue(any("game_pass_ownership_server_checked must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_missing_subscription_status_change(self):
        self.plan["entitlements"]["subscription_status_change_handled"] = False
        self.assertTrue(any("subscription_status_change_handled must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_subscription_expiry_that_removes_permanent_benefits(self):
        self.plan["entitlements"]["subscription_expiry_revokes_only_term_benefits"] = False
        self.assertTrue(any("subscription_expiry_revokes_only_term_benefits must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_cross_platform_benefit_mismatch(self):
        self.plan["entitlements"]["same_benefits_across_platforms"] = False
        self.assertTrue(any("same_benefits_across_platforms must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_hardcoded_prices(self):
        self.plan["products"][0]["dynamic_price"] = False
        self.assertTrue(any("dynamic_price must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_fake_urgency(self):
        self.plan["shop_ux"]["no_fake_discount_or_urgency"] = False
        self.assertTrue(any("no_fake_discount_or_urgency must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_pressure_prompts(self):
        self.plan["shop_ux"]["no_pressure_prompts"] = False
        self.assertTrue(any("no_pressure_prompts must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_core_gameplay_paywall(self):
        self.plan["shop_ux"]["no_core_gameplay_paywall"] = False
        self.assertTrue(any("no_core_gameplay_paywall must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_paid_random_reward_shop_policy(self):
        self.plan["shop_ux"]["no_paid_random_rewards"] = False
        self.assertTrue(any("no_paid_random_rewards must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_personal_data_analytics(self):
        self.plan["analytics"]["no_personal_data"] = False
        self.assertTrue(any("no_personal_data must be true" in error for error in v48.validate_plan(self.plan)))

    def test_rejects_missing_redelivery_test(self):
        self.plan["test_plan"]["receipt_redelivery"] = False
        self.assertTrue(any("test_plan.receipt_redelivery must be true" in error for error in v48.validate_plan(self.plan)))

    def test_audit_never_claims_live_transaction_verification(self):
        report = v48._report(self.plan, v48.validate_plan(self.plan))
        self.assertEqual("ready_for_studio_review", report["status"])
        self.assertFalse(report["marketplace_api_verified"])
        self.assertFalse(report["purchase_receipts_verified"])
        self.assertFalse(report["data_store_fulfillment_verified"])
        self.assertFalse(report["subscription_status_verified"])
        self.assertFalse(report["live_prices_verified"])

    def test_fingerprint_is_stable_across_key_order(self):
        reordered = json.loads(json.dumps(self.plan, sort_keys=True))
        self.assertEqual(v48.plan_fingerprint(self.plan), v48.plan_fingerprint(reordered))

    def test_test_plan_changes_do_not_change_design_fingerprint(self):
        changed = copy.deepcopy(self.plan)
        changed["test_plan"]["new_purchase"] = False
        self.assertEqual(v48.plan_fingerprint(self.plan), v48.plan_fingerprint(changed))

    def test_core_benefit_change_changes_fingerprint(self):
        changed = copy.deepcopy(self.plan)
        changed["products"][0]["benefits"][0] = "Unlocks a different decorative nameplate"
        self.assertNotEqual(v48.plan_fingerprint(self.plan), v48.plan_fingerprint(changed))

    def test_compare_reports_exact_changed_fields(self):
        changed = copy.deepcopy(self.plan)
        changed["products"][0]["display_name"] = "New nameplate"
        report = v48.compare_plans(self.plan, changed)
        self.assertEqual("compared", report["status"])
        self.assertFalse(report["same_declared_plan"])
        self.assertIn("products[0].display_name", report["changed_fields"])

    def test_compare_blocks_invalid_plan(self):
        changed = copy.deepcopy(self.plan)
        changed["receipt_fulfillment"]["idempotency_key"] = "wrong"
        self.assertEqual("blocked", v48.compare_plans(self.plan, changed)["status"])

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for value in ("../secret.json", "a/../../secret", "C:/secret.json", "folder\\secret.json"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    v48.safe_path(root, value)

    def test_duplicate_json_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "duplicate.json").write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                v48.load_json(root, "duplicate.json")

    def test_nonstandard_json_constants_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "constant.json").write_text('{"value": NaN}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Non-standard JSON constant"):
                v48.load_json(root, "constant.json")

    def test_input_size_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "large.json").write_text(" " * (v48.MAX_INPUT_BYTES + 1), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "size limit"):
                v48.load_json(root, "large.json")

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
                v48.safe_path(root, "link.json")

    def test_report_is_written_atomically(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            v48.write_report(root, "reports/audit.json", {"status": "ready_for_studio_review"})
            actual = json.loads((root / "reports" / "audit.json").read_text(encoding="utf-8"))
            self.assertEqual({"status": "ready_for_studio_review"}, actual)

    def test_cumulative_auditor_patch_is_idempotent(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import patch_cumulative_package
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "repository_audit.py"
            source = (
                "EXPECTED_SKILLS_V47 = 292\n"
                "for newer_version in range(47, 35, -1):\n"
                "    pass\n"
                '    is_v47 = (root / "v47" / "VERSION").is_file()\n'
                "    if is_v47:\n"
                "        expected_skills = EXPECTED_SKILLS_V47\n"
                "    for item in required:\n"
                "        pass\n"
            )
            path.write_text(source, encoding="utf-8")
            patch_cumulative_package.patch_repository_audit(path)
            upgraded = path.read_text(encoding="utf-8")
            self.assertIn("EXPECTED_SKILLS_V48 = 296", upgraded)
            self.assertIn("range(48, 35, -1):", upgraded)
            self.assertIn('is_v48 = (root / "v48" / "VERSION").is_file()', upgraded)
            self.assertIn('"v48/tools/v48.py"', upgraded)
            compile(upgraded, str(path), "exec")
            patch_cumulative_package.patch_repository_audit(path)
            self.assertEqual(upgraded, path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
