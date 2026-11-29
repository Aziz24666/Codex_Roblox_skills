# V47.0.0 — First-Session Experience and Onboarding

## Added

Four native Codex skills covering first-session architecture, contextual tutorial systems, onboarding funnel analytics, and accessible cross-device onboarding.

The V47 offline CLI adds:

- Strict onboarding-plan validation and stable step IDs.
- Sequential tutorial step ordering and contiguous AnalyticsService funnel step numbers.
- Server-verified milestone and server-only published-experience analytics requirements.
- Player-agency checks for skip, replay, and access to core gameplay.
- Touch, gamepad, and keyboard/mouse input-hint coverage.
- Accessibility declarations for non-color signals, captions, reduced motion, text size, and preferred-input adaptation.
- Server-authoritative milestone persistence and reconnect-resume requirements.
- Privacy-conscious analytics defaults and a documented playtest matrix.
- Canonical plan fingerprints and baseline/candidate comparison.

## Compatibility

V47 retains all V1–V46 capabilities and adds four new skills, increasing the cumulative count from 288 to 292.

## Verification boundaries

The CLI validates declared design and test-plan metadata only. It does not execute Luau, inspect runtime UI, verify RemoteEvents or DataStore behavior, run Studio, send AnalyticsService events, inspect live analytics, test devices, or prove retention. Roblox documents that onboarding funnel events are server-only and require a published experience; they cannot be sent from Studio. Studio/device playtests, published test-experience verification, and human review remain required.
