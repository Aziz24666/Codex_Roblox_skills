# V47 CLI reference

V47 includes an offline Python CLI for reviewing a first-session onboarding plan. The runtime uses only the Python standard library. The JSON Schema test dependency is declared in tests/requirements-test.txt.

## Commands

    python .\v47\tools\v47.py doctor --root C:\Path\To\YourGame
    python .\v47\tools\v47.py validate --root C:\Path\To\YourGame --plan .codex\onboarding\onboarding-plan.json
    python .\v47\tools\v47.py audit --root C:\Path\To\YourGame --plan .codex\onboarding\onboarding-plan.json --output .codex\reports\onboarding-audit.json
    python .\v47\tools\v47.py compare --root C:\Path\To\YourGame --baseline .codex\onboarding\baseline.json --candidate .codex\onboarding\candidate.json --output .codex\reports\onboarding-diff.json

## Checks

The CLI checks strict fields, stable IDs, sequential tutorial and analytics steps, server verification, skip/replay behavior, input-hint coverage for each supported device, accessibility declarations, server-authoritative persistence, server-only published-game analytics assumptions, privacy-conscious event defaults, and the declared playtest matrix.

## Important limits

The CLI inspects JSON declarations only. It does not execute Luau, inspect PlayerGui, validate RemoteEvents, write DataStores, run Roblox Studio, test devices, send AnalyticsService events, inspect the Creator Hub dashboard, or measure retention. A passing plan is a design checklist—not evidence that the live experience works. Run actual Studio/device playtests and verify analytics in a published test experience.
