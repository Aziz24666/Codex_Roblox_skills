# Recoverable execution and checkpoints

The checkpoint journal records task status transitions against one immutable plan fingerprint. It is stored as JSON under a safe relative path and updated with a temporary file plus atomic replace.

## Suggested lifecycle

1. Validate the task plan and review its scope.
2. Record a task as in_progress.
3. Make the implementation change through the chosen coding tool or developer.
4. Collect an actual test report, diff summary, or review record in a file.
5. Record completed with a relative evidence path that exists.
6. Continue only after all dependencies are completed.

Use blocked when an essential prerequisite fails. Resume from blocked only after reviewing the reason and restoring a safe state. A checkpoint is a declaration; it does not run code, authenticate the person who wrote it, or verify that the attached evidence is genuine.

## Journal safety

Journal events contain a stable event ID, task ID, status, note, evidence paths, and UTC timestamp. Reusing an event ID with identical checkpoint data is idempotent; reusing it for different data is an error. The journal is tied to a plan fingerprint and cannot be reused with a modified plan.

Never put tokens, passwords, API keys, cookies, or private player data in notes or evidence. The tool does not perform Git operations, revert changes, launch Studio, or execute shell commands.
