---
name: roblox-release-evidence-and-operational-handoff
description: Produce traceable Roblox release evidence, operational ownership, monitoring handoff, and truthful go/no-go records across build, Studio, compatibility, and rollback checks.
---

# Release evidence and operational handoff

A release record should let someone who did not build the game understand what was shipped, what was tested, what remains uncertain, who owns operations, and how to recover. Do not replace evidence with a checklist marked complete.

## Release evidence manifest

Tie every evidence item to candidate version, source commit, build identifier, artifact digest, environment, timestamp, executor, and result. Keep the raw report or an immutable reference. Evidence must be specific enough to reproduce the check.

Minimum categories:
- Build and artifact integrity.
- Automated unit, integration, and regression tests.
- Roblox Studio smoke tests and published test-experience checks.
- Multiplayer join, teleport, reconnect, and cross-place flows.
- Place ID, revision, publish-operation, and dependency verification.
- Data and configuration compatibility, including old/new version combinations.
- Security and secret-handling review.
- Rollback rehearsal and recovery timing.
- Operations handoff, alert ownership, and escalation path.

Do not accept a green summary without a run identifier, log, artifact, or human review reference. Mark unavailable checks pending or not run; never convert missing evidence into a pass.

## Deployment evidence

For each Assets API place publish, preserve Place ID and artifact hash, returned Operation ID, terminal operation result, revision ID, published flag, and timestamp. An operation still processing is not a successful release. Record errors without copying authorization headers or secrets.

For Studio-managed publishing, capture place identity, published version from version history, operator, timestamp, and human confirmation. For config changes, capture config version and deployment strategy, then verify resulting values from the authorized environment.

## Operations handoff

Identify release owner, operations owner, escalation channel, dashboards, alert thresholds, rollback runbook, previous known-good artifacts, affected places, data compatibility window, and player-facing communication owner. State the monitoring period and conditions that end elevated monitoring.

Include change summary, known limitations, pending follow-ups, and deliberate risk acceptance. Do not label a release production-ready when Studio tests, place revisions, compatibility checks, or approvals are missing.

## Privacy and credentials

Store machine credentials in protected CI or secret-management facilities. Limit permissions to the target experience and required operations. Do not attach API keys, session cookies, player identifiers, chat logs, or unrelated personal data to evidence. Prefer aggregate operational metrics and redact incident samples.

## Evidence quality rules

- A test names the test, environment, version, executor, and outcome.
- Artifact references are immutable or content-addressed where practical.
- Every required place has distinct publish confirmation.
- Pending, failed, skipped, and not-applicable are separate states.
- Every exception has an owner and review date.
- A boolean approval in JSON is a declaration, not authenticated approval.

## Official references

- https://create.roblox.com/docs/cloud/guides/usage-place-publishing
- https://create.roblox.com/docs/projects/version-history
- https://create.roblox.com/docs/cloud/auth/api-keys
