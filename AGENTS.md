# Codex Roblox Game Studio Kit — Agent instructions

Use the cumulative toolkit as a connected production workflow. Inspect the actual project before editing, preserve existing architecture and user data, and verify changes with available static, unit, integration, and Studio checks.

<!-- V49_RELEASE_ORCHESTRATION -->
## V49 release-orchestration guardrails

Validate the V49 release manifest before multi-place deployment. Confirm each place upload independently by polling its operation to a terminal result and verifying the resulting revision/published state. Do not infer an atomic multi-place release. Keep API credentials in protected secrets, never in plans or logs. A Roblox version-history restore creates a new place version and does not itself publish it. A percentage in a plan is not a traffic-routing mechanism. The offline V49 report validates declarations only and cannot authenticate approvals or prove a Studio test, publish, rollback, or production rollout.
