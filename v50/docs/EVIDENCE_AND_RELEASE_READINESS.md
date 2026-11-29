# Evidence and release readiness

The report reads the plan and its optional checkpoint journal, resolves evidence paths under the project root, and summarizes task completion, blockers, and missing files.

A report of ready_for_human_release_review means every planned task has a latest completed checkpoint with one or more evidence files still present. It does not prove the contents or authenticity of those files.

## Required real-world checks

A project may also require Roblox Studio smoke tests, multiplayer sessions, published test-experience checks, live DataStore behavior, teleport/reconnect checks, platform policy review, security review, performance profiling, accessibility review, place-version confirmation, and rollback rehearsal.

Record checks as pending or not run when no compatible environment is available. A green static analyzer or unit test must not be described as Studio or live-game verification.

## Final handoff

List what changed, which tasks completed, the exact evidence paths, tests not run, known risks, unresolved blockers, recovery plan, responsible owners, and the human approvals still required.
