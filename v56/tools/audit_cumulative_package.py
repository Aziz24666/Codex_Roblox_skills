#!/usr/bin/env python3
"""Audit the cumulative V1-V56 Roblox Codex package and performance tooling."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def audit(root: Path) -> list[str]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        return ["Package root is not a directory."]

    required = [
        "AGENTS.md", "README.md", "LICENSE", "INDEX.md", "tools/project.py",
        "tools/registry.py", "tools/repository_audit.py", ".roblox-codex/skill-registry.json",
        "v51/VERSION", "v51/tools/registry.py",
        "v52/VERSION", "v52/tools/studio_mcp.py",
        "v53/VERSION", "v53/tools/luau_pipeline.py",
        "v54/VERSION", "v54/tools/security_audit.py",
        "v55/VERSION", "v55/tools/studio_test.py", "v55/tools/audit_cumulative_package.py",
        "v56/VERSION", "v56/README.md", "v56/INDEX_V56.md",
        "v56/tools/performance.py", "v56/tools/patch_cumulative_package.py",
        "v56/tools/audit_cumulative_package.py", "v56/tests/test_performance.py",
        "v56/docs/PERFORMANCE_AND_DEVICE_ENGINEERING.md",
        "v56/schemas/performance-config.schema.json",
        "v56/examples/performance-config.example.json",
        "v56/examples/RobloxCodexPerformanceConfig.lua",
        "v56/examples/RobloxCodexPerformance.server.lua",
        "v56/examples/RobloxCodexPerformance.client.lua",
        "INDEX_V56.md", "RELEASE_NOTES_V56.md",
    ] + [f"INDEX_V{number}.md" for number in range(37, 57)]
    issues = ["Missing required file: " + name for name in required if not (root / name).is_file()]

    try:
        if (root / "v55/VERSION").read_text(encoding="utf-8").strip() != "55.0.0":
            issues.append("Inherited V55 version marker is incorrect.")
        if (root / "v56/VERSION").read_text(encoding="utf-8").strip() != "56.0.0":
            issues.append("V56 version marker is incorrect.")

        readme = (root / "README.md").read_text(encoding="utf-8")
        for marker in (
            "Current release: V56.0.0", "V56.0.0", "V55.0.0", "V54.0.0",
            "304 native Codex skills", "Advanced Performance and Device Engineering",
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
        if "V56.0.0" not in index or "Advanced Performance and Device Engineering" not in index:
            issues.append("Root INDEX.md does not identify V56 performance engineering.")
        if "V55.0.0" not in index or "automated testing" not in index.lower():
            issues.append("Root INDEX.md does not preserve the V55 automated-testing milestone.")

        agents = (root / "AGENTS.md").read_text(encoding="utf-8")
        if "<!-- V56_PERFORMANCE_DEVICE_ENGINEERING -->" not in agents:
            issues.append("AGENTS.md is missing the V56 performance guardrail marker.")
        for marker in (
            "<!-- V51_UNIFIED_FOUNDATION -->", "<!-- V52_STUDIO_MCP -->",
            "<!-- V53_LUAU_ENGINEERING_AND_BUILD_AUTOMATION -->",
            "<!-- V54_SECURITY_AND_TRUST_BOUNDARY_AUDIT -->",
            "<!-- V55_STUDIO_AUTOMATED_TESTING -->",
        ):
            if marker not in agents:
                issues.append("AGENTS.md is missing inherited guardrail marker " + marker)

        skills = list((root / ".agents/skills").glob("*/SKILL.md"))
        if len(skills) != 304:
            issues.append(f"Expected 304 native skills; found {len(skills)}.")
        registry = json.loads((root / ".roblox-codex/skill-registry.json").read_text(encoding="utf-8"))
        if registry.get("complete") is not True or registry.get("skill_count") != 304:
            issues.append("Inherited native skill registry is not complete at 304.")
        if (root / "tools/registry.py").read_bytes() != (root / "v51/tools/registry.py").read_bytes():
            issues.append("Root canonical registry differs from V51 registry.")

        schema = json.loads((root / "v56/schemas/performance-config.schema.json").read_text(encoding="utf-8"))
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            issues.append("V56 performance config schema dialect is unexpected.")
        sample = json.loads((root / "v56/examples/performance-config.example.json").read_text(encoding="utf-8"))
        sys.path.insert(0, str(root / "v56/tools"))
        import performance
        performance.validate_config(sample)
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            outputs = performance.scaffold(project, sample)
            if len(outputs) != 3:
                issues.append("V56 scaffold did not create the three expected probe files.")
            doctor_config = performance.validate_config(sample)
            doctor = []
            for relative in performance.TEMPLATES:
                destination = relative.replace("src/", doctor_config["source_root"].rstrip("/") + "/", 1)
                target = performance.resolve_project_path(project, destination)
                if not target.is_file():
                    doctor.append(destination)
            if doctor:
                issues.append("V56 generated project is missing probe files: " + ", ".join(doctor))
            generated_config = project / "src/ReplicatedStorage/RobloxCodexPerformanceConfig.lua"
            if generated_config.is_file():
                rendered = generated_config.read_text(encoding="utf-8")
                if 'run_id = "baseline-desktop-001"' not in rendered:
                    issues.append("V56 ModuleScript is not rendered from its JSON config.")
            if any(not item.is_file() for item in outputs):
                issues.append("V56 scaffold returned a path that was not created.")

        # Run V55's compatibility audit against this V56 package as a separate inherited gate.
        result = subprocess.run(
            [sys.executable, str(root / "v55/tools/audit_cumulative_package.py"), "--root", str(root)],
            capture_output=True, text=True, timeout=60, check=False,
        )
        if result.returncode != 0:
            issues.append("Inherited V55 audit failed: " + (result.stdout + result.stderr)[-2000:])
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError, TypeError, ImportError, subprocess.TimeoutExpired) as exc:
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
    print("PASS: cumulative V1-V56 package; matched V55 audit passed; all 304 inherited native skills retained.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
