# V51.0.0 — Unified Architecture and Integration Foundation

## Added

- Canonical JSON skill registry across installed and versioned source trees.
- Stable source precedence, front-matter validation, duplicate-name handling, alternate source details, and content-conflict reporting.
- Explicit toolkit-root/project-root separation.
- Project-local `roblox-codex.json` configuration and schema.
- SHA-256-pinned hydration of the 304-skill V50 cumulative baseline for fresh source checkouts.
- Safe installer with dry-run, explicit partial-install opt-in, ownership/hash manifest, conflict preflight, and rollback.
- Dynamic request-specific planner with metadata-based skill ranking, preferred/disabled skills, and conditional integration/security/performance/release stages.
- Portable generated registry in `.roblox-codex/skill-registry.json` in the cumulative release package.
- Cross-platform unit tests, cumulative package audits, archive parity checks, and checksums.

## Compatibility

V51 retains the full V1–V50 cumulative toolkit and the same **304 native Codex skills**. No new native skills are added in V51.

The existing V50 project orchestration CLI is preserved at `tools/project.py`; V51 adds a separate `tools/registry.py` entry point.

## Safeguards

- Hydration verifies the pinned archive SHA-256, rejects unsafe paths, enforces entry/file/aggregate size limits, validates all skill metadata, refuses duplicates, and never extracts unrelated archive files.
- Registry discovery skips symlinked paths and reports invalid skill sources.
- Install preflights all destinations and source hashes, refuses unmanaged/locally modified content, records managed file hashes, and rolls back replaced files if a write fails.
- Partial installs require an explicit `--allow-partial` option.
- Project path traversal and symlink components are rejected for managed writes.

## Limitations

V51's planner is deterministic heuristic routing, not an AI judgment. The registry verifies metadata and file hashes, not whether a skill is accurate or applicable. The CLI does not execute Luau, edit game source, launch Roblox Studio, run multiplayer tests, query production services, publish places, or authenticate approvals. Human review remains mandatory for project changes and release decisions.

## Release gate

Run Python 3.13 cross-platform tests on Ubuntu and Windows, V26–V51 regression suites, all applicable cumulative audits, complete 304-skill registry generation and external-project install tests, package hygiene checks, ZIP/TAR.XZ content parity, and SHA-256 validation before publication.
