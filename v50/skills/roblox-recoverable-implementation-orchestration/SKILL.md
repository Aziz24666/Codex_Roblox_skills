---
name: roblox-recoverable-implementation-orchestration
description: Coordinate bounded Roblox implementation steps with explicit checkpoints, safe file boundaries, dependency gates, resumable state, and human-controlled recovery.
---

# Recoverable implementation orchestration

Treat implementation as a sequence of recoverable changes. A task is not complete because an agent said it finished; record what changed, how it was tested, and how to resume safely.

## Before changing files

- Confirm the accepted task plan and exact project root.
- Recheck the current branch, working tree, existing edits, generated files, and user-owned content.
- Identify files allowed to change and files that must not be touched.
- Record the current state and an initial checkpoint.
- Define the smallest change that can be reviewed and verified independently.

Never overwrite uncommitted user work, delete assets without approval, or copy secrets into test evidence.

## Implement in bounded slices

For each slice:
1. Read the relevant code and adjacent tests.
2. Make one cohesive change with a clear owner and interface.
3. Keep server authority, data ownership, and client trust boundaries explicit.
4. Run the narrowest applicable checks.
5. Record changed files, test commands, output paths, and unresolved failures.
6. Save a checkpoint before moving to the next dependent task.

Prefer idempotent operations and stable task/event identifiers. A retry must not duplicate currency, rewards, purchases, inventory grants, quest progress, or player-data migrations.

## Resume safely

On interruption, load the exact plan and checkpoint journal. Verify the plan fingerprint, inspect the working tree, compare recorded changed files with actual files, and rerun the last relevant tests before continuing.

Never infer that a task completed just because an in_progress checkpoint exists. A completed checkpoint must point to real evidence. If the evidence is missing, stale, or belongs to another plan, stop and repair the record rather than advancing.

Use safe relative paths and keep checkpoint writes atomic. Do not store access tokens, API keys, passwords, cookies, or private player data in the journal.

## Failure and recovery

Mark a task blocked when prerequisites fail or required evidence cannot be collected. Record the reason and the next safe action. Resume only after the blocker has an owner and the prerequisite passes.

Do not automatically revert arbitrary file changes or player data. Recovery depends on the type of change: restore a reviewed source checkpoint, apply a forward fix, rerun a migration safely, or request human intervention. Keep a human decision point for destructive changes.

## V50 tool boundaries

The V50 checkpoint command records a task status and references evidence files; it does not execute code, make file changes, create Git commits, or prove that attached evidence is truthful. The CLI is an orchestration ledger, not a sandbox, build runner, or autonomous coding agent.
