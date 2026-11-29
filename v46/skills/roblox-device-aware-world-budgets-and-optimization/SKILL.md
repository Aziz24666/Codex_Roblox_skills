---
name: roblox-device-aware-world-budgets-and-optimization
description: Set measurable per-device budgets for procedural Roblox worlds, including active chunks, instances, memory, content density, and graceful quality scaling.
---

# Device-aware world budgets and optimization

Create explicit low, medium, and high device tiers before increasing procedural density. For each tier, declare maximum active chunks, generated instances per chunk, and an approximate memory budget. Make the low tier a real acceptance target, not a label that merely inherits high-end settings. Keep budget values monotonic and document how the runtime chooses a tier.

Treat budgets as enforceable limits. Use bounded candidate sampling, spatial partitioning, deterministic density reduction, and early rejection before creating Instances. Prefer Terrain or appropriately batched assets where they fit the design. Avoid one Instance per tiny visual detail. Keep collision and gameplay geometry separate from decorative detail so cosmetic quality can be reduced without changing gameplay.

Use distance-based detail tiers and lightweight substitutes for far-away content. Evaluate Model.LevelOfDetail and supported SLIM options where appropriate, but confirm asset compatibility and actual device behavior. Avoid making every distant model Persistent. Instance streaming can reduce client memory and initial loading work, but it does not replace limits on server-side generation, replicated data, or the number of live Instances.

Measure rather than guess. Profile join time, frame pacing, memory, server heartbeat, replication, and chunk generation on representative low-end mobile, mid-range mobile, and desktop devices. Capture repeatable scenarios and compare medians and high-percentile results; do not treat one capture as proof. Define headroom for peaks, teleports, simultaneous players, and worst-case biome density.

When a budget is exceeded, fail safely: reduce cosmetic density, defer optional work, or reject a generation request with a bounded diagnostic. Never silently remove critical navigation, spawn safety, collision, accessibility cues, or server-authoritative gameplay content to satisfy a visual budget. Keep content changes versioned and test them across all supported tiers.

The V46 tool checks declared budgets and ordering only. Its memory values are planning limits, not measurements of actual Roblox memory use.
