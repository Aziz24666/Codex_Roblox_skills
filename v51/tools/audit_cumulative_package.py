#!/usr/bin/env python3
"""Audit the reconstructed cumulative V1-V51 Roblox Codex package."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

EXPECTED_SKILLS = 304


def folder_name_matches_metadata(folder_name: str, skill_name: str) -> bool:
    """Accept canonical names and exact historical -vN folder aliases only."""
    return folder_name == skill_name or re.fullmatch(re.escape(skill_name) + r"-v[1-9]\d*", folder_name) is not None


REQUIRED = (
    "AGENTS.md", "README.md", "LICENSE", "INDEX.md", "tools/project.py", "tools/registry.py",
    "tools/repository_audit.py", "INDEX_V51.md", "RELEASE_NOTES_V51.md",
    "v51/VERSION", "v51/README.md", "v51/INDEX_V51.md", "v51/tools/registry.py",
    "v51/tools/patch_cumulative_package.py", "v51/tools/audit_cumulative_package.py",
    "v51/tests/test_registry.py", "v51/tests/requirements-test.txt",
    "v51/schemas/skill-registry.schema.json", "v51/schemas/project-config.schema.json",
    "v51/examples/project-config.example.json", "v51/docs/TOOLKIT_PROJECT_SEPARATION.md",
    "v51/docs/REGISTRY_AND_INSTALLATION.md", ".roblox-codex/skill-registry.json",
    *(f"INDEX_V{n}.md" for n in range(37, 51)),
)


def audit(root: Path) -> list[str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        return ["Package root is not a directory."]
    issues = [f"Missing required file: {path}" for path in REQUIRED if not (root / path).is_file()]
    version = root / "v51" / "VERSION"
    if version.is_file() and version.read_text(encoding="utf-8").strip() != "51.0.0":
        issues.append("Unexpected V51 version marker.")
    readme = (root / "README.md").read_text(encoding="utf-8") if (root / "README.md").is_file() else ""
    if "V51.0.0" not in readme or "304 native Codex skills" not in readme:
        issues.append("README does not describe V51.0.0 and the unchanged 304-skill total.")
    agents = (root / "AGENTS.md").read_text(encoding="utf-8") if (root / "AGENTS.md").is_file() else ""
    for marker in ("<!-- V49_RELEASE_ORCHESTRATION -->", "<!-- V50_PROJECT_ORCHESTRATION -->", "<!-- V51_UNIFIED_FOUNDATION -->"):
        if marker not in agents:
            issues.append(f"AGENTS.md is missing guardrail marker {marker}.")
    for left, right in (("tools/registry.py", "v51/tools/registry.py"),):
        try:
            if (root / left).read_bytes() != (root / right).read_bytes():
                issues.append(f"{left} differs from {right}.")
        except OSError as exc:
            issues.append(f"Could not compare registry tool copies: {exc}")

    skill_root = root / ".agents" / "skills"
    skills = sorted(skill_root.glob("*/SKILL.md")) if skill_root.is_dir() else []
    if len(skills) != EXPECTED_SKILLS:
        issues.append(f"Expected {EXPECTED_SKILLS} installed native skills; found {len(skills)}.")
    names: set[str] = set()
    for path in skills:
        try:
            content = path.read_text(encoding="utf-8")
            lines = content.splitlines()
            if len(lines) < 3 or lines[0].strip() != "---" or not lines[1].startswith("name: ") or not lines[2].startswith("description: "):
                issues.append(f"Malformed skill metadata: {path.relative_to(root).as_posix()}")
                continue
            name = lines[1].split(":", 1)[1].strip().strip("'\"")
            if not folder_name_matches_metadata(path.parent.name, name):
                issues.append(f"Skill folder/metadata mismatch: {path.relative_to(root).as_posix()}")
            if name in names:
                issues.append(f"Duplicate installed skill name: {name}")
            names.add(name)
        except (OSError, UnicodeError) as exc:
            issues.append(f"Could not read {path}: {exc}")

    registry_path = root / ".roblox-codex" / "skill-registry.json"
    if registry_path.is_file():
        try:
            data = json.loads(registry_path.read_text(encoding="utf-8"))
            if data.get("registry_version") != "51.0.0" or data.get("complete") is not True or data.get("status") != "complete":
                issues.append("Generated registry is not marked complete at V51.0.0.")
            if data.get("expected_skill_count") != EXPECTED_SKILLS or data.get("skill_count") != EXPECTED_SKILLS:
                issues.append("Generated registry does not contain exactly 304 unique skills.")
            registry_names = [item.get("name") for item in data.get("skills", [])]
            if len(registry_names) != EXPECTED_SKILLS or len(set(registry_names)) != EXPECTED_SKILLS:
                issues.append("Generated registry has missing or duplicate skill names.")
            if data.get("toolkit_root") != ".":
                issues.append("Generated registry toolkit_root is not portable (expected '.').")
            if data.get("issues"):
                issues.append("Generated registry contains metadata issues.")
        except (OSError, UnicodeError, json.JSONDecodeError, AttributeError, TypeError) as exc:
            issues.append(f"Could not validate generated registry: {exc}")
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
    print("PASS: cumulative V1-V51 package audit (304 native skills; V51 registry complete).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
