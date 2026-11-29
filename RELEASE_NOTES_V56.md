# V56.0.0 — Advanced Performance and Device Engineering

## Added

- Project-local performance CLI for config initialization, safe source scaffolding, capture validation, diagnostics, and repeated-run comparison.
- Client/server Luau collectors are disabled by default and require an explicit `SETTINGS.enabled = true` opt-in.
- Read-only Luau collector for client `PreRender` frame-time samples and server `Stats.HeartbeatTime` / `Stats.PhysicsStepTime` samples.
- Session memory, aggregate round-trip ping, instance-count, and client draw-call/triangle observations where available.
- Explicit scenario, build, device, OS, input capability, network-condition, duration, warmup, and player-load metadata.
- Before/after comparison across matched groups, at least three runs per build, robust median/MAD noise estimation, metric-specific diagnostic next steps, and `incomplete` outcomes for missing or mismatched evidence.
- Config and capture JSON schemas, documentation, fixture tests, and a cumulative V1–V56 audit.

## Compatibility

Preserves all V1–V55 capabilities and all 304 native Codex skills. Adds no native skill folders and does not modify the inherited V51 registry.

## Verification boundary

CI checks Python tooling on Ubuntu and Windows, validates schemas and project scaffolding, compiles V56 Luau examples, and runs inherited cumulative regression suites. CI does not execute Roblox Studio or reproduce actual devices, network emulation, thermal throttling, live player counts, MicroProfiler captures, or long-session runtime behavior. Those measurements must be taken manually on the intended test targets. The collector does not apply network simulation, alter game state, access DataStores, or publish experiences.
