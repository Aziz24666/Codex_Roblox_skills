# V55.0.0 — Roblox Studio Automated Testing Framework

## Added

- Studio-only server and client TestService suites.
- Plugin-run multiplayer orchestration through StudioTestService, with up to eight simulated clients, late joins, and client leave observation.
- Client-ready handshakes and structured per-client result collection.
- Optional client-side UI tap sequences using VirtualInput.
- LogService MessageOut capture with a bounded log buffer and basic redaction.
- Project-local CLI for test configuration, safe scaffold creation, structural checks, report validation, and failed-test regression scaffolding.
- Local Studio plugin .rbxmx builder with Plugin RunContext.
- Cross-platform Python tests, Luau compile checks, cumulative package patching, and V1–V55 regression audits.

## Compatibility

Preserves all V1–V54 capabilities and all 304 inherited native Codex skills. No new native skill folders are added.

## Verification boundary

CI can compile V55 Luau scripts and test the Python tooling, report-state rules, project path safety, plugin XML model, and cumulative package. CI does not run Roblox Studio. Real gameplay, server/client coordination, UI interaction, player leave behavior, deliberate failure detection, and Output capture must be validated in a live Studio test session. V55 does not save or publish a place.
