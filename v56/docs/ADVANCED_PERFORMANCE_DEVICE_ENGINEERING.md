# V56 — Advanced Performance and Device Engineering

V56 provides a repeatable, evidence-first performance workflow for Roblox projects. It captures client and server roles separately because Roblox exposes different measurements in each execution context. Do not combine client and server metrics into one comparison group.

## 1. Prepare the project

Run from the game-project root, using the toolkit checkout as `TOOLKIT_ROOT`:

```sh
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . init
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . scaffold
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . validate
```

The config is `.roblox-codex/performance.json`. Both copied collector scripts are **disabled by default**; set `SETTINGS.enabled = true` only after reviewing the scenario and intentionally starting a controlled benchmark. Scaffolding places a LocalScript in `src/StarterPlayer/StarterPlayerScripts/` and a server Script in `src/ServerScriptService/`. It refuses to overwrite existing files. If your Rojo source root differs, edit `source_root` before scaffolding.

## 2. Define a controlled benchmark

Edit both scripts' `SETTINGS`. For every run:

- Give the run a unique `runId`; use the same `buildId` and `scenarioId` for all repetitions of the same build/scenario.
- Keep duration, warmup, scenario route, camera path, graphics settings, player count, device, OS, and network profile consistent.
- Record the actual device model and class (including a low-end/mobile category where relevant), OS version, and input capabilities.
- Keep the player cohort stable. A join/leave during capture marks `session_stable=false`; that capture is not comparable.
- Warm up before sampling. Avoid Studio as a substitute for a real client device when assessing end-user rendering performance.

Use at least three repetitions for the baseline build and at least three for the candidate build. Keep client JSON captures together in one directory and server JSON captures in another. Each capture is emitted as one Output line prefixed with `ROBLOX_CODEX_PERF_CAPTURE:`. Copy only the JSON payload after the prefix to its own `.json` file. Do not edit measured values.

## 3. Validate and compare

Validate each capture:

```sh
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . capture --input captures/client/baseline-01.json
```

Compare client runs:

```sh
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . compare --before-dir captures/client/baseline --after-dir captures/client/candidate --output reports/client-comparison.json
```

Compare server runs separately:

```sh
python TOOLKIT_ROOT/v56/tools/performance.py --project-root . compare --before-dir captures/server/baseline --after-dir captures/server/candidate --output reports/server-comparison.json
```

Each side must contain at least three valid captures from exactly one build. All runs must match on scenario, role, device class/model, OS, input capabilities, network profile, player count, duration, and warmup. Metric coverage must be identical. Missing or mismatched evidence produces `incomplete`, never a pass or a silently partial comparison.

For each metric, V56 computes a per-run median, then the group median and median absolute deviation (MAD). The noise threshold is the maximum of 1.4826 × either group's MAD, 1% of the baseline median, and a small absolute floor. A change inside that band is `within_noise`; outside it is an `improvement` or `regression`. This is a screening heuristic, not a statistical significance test or causal proof. Investigate borderline changes with more repetitions and Roblox MicroProfiler.

## 4. What is measured

Client: `Stats.FrameTime`, `RenderCPUFrameTime`, `RenderGPUFrameTime`, `InstanceCount`, `SceneDrawcallCount`, `SceneTriangleCount`, `DataSendKbps`, `DataReceiveKbps`, `GetTotalMemoryUsageMb()` when memory tracking is enabled, and `Player:GetNetworkPing()`.

Server: `Stats.HeartbeatTime`, `PhysicsStepTime`, `InstanceCount`, `DataSendKbps`, `DataReceiveKbps`, average `Player:GetNetworkPing()` across connected players, and `GetTotalMemoryUsageMb()` when memory tracking is enabled. Time values are converted from seconds to milliseconds; `GetNetworkPing()` returns round-trip latency in seconds.

Network profile latency/jitter/packet-loss fields are metadata you enter based on the test environment or an external network profile. The collector does not apply or measure jitter or packet loss. Do not claim those values were observed by this script.

## 5. Safety and evidence boundaries

- Collectors only read performance properties and emit JSON to Output. They do not edit game state, change physics, manipulate players, invoke remotes, write DataStores, or publish.
- Avoid logging player names, private identifiers, credentials, or personal data. The sample stores player count, not a player roster.
- `Stats.MemoryTrackingEnabled` is checked before calling the memory method. If memory tracking is unavailable, the memory metric is omitted; compare only captures with matching metric coverage.
- Roblox `Stats` values are point-in-time engine observations. They do not replace MicroProfiler captures, platform-specific memory tools, or testing on the intended physical devices.
- A green CI run validates tooling and syntax only. It does not demonstrate device performance, network emulation, large-server behaviour, thermal throttling, or long-session stability.

## Official Roblox references

- [Stats](https://create.roblox.com/docs/reference/engine/classes/Stats)
- [RunService](https://create.roblox.com/docs/reference/engine/classes/RunService)
- [Player:GetNetworkPing](https://create.roblox.com/docs/reference/engine/classes/Player)
- [Identify performance issues](https://create.roblox.com/docs/performance-optimization/identify)
- [MicroProfiler task scheduler](https://create.roblox.com/docs/performance-optimization/microprofiler/task-scheduler)
