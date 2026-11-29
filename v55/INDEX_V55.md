# V55 — Roblox Studio Automated Testing Framework

V55 delivers the V54 roadmap milestone: testing actual Roblox game behavior inside Studio rather than testing only the toolkit.

## Capabilities

- TestService suite/test registration, tag/suite/TestId filtering, asynchronous execution, per-test results, failed assertions, skipped cases, timeouts, and uncaught errors.
- Studio plugin controls for solo and multiplayer sessions using StudioTestService, with multiplayer client counts limited to eight.
- Server-side join-readiness checks and a client request/response channel for client probes and UI actions.
- VirtualInput-based game UI click, key, and text input with availability checks and protected error reporting.
- LogService Output-history capture with explicit evidence availability and bounded log count.
- Machine-readable run reports, evidence classification, and exact TestId replay filters.
- Safe project-local manifest initialization and non-overwriting harness scaffolding.
- Cumulative V1–V55 package, regression, and archive verification.

## Quick start

    python v55/tools/studio_test_framework.py --project-root . init
    python v55/tools/studio_test_framework.py --project-root . scaffold --apply
    python v55/tools/studio_test_framework.py --project-root . doctor --json

Use the Rojo project file inside roblox-codex-tests/ as a reference for mapping the harness into the experience. Merge its nodes into the game's existing project tree; do not replace a production Rojo project file blindly. Install the supplied plugin file as a Studio plugin, open the target place, and run the suite from the plugin UI.

Save the JSON report shown by the plugin, then validate it:

    python v55/tools/studio_test_framework.py --project-root . report path/to/studio-test-report.json --json
    python v55/tools/studio_test_framework.py --project-root . replay path/to/studio-test-report.json --json

## Evidence states

- **passed** — completed TestService run, at least one pass, zero failures, consistent counts, all requested clients observed, and Output evidence available.
- **failed** — TestService reports a failed/timed-out test or a non-zero failure count.
- **blocked** — execution was explicitly blocked, TestService was unavailable, or no tests matched/ran.
- **incomplete** — execution did not finish, evidence is missing/inconsistent, a requested client did not join, or Output history could not be captured.

Skipped tests are not automatically successful. The project manifest controls whether skipped cases are acceptable alongside passing tests.

## Boundaries

The Python CLI validates local files and reports; it does not launch Studio. The plugin starts a session only after a developer clicks a run button. The server runner exits outside Studio playtesting when TestService.Enabled is false. UI automation is restricted to experience GUI; VirtualInput cannot interact with CoreGui. The harness does not publish, save, or alter production places.
