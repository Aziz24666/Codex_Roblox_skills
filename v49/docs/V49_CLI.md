# V49 CLI

Use Python 3.10 or later from the repository or extracted package root.

- Doctor: python v49/tools/v49.py doctor --root .
- Validate: python v49/tools/v49.py validate --root . --plan v49/examples/release-plan.example.json
- Audit: python v49/tools/v49.py audit --root . --plan v49/examples/release-plan.example.json --output v49/reports/release-audit.json
- Fingerprint: python v49/tools/v49.py fingerprint --root . --plan v49/examples/release-plan.example.json
- Compare: python v49/tools/v49.py compare --root . --baseline v49/examples/release-plan.example.json --candidate v49/examples/release-plan.example.json --output v49/reports/release-diff.json

## Commands

- doctor checks the V49 file layout and version marker.
- validate checks semantic versions, place IDs and dependencies, data/config compatibility declarations, rollout gates, rollback alignment, evidence categories, credentials, and path safety.
- audit writes a machine-readable report with pending/failed evidence and external-verification flags.
- fingerprint creates a canonical SHA-256 of the release design; evidence state and approvals are excluded.
- compare lists changed design fields and flags compatibility review when place, data, config, rollout, or rollback fields change.

## Status values

- blocked: invalid plan, failed evidence, or failed rollback rehearsal.
- awaiting_evidence: evidence or rollback rehearsal is pending.
- awaiting_human_approval: evidence declarations pass but required owner approvals are absent.
- ready_for_release_gate_review: all declared evidence and approvals are present. This does not authenticate approvers or prove deployment success.

The CLI is offline. It does not publish places, call Roblox APIs, run Studio tests, route players, authenticate approvals, or execute rollback.
