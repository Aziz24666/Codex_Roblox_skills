#!/usr/bin/env python3
"""Audit V1-V56 cumulative package continuity and V56 performance evidence tooling."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

MARKERS = (
    "V37_PROJECT_IMPLEMENTATION_ORCHESTRATION", "V38_PRODUCTION_INCIDENT_RESPONSE",
    "V39_DETERMINISTIC_ECONOMY_PROGRESSION", "V40_DATA_PERSISTENCE_TRANSACTION_INTEGRITY",
    "V41_MATCHMAKING_PARTY_MULTIPLAYER_ORCHESTRATION", "V42_LIVEOPS_EVENTS_CONFIG_MANAGEMENT",
    "V43_EXPERIMENTATION_DECISION_INTELLIGENCE", "V44_PLAYER_FEEDBACK_RESEARCH_OPERATIONS",
    "V45_QUEST_DIALOGUE_NARRATIVE_SYSTEMS", "V46_PROCEDURAL_WORLDS_AND_STREAMING",
    "V47_FIRST_SESSION_ONBOARDING", "V48_ETHICAL_COMMERCE", "V49_RELEASE_ORCHESTRATION",
    "V50_PROJECT_ORCHESTRATION", "V51_UNIFIED_FOUNDATION", "V52_STUDIO_MCP",
    "V53_LUAU_ENGINEERING_AND_BUILD_AUTOMATION", "V54_SECURITY_AND_TRUST_BOUNDARY_AUDIT",
    "V55_STUDIO_AUTOMATED_TESTING", "V56_ADVANCED_PERFORMANCE_DEVICE_ENGINEERING",
)


def audit(root: Path) -> list[str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        return ["Package root is not a directory."]
    required = [
        "AGENTS.md", "README.md", "LICENSE", "INDEX.md", "ROADMAP_MILESTONE_STATUS.md",
        "tools/project.py", "tools/registry.py", "tools/repository_audit.py",
        ".roblox-codex/skill-registry.json", "v51/VERSION", "v51/tools/registry.py",
        "v52/VERSION", "v52/tools/studio_mcp.py", "v53/VERSION", "v53/tools/luau_pipeline.py",
        "v54/VERSION", "v54/tools/security_audit.py", "v55/VERSION", "v55/tools/studio_test.py",
        "v56/VERSION", "v56/README.md", "v56/INDEX_V56.md", "v56/tools/performance.py",
        "v56/tools/patch_cumulative_package.py", "v56/tools/audit_cumulative_package.py",
        "v56/tests/test_performance.py", "v56/docs/ADVANCED_PERFORMANCE_DEVICE_ENGINEERING.md",
        "v56/schemas/performance-config.schema.json", "v56/schemas/performance-capture.schema.json",
        "v56/examples/performance-config.example.json", "v56/examples/performance-capture.example.json",
        "v56/examples/project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua",
        "v56/examples/project/src/ServerScriptService/RobloxCodexPerformanceServer.server.lua",
        "INDEX_V56.md", "RELEASE_NOTES_V56.md",
    ] + [f"INDEX_V{n}.md" for n in range(37, 57)]
    issues = ["Missing required file: " + path for path in required if not (root / path).is_file()]
    try:
        for version in range(51, 57):
            if (root / f"v{version}/VERSION").read_text(encoding="utf-8").strip() != f"{version}.0.0":
                issues.append(f"V{version} version marker is incorrect.")
        readme = (root / "README.md").read_text(encoding="utf-8")
        for marker in ("Current release: V56.0.0", "V56.0.0", "V55.0.0", "V54.0.0",
                       "304 native Codex skills", "Advanced Performance and Device Engineering"):
            if marker not in readme:
                issues.append("Root README is missing compatibility text: " + marker)
        for count in (207, 210, 213, 216, 220, 224, 228, 232, 236, 240, 244, 248,
                      252, 256, 260, 264, 268, 272, 276, 280, 284, 288, 292, 296, 300, 304):
            if f"{count} native Codex skills" not in readme:
                issues.append(f"README is missing historical skill count {count}.")
        index = (root / "INDEX.md").read_text(encoding="utf-8")
        if "V56.0.0" not in index or "performance" not in index.lower():
            issues.append("Root INDEX.md does not identify V56 performance engineering.")
        agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        for marker in MARKERS:
            if f"<!-- {marker} -->" not in agents:
                issues.append("AGENTS.md is missing guardrail marker " + marker)
        if (root / "tools/registry.py").read_bytes() != (root / "v51/tools/registry.py").read_bytes():
            issues.append("Root registry differs from the inherited V51 canonical registry.")
        skills = list((root / ".agents/skills").glob("*/SKILL.md"))
        if len(skills) != 304:
            issues.append(f"Expected 304 native skills; found {len(skills)}.")
        names = [p.parent.name.casefold() for p in skills]
        if len(names) != len(set(names)):
            issues.append("Native skill folder names are not unique.")
        registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
        if registry.get("complete") is not True or registry.get("skill_count") != 304:
            issues.append("Canonical skill registry is not complete at 304.")

        sys.path.insert(0, str(root / "v56/tools"))
        import performance
        config = json.loads((root / "v56/examples/performance-config.example.json").read_text(encoding="utf-8"))
        capture = json.loads((root / "v56/examples/performance-capture.example.json").read_text(encoding="utf-8"))
        performance.validate_config(config)
        performance.validate_capture(capture)
        for schema_path in ("v56/schemas/performance-config.schema.json", "v56/schemas/performance-capture.schema.json"):
            schema = json.loads((root / schema_path).read_text(encoding="utf-8"))
            if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
                issues.append(f"Unexpected JSON schema dialect: {schema_path}")
        client = (root / "v56/examples/project/src/StarterPlayer/StarterPlayerScripts/RobloxCodexPerformanceClient.client.lua").read_text(encoding="utf-8")
        server = (root / "v56/examples/project/src/ServerScriptService/RobloxCodexPerformanceServer.server.lua").read_text(encoding="utf-8")
        for marker in ("Stats.FrameTime", "Stats.RenderCPUFrameTime", "Stats.RenderGPUFrameTime", "GetNetworkPing", "PreRender"):
            if marker not in client:
                issues.append("Client collector missing documented measurement: " + marker)
        for marker in ("Stats.HeartbeatTime", "Stats.PhysicsStepTime", "GetNetworkPing", "RunService.Heartbeat"):
            if marker not in server:
                issues.append("Server collector missing documented measurement: " + marker)
        for source in (client, server):
            if "MemoryTrackingEnabled" not in source or "GetTotalMemoryUsageMb" not in source:
                issues.append("Collector must guard memory sampling with MemoryTrackingEnabled.")
            if "enabled = false" not in source or "if not SETTINGS.enabled then" not in source:
                issues.append("Collector must be disabled by default and require explicit opt-in.")
            if "ROBLOX_CODEX_PERF_CAPTURE:" not in source:
                issues.append("Collector does not emit the documented capture prefix.")
        if "Verification Intelligence and Evidence Engine milestone is not declared complete" not in (root / "ROADMAP_MILESTONE_STATUS.md").read_text(encoding="utf-8"):
            issues.append("Roadmap milestone ledger must preserve the outstanding V55 evidence-engine milestone.")
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, TypeError, ImportError) as exc:
        issues.append("Could not inspect cumulative package: " + str(exc))
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    problems = audit(args.root)
    if problems:
        for problem in problems:
            print("FAIL: " + problem)
        return 1
    print("PASS: cumulative V1-V56 package; all 304 native skills retained; V56 capture evidence validated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
