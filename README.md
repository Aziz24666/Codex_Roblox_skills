# Roblox Codex Game Studio Kit

[![V56 Quality](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v56-quality.yml/badge.svg)](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v56-quality.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Next release candidate: V56.0.0 — Advanced Performance and Device Engineering.** The cumulative V1–V56 toolkit preserves **304 native Codex skills**. V56 adds repeatable client/server performance capture, matched device/network/load metadata, noise-aware comparisons and diagnostic next steps while preserving V1–V55 capabilities. V56 adds no native skill folders; it adds a project-local performance engineering workflow.

## What's new in V52

- **Official Studio MCP connection:** use Roblox Studio's built-in stdio server instead of a competing bridge.
- **Launcher diagnostics:** detect Roblox's documented Windows and macOS launchers; clearly report Linux as unsupported by the current official guide.
- **Codex setup:** preview and explicitly apply a Codex CLI `config.toml` entry.
- **Safe configuration:** preserve existing MCP servers, back up current config, reject malformed TOML or conflicting entries, write atomically, and verify the result.
- **Live MCP probe:** initialize the local MCP process, inspect its tools, and call only `list_roblox_studios`.
- **Studio workflow:** script search/read, Explorer/DataModel inspection, approved script edits, Luau execution, playtest control, and Output evidence.
- **Multiple Studio windows:** explicitly select a `studio_id` and pass it to every operation.
- **Human approval boundaries:** no unapproved script changes, code execution, playtests, saving, or publishing.

### V52 quick start

Enable **Assistant → … → Manage MCP Servers → Studio as MCP server** in Roblox Studio. Then use the supported **Quick connect → Codex CLI** option or run:

    python v52/tools/studio_mcp.py doctor
    python v52/tools/studio_mcp.py configure
    python v52/tools/studio_mcp.py configure --apply
    python v52/tools/studio_mcp.py probe

Read [the complete V52 integration guide](https://github.com/Aziz24666/Codex_Roblox_skills/blob/main/v52/docs/STUDIO_MCP_INTEGRATION.md) before the first Studio edit. The probe is read-only and does not prove that gameplay is correct.

## What's new in V56

- **Client and server performance capture:** sample client frame intervals, server heartbeat and physics timings, process/session memory, round-trip ping, and available scene statistics.
- **Matched test conditions:** record build, scenario, device/OS/input, declared network profile, player load, warmup and capture duration.
- **Noise-aware comparisons:** compare repeated baseline/candidate runs using medians and robust median-absolute-deviation estimates; classify evidence gaps as `incomplete`, never as a pass.
- **Diagnostic next steps:** metric-specific MicroProfiler/Developer Console investigation suggestions without pretending to establish root cause.
- **Non-destructive integration:** read-only collector, scripts disabled by default, project-local scaffold refuses overwrite, and no DataStore/network/publishing actions.

Unpack the versioned source package at the toolkit root before using the CLI:

    tar -xzf V56-SOURCE-BUNDLE.tar.gz -C .
    python v56/tools/performance_lab.py --project-root . init
    python v56/tools/performance_lab.py --project-root . scaffold
    python v56/tools/performance_lab.py --project-root . validate
    python v56/tools/performance_lab.py --project-root . doctor --json

The complete V56 source, schemas, examples, tests and performance engineering guide are included in [V56-SOURCE-BUNDLE.tar.gz](V56-SOURCE-BUNDLE.tar.gz). CI validates the tooling and compiles the Luau examples; physical-device, long-session, thermal and real-network measurements must still be collected on the intended Roblox runtime/device. V56 records jitter and packet loss as operator-entered condition metadata, not measured values.

## What's new in V55

- **Studio-native automated tests:** separate server/client suites using Roblox TestService.
- **Multiplayer orchestration:** plugin-driven StudioTestService runs with up to eight clients, late joins, and observed client disconnects.
- **UI interaction:** optional client-side VirtualInput tap sequences with game-specific UI assertions.
- **RemoteEvent testing:** client tests exercise real remotes; server tests verify server-authoritative state after client reports.
- **Evidence collection:** bounded Studio Output capture and report validation that rejects incomplete or contradictory results.
- **Regression scaffolding:** generate intentionally skipped test templates from failed/timeout/unknown test evidence.

Quick start in a Roblox game project:

    python v55/tools/studio_test.py --project-root . init
    python v55/tools/studio_test.py --project-root . scaffold
    python v55/tools/studio_test.py --project-root . validate
    python v55/tools/build_plugin.py --output ./RobloxCodexStudioTestRunner-v55.rbxmx

Read [the V55 Studio automated testing guide](https://github.com/Aziz24666/Codex_Roblox_skills/blob/main/v55/docs/ROBLOX_STUDIO_AUTOMATED_TESTING.md). V55 CI compiles the Luau examples and runs cross-platform/cumulative checks; actual Studio playtests still require Roblox Studio. V55 does not save or publish experiences.

## What's new in V54

- Read-only Luau source scanning for credential-like literals, dynamic code loading, and literal numeric asset require() calls.
- Manual-review inventory for server remote entry points, HTTP requests, DataStore operations, environment APIs, and client-local context.
- Credential redaction, Lua comment/string masking, deterministic JSON reports, project-root path confinement, and bounded source-file sizes.
- No source edits, code execution, network access, Studio control, or publishing.

Quick start in a Roblox game project:

    python v54/tools/security_audit.py --project-root . init
    python v54/tools/security_audit.py --project-root . doctor --json
    python v54/tools/security_audit.py --project-root . scan --json

Read [the V54 security audit guide](https://github.com/Aziz24666/Codex_Roblox_skills/blob/main/v54/docs/ROBLOX_SECURITY_AUDIT.md). A clean heuristic scan is not a security certification; review all findings and test the actual experience.

## What's new in V53

- Project-local pipeline configuration for source paths, exclusions, executable commands, timeouts, and Rojo build paths.
- Luau analyzer, Selene linter, StyLua formatting checks, and Rojo build orchestration.
- Path boundary protection, bounded subprocess execution, shell execution disabled, and explicit file-write/overwrite switches.
- Machine-readable reports distinguish passed, failed, blocked, and timeout outcomes.

Quick start in a Roblox game project:

    python v53/tools/luau_pipeline.py --project-root . init
    python v53/tools/luau_pipeline.py --project-root . doctor --json
    python v53/tools/luau_pipeline.py --project-root . check --json
    python v53/tools/luau_pipeline.py --project-root . verify --build --json

Read [the V53 integration guide](https://github.com/Aziz24666/Codex_Roblox_skills/blob/main/v53/docs/LUAU_ENGINEERING_AND_BUILD_AUTOMATION.md). V53 orchestrates installed tools; it does not silently download them. Formatting is check-only by default, and builds do not overwrite existing artifacts unless explicitly requested. A Rojo build is not a Studio playtest.

## V52 foundation — Roblox Studio MCP

V52 connects Codex to Roblox Studio's official built-in MCP server. It provides Studio session discovery, safe Codex config handling, approval boundaries for edits and Luau execution, and documented playtest/Output workflows. See [the V52 Studio MCP guide](https://github.com/Aziz24666/Codex_Roblox_skills/blob/main/v52/docs/STUDIO_MCP_INTEGRATION.md).

## V51 foundation

V51.0.0 provides toolkit/project-root separation, a canonical skill registry, SHA-256-pinned hydration, safe skill installation, project-specific configuration, and deterministic request-specific planning.

From the toolkit checkout, restore the full skill set once:

    python v51/tools/registry.py hydrate --toolkit-root .

For a separate game project:

    python v51/tools/registry.py config-init --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame
    python v51/tools/registry.py doctor --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame
    python v51/tools/registry.py discover --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame

## Cumulative skill totals

| Release | Native Codex skills |
|---|---:|
| V25 | 207 native Codex skills |
| V26 | 210 native Codex skills |
| V27 | 213 native Codex skills |
| V28 | 216 native Codex skills |
| V29 | 220 native Codex skills |
| V30 | 224 native Codex skills |
| V31 | 228 native Codex skills |
| V32 | 232 native Codex skills |
| V33 | 236 native Codex skills |
| V34 | 240 native Codex skills |
| V35 | 244 native Codex skills |
| V36 | 248 native Codex skills |
| V37 | 252 native Codex skills |
| V38 | 256 native Codex skills |
| V39 | 260 native Codex skills |
| V40 | 264 native Codex skills |
| V41 | 268 native Codex skills |
| V42 | 272 native Codex skills |
| V43 | 276 native Codex skills |
| V44 | 280 native Codex skills |
| V45 | 284 native Codex skills |
| V46 | 288 native Codex skills |
| V47 | 292 native Codex skills |
| V48 | 296 native Codex skills |
| V49 | 300 native Codex skills |
| V50 | 304 native Codex skills |
| V51 | 304 native Codex skills |
| V52 | 304 native Codex skills |
| V53 | 304 native Codex skills |
| V54 | 304 native Codex skills |
| V55 | 304 native Codex skills |
| V56 | 304 native Codex skills |

Historical audit compatibility identifiers: `Current release: V37.0.0`; `Current release: V38.0.0`; `Current release: V39.0.0`; `Current release: V40.0.0`; `Current release: V41.0.0`; `Current release: V42.0.0`; `Current release: V43.0.0`; `Current release: V44.0.0`; `Current release: V45.0.0`; `Current release: V46.0.0`; `Current release: V47.0.0`; `Current release: V48.0.0`; `Current release: V49.0.0`; `Current release: V50.0.0`; `Current release: V51.0.0`; `Current release: V52.0.0`; `Current release: V53.0.0`; `Current release: V54.0.0`; `Current release: V55.0.0`; `Current release: V56.0.0`. These are retained historical labels for cumulative audit compatibility; V56.0.0 is the current release.

## Compatibility and limitations

V56 preserves the full V1–V55 cumulative toolkit and all 304 existing native skills. The comparison requires matched scenario/device/network/player-load groups, repeated runs, distinct build IDs and comparable metrics. It accounts for measurement noise and returns `incomplete` when evidence is insufficient. The collector does not apply network simulation or independently authenticate device/build metadata. Process/session memory is a broad estimate; `Player:GetNetworkPing()` is round-trip latency, not jitter or packet-loss measurement. Real hardware, thermal, long-session and network-condition validation require the intended Roblox runtime/device.

V55 preserves the full V1–V54 cumulative toolkit and all 304 existing native skills. The Studio test plugin uses TestService, StudioTestService, and VirtualInput only in a local Studio test session. The captured report must include a complete server result and every expected client result before V55 can accept a pass. CI does not execute Studio; runtime acceptance tests remain a Studio task.

V54 preserves the full V1–V53 cumulative toolkit and all 304 existing native skills. Its heuristic scan does not certify an experience as secure and must be paired with human review and runtime testing.

V52 preserves the full V1–V51 cumulative toolkit and all 304 existing native skills. It adds no duplicate skill-count padding. Roblox Studio MCP capabilities depend on the installed Studio build and the tools actually returned by `tools/list`. The V52 probe validates server initialization, essential tool availability, and Studio session discovery; it does not edit scripts or execute Luau.

The official Studio MCP guide currently documents Windows and macOS launcher commands. Linux is reported as unsupported rather than guessed. See [V52 integration documentation](https://github.com/Aziz24666/Codex_Roblox_skills/blob/main/v52/docs/STUDIO_MCP_INTEGRATION.md).

The existing V51 planner remains deterministic heuristic routing. It proposes tasks but does not autonomously edit game source, run production services, or publish places. Studio changes and production decisions require user review and approval.

## Official references

- [Roblox Studio MCP](https://create.roblox.com/docs/studio/mcp)
- [Use Open Cloud with Studio MCP](https://create.roblox.com/docs/studio/mcp-open-cloud)
- [Roblox performance optimization](https://create.roblox.com/docs/performance-optimization)
- [Test on hardware](https://create.roblox.com/docs/performance-optimization/test-on-hardware)
- [Roblox Stats API](https://create.roblox.com/docs/reference/engine/classes/Stats)
- [Roblox Studio testing modes](https://create.roblox.com/docs/studio/testing-modes)
- [Codex MCP setup](https://developers.openai.com/learn/docs-mcp)
