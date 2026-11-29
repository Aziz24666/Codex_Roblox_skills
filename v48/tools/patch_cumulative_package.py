#!/usr/bin/env python3
"""Install V48 into a verified cumulative V1-V47 Roblox Codex package."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

MARKER = "<!-- V48_ETHICAL_COMMERCE -->"
GUIDANCE = """<!-- V48_ETHICAL_COMMERCE -->
## V48 ethical monetization and purchase reliability
Treat the shop as an optional, transparent value exchange. Keep core gameplay complete without purchases and describe exact benefits before any purchase prompt. Prefer cosmetics, social expression, convenience, and supporter benefits over competitive advantages. V48 excludes paid random rewards, false scarcity, fake discounts, restarting countdowns, guilt language, and pressure prompts. Use a canonical server-owned product catalog and distinguish permanent game passes, repeatable developer products, and term-bound subscriptions. Fetch prices dynamically; do not hard-code labels because managed pricing can vary. Developer products require one owned receipt-registration path, PurchaseId idempotency, durable benefit and receipt state, and retry when a player or storage is unavailable. Never treat PromptProductPurchaseFinished as proof of a completed sale. A successful receipt decision follows durable fulfillment. DataStore UpdateAsync transforms must not yield or perform external side effects. For subscriptions, query status on the server, reconcile on join and status changes, and revoke only term-bound benefits when a successful authoritative check confirms inactivity. Preserve permanent entitlements during migrations. Keep benefits consistent across supported platforms. Track prompts separately from server-confirmed receipts and durable grants; use aggregate, privacy-minimal reporting. The V48 CLI validates declared plans only; it cannot verify live product IDs, MarketplaceService, receipts, DataStores, subscription status, live prices, or player outcomes. Require published-experience purchase and recovery tests, device checks, policy review, and human release approval.
""".strip() + "\n"


def _replace_once(content: str, old: str, new: str, label: str) -> str:
    if old not in content:
        raise ValueError(f"Cannot update cumulative repository audit: expected {label} pattern was not found.")
    return content.replace(old, new, 1)


def patch_repository_audit(path: Path) -> None:
    if not path.is_file():
        raise ValueError("Cumulative package is missing tools/repository_audit.py.")
    content = path.read_text(encoding="utf-8")
    if "EXPECTED_SKILLS_V48 = 296" in content:
        if 'is_v48 = (root / "v48" / "VERSION").is_file()' not in content:
            raise ValueError("Cumulative repository audit appears partially patched: V48 marker is missing.")
        if '"v48/tools/v48.py"' not in content:
            raise ValueError("Cumulative repository audit appears partially patched: V48 requirements are missing.")
        return

    content = _replace_once(
        content, "EXPECTED_SKILLS_V47 = 292\n",
        "EXPECTED_SKILLS_V47 = 292\nEXPECTED_SKILLS_V48 = 296\n",
        "V47 skill count",
    )
    content = _replace_once(
        content, "for newer_version in range(47, 35, -1):",
        "for newer_version in range(48, 35, -1):", "future-version link scan",
    )
    content = _replace_once(
        content, '    is_v47 = (root / "v47" / "VERSION").is_file()',
        '    is_v48 = (root / "v48" / "VERSION").is_file()\n'
        '    is_v47 = (root / "v47" / "VERSION").is_file()',
        "V47 release marker",
    )
    content = _replace_once(
        content, "    if is_v47:\n        expected_skills = EXPECTED_SKILLS_V47",
        "    if is_v48:\n        expected_skills = EXPECTED_SKILLS_V48\n"
        "    elif is_v47:\n        expected_skills = EXPECTED_SKILLS_V47",
        "skill-count selection",
    )
    required_block = '''    if is_v48:
        required += (
            "INDEX_V48.md", "v48/VERSION", "v48/INDEX_V48.md", "v48/tools/v48.py",
            "v48/tools/patch_cumulative_package.py", "v48/tools/audit_cumulative_package.py",
            "v48/tests/test_v48.py", "v48/tests/requirements-test.txt",
            "v48/schemas/commerce-plan.schema.json",
            "v48/examples/commerce-plan.example.json",
            "v48/docs/MONETIZATION_ARCHITECTURE.md",
            "v48/docs/DEVELOPER_PRODUCT_RECEIPTS.md",
            "v48/docs/SUBSCRIPTION_ENTITLEMENTS.md",
            "v48/docs/TRANSPARENT_SHOP_AND_ANALYTICS.md", "v48/docs/V48_CLI.md",
            ".agents/skills/roblox-ethical-monetization-and-product-catalog/SKILL.md",
            ".agents/skills/roblox-developer-product-receipt-reliability/SKILL.md",
            ".agents/skills/roblox-subscription-entitlement-lifecycle/SKILL.md",
            ".agents/skills/roblox-transparent-shop-ux-and-commerce-analytics/SKILL.md",
        )
'''
    content = _replace_once(
        content, "    for item in required:\n",
        required_block + "    for item in required:\n",
        "required-file validation",
    )
    path.write_text(content, encoding="utf-8")


def patch(package_root: Path, source_root: Path) -> int:
    root = package_root.expanduser().resolve()
    source = source_root.expanduser().resolve()
    repo = source.parent
    if not root.is_dir():
        raise ValueError("Cumulative package root must already exist.")
    version_file = source / "VERSION"
    if not version_file.is_file() or version_file.read_text(encoding="utf-8").strip() != "48.0.0":
        raise ValueError("V48 source VERSION must be 48.0.0.")
    new_skills = sorted((source / "skills").glob("*/SKILL.md"))
    if len(new_skills) != 4:
        raise ValueError(f"Expected exactly four V48 skills; found {len(new_skills)}.")

    skill_root = root / ".agents" / "skills"
    skill_root.mkdir(parents=True, exist_ok=True)
    existing_count = len(list(skill_root.glob("*/SKILL.md")))
    new_names = {item.parent.name for item in new_skills}
    collisions = {name for name in new_names if (skill_root / name / "SKILL.md").is_file()}
    if existing_count == 292 and collisions:
        raise ValueError("V48 skill name collision(s): " + ", ".join(sorted(collisions)))
    if existing_count == 296 and collisions != new_names:
        raise ValueError("A partially installed V48 skill set already exists.")
    if existing_count not in {292, 296}:
        raise ValueError(f"Expected 292 V47 skills or 296 already-patched skills; found {existing_count}.")

    shutil.copytree(
        source, root / "v48", dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "test-output"),
    )
    for item in new_skills:
        destination = skill_root / item.parent.name
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination / "SKILL.md")

    # Keep all historical versioned auditor entry points aligned with V48.
    for version_number in range(37, 48):
        destination = root / f"v{version_number}" / "tools" / "audit_cumulative_package.py"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / "tools" / "audit_cumulative_package.py", destination)

    # Preserve the V47-patched package auditor; do not replace it with the
    # older source-tree baseline auditor.
    for relative in ("README.md", "INDEX.md"):
        origin = repo / relative
        if not origin.is_file():
            raise ValueError(f"Repository source is missing {relative}.")
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)
    for version_number in range(37, 49):
        for filename in (f"INDEX_V{version_number}.md", f"RELEASE_NOTES_V{version_number}.md"):
            origin = repo / filename
            if origin.is_file():
                shutil.copy2(origin, root / filename)

    patch_repository_audit(root / "tools" / "repository_audit.py")
    agents = root / "AGENTS.md"
    if not agents.is_file():
        raise ValueError("Cumulative package is missing AGENTS.md.")
    current = agents.read_text(encoding="utf-8")
    if MARKER not in current:
        agents.write_text(current.rstrip() + "\n\n" + GUIDANCE, encoding="utf-8")

    final_count = len(list(skill_root.glob("*/SKILL.md")))
    if final_count != 296:
        raise ValueError(f"Expected 296 native skills after V48 installation; found {final_count}.")
    print(f"PASS: installed V48; cumulative native skills={final_count}.")
    return final_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        patch(args.package_root, args.source_root)
        return 0
    except (OSError, ValueError) as exc:
        print("ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
