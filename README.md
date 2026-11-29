# Roblox Codex Game Studio Kit

[![V51 Quality](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v51-quality.yml/badge.svg)](https://github.com/Aziz24666/Codex_Roblox_skills/actions/workflows/v51-quality.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Current development: V51.0.0 — Unified Architecture and Integration Foundation.** The cumulative V1–V51 toolkit contains **304 native Codex skills**. V51 does not inflate the count: it improves how all existing skills are found, configured, installed, and routed across separate game projects.

## What's new in V51

- **Toolkit/project separation:** point the CLI at one toolkit checkout and any separate Roblox game project.
- **Canonical skill registry:** discover, validate, deduplicate, and rank skill sources; installed copies win, then the newest version source. Shadowed content conflicts are reported.
- **Pinned baseline hydration:** restore all 304 native skills in a fresh source checkout from the immutable V50.0.0 cumulative ZIP, with SHA-256 verification and strict archive limits. Hydration writes only skill Markdown files and refuses mismatched existing content.
- **Project-specific configuration:** store toolkit path, install directory, preferred skills, disabled skills, and planner controls in `roblox-codex.json`.
- **Safe skill installation:** dry-run support, explicit opt-in for partial installs, an ownership/hash manifest, and refusal to overwrite user-owned or locally modified skills.
- **Dynamic planning:** task graphs adapt to feature, integration, security, testing, performance, and release signals instead of always using the same five stages.
- **Diagnostics:** report complete or partial registry health and generate an auditable skill catalog.

### V51 quick start

From the toolkit checkout, restore the full skill set once:

    python v51/tools/registry.py hydrate --toolkit-root .

Create project-specific settings for a separate game project:

    python v51/tools/registry.py config-init --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame

Inspect and use the toolkit from that project:

    python v51/tools/registry.py doctor --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame
    python v51/tools/registry.py discover --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame
    python v51/tools/registry.py install --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame --dry-run
    python v51/tools/registry.py plan --toolkit-root ../Codex_Roblox_skills --project-root ../MyRobloxGame --request "Build secure multiplayer checkpoints with persistence and mobile performance checks"

Use `--help` on each command for all options. `discover` creates `.roblox-codex/skill-registry.json`; `install` creates `.roblox-codex/install-manifest.json` when not in dry-run mode.

## Cumulative skill totals

Historical cumulative totals retained for compatibility: V25 — 207 native Codex skills; V26 — 210 native Codex skills; V27 — 213 native Codex skills; V28 — 216 native Codex skills; V29 — 220 native Codex skills; V30 — 224 native Codex skills; V31 — 228 native Codex skills; V32 — 232 native Codex skills; V33 — 236 native Codex skills; V34 — 240 native Codex skills; V35 — 244 native Codex skills; V36 — 248 native Codex skills; V37 — 252 native Codex skills; V38 — 256 native Codex skills; V39 — 260 native Codex skills; V40 — 264 native Codex skills; V41 — 268 native Codex skills; V42 — 272 native Codex skills; V43 — 276 native Codex skills; V44 — 280 native Codex skills; V45 — 284 native Codex skills; V46 — 288 native Codex skills; V47 — 292 native Codex skills; V48 — 296 native Codex skills; V49 — 300 native Codex skills; V50 — 304 native Codex skills; V51 — 304 native Codex skills.

## Prior releases

- **V50.0.0:** project reconnaissance, task decomposition and skill routing, recoverable checkpoints, and evidence-driven human handoff.
- **V49:** multi-place release coordination, compatibility/migration gates, staged rollout/rollback rehearsal, and operational handoff.
- **V48:** ethical monetization, reliable developer-product receipts, subscription entitlement lifecycle, transparent shop UX, and commerce analytics.
- **V47:** accessible first-session onboarding, contextual tutorials, and onboarding funnel analytics.
- **V46:** deterministic procedural worlds, chunk lifecycle, device-aware budgets, and reproducible world validation.
- **V45:** quest/objective graphs, branching dialogue, quest-state integration, and narrative QA.
- **V44:** privacy-conscious playtest research, structured feedback coding, and player feedback triage.
- **V43:** native Roblox experiments, AnalyticsService instrumentation, and Open Cloud lifecycle guidance.
- **V42:** LiveOps event lifecycle, Experience Configs, safe feature-flag rollouts, and configuration compatibility.
- **V41:** matchmaking queues, parties/lobbies, cross-server coordination, and teleport/reconnect recovery.
- **V40:** profile lifecycle/session ownership, resilient saving, schema migrations, and idempotent rewards.
- **V39:** economy source/sink modeling, deterministic simulation, progression pacing, and fairness review.

All earlier skill releases and historical regression suites remain included in the cumulative archive.

## Registry, installation, and planner boundaries

A fresh Git source checkout contains historical source material but is not itself the complete distributable set. Run the explicit `hydrate` command to restore the exact 304 skill Markdown files from the pinned V50.0.0 archive. The release archive already contains the complete 304-skill set and a portable generated registry at `.roblox-codex/skill-registry.json`.

The registry validates skill front matter, de-duplicates names, selects sources by documented precedence, and records alternate paths and differing-content collisions. A partial registry is not represented as complete. The installer refuses partial installs unless `--allow-partial` is explicitly specified. It never overwrites unmanaged or locally modified project files and records toolkit-managed hashes in `.roblox-codex/install-manifest.json`.

The planner uses deterministic metadata/keyword heuristics. It creates a proposal only; it does not execute Luau, edit game source, launch Roblox Studio, run multiplayer tests, query DataStores or marketplace services, publish places, or authenticate approvals. Review proposed skills and task plans before acting.

## Official references

- [Roblox Studio MCP](https://create.roblox.com/docs/studio/mcp)
- [Roblox Studio testing modes](https://create.roblox.com/docs/studio/testing-modes)
- [Roblox place publishing](https://create.roblox.com/docs/cloud/guides/usage-place-publishing)
- [Roblox API keys](https://create.roblox.com/docs/cloud/auth/api-keys)
- [Roblox version history](https://create.roblox.com/docs/projects/version-history)
- [Experience configs](https://create.roblox.com/docs/production/configs)
