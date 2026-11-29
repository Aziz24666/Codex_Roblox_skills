#!/usr/bin/env python3
"""Audit the cumulative V1-V55 Roblox Codex package and Studio test scaffolding."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import xml.etree.ElementTree as ET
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
    "V54_SECURITY_AND_TRUST_BOUNDARY_AUDIT",
    "V55_STUDIO_AUTOMATED_TESTING",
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
        "v53/VERSION", "v53/tools/luau_pipeline.py",
        ".roblox-codex/skill-registry.json",
        "v54/VERSION", "v54/README.md", "v54/INDEX_V54.md",
        "v54/tools/security_audit.py", "v54/tools/patch_cumulative_package.py",
        "v54/tools/audit_cumulative_package.py", "v54/tests/test_security_audit.py",
        "v54/docs/ROBLOX_SECURITY_AUDIT.md", "v54/schemas/security-audit-config.schema.json",
        "v54/examples/security-audit-config.example.json",
        "v55/VERSION", "v55/README.md", "v55/INDEX_V55.md",
        "v55/tools/studio_test.py", "v55/tools/build_plugin.py",
        "v55/tools/patch_cumulative_package.py", "v55/tools/audit_cumulative_package.py",
        "v55/tests/test_studio_test.py", "v55/tests/test_build_plugin.py",
        "v55/docs/ROBLOX_STUDIO_AUTOMATED_TESTING.md",
        "v55/schemas/studio-test-config.schema.json",
        "v55/examples/studio-test-config.example.json",
        "v55/examples/StudioTestRunner.plugin.lua",
        "v55/examples/project/src/ServerScriptService/RobloxCodexServerTestRunner.server.lua",
        "v55/examples/project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexClientTestRunner.client.lua",
        "v55/examples/project/src/ReplicatedStorage/RobloxCodexTests/ServerTests.lua",
        "v55/examples/project/src/ReplicatedStorage/RobloxCodexTests/ClientTests.lua",
        "INDEX_V55.md", "RELEASE_NOTES_V55.md",
    ] + [f"INDEX_V{number}.md" for number in range(37, 56)]
    issues = ["Missing required file: " + path for path in required if not (root / path).is_file()]

    try:
        if (root / "v54/VERSION").read_text(encoding="utf-8").strip() != "54.0.0":
            issues.append("Inherited V54 version marker is incorrect.")
        if (root / "v55/VERSION").read_text(encoding="utf-8").strip() != "55.0.0":
            issues.append("V55 version marker is incorrect.")

        readme = (root / "README.md").read_text(encoding="utf-8")
        for marker in (
            "Current release: V55.0.0",
            "V55.0.0",
            "V54.0.0",
            "304 native Codex skills",
            "Roblox Studio Automated Testing Framework",
        ):
            if marker not in readme:
                issues.append("Root README is missing compatibility text: " + marker)
        history_counts = (
            207, 210, 213, 216, 220, 224, 228, 232, 236, 240, 244, 248,
            252, 256, 260, 264, 268, 272, 276, 280, 284, 288, 292, 296, 300, 304,
        )
        for count in history_counts:
            if f"{count} native Codex skills" not in readme:
                issues.append(f"README is missing historical skill count {count}.")

        index = (root / "INDEX.md").read_text(encoding="utf-8")
        if "V55.0.0" not in index or "automated testing" not in index.lower():
            issues.append("Root INDEX.md does not identify V55 Studio automated testing.")

        agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        for marker in MARKERS:
            if f"<!-- {marker} -->" not in agents:
                issues.append("AGENTS.md is missing guardrail marker " + marker)

        if (root / "tools/registry.py").read_bytes() != (root / "v51/tools/registry.py").read_bytes():
            issues.append("Root registry differs from the inherited V51 registry.")

        skills = list((root / ".agents/skills").glob("*/SKILL.md"))
        if len(skills) != 304:
            issues.append(f"Expected 304 native skills; found {len(skills)}.")
        names = [path.parent.name.casefold() for path in skills]
        if len(names) != len(set(names)):
            issues.append("Native skill folder names are not unique.")

        registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
        if registry.get("complete") is not True or registry.get("skill_count") != 304:
            issues.append("Skill registry is not complete at 304.")

        schema = json.loads((root / "v55/schemas/studio-test-config.schema.json").read_text(encoding="utf-8"))
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            issues.append("V55 config schema dialect is unexpected.")
        sample = json.loads((root / "v55/examples/studio-test-config.example.json").read_text(encoding="utf-8"))

        sys.path.insert(0, str(root / "v55/tools"))
        import studio_test
        import build_plugin

        studio_test.validate_config(sample)
        with tempfile.TemporaryDirectory() as temp:
            temp_root = Path(temp)
            scaffold_result = studio_test.scaffold(temp_root, sample)
            validation = studio_test.validate_project(temp_root, sample)
            if len(scaffold_result) != 5 or validation.get("status") != "passed":
                issues.append("V55 sample scaffold did not validate.")
            plugin_output = temp_root / "RobloxCodexStudioTestRunner.rbxmx"
            build_plugin.build(root / "v55/examples/StudioTestRunner.plugin.lua", plugin_output)
            model = ET.parse(plugin_output).getroot()
            plugin_item = model.find("./Item")
            if plugin_item is None or plugin_item.attrib.get("class") != "Script":
                issues.append("V55 built plugin model does not contain a Script.")
            else:
                properties = {node.attrib.get("name"): node for node in plugin_item.find("Properties")}
                if properties.get("RunContext") is None or properties["RunContext"].text != "3":
                    issues.append("V55 plugin model does not use Plugin RunContext.")
                if properties.get("Source") is None or not (properties["Source"].text or "").strip():
                    issues.append("V55 plugin model has no source code.")

    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, TypeError, ImportError, ET.ParseError) as exc:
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
    print("PASS: cumulative V1-V55 package; Studio test scaffold validated; all 304 inherited native skills retained.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
