# Roblox Codex Game Studio Kit

[![V46 Quality](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v46-quality.yml/badge.svg)](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v46-quality.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Current release: V46.0.0 — Procedural Worlds and Streaming Architecture.** The cumulative V1–V46 toolkit contains **288 native Codex skills**. V46 is staged for cumulative verification; publication is performed by the release workflow after the verified release commit reaches `main`.

[Open the V46 release page](https://github.com/Aziz24666/Codex_Roblox_skills/releases/tag/v46.0.0).

## What's new in V46

V46 adds four production-focused skills:

- **Deterministic procedural world generation:** stable seeds, chunk identity, repeatable content placement, bounded generation, and server-authoritative gameplay content.
- **Chunk streaming and world lifecycle:** explicit chunk states, idempotent cleanup, late-arriving streamed content, and integration with Workspace instance streaming.
- **Device-aware world budgets:** low/medium/high limits for active chunks, generated instances, and memory planning.
- **Procedural validation and reproducibility:** golden-seed regression design, world invariants, canonical recipe fingerprints, and evidence-aware release gates.

It also adds an offline CLI:

```powershell
python .\v46\tools\v46.py doctor --root C:\Path\To\YourGame
python .\v46\tools\v46.py validate --root C:\Path\To\YourGame --manifest .codex\world\world-generation-manifest.json
python .\v46\tools\v46.py audit --root C:\Path\To\YourGame --manifest .codex\world\world-generation-manifest.json --output .codex\reports\world-audit.json
python .\v46\tools\v46.py compare --root C:\Path\To\YourGame --baseline .codex\world\baseline.json --candidate .codex\world\candidate.json --output .codex\reports\recipe-comparison.json
```

Start with `AGENTS.md`, `INDEX_V46.md`, and the example manifest at `v46/examples/world-generation-manifest.example.json`.

## Cumulative skill totals

Historical cumulative totals retained for compatibility: V25 — 207 native Codex skills; V26 — 210 native Codex skills; V27 — 213 native Codex skills; V28 — 216 native Codex skills; V29 — 220 native Codex skills; V30 — 224 native Codex skills; V31 — 228 native Codex skills; V32 — 232 native Codex skills; V33 — 236 native Codex skills; V34 — 240 native Codex skills; V35 — 244 native Codex skills; V36 — 248 native Codex skills; V37 — 252 native Codex skills; V38 — 256 native Codex skills; V39 — 260 native Codex skills; V40 — 264 native Codex skills; V41 — 268 native Codex skills; V42 — 272 native Codex skills; V43 — 276 native Codex skills; V44 — 280 native Codex skills; V45 — 284 native Codex skills; V46 — 288 native Codex skills.

## Earlier production systems

- **V45:** quest/objective graphs, branching dialogue, quest-state integration, narrative QA, and localization readiness.
- **V44:** privacy-conscious playtest research, structured feedback coding, descriptive summaries, and human-owned feedback triage.
- **V43:** native Roblox experiments, AnalyticsService instrumentation, experiment reviews, and Open Cloud lifecycle guidance.
- **V42:** LiveOps event lifecycle, Experience Configs, safe feature-flag rollouts, and configuration compatibility.
- **V41:** matchmaking queues, parties/lobbies, cross-server coordination, and teleport/reconnect recovery.
- **V40:** profile lifecycle/session ownership, resilient saving, schema migrations, and idempotent rewards.
- **V39:** economy source/sink modeling, deterministic simulation, progression pacing, and fairness review.
- **V38:** incident triage, privacy-safe service health, approved mitigation/recovery, and communications.
- **V37:** project reconnaissance, feature dependency planning, scoped implementation, and evidence-based handoff.

All earlier skill releases and historical regression suites remain in the cumulative archive.

## V46 validation boundaries

The CLI validates declared manifests and compares canonical fingerprints of the world recipe and ordered content pools. It does not generate terrain, execute Luau, inspect Roblox assets, run Studio, prove chunk seam continuity, measure memory/FPS/network performance, or contact Roblox services. A matching fingerprint means the declarations match; it does not prove identical runtime output.

Configure `Workspace.StreamingEnabled` in Studio; it is not scriptable at runtime. Keep gameplay-critical generation and spawn placement server-authoritative. Perform Studio tests, low-end mobile profiling, multiplayer/teleport checks, and human release review before shipping.

## Official references

- [Roblox instance streaming](https://create.roblox.com/docs/workspace/streaming)
- [Roblox streaming techniques](https://create.roblox.com/docs/workspace/streaming/techniques)
- [Roblox Workspace reference](https://create.roblox.com/docs/reference/engine/classes/Workspace)
- [Roblox performance optimization](https://create.roblox.com/docs/performance-optimization)
