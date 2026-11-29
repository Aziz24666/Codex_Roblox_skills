#!/usr/bin/env python3
"""Offline validator for Roblox V48 ethical commerce and purchase-reliability plans."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path, PureWindowsPath
from typing import Any

VERSION = "48.0.0"
MAX_INPUT_BYTES = 2 * 1024 * 1024
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PRODUCT_KINDS = {"game_pass", "developer_product", "subscription"}
BENEFIT_CATEGORIES = {"cosmetic", "social", "convenience", "access", "supporter", "content"}
PRODUCT_FIELDS = {
    "product_key", "kind", "marketplace_id", "subscription_id", "display_name",
    "description", "benefit_category", "benefits", "repeatable",
    "competitive_advantage", "paid_random_reward", "platform_parity", "dynamic_price",
}
TOP_FIELDS = {
    "schema_version", "project_id", "display_name", "currency", "products",
    "receipt_fulfillment", "entitlements", "shop_ux", "analytics", "test_plan",
}
RECEIPT_FIELDS = {
    "api", "server_only", "single_registration_owner", "all_products_registered",
    "idempotency_key", "durable_write", "grant_and_receipt_state_coupled",
    "retry_on_missing_player", "retry_on_transient_failure",
    "client_authoritative_grants", "prompt_finish_used_as_receipt", "success_decision",
}
ENTITLEMENT_FIELDS = {
    "game_pass_ownership_server_checked", "subscription_status_server_checked",
    "subscription_status_change_handled", "subscription_reconciled_on_join",
    "subscription_expiry_revokes_only_term_benefits", "same_benefits_across_platforms",
    "uses_existing_profile_system",
}
SHOP_FIELDS = {
    "price_fetched_dynamically", "shows_price_before_prompt",
    "benefits_described_before_prompt", "subscription_price_and_duration_clear",
    "subscription_cancel_information_clear", "no_fake_discount_or_urgency",
    "no_restartable_countdowns", "no_pressure_prompts", "no_core_gameplay_paywall",
    "no_paid_random_rewards", "no_competitive_power_advantage",
}
ANALYTICS_FIELDS = {
    "track_offer_views", "track_purchase_prompts", "track_server_confirmed_receipts",
    "track_successful_fulfillment", "track_subscription_status_changes",
    "aggregate_reporting", "no_personal_data",
}
TEST_FIELDS = {
    "new_purchase", "duplicate_receipt", "receipt_redelivery", "datastore_failure",
    "player_not_in_server", "unknown_product", "gamepass_ownership_refresh",
    "subscription_join_reconcile", "subscription_status_change", "subscription_expiry",
    "price_update", "mobile_gamepad_desktop_shop", "benefit_parity", "accessibility",
    "no_purchase_prompt_on_core_progress",
}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_string(value: Any, minimum: int, maximum: int) -> bool:
    return isinstance(value, str) and minimum <= len(value.strip()) <= maximum


def _is_slug(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 64 and bool(SLUG.fullmatch(value))


def _object(value: Any, label: str, allowed: set[str], errors: list[str]) -> dict:
    if not isinstance(value, dict):
        errors.append(f"{label} must be an object.")
        return {}
    extra = sorted(set(value) - allowed)
    if extra:
        errors.append(f"{label} has unsupported fields: {', '.join(extra)}.")
    return value


def _required_true(obj: dict, fields: set[str], label: str, errors: list[str]) -> None:
    for field in sorted(fields):
        if obj.get(field) is not True:
            errors.append(f"{label}.{field} must be true.")


def validate_plan(plan: Any) -> list[str]:
    errors: list[str] = []
    top = _object(plan, "plan", TOP_FIELDS, errors)
    if not top:
        return errors
    missing = sorted(TOP_FIELDS - set(top))
    if missing:
        errors.append("plan is missing fields: " + ", ".join(missing) + ".")
    if not _is_int(top.get("schema_version")) or top.get("schema_version") != 1:
        errors.append("schema_version must be integer 1 (boolean is not accepted).")
    if not _is_slug(top.get("project_id")):
        errors.append("project_id must be a lowercase stable ID.")
    if not _is_string(top.get("display_name"), 3, 80):
        errors.append("display_name must contain 3-80 characters.")
    if top.get("currency") != "Robux":
        errors.append("currency must be Robux.")

    products = top.get("products")
    if not isinstance(products, list) or not 1 <= len(products) <= 40:
        errors.append("products must contain 1-40 entries.")
        products = []
    product_keys: set[str] = set()
    marketplace_ids: set[int] = set()
    subscription_ids: set[str] = set()
    kinds: set[str] = set()
    for index, raw in enumerate(products):
        label = f"products[{index}]"
        product = _object(raw, label, PRODUCT_FIELDS, errors)
        # The two identifier fields are mutually exclusive by product kind.
        # They are validated below with kind-specific rules, not required on all entries.
        required_product_fields = PRODUCT_FIELDS - {"marketplace_id", "subscription_id"}
        missing_fields = sorted(required_product_fields - set(product))
        if missing_fields:
            errors.append(f"{label} is missing fields: {', '.join(missing_fields)}.")
        key = product.get("product_key")
        if not _is_slug(key):
            errors.append(f"{label}.product_key must be a lowercase stable ID.")
        elif key in product_keys:
            errors.append(f"Duplicate product_key: {key}.")
        else:
            product_keys.add(key)
        kind = product.get("kind")
        if not isinstance(kind, str) or kind not in PRODUCT_KINDS:
            errors.append(f"{label}.kind must be one of: {', '.join(sorted(PRODUCT_KINDS))}.")
        else:
            kinds.add(kind)
        if not _is_string(product.get("display_name"), 2, 60):
            errors.append(f"{label}.display_name must contain 2-60 characters.")
        if not _is_string(product.get("description"), 10, 240):
            errors.append(f"{label}.description must contain 10-240 characters.")
        if not isinstance(product.get("benefit_category"), str) or product.get("benefit_category") not in BENEFIT_CATEGORIES:
            errors.append(f"{label}.benefit_category is not supported.")
        benefits = product.get("benefits")
        if not isinstance(benefits, list) or not 1 <= len(benefits) <= 8:
            errors.append(f"{label}.benefits must contain 1-8 known benefits.")
        else:
            for benefit_index, benefit in enumerate(benefits):
                if not _is_string(benefit, 4, 160):
                    errors.append(f"{label}.benefits[{benefit_index}] must contain 4-160 characters.")
        for field in ("competitive_advantage", "paid_random_reward", "platform_parity", "dynamic_price"):
            expected = field in {"platform_parity", "dynamic_price"}
            if product.get(field) is not expected:
                errors.append(f"{label}.{field} must be {str(expected).lower()}.")
        if kind == "game_pass":
            if not _is_int(product.get("marketplace_id")) or product.get("marketplace_id", 0) < 1:
                errors.append(f"{label}.marketplace_id must be a positive integer for a game pass.")
            elif product.get("marketplace_id") in marketplace_ids:
                errors.append(f"Duplicate marketplace_id: {product.get('marketplace_id')}.")
            else:
                marketplace_ids.add(product["marketplace_id"])
            if "subscription_id" in product:
                errors.append(f"{label} game_pass must not define subscription_id.")
            if product.get("repeatable") is not False:
                errors.append(f"{label}.repeatable must be false for a game pass.")
        elif kind == "developer_product":
            if not _is_int(product.get("marketplace_id")) or product.get("marketplace_id", 0) < 1:
                errors.append(f"{label}.marketplace_id must be a positive integer for a developer product.")
            elif product.get("marketplace_id") in marketplace_ids:
                errors.append(f"Duplicate marketplace_id: {product.get('marketplace_id')}.")
            else:
                marketplace_ids.add(product["marketplace_id"])
            if "subscription_id" in product:
                errors.append(f"{label} developer_product must not define subscription_id.")
            if product.get("repeatable") is not True:
                errors.append(f"{label}.repeatable must be true for a developer product.")
        elif kind == "subscription":
            subscription_id = product.get("subscription_id")
            if not _is_string(subscription_id, 3, 100):
                errors.append(f"{label}.subscription_id must contain 3-100 characters.")
            elif subscription_id in subscription_ids:
                errors.append(f"Duplicate subscription_id: {subscription_id}.")
            else:
                subscription_ids.add(subscription_id)
            if "marketplace_id" in product:
                errors.append(f"{label} subscription must not define marketplace_id.")
            if product.get("repeatable") is not True:
                errors.append(f"{label}.repeatable must be true for a subscription.")

    receipt = _object(top.get("receipt_fulfillment"), "receipt_fulfillment", RECEIPT_FIELDS, errors)
    missing = sorted(RECEIPT_FIELDS - set(receipt))
    if missing:
        errors.append("receipt_fulfillment is missing fields: " + ", ".join(missing) + ".")
    if not isinstance(receipt.get("api"), str) or receipt.get("api") not in {"BindReceiptHandler", "ProcessReceipt"}:
        errors.append("receipt_fulfillment.api must be BindReceiptHandler or ProcessReceipt.")
    _required_true(receipt, {
        "server_only", "single_registration_owner", "all_products_registered",
        "grant_and_receipt_state_coupled", "retry_on_missing_player",
        "retry_on_transient_failure",
    }, "receipt_fulfillment", errors)
    if receipt.get("idempotency_key") != "PurchaseId":
        errors.append("receipt_fulfillment.idempotency_key must be PurchaseId.")
    if receipt.get("durable_write") != "DataStoreService:UpdateAsync":
        errors.append("receipt_fulfillment.durable_write must be DataStoreService:UpdateAsync.")
    if receipt.get("client_authoritative_grants") is not False:
        errors.append("receipt_fulfillment.client_authoritative_grants must be false.")
    if receipt.get("prompt_finish_used_as_receipt") is not False:
        errors.append("receipt_fulfillment.prompt_finish_used_as_receipt must be false.")
    api_name = receipt.get("api")
    expected_decision = {"BindReceiptHandler": "Processed", "ProcessReceipt": "PurchaseGranted"}.get(api_name) if isinstance(api_name, str) else None
    if expected_decision and receipt.get("success_decision") != expected_decision:
        errors.append(f"receipt_fulfillment.success_decision must be {expected_decision} for {receipt.get('api')}.")

    entitlements = _object(top.get("entitlements"), "entitlements", ENTITLEMENT_FIELDS, errors)
    missing = sorted(ENTITLEMENT_FIELDS - set(entitlements))
    if missing:
        errors.append("entitlements is missing fields: " + ", ".join(missing) + ".")
    _required_true(entitlements, ENTITLEMENT_FIELDS, "entitlements", errors)
    if "game_pass" in kinds and entitlements.get("game_pass_ownership_server_checked") is not True:
        errors.append("Game pass ownership must be checked on the server.")
    if "subscription" in kinds:
        for field in ("subscription_status_server_checked", "subscription_status_change_handled",
                      "subscription_reconciled_on_join", "subscription_expiry_revokes_only_term_benefits"):
            if entitlements.get(field) is not True:
                errors.append(f"Subscription plans require entitlements.{field}.")

    shop = _object(top.get("shop_ux"), "shop_ux", SHOP_FIELDS, errors)
    missing = sorted(SHOP_FIELDS - set(shop))
    if missing:
        errors.append("shop_ux is missing fields: " + ", ".join(missing) + ".")
    _required_true(shop, SHOP_FIELDS, "shop_ux", errors)
    analytics = _object(top.get("analytics"), "analytics", ANALYTICS_FIELDS, errors)
    missing = sorted(ANALYTICS_FIELDS - set(analytics))
    if missing:
        errors.append("analytics is missing fields: " + ", ".join(missing) + ".")
    _required_true(analytics, ANALYTICS_FIELDS, "analytics", errors)
    tests = _object(top.get("test_plan"), "test_plan", TEST_FIELDS, errors)
    missing = sorted(TEST_FIELDS - set(tests))
    if missing:
        errors.append("test_plan is missing fields: " + ", ".join(missing) + ".")
    _required_true(tests, TEST_FIELDS, "test_plan", errors)
    return errors


def _contract(plan: dict) -> dict:
    return {key: value for key, value in plan.items() if key != "test_plan"}


def plan_fingerprint(plan: dict) -> str:
    canonical = json.dumps(_contract(plan), sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _changed_fields(left: Any, right: Any, prefix: str = "") -> list[str]:
    if isinstance(left, dict) and isinstance(right, dict):
        changes: list[str] = []
        for key in sorted(set(left) | set(right)):
            path = f"{prefix}.{key}" if prefix else key
            if key not in left or key not in right:
                changes.append(path)
            else:
                changes.extend(_changed_fields(left[key], right[key], path))
        return changes
    if isinstance(left, list) and isinstance(right, list):
        changes = []
        for index in range(max(len(left), len(right))):
            path = f"{prefix}[{index}]"
            if index >= len(left) or index >= len(right):
                changes.append(path)
            else:
                changes.extend(_changed_fields(left[index], right[index], path))
        return changes
    return [] if left == right else [prefix]


def compare_plans(baseline: Any, candidate: Any) -> dict:
    left_errors = validate_plan(baseline)
    right_errors = validate_plan(candidate)
    report: dict[str, Any] = {
        "tool_version": VERSION,
        "status": "blocked" if left_errors or right_errors else "compared",
        "baseline_valid": not left_errors,
        "candidate_valid": not right_errors,
        "baseline_errors": left_errors,
        "candidate_errors": right_errors,
        "same_declared_plan": False,
        "baseline_fingerprint": None,
        "candidate_fingerprint": None,
        "changed_fields": [],
    }
    if left_errors or right_errors:
        return report
    left_hash = plan_fingerprint(baseline)
    right_hash = plan_fingerprint(candidate)
    changed = _changed_fields(_contract(baseline), _contract(candidate))
    report.update({
        "same_declared_plan": left_hash == right_hash,
        "baseline_fingerprint": left_hash,
        "candidate_fingerprint": right_hash,
        "changed_fields": changed,
    })
    return report


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON constant is not allowed: {value}")


def safe_path(root: Path, relative: str) -> Path:
    root = root.expanduser().resolve()
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("Path must be a non-empty relative path.")
    if "\\" in relative:
        raise ValueError("Windows-style path separators are not accepted.")
    candidate_part = Path(relative)
    windows_part = PureWindowsPath(relative)
    if candidate_part.is_absolute() or windows_part.is_absolute() or windows_part.drive:
        raise ValueError("Absolute paths are not accepted.")
    if any(part in {"", ".", ".."} for part in candidate_part.parts):
        raise ValueError("Path traversal or empty path components are not accepted.")
    current = root
    for part in candidate_part.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Symlink paths are not accepted.")
    resolved = (root / candidate_part).resolve(strict=False)
    if not resolved.is_relative_to(root):
        raise ValueError("Path escapes the project root.")
    return resolved


def load_json(root: Path, relative: str) -> Any:
    path = safe_path(root, relative)
    if not path.is_file():
        raise ValueError(f"Input file does not exist: {relative}")
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES}-byte size limit: {relative}")
    raw = path.read_bytes()
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid UTF-8 JSON in {relative}: {exc}") from exc


def write_report(root: Path, relative: str, report: dict) -> Path:
    destination = safe_path(root, relative)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=destination.parent,
            prefix=f".{destination.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = stream.name
            json.dump(report, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
    return destination


def _report(plan: dict, errors: list[str]) -> dict:
    return {
        "tool_version": VERSION,
        "status": "blocked" if errors else "ready_for_studio_review",
        "plan_valid": not errors,
        "plan_fingerprint": plan_fingerprint(plan) if not errors else None,
        "errors": errors,
        "marketplace_api_verified": False,
        "purchase_receipts_verified": False,
        "data_store_fulfillment_verified": False,
        "subscription_status_verified": False,
        "live_prices_verified": False,
        "player_satisfaction_verified": False,
    }


def command_doctor(args: argparse.Namespace) -> int:
    root = args.root.expanduser().resolve()
    if not root.is_dir():
        print(f"ERROR: project root is not a directory: {root}")
        return 2
    required = (
        "v48/VERSION", "v48/schemas/commerce-plan.schema.json",
        "v48/examples/commerce-plan.example.json",
    )
    missing = [item for item in required if not (root / item).is_file()]
    if missing:
        print("ERROR: missing V48 files: " + ", ".join(missing))
        return 2
    if sys.version_info < (3, 11):
        print("ERROR: Python 3.11 or later is required.")
        return 2
    print(f"PASS: V{VERSION} CLI prerequisites found at {root}.")
    return 0


def command_validate(args: argparse.Namespace) -> int:
    plan = load_json(args.root, args.plan)
    errors = validate_plan(plan)
    if errors:
        for error in errors:
            print("FAIL: " + error)
        return 1
    print("PASS: commerce plan is structurally and semantically valid.")
    print("Fingerprint: " + plan_fingerprint(plan))
    return 0


def command_audit(args: argparse.Namespace) -> int:
    plan = load_json(args.root, args.plan)
    errors = validate_plan(plan)
    report = _report(plan, errors)
    output = write_report(args.root, args.output, report)
    print(("FAIL" if errors else "PASS") + f": audit report written to {output}.")
    if errors:
        for error in errors:
            print("FAIL: " + error)
        return 1
    print("Status: ready_for_studio_review (no live transaction verification performed).")
    return 0


def command_fingerprint(args: argparse.Namespace) -> int:
    plan = load_json(args.root, args.plan)
    errors = validate_plan(plan)
    if errors:
        for error in errors:
            print("FAIL: " + error)
        return 1
    print(plan_fingerprint(plan))
    return 0


def command_compare(args: argparse.Namespace) -> int:
    baseline = load_json(args.root, args.baseline)
    candidate = load_json(args.root, args.candidate)
    report = compare_plans(baseline, candidate)
    output = write_report(args.root, args.output, report)
    print(f"Comparison status: {report['status']}; report written to {output}.")
    if report["status"] == "blocked":
        for error in report["baseline_errors"] + report["candidate_errors"]:
            print("FAIL: " + error)
        return 1
    if report["same_declared_plan"]:
        print("PASS: the declared commerce plans are identical.")
    else:
        print("Changed fields: " + ", ".join(report["changed_fields"]))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    doctor = subparsers.add_parser("doctor", help="check V48 CLI prerequisites")
    doctor.add_argument("--root", required=True, type=Path)
    doctor.set_defaults(func=command_doctor)

    validate = subparsers.add_parser("validate", help="validate a commerce plan")
    validate.add_argument("--root", required=True, type=Path)
    validate.add_argument("--plan", required=True)
    validate.set_defaults(func=command_validate)

    audit = subparsers.add_parser("audit", help="write a review-readiness report")
    audit.add_argument("--root", required=True, type=Path)
    audit.add_argument("--plan", required=True)
    audit.add_argument("--output", required=True)
    audit.set_defaults(func=command_audit)

    fingerprint = subparsers.add_parser("fingerprint", help="print a stable plan fingerprint")
    fingerprint.add_argument("--root", required=True, type=Path)
    fingerprint.add_argument("--plan", required=True)
    fingerprint.set_defaults(func=command_fingerprint)

    compare = subparsers.add_parser("compare", help="compare two valid commerce plans")
    compare.add_argument("--root", required=True, type=Path)
    compare.add_argument("--baseline", required=True)
    compare.add_argument("--candidate", required=True)
    compare.add_argument("--output", required=True)
    compare.set_defaults(func=command_compare)
    args = parser.parse_args()
    try:
        return args.func(args)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
