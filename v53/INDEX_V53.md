# V53 — Luau Engineering and Build Automation

V53 adds a project-root-aware engineering pipeline for Luau static analysis, linting, formatting checks, and Rojo builds.

## Components
- `tools/luau_pipeline.py`: local CLI for `luau-analyze`, Selene, StyLua, and Rojo.
- `schemas/luau-pipeline.schema.json`: project-local configuration schema.
- `tests/test_luau_pipeline.py`: cross-platform safety, configuration, process-runner, and build tests.
- `docs/LUAU_ENGINEERING_AND_BUILD_AUTOMATION.md`: setup, commands, config, and engineering guardrails.
- `tools/patch_cumulative_package.py` and `tools/audit_cumulative_package.py`: cumulative release packaging and integrity checks.

V53 keeps 304 inherited native Codex skills. It does not change the skill registry or claim a Rojo build is a Studio runtime test.
