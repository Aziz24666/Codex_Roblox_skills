---
name: roblox-evidence-driven-release-readiness-and-handoff
description: Assess Roblox project completion from traceable build, test, Studio, multiplayer, compatibility, security, and release evidence, then prepare a human-reviewed handoff.
---

# Evidence-driven release readiness and handoff

Release readiness is a conclusion supported by evidence, not a percentage of tasks marked complete. The goal is to show exactly what was tested, what was not tested, and who must make the final decision.

## Required evidence families

Collect, where applicable:
- Project analysis and architecture-impact map.
- Build and static validation output.
- Unit and integration test reports.
- Roblox Studio smoke tests and test-experience results.
- Multiplayer join, teleport, reconnect, and cross-place tests.
- DataStore, migration, reward idempotency, and purchase/entitlement checks.
- Security, privacy, moderation, and platform-policy review.
- Performance, memory, device, and accessibility evidence.
- Per-place deployment confirmation and rollback rehearsal.
- Operations handoff, alerts, runbooks, and escalation owner.

Every record should include the candidate version, source commit or artifact digest, environment, timestamp, executor, result, and immutable evidence reference.

## Status distinctions

Keep these states separate:
- Not run: no execution occurred.
- Pending: execution or review is still required.
- Passed: the named check ran and produced an acceptable result.
- Failed: the check ran and did not meet its acceptance criteria.
- Blocked: a prerequisite or environment prevented execution.
- Not applicable: a human explains why a check does not apply.

A static source scan is not a Studio test. A unit-test pass is not multiplayer validation. A successful place upload request is not proof that the place is live. A boolean in a JSON file is not authenticated human approval.

## Readiness decision

Block readiness on unresolved critical defects, missing required evidence, invalid task dependencies, unsafe migrations, missing place confirmations, unowned incidents, or absent human approvals.

When evidence is incomplete, report the exact missing category and next action. Never manufacture a green status to make a release appear ready.

## Human handoff

Provide:
- Change summary and impacted systems.
- Completed tasks with evidence paths.
- Pending and blocked tasks with owners.
- Known risks and accepted limitations.
- Test environments, results, and failed/retried checks.
- Recovery and rollback instructions.
- Required product, engineering, and operations approvals.

The final production go/no-go belongs to the responsible humans through their authorized process.

## V50 report boundary

The project.py report command summarizes plan validation and checkpoint journal declarations. ready_for_human_release_review means every planned task is recorded completed with evidence paths that exist locally. It does not authenticate evidence, run Roblox Studio, validate live services, publish the game, or approve production release.
