#!/usr/bin/env python3
"""Audit the cumulative V1-V53 Roblox Codex package."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

MARKERS = (
    "V37_PROJECT_IMPLEMENTATION_ORCHESTRATION",
    "V38_PRODUCTION_INCIDENT_RESPONSE",
    "V39_DETERMINISTIC_ECONOMY_PROGRESSION",
    "V40_DATA_PERSISTENCE_TRANSACTION_INTEGRITY",
    "V41_MATCHMAKING_PARTY_MULTIPLAYER_ORCHESTRATION",
    "V42_LIVEOPS_EVENTS_CONFIG_MANAGEMENT",
    "V43_EXPERIMENTATION_DECISION_INTELLIGENCE",
    "V44_PLAYER_FEEDBACK_RESEARCH_OPERATIONS",
    "V45_QUEST_DIALOGUE_NARRATIVE_SYSTEMS",
    "V46_PROCEDURAL_WORLDS_AND_STREAMING",
    "V47_FIRST_SESSION_ONBOARDING",
    "V48_ETHICAL_COMMERCE",
    "V49_RELEASE_ORCHESTRATION",
    "V50_PROJECT_ORCHESTRATION",
    "V51_UNIFIED_FOUNDATION",
    "V52_STUDIO_MCP",
    "V53_LUAU_ENGINEERING_AND_BUILD_AUTOMATION",
)

def audit(root: Path) -> list[str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        return ["Package root is not a directory."]
    required = [
        "AGENTS.md", "README.md", "LICENSE", "INDEX.md",
        "tools/project.py", "tools/registry.py", "tools/repository_audit.py",
        "v51/VERSION", "v51/tools/registry.py",
        "v52/VERSION", "v52/tools/studio_mcp.py",
        ".roblox-codex/skill-registry.json",
        "v53/VERSION", "v53/README.md", "v53/INDEX_V53.md",
        "v53/tools/luau_pipeline.py", "v53/tools/patch_cumulative_package.py",
        "v53/tools/audit_cumulative_package.py", "v53/tests/test_luau_pipeline.py",
        "v53/tests/requirements-test.txt", "v53/docs/LUAU_ENGINEERING_AND_BUILD_AUTOMATION.md",
        "v53/schemas/luau-pipeline.schema.json",
        "INDEX_V53.md", "RELEASE_NOTES_V53.md",
    ] + [f"INDEX_V{n}.md" for n in range(37, 53)]
    issues = ["Missing required file: " + p for p in required if not (root / p).is_file()]
    try:
        if (root / "v52/VERSION").read_text(encoding="utf-8").strip() != "52.0.0":
            issues.append("Inherited V52 version marker is incorrect.")
        if (root / "v53/VERSION").read_text(encoding="utf-8").strip() != "53.0.0":
            issues.append("V53 version marker is incorrect.")
        readme = (root / "README.md").read_text(encoding="utf-8")
        for text in ("Current release: V53.0.0", "V53.0.0", "V52.0.0",
                     "V51.0.0", "304 native Codex skills"):
            if text not in readme:
                issues.append("Root README is missing compatibility text: " + text)
        history_counts = (207, 210, 213, 216, 220, 224, 228, 232, 236, 240, 244, 248,
                          252, 256, 260, 264, 268, 272, 276, 280, 284, 288, 292, 296,
                          300, 304)
        for count in history_counts:
            if f"{count} native Codex skills" not in readme:
                issues.append(f"README is missing historical skill count {count}.")
        index = (root / "INDEX.md").read_text(encoding="utf-8")
        if "V53.0.0" not in index or "Luau" not in index:
            issues.append("Root INDEX.md does not identify V53 Luau engineering.")
        agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        for marker in MARKERS:
            if f"<!-- {marker} -->" not in agents:
                issues.append("AGENTS.md is missing guardrail marker " + marker)
        if (root / "tools/registry.py").read_bytes() != (root / "v51/tools/registry.py").read_bytes():
            issues.append("Root registry differs from the inherited V51 registry.")
        skills = list((root / ".agents/skills").glob("*/SKILL.md"))
        if len(skills) != 304:
            issues.append(f"Expected 304 native skills; found {len(skills)}.")
        registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
        if registry.get("complete") is not True or registry.get("skill_count") != 304:
            issues.append("Skill registry is not complete at 304.")
        schema = json.loads((root / "v53/schemas/luau-pipeline.schema.json").read_text(encoding="utf-8"))
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            issues.append("V53 pipeline schema dialect is unexpected.")
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, TypeError) as exc:
        issues.append("Could not inspect cumulative package: " + str(exc))
    return issues

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    problems = audit(args.root)
    if problems:
        for item in problems:
            print("FAIL: " + item)
        return 1
    print("PASS: cumulative V1-V53 package; all 304 inherited native skills retained.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
