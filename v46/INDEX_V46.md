# Roblox Codex Game Studio Kit — V46

V46.0.0 adds **4 new native Codex skills**, bringing the cumulative V1–V46 package to **288 native Codex skills**.

## V46 — Procedural Worlds and Streaming Architecture

- Deterministic, seed-driven procedural world generation with stable chunk identity and server-owned gameplay decisions.
- Chunk lifecycle and integration with Roblox instance streaming, including stream-out, reconnect, teleport, and late-arriving content behavior.
- Low/medium/high device-aware world budgets for active chunks, generated instances, and memory planning.
- Procedural world validation, golden-seed regression design, and canonical recipe fingerprints.

## Offline CLI

The V46 CLI validates a world-generation manifest, audits declared budgets and invariants, and compares two declared recipes. It checks seed coverage, generator identity, deterministic flags, chunk and streaming relationships, content-pool IDs, server authority, and budget monotonicity.

## Limitations

V46 validates declarations only. It does not generate Terrain, execute Luau, inspect assets, run Studio, prove seam continuity, measure device performance, or establish runtime reproducibility. A matching recipe fingerprint is not proof of identical generated output. All previous V1–V45 capabilities remain included.
