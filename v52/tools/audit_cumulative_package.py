#!/usr/bin/env python3
"""Audit the cumulative V1-V52 Roblox Codex release package."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

def audit(root: Path) -> list[str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        return ["Package root is not a directory."]
    required = [
        "AGENTS.md", "README.md", "LICENSE", "INDEX.md", "tools/project.py",
        "tools/registry.py", "tools/repository_audit.py", "v51/VERSION",
        "v51/tools/registry.py", ".roblox-codex/skill-registry.json",
        "v52/VERSION", "v52/README.md", "v52/INDEX_V52.md",
        "v52/tools/studio_mcp.py", "v52/tools/patch_cumulative_package.py",
        "v52/tools/audit_cumulative_package.py", "v52/tests/test_studio_mcp.py",
        "v52/tests/requirements-test.txt", "v52/docs/STUDIO_MCP_INTEGRATION.md",
        "v52/schemas/studio-mcp-diagnostics.schema.json", "INDEX_V52.md",
        "RELEASE_NOTES_V52.md",
    ] + [f"INDEX_V{v}.md" for v in range(37, 52)]
    issues = ["Missing required file: " + p for p in required if not (root / p).is_file()]
    try:
        if (root / "v51/VERSION").read_text(encoding="utf-8").strip() != "51.0.0":
            issues.append("Unexpected inherited V51 version marker.")
        if (root / "v52/VERSION").read_text(encoding="utf-8").strip() != "52.0.0":
            issues.append("Unexpected V52 version marker.")
        readme = (root / "README.md").read_text(encoding="utf-8")
        if "Current release: V52.0.0" not in readme or "304 native Codex skills" not in readme:
            issues.append("README does not identify current V52.0.0 and 304 native skills.")
        index = (root / "INDEX.md").read_text(encoding="utf-8")
        if "V52.0.0" not in index or "Studio MCP" not in index:
            issues.append("Root index does not identify V52 Studio MCP.")
        agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        markers = (
            "V37_PROJECT_IMPLEMENTATION_ORCHESTRATION", "V38_PRODUCTION_INCIDENT_RESPONSE",
            "V39_DETERMINISTIC_ECONOMY_PROGRESSION", "V40_DATA_PERSISTENCE_TRANSACTION_INTEGRITY",
            "V41_MATCHMAKING_PARTY_MULTIPLAYER_ORCHESTRATION", "V42_LIVEOPS_EVENTS_CONFIG_MANAGEMENT",
            "V43_EXPERIMENTATION_DECISION_INTELLIGENCE", "V44_PLAYER_FEEDBACK_RESEARCH_OPERATIONS",
            "V45_QUEST_DIALOGUE_NARRATIVE_SYSTEMS", "V46_PROCEDURAL_WORLDS_AND_STREAMING",
            "V47_FIRST_SESSION_ONBOARDING", "V48_ETHICAL_COMMERCE",
            "V49_RELEASE_ORCHESTRATION", "V50_PROJECT_ORCHESTRATION",
            "V51_UNIFIED_FOUNDATION", "V52_STUDIO_MCP",
        )
        for marker in markers:
            if marker not in agents:
                issues.append("AGENTS.md missing " + marker)
        if (root / "tools/registry.py").read_bytes() != (root / "v51/tools/registry.py").read_bytes():
            issues.append("Root registry differs from the V51 registry copy.")
        skills = list((root / ".agents/skills").glob("*/SKILL.md"))
        if len(skills) != 304:
            issues.append(f"Expected 304 native skills; found {len(skills)}.")
        registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
        if registry.get("complete") is not True or registry.get("skill_count") != 304:
            issues.append("V51 skill registry is not complete at 304.")
        if registry.get("toolkit_root") not in (".", None):
            issues.append("V51 skill registry toolkit root is not portable.")
        schema = json.loads((root / "v52/schemas/studio-mcp-diagnostics.schema.json").read_text(encoding="utf-8"))
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            issues.append("V52 diagnostics schema dialect is unexpected.")
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, TypeError) as exc:
        issues.append("Could not inspect package: " + str(exc))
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
    print("PASS: cumulative V1-V52 package audit; 304 native skills preserved.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
