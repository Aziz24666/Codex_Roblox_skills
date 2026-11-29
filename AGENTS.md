# Codex Roblox Game Studio Kit — Agent instructions

Use the cumulative toolkit as a connected production workflow. Inspect the actual project before editing, preserve existing architecture and user data, and verify changes with available static, unit, integration, and Studio checks.

<!-- V37_PROJECT_IMPLEMENTATION_ORCHESTRATION -->
## V37 project implementation orchestration

Map the existing project and change impact before implementation. Decompose features into dependency-aware tasks, state acceptance criteria, and preserve evidence-backed handoff details.

<!-- V38_PRODUCTION_INCIDENT_RESPONSE -->
## V38 production incident response

Treat production incidents as evidence-driven investigations. Preserve timelines, distinguish symptoms from confirmed causes, document mitigations and recovery actions, and require human approval for production changes.

<!-- V39_DETERMINISTIC_ECONOMY_PROGRESSION -->
## V39 deterministic economy and progression

Model economy sources, sinks, progression pacing, and reward fairness with deterministic assumptions. Do not use gambling mechanics or obscure purchase odds; report simulation assumptions and limitations.

<!-- V40_DATA_PERSISTENCE_TRANSACTION_INTEGRITY -->
## V40 data persistence and transaction integrity

Respect profile/session ownership, idempotent rewards, schema migrations, retry behavior, and recovery boundaries. Never claim persistence reliability without failure and migration tests.

<!-- V41_MATCHMAKING_PARTY_MULTIPLAYER_ORCHESTRATION -->
## V41 matchmaking and multiplayer orchestration

Keep party, queue, teleport, and cross-server state transitions explicit. Handle reconnects and partial failures; validate server ownership and avoid claiming matchmaking was exercised without Studio evidence.

<!-- V42_LIVEOPS_EVENTS_CONFIG_MANAGEMENT -->
## V42 LiveOps and configuration management

Treat live configuration and event rollouts as controlled operations. Validate schemas, compatibility, staged rollout plans, rollback readiness, and audit trails before production changes.

<!-- V43_EXPERIMENTATION_DECISION_INTELLIGENCE -->
## V43 experimentation and decision intelligence

Design experiments with clear hypotheses, privacy-conscious analytics, valid assignment, and predeclared decision criteria. Do not infer causal impact from unverified or insufficient data.

<!-- V44_PLAYER_FEEDBACK_RESEARCH_OPERATIONS -->
## V44 player feedback research operations

Handle player feedback with privacy-conscious collection, structured evidence, representative sampling, and transparent limitations. Do not treat anecdotal feedback as proof of population-wide behavior.

<!-- V45_QUEST_DIALOGUE_NARRATIVE_SYSTEMS -->
## V45 quest, dialogue, and narrative systems

Keep quest progression, branching dialogue, and narrative state testable and recoverable. Validate prerequisites, transitions, and content references rather than relying on prose-only checks.

<!-- V46_PROCEDURAL_WORLDS_AND_STREAMING -->
## V46 procedural worlds and streaming

Use deterministic seeds and explicit chunk lifecycles for procedural worlds. Respect device-aware budgets, streaming boundaries, and reproducible validation fixtures.

<!-- V47_FIRST_SESSION_ONBOARDING -->
## V47 first-session onboarding

Make onboarding contextual, accessible, and measurable without coercive engagement patterns. Verify that tutorials can be completed, skipped, resumed, and understood across supported devices.

<!-- V48_ETHICAL_COMMERCE -->
## V48 ethical commerce

Use transparent shop UX, accurate pricing, reliable purchase receipts, and explicit subscription entitlements. Do not use gambling mechanics, deceptive purchase flows, or pressure-based monetization; validate grants idempotently.

<!-- V49_RELEASE_ORCHESTRATION -->
## V49 release-orchestration guardrails

Validate the V49 release manifest before multi-place deployment. Confirm each place upload independently by polling its operation to a terminal result and verifying the resulting revision/published state. Do not infer an atomic multi-place release. Keep API credentials in protected secrets, never in plans or logs. A Roblox version-history restore creates a new place version and does not itself publish it. A percentage in a plan is not a traffic-routing mechanism. The offline V49 report validates declarations only and cannot authenticate approvals or prove a Studio test, publish, rollback, or production rollout.

<!-- V50_PROJECT_ORCHESTRATION -->
## V50 project orchestration guardrails

Inspect the actual Roblox project before editing. Use V50 reconnaissance, deterministic task routing, dependency validation, and resumable checkpoints as a coordination layer over the installed toolkit. Validate each task plan and review suggested skills before implementation. Record actual evidence files and preserve the plan fingerprint when resuming.

V50 is not an autonomous game executor. Its offline CLI does not execute Luau, write project files, launch Studio, run live multiplayer tests, query production services, publish places, or authenticate approvals. Do not claim those actions occurred unless separate tools produced evidence. Require human review of scope and a real go/no-go before production release.

<!-- V51_UNIFIED_FOUNDATION -->
## V51 unified foundation guardrails

Keep `--toolkit-root` and `--project-root` distinct. Use the canonical registry to discover and validate skills; do not infer missing skills or present a partial registry as complete. Hydrate only from the pinned V50.0.0 archive and verify its SHA-256 before writing. The V51 installer must preserve user-owned and locally modified skill files, and its ownership manifest must remain inside the selected project. Treat dynamic plans and keyword matches as suggestions, not evidence that work was executed. V51 does not execute project code, edit game source, open Studio, test live services, or publish Roblox places.

<!-- V52_STUDIO_MCP -->
## V52 Roblox Studio MCP guardrails

Use only Roblox Studio's official built-in MCP server. Start with `list_roblox_studios`, confirm the intended place, and pass the chosen `studio_id` on every subsequent Studio tool call. Never silently select a session when multiple instances are open. Read project state and relevant scripts before editing. Show scoped changes and obtain explicit user approval before `multi_edit` or state-changing `execute_luau` calls. Treat Luau execution as code execution. Start playtests only for an explained, approved test; collect real Output evidence and stop the playtest when complete. Do not save or publish without explicit approval. V52's CLI probe is read-only and does not prove gameplay correctness.


<!-- V53_LUAU_ENGINEERING_AND_BUILD_AUTOMATION -->
## V53 Luau engineering and build automation guardrails

Use the V53 project-local pipeline to discover Luau source and invoke configured analyzer, linter, formatter, and Rojo tools. Keep toolkit and project roots distinct; reject absolute paths, parent traversal, and symlink traversal. Invoke tools as argument arrays with shell execution disabled and bounded timeouts. Missing tools, non-zero exits, timeouts, empty source sets, and missing build artifacts must never be marked passed. Formatting is check-only unless the user explicitly requests `format --apply`; do not overwrite existing build artifacts without an explicit overwrite flag. A Rojo build is packaging/serialization evidence, not a Studio playtest, gameplay proof, or production publish. Preserve command output and distinguish passed, failed, blocked, and timeout states.


<!-- V54_SECURITY_AND_TRUST_BOUNDARY_AUDIT -->
## V54 security and trust-boundary audit guardrails

Use V54 as a read-only heuristic review, not as a security certification. Treat critical/high findings as urgent investigation items; rotate any real credential that may have been committed. Treat remote entry points, HTTP requests, and DataStore calls as manual-review inventory rather than automatic proof of a vulnerability. Validate all client-supplied arguments and keep authoritative state changes on the server. Review external module provenance. Do not assume a clean scan proves safety: V54 is lexical, may miss indirect or obfuscated behavior, and may produce false positives. Never paste credentials into reports, prompts, or logs; V54 redacts matched credential-like values. V54 does not execute code, edit game source, contact Roblox services, launch Studio, or publish experiences.


<!-- V55_STUDIO_AUTOMATED_TESTING -->
## V55 Studio automated testing guardrails

- Use only Roblox's documented TestService, StudioTestService, and VirtualInput APIs. Check TestService.Enabled before registering or running tests; published live servers must remain inert.
- ExecuteMultiplayerTestAsync is a Studio plugin operation. Keep AddPlayers and EndTest in the server test DataModel. Check CanLeaveTest before LeaveTest on a client.
- Enforce the eight-client limit, wait for each client readiness signal, and correlate each report with the run ID and player identity. Missing client reports, NoTests, all-skipped suites, unknown statuses, or unobserved requested disconnects are never a pass.
- Compare TestRunResult.Status with Enum.TestRunStatus.Pass; reconcile the summary counts with individual TestResult statuses. Preserve failed and timed-out test IDs and bounded failure details.
- Keep client and server test responsibilities separate. Client suites may exercise UI or send test requests; server suites must inspect authoritative server-side state after client reports. Never treat client-supplied state as authoritative.
- Inject VirtualInput only as part of an explicitly started Studio test with coordinates provided by the developer. Respect CoreGui protections and mark unavailable or rejected input as incomplete. A delivered click is not proof that the expected UI state changed.
- Capture bounded Output evidence and apply only best-effort redaction. Do not place credentials, cookies, private user data, or secrets in test labels, failures, or logs.
- Regression scaffolds generated from failures must remain skipped until a developer implements a deterministic reproduction and assertions. Never label a TODO scaffold as a passing regression test.
- Test fixtures must not mutate production DataStores, publish places, or perform irreversible production actions. V55 does not save places or publish experiences.
- CI may compile Luau and test the Python/evidence pipeline, but it cannot claim a Studio runtime test passed unless the corresponding Studio session actually ran and returned complete evidence.

<!-- V56_ADVANCED_PERFORMANCE_AND_DEVICE_ENGINEERING -->
## V56 advanced performance and device engineering
- Compare only matched scenario, build, device/OS/input, network condition, player-load, warmup and duration groups. Require repeated captures and distinct baseline/candidate build IDs. A validated report or supplied metadata is not proof that the named environment was actually tested.
- Treat insufficient samples, unmatched groups, missing one-sided metrics and non-comparable zero baselines as incomplete, never as a pass. Distinguish stable-within-noise from improvement and regression; do not claim a gain below measured noise.
- Frame time is client-side; HeartbeatTime and PhysicsStepTime are server metrics. Interpret process/session memory as broad OS-reported memory, not per-feature allocation. Player:GetNetworkPing is round-trip isolated latency; jitter and packet-loss fields are operator-entered condition metadata, not measurements.
- Physical-device, mobile thermal, long-session, large-player-count and real network-condition checks require the intended Roblox runtime/device. CI can validate tooling and compile code but cannot claim those measurements.
- Capture MicroProfiler and Developer Console evidence for deeper diagnosis. Metric-specific suggestions are hypotheses to investigate, not confirmed root causes.
- Performance collector remains read-only. Do not silently apply network simulation, modify game state, access production DataStores or publish places. Require review and explicit authorization for changes/releases.
