# V55.0.0 — Roblox Studio Automated Testing Framework

## Added
- Studio plugin controls for solo and 2/4/8-client play sessions using Roblox StudioTestService.
- Server-side TestService suite registration, filtering, asynchronous execution, per-test results, failed checks, skips, timeouts, and uncaught-error details.
- Client-agent readiness and probe, experience-GUI click, key, text, and leave-request helpers using VirtualInput where available.
- Player join readiness and helper hooks for multiplayer/join-leave tests.
- Bounded LogService history capture with explicit availability and scope.
- Machine-readable run reports, passed/failed/blocked/incomplete evidence classification, and opaque TestId replay plans.
- Safe project manifest initialization, no-overwrite Studio/Rojo harness scaffolding, JSON schema, examples, and cross-platform unit tests.
- Cumulative V1–V55 packaging, 304-skill preservation checks, full regression execution, archive parity, and checksums.

## Compatibility
Preserves V1–V54 and all 304 native Codex skills. V54's read-only heuristic security scanner remains present. No duplicate skill folders are introduced.

## Verification boundary
CI tests the Python CLI, manifest, report validation, static harness templates, cumulative regression suites, and release archives. CI does not launch Roblox Studio or claim that a real experience was playtested. A successful result requires a completed TestService run, consistent per-test evidence, all requested clients, and available Output history. Use a disposable development place; the harness does not save or publish experiences.
