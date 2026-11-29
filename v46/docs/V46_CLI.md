# V46 CLI reference

The V46 CLI is an offline Python validator for procedural world-generation manifests. Its runtime uses the Python standard library; the optional test dependency is in `tests/requirements-test.txt`.

## Commands

```powershell
python .\v46\tools\v46.py doctor --root C:\Path\To\YourGame
python .\v46\tools\v46.py validate --root C:\Path\To\YourGame --manifest .codex\world\world-generation-manifest.json
python .\v46\tools\v46.py audit --root C:\Path\To\YourGame --manifest .codex\world\world-generation-manifest.json --output .codex\reports\world-audit.json
python .\v46\tools\v46.py compare --root C:\Path\To\YourGame --baseline .codex\world\baseline.json --candidate .codex\world\candidate.json --output .codex\reports\world-recipe-comparison.json
```

## Checks

The validator checks strict fields, seed ranges and coverage, stable algorithm IDs, deterministic flags, chunk dimensions, noise ranges, streaming radius relationships, chunk load/unload/prefetch ordering, server authority for gameplay generation and critical spawn placement, unique content-pool IDs, device-tier eligibility, exactly one low/medium/high budget, monotonic budgets, and required world invariants.

The compare command hashes canonical JSON for the declared `world` configuration and ordered `content_pools`. It reports changed recipe fields. Budget and streaming-only edits do not change the recipe fingerprint.

## Safety and limits

Inputs are capped at 2 MiB. Duplicate JSON keys, non-standard constants, path traversal, absolute paths, Windows-style separators, and symlink paths are rejected. Reports are written atomically.

The CLI does not execute Luau, generate Terrain, inspect assets, run Studio, contact Roblox, observe clients, measure memory/FPS/network use, or verify actual chunk seams. The comparison does not prove that generated runtime output is identical. Configure Workspace streaming in Studio and require target-device testing and human review.
