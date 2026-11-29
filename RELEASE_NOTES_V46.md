# V46.0.0 — Procedural Worlds and Streaming Architecture

## Added

Four native Codex skills covering deterministic procedural generation, chunk streaming and lifecycle, device-aware world budgets, and procedural validation/reproducibility.

The V46 offline CLI adds:

- Strict world-generation manifest validation.
- Seed, algorithm, generator-version, coordinate, noise, and chunk configuration checks.
- Roblox instance-streaming and logical chunk-radius consistency checks.
- Server-authority checks for gameplay generation and critical spawn placement.
- Unique content-pool validation and low/medium/high monotonic budget checks.
- Required world invariants and deterministic test-seed coverage.
- Canonical SHA-256 recipe fingerprints and baseline/candidate comparison.

## Compatibility

V46 retains the cumulative V1–V45 skills and adds four new skills, bringing the total from 284 to 288.

## Verification boundaries

The CLI is offline and validates declared metadata only. It does not generate Terrain, execute Luau, inspect Roblox assets, run Studio, prove deterministic runtime output, measure device performance, or contact Roblox services. Roblox instance streaming must be configured in Studio. Studio/device testing and human review remain release requirements.

See [V46 CLI reference](v46/docs/V46_CLI.md), [V46 feature index](v46/INDEX_V46.md), and [example manifest](v46/examples/world-generation-manifest.example.json).
