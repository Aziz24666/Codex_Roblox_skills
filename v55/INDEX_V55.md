# V55 — Roblox Studio Automated Testing Framework

V55 implements the next Studio automated testing milestone.

## Deliverables

- TestService server/client suites using RegisterSuite() and RunTestsAsync().
- StudioTestService plugin runner using ExecuteMultiplayerTestAsync(), late joins, client leave verification, and up to eight simulated clients.
- Client-ready handshakes and structured per-client result summaries.
- VirtualInput UI tap sequences in client contexts, honoring CoreGui protections.
- LogService Output capture with a bounded log buffer and basic credential-pattern redaction.
- Project CLI for config, scaffold, validation, report review, and failed-test regression scaffolding.
- Local .rbxmx builder with Plugin RunContext.
- Cross-platform Python tests, Luau compile checks, cumulative package patching, and regression audits.

## Quick start

    python v55/tools/studio_test.py --project-root . init
    python v55/tools/studio_test.py --project-root . scaffold
    python v55/tools/studio_test.py --project-root . validate
    python v55/tools/build_plugin.py --output ./RobloxCodexStudioTestRunner-v55.rbxmx

## Compatibility

Preserves all 304 native Codex skills and V1–V54 capabilities. Adds no duplicate skill folders and does not change the inherited V51 canonical registry. V55 does not save places, publish experiences, or claim real Studio runtime verification from static CI.

See the [V55 automated testing guide](docs/ROBLOX_STUDIO_AUTOMATED_TESTING.md) for full usage and limitations.
