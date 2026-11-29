#!/usr/bin/env python3
"""Audit a reconstructed cumulative V1-V47 Roblox Codex package."""
from __future__ import annotations

import argparse
from pathlib import Path

EXPECTED_SKILLS = 292
HISTORICAL = (
    "207 native Codex skills", "210 native Codex skills", "213 native Codex skills",
    "216 native Codex skills", "220 native Codex skills", "224 native Codex skills",
    "228 native Codex skills", "232 native Codex skills", "236 native Codex skills",
    "240 native Codex skills", "244 native Codex skills", "248 native Codex skills",
    "252 native Codex skills", "256 native Codex skills", "260 native Codex skills",
    "264 native Codex skills", "268 native Codex skills", "272 native Codex skills",
    "276 native Codex skills", "280 native Codex skills", "284 native Codex skills",
    "288 native Codex skills", "292 native Codex skills",
)
SKILLS = (
    "roblox-first-session-onboarding-architecture",
    "roblox-contextual-tutorial-and-guidance-systems",
    "roblox-onboarding-funnel-analytics-and-iteration",
    "roblox-accessible-cross-device-onboarding",
)
REQUIRED = (
    "AGENTS.md", "README.md", "LICENSE", "INDEX.md",
    *(f"INDEX_V{n}.md" for n in range(37, 48)),
    "tools/repository_audit.py",
    "v47/VERSION", "v47/INDEX_V47.md", "v47/tools/v47.py",
    "v47/tools/patch_cumulative_package.py", "v47/tools/audit_cumulative_package.py",
    "v47/tests/test_v47.py", "v47/tests/requirements-test.txt",
    "v47/schemas/onboarding-plan.schema.json",
    "v47/examples/onboarding-plan.example.json",
    "v47/docs/FIRST_SESSION_ARCHITECTURE.md",
    "v47/docs/CONTEXTUAL_TUTORIALS.md",
    "v47/docs/ONBOARDING_FUNNEL_ANALYTICS.md",
    "v47/docs/ACCESSIBLE_CROSS_DEVICE_UX.md", "v47/docs/V47_CLI.md",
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
    version_path = root / "v47" / "VERSION"
    version = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else ""
    if version != "47.0.0":
        issues.append(f"Unexpected V47 version: {version!r}.")
    readme = (root / "README.md").read_text(encoding="utf-8") if (root / "README.md").is_file() else ""
    if "V47.0.0" not in readme or "292 native Codex skills" not in readme:
        issues.append("README does not describe V47.0.0 and 292 native skills.")
    missing = [label for label in HISTORICAL if label not in readme]
    if missing:
        issues.append("README is missing historical skill totals: " + ", ".join(missing) + ".")
    agents = (root / "AGENTS.md").read_text(encoding="utf-8") if (root / "AGENTS.md").is_file() else ""
    if "<!-- V47_FIRST_SESSION_ONBOARDING -->" not in agents:
        issues.append("AGENTS.md is missing V47 onboarding guidance.")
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
    print("PASS: cumulative V1-V47 package audit (292 native skills).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
