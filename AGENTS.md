# Codex Roblox Game Studio Kit — Agent instructions

Use the cumulative toolkit as a connected production workflow. Inspect the actual project before editing, preserve existing architecture and user data, and verify changes with available static, unit, integration, and Studio checks.

<!-- V49_RELEASE_ORCHESTRATION -->
## V49 release-orchestration guardrails

Validate the V49 release manifest before multi-place deployment. Confirm each place upload independently by polling its operation to a terminal result and verifying the resulting revision/published state. Do not infer an atomic multi-place release. Keep API credentials in protected secrets, never in plans or logs. A Roblox version-history restore creates a new place version and does not itself publish it. A percentage in a plan is not a traffic-routing mechanism. The offline V49 report validates declarations only and cannot authenticate approvals or prove a Studio test, publish, rollback, or production rollout.

<!-- V50_PROJECT_ORCHESTRATION -->
## V50 autonomous project orchestration guidance

Inspect the actual Roblox project before proposing edits. Use V50 reconnaissance, deterministic task routing, dependency validation, and resumable checkpoints as a coordination layer over the installed toolkit. Validate each task plan and review suggested skills before implementation. Record actual evidence files and preserve the plan fingerprint when resuming.

V50 is not an autonomous game executor. Its offline CLI does not execute Luau, write project files, launch Studio, run live multiplayer tests, query production services, publish places, or authenticate approvals. Do not claim those actions occurred unless separate tools produced evidence. Require human review of scope and a real go/no-go before production release.
