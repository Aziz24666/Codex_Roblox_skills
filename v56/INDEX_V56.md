# V56 — Advanced Performance and Device Engineering

## Deliverables

- Project-local configuration and non-overwriting collector scaffolding; client/server collectors are opt-in and disabled by default.
- Client frame/render/memory/network observations and server heartbeat/physics/memory/network observations from Roblox's documented `Stats` API.
- Explicit scenario, build, device class/model, operating system, input capability, network-profile, player-load, warmup, and duration metadata.
- Capture validation with bounded JSON size, finite non-negative samples, units, timestamps, and stable player-load evidence.
- Matched before/after comparisons with at least three runs per build, median and median-absolute-deviation (MAD) estimates, and an explicit noise band.
- Metric-specific investigation recommendations and `incomplete` outcomes for mismatched or insufficient evidence.
- Cross-platform tests, JSON schemas, Luau compilation, cumulative package overlay, and inherited regression checks.

## Quick start

From the Roblox game project root:

```sh
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . init
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . scaffold
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . validate
```

Configure both collector scripts with the same run ID, build ID, scenario ID, duration, warmup, player load, and network profile. Keep client and server captures in separate folders. Repeat the same scenario at least three times on the same target device for each build, then compare client captures separately from server captures.

## Compatibility and boundaries

V56 preserves V1–V55 and all 304 native Codex skills. It adds no native skill folders and does not change the V51 canonical registry. The collectors are observational: they do not change game state, simulate network impairment, access DataStores, save places, or publish experiences. Network jitter and packet-loss values are manually supplied profile metadata, not measured by the collector. CI cannot replace a real low-end device, mobile device, representative server load, or long-session run.

The roadmap's V55 Verification Intelligence and Evidence Engine milestone is not declared complete by V56. The actual historical V54/V55 release labels remain unchanged; roadmap milestone completion must be tracked separately from version numbers.
