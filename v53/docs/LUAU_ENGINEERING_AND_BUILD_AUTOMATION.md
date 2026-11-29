# V53 — Luau Engineering and Build Automation

V53 adds a local engineering pipeline for Roblox Luau projects. It orchestrates installed tools; it does not bundle or silently install third-party executables.

## Setup

From the root of the Roblox game project:

```sh
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . init
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . doctor --json
```

Review `.roblox-codex/luau-pipeline.json`. The defaults assume source under `src/` and a Rojo manifest named `default.project.json`. Adjust `source_paths`, `exclude_paths`, `project_file`, and `build_output` to match the real project. The CLI never downloads or installs executables.

Install Luau's analyzer, Selene, StyLua, and Rojo using their official distribution channels, then make the commands available on `PATH` or set an explicit executable path in the config. Check the installed versions' `--help` output before adjusting command arguments.

For Roblox projects, configure Selene's Roblox standard library in the project's `selene.toml`:

```toml
std = "roblox"
```

This supplies Roblox-specific globals and Roblox lint rules. Projects using TestEZ can follow Selene's Roblox guide for the `roblox+testez` standard and its required test configuration. Selene may generate its Roblox definitions on first use; for network-restricted or tightly controlled environments, follow Selene's pinned-standard-library instructions. V53 itself does not install Selene or download tool binaries.

## Commands

```sh
# Run analyzer, linter, and formatting checks
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . check --json

# Run a single quality stage
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . analyze
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . lint
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . format

# Explicitly permit StyLua to modify source files
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . format --apply

# Build the configured Rojo project
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . build

# Replace an existing artifact only when intended
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . build --overwrite

# Run checks, then build only when all quality stages pass
python <toolkit-root>/v53/tools/luau_pipeline.py --project-root . verify --build --json
```

Formatting is check-only unless `--apply` is specified. Existing Rojo output is never replaced unless `--overwrite` is supplied.

## Configuration

The schema is `v53/schemas/luau-pipeline.schema.json`. It describes:

- Luau source directories and explicit exclusions.
- Rojo manifest and output artifact paths.
- Enablement and command arrays for `luau-analyze`, `selene`, `stylua`, and `rojo`.
- Bounded per-stage timeouts.

Paths are relative to the selected project root. Absolute paths, parent traversal, and symlink traversal are rejected. Built-in exclusions include `.git`, `.roblox-codex`, `node_modules`, `target`, `build`, and `__pycache__`.

## Status and evidence

- `passed`: the command exits with code zero; a Rojo build also has to create a non-empty artifact.
- `failed`: a command exits non-zero or a build artifact is missing/empty.
- `blocked`: required source, configuration, or executable is unavailable or invalid.
- `timeout`: a tool exceeds its configured time budget.

Commands are executed as argument arrays with shell execution disabled. Output is bounded in the JSON report. Missing tools and empty source sets are never represented as successful checks.

## Engineering guardrails

1. Inspect the real project structure, mappings, packages, and existing coding conventions before changing configuration or scripts.
2. Keep `--!strict` and type annotations consistent with the project architecture. V53 does not insert strict-mode directives automatically.
3. Fix analyzer/linter diagnostics at the source; do not blanket-suppress rules simply to get a green result.
4. Review every diff after `format --apply`.
5. Treat a Rojo build as a packaging/serialization check, not as a substitute for Studio playtesting.
6. Use V52's official Studio MCP workflow for separately approved Studio inspection, runtime tests, and Output collection.
7. Do not claim runtime correctness, multiplayer correctness, asset availability, save success, or publishing from a successful static check or Rojo build.
8. Never store credentials in the project config or generated reports.

V53 does not execute arbitrary shell commands, alter Luau source during ordinary checks, launch Studio, call Open Cloud APIs, or publish experiences.
