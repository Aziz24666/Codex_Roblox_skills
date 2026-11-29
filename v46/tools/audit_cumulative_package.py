#!/usr/bin/env python3
"""Audit a reconstructed cumulative V1-V46 Roblox Codex package."""
from __future__ import annotations

import argparse
from pathlib import Path

EXPECTED_SKILLS = 288
HISTORICAL = (
    "207 native Codex skills", "210 native Codex skills", "213 native Codex skills",
    "216 native Codex skills", "220 native Codex skills", "224 native Codex skills",
    "228 native Codex skills", "232 native Codex skills", "236 native Codex skills",
    "240 native Codex skills", "244 native Codex skills", "248 native Codex skills",
    "252 native Codex skills", "256 native Codex skills", "260 native Codex skills",
    "264 native Codex skills", "268 native Codex skills", "272 native Codex skills",
    "276 native Codex skills", "280 native Codex skills", "284 native Codex skills",
    "288 native Codex skills",
)
SKILLS = (
    "roblox-deterministic-procedural-world-generation",
    "roblox-chunk-streaming-and-world-lifecycle",
    "roblox-device-aware-world-budgets-and-optimization",
    "roblox-procedural-world-validation-and-reproducibility",
)
REQUIRED = (
    "AGENTS.md", "README.md", "LICENSE", "INDEX.md",
    *(f"INDEX_V{n}.md" for n in range(37, 47)),
    "tools/repository_audit.py",
    "v46/VERSION", "v46/INDEX_V46.md", "v46/tools/v46.py",
    "v46/tools/patch_cumulative_package.py", "v46/tools/audit_cumulative_package.py",
    "v46/tests/test_v46.py", "v46/tests/requirements-test.txt",
    "v46/schemas/world-generation-manifest.schema.json",
    "v46/examples/world-generation-manifest.example.json",
    "v46/docs/PROCEDURAL_WORLD_ARCHITECTURE.md",
    "v46/docs/CHUNK_STREAMING_AND_LIFECYCLE.md",
    "v46/docs/DEVICE_WORLD_BUDGETS.md",
    "v46/docs/REPRODUCIBLE_GENERATION_AND_QA.md", "v46/docs/V46_CLI.md",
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
    version_path = root / "v46" / "VERSION"
    version = version_path.read_text(encoding="utf-8").strip() if version_path.is_file() else ""
    if version != "46.0.0":
        issues.append(f"Unexpected V46 version: {version!r}.")
    readme = (root / "README.md").read_text(encoding="utf-8") if (root / "README.md").is_file() else ""
    if "Current release: V46.0.0" not in readme or "288 native Codex skills" not in readme:
        issues.append("README does not describe V46.0.0 and 288 native skills.")
    missing = [label for label in HISTORICAL if label not in readme]
    if missing:
        issues.append("README is missing historical skill totals: " + ", ".join(missing) + ".")
    agents = (root / "AGENTS.md").read_text(encoding="utf-8") if (root / "AGENTS.md").is_file() else ""
    if "<!-- V46_PROCEDURAL_WORLDS_AND_STREAMING -->" not in agents:
        issues.append("AGENTS.md is missing V46 procedural-world guidance.")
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
    print("PASS: cumulative V1-V46 package audit (288 native skills).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
