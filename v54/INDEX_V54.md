# V54 — Roblox Security and Trust-Boundary Audit

V54 adds read-only Luau source scanning focused on common trust-boundary and risky-code patterns.

## Components
- tools/security_audit.py: project-local CLI for config initialization, diagnostics, and source scanning.
- schemas/security-audit-config.schema.json: schema for project-local scan configuration.
- examples/security-audit-config.example.json: validated example configuration.
- tests/test_security_audit.py: configuration, path-safety, comment masking, redaction, and detection tests.
- tools/patch_cumulative_package.py and tools/audit_cumulative_package.py: cumulative package overlay and integrity checks.
- docs/ROBLOX_SECURITY_AUDIT.md: rule catalogue, usage, and limitations.

V54 preserves all 304 inherited native Codex skills. It adds no skill folders. The scanner is an advisory heuristic and does not prove the absence of security vulnerabilities.
