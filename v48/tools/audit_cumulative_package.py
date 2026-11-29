#!/usr/bin/env python3
"""Audit a reconstructed cumulative V1-V48 Roblox Codex package."""
from __future__ import annotations

import argparse
from pathlib import Path

EXPECTED_SKILLS = 296
HISTORICAL = (
    "207 native Codex skills", "210 native Codex skills", "213 native Codex skills",
    "216 native Codex skills", "220 native Codex skills", "224 native Codex skills",
    "228 native Codex skills", "232 native Codex skills", "236 native Codex skills",
    "240 native Codex skills", "244 native Codex skills", "248 native Codex skills",
    "252 native Codex skills", "256 native Codex skills", "260 native Codex skills",
    "264 native Codex skills", "268 native Codex skills", "272 native Codex skills",
    "276 native Codex skills", "280 native Codex skills", "284 native Codex skills",
    "288 native Codex skills", "292 native Codex skills", "296 native Codex skills",
)
SKILLS = (
    "roblox-ethical-monetization-and-product-catalog",
    "roblox-developer-product-receipt-reliability",
    "roblox-subscription-entitlement-lifecycle",
    "roblox-transparent-shop-ux-and-commerce-analytics",
)
REQUIRED = (
    "AGENTS.md", "README.md", "LICENSE", "INDEX.md",
    *(f"INDEX_V{n}.md" for n in range(37, 49)),
    "tools/repository_audit.py",
    "v48/VERSION", "v48/INDEX_V48.md", "v48/tools/v48.py",
    "v48/tools/patch_cumulative_package.py", "v48/tools/audit_cumulative_package.py",
    "v48/tests/test_v48.py", "v48/tests/requirements-test.txt",
    "v48/schemas/commerce-plan.schema.json",
    "v48/examples/commerce-plan.example.json",
    "v48/docs/MONETIZATION_ARCHITECTURE.md",
    "v48/docs/DEVELOPER_PRODUCT_RECEIPTS.md",
    "v48/docs/SUBSCRIPTION_ENTITLEMENTS.md",
    "v48/docs/TRANSPARENT_SHOP_AND_ANALYTICS.md", "v48/docs/V48_CLI.md",
    *(f".agents/skills/{name}/SKILL.md" for name in SKILLS),
)


def audit(root: Path) -> list[str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        return ["Package root is not a directory."]
    issues = [f"Missing required file: {path}" for path in REQUIRED if not (root / path).is_file()]
    skills_root = root / ".agents" / "skills"
    skills = list(skills_root.glob("*/SKILL.md")) if skills_root.is_dir() else []
    if len(skills) != EXPECTED_SKILLS:
        issues.append(f"Expected {EXPECTED_SKILLS} native skills; found {len(skills)}.")
    version_path = root / "v48" / "VERSION"
    version = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else ""
    if version != "48.0.0":
        issues.append(f"Unexpected V48 version: {version!r}.")
    readme = (root / "README.md").read_text(encoding="utf-8") if (root / "README.md").is_file() else ""
    if "V48.0.0" not in readme or "296 native Codex skills" not in readme:
        issues.append("README does not describe V48.0.0 and 296 native skills.")
    missing = [label for label in HISTORICAL if label not in readme]
    if missing:
        issues.append("README is missing historical skill totals: " + ", ".join(missing) + ".")
    agents = (root / "AGENTS.md").read_text(encoding="utf-8") if (root / "AGENTS.md").is_file() else ""
    if "<!-- V48_ETHICAL_COMMERCE -->" not in agents:
        issues.append("AGENTS.md is missing V48 ethical-commerce guidance.")
    for skill in skills:
        content = skill.read_text(encoding="utf-8")
        if content.startswith("---\n"):
            first = content.splitlines()[1:3]
            if len(first) < 2 or not first[0].startswith("name: ") or not first[1].startswith("description: "):
                issues.append(f"Skill metadata is malformed: {skill.relative_to(root).as_posix()}")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    issues = audit(args.root)
    if issues:
        for issue in issues:
            print("FAIL: " + issue)
        return 1
    print("PASS: cumulative V1-V48 package audit (296 native skills).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
