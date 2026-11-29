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

Use the V55 TestService harness only in a disposable Studio development/test place. The plugin starts solo or multiplayer test sessions only after a developer explicitly selects a run. The server runner must exit if RunService:IsStudio() or TestService.Enabled is false; never run the test harness in a published experience. Review every test ModuleScript before loading it because tests execute project code. Keep production DataStores and external service side effects disabled or mocked.

TestService reports must be read from the returned TestRunResult and each TestResult; do not parse a human summary string as the source of counts. Preserve opaque TestIds exactly for replay. Distinguish passed, failed, blocked, and incomplete; no matching tests, timed-out cases, missing TestIds, inconsistent counts, missing requested clients, and missing Output evidence must never become a pass. Skips are not passes unless the project explicitly permits them alongside at least one passing test.

StudioTestService multiplayer simulation is limited to eight clients per session. Use the smallest number needed, wait for client-agent readiness, and assert server-side join/leave state. Client input is permitted only for the experience GUI through VirtualInput; never attempt to interact with CoreGui. A successful virtual click proves input injection, not the resulting gameplay behavior.

Treat LogService history as bounded evidence that may omit remote client/server context. Preserve its availability and scope, and use the official V52 Studio MCP Output collection when context-specific logs are needed. Do not claim CI ran Roblox Studio: CI validates code, templates, and cumulative regressions, while real runtime evidence must come from an actual Studio session. V55 does not publish, save, or modify production places.
