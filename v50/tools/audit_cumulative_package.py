#!/usr/bin/env python3
"""Audit the reconstructed cumulative V1-V50 Roblox Codex package."""
from __future__ import annotations
import argparse
from pathlib import Path

EXPECTED_SKILLS = 304
HISTORICAL = (
    "207 native Codex skills", "210 native Codex skills", "213 native Codex skills",
    "216 native Codex skills", "220 native Codex skills", "224 native Codex skills",
    "228 native Codex skills", "232 native Codex skills", "236 native Codex skills",
    "240 native Codex skills", "244 native Codex skills", "248 native Codex skills",
    "252 native Codex skills", "256 native Codex skills", "260 native Codex skills",
    "264 native Codex skills", "268 native Codex skills", "272 native Codex skills",
    "276 native Codex skills", "280 native Codex skills", "284 native Codex skills",
    "288 native Codex skills", "292 native Codex skills", "296 native Codex skills",
    "300 native Codex skills", "304 native Codex skills",
)
SKILLS = (
    "roblox-autonomous-project-reconnaissance-and-health",
    "roblox-task-decomposition-and-skill-routing",
    "roblox-recoverable-implementation-orchestration",
    "roblox-evidence-driven-release-readiness-and-handoff",
)
REQUIRED = (
    "AGENTS.md", "README.md", "LICENSE", "INDEX.md", "tools/project.py",
    *(f"INDEX_V{n}.md" for n in range(37, 51)),
    "tools/repository_audit.py",
    "v50/VERSION", "v50/INDEX_V50.md", "v50/tools/project.py",
    "v50/tools/patch_cumulative_package.py", "v50/tools/audit_cumulative_package.py",
    "v50/tests/test_project.py", "v50/tests/requirements-test.txt",
    "v50/schemas/orchestration-plan.schema.json", "v50/examples/orchestration-plan.example.json",
    "v50/docs/PROJECT_RECONNAISSANCE.md", "v50/docs/TASK_DECOMPOSITION_AND_ROUTING.md",
    "v50/docs/RECOVERABLE_EXECUTION_AND_CHECKPOINTS.md",
    "v50/docs/EVIDENCE_AND_RELEASE_READINESS.md", "v50/docs/V50_CLI.md",
    *(f".agents/skills/{name}/SKILL.md" for name in SKILLS),
    *(f"v50/skills/{name}/SKILL.md" for name in SKILLS),
)


def audit(root: Path) -> list[str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        return ["Package root is not a directory."]
    issues = [f"Missing required file: {relative}" for relative in REQUIRED if not (root / relative).is_file()]
    skill_root = root / ".agents" / "skills"
    skills = sorted(skill_root.glob("*/SKILL.md")) if skill_root.is_dir() else []
    if len(skills) != EXPECTED_SKILLS:
        issues.append(f"Expected {EXPECTED_SKILLS} native skills; found {len(skills)}.")
    version_file = root / "v50" / "VERSION"
    version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else ""
    if version != "50.0.0":
        issues.append(f"Unexpected V50 version: {version!r}.")
    readme = (root / "README.md").read_text(encoding="utf-8") if (root / "README.md").is_file() else ""
    if "V50.0.0" not in readme or "304 native Codex skills" not in readme:
        issues.append("README does not describe V50.0.0 and 304 native skills.")
    missing_totals = [label for label in HISTORICAL if label not in readme]
    if missing_totals:
        issues.append("README is missing historical skill totals: " + ", ".join(missing_totals) + ".")
    agents = (root / "AGENTS.md").read_text(encoding="utf-8") if (root / "AGENTS.md").is_file() else ""
    if "<!-- V50_PROJECT_ORCHESTRATION -->" not in agents:
        issues.append("AGENTS.md is missing V50 project-orchestration guidance.")
    try:
        if (root / "tools" / "project.py").read_bytes() != (root / "v50" / "tools" / "project.py").read_bytes():
            issues.append("Root tools/project.py differs from v50/tools/project.py.")
    except OSError as exc:
        issues.append(f"Could not compare project CLI copies: {exc}")
    names: dict[str, str] = {}
    for skill in skills:
        relative = skill.relative_to(root).as_posix()
        try:
            content = skill.read_text(encoding="utf-8")
            lines = content.splitlines()
            if len(lines) < 3 or lines[0] != "---" or not lines[1].startswith("name: ") or not lines[2].startswith("description: "):
                issues.append(f"Malformed skill metadata: {relative}")
                continue
            name = lines[1].split(":", 1)[1].strip()
            if name in names:
                issues.append(f"Duplicate skill name {name!r}: {names[name]} and {relative}")
            names[name] = relative
        except (OSError, UnicodeError) as exc:
            issues.append(f"Could not read skill {relative}: {exc}")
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
    print("PASS: cumulative V1-V50 package audit (304 native skills).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
