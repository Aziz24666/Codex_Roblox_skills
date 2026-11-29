# V54 — Roblox Security and Trust-Boundary Audit

V54 adds a read-only heuristic scanner for Roblox Luau projects.

~~~sh
python v54/tools/security_audit.py --project-root . init
python v54/tools/security_audit.py --project-root . doctor --json
python v54/tools/security_audit.py --project-root . scan --json
~~~

The scan reports credential-like literals, dynamic code loading, numeric asset require() calls, and review points for server remotes, HTTP requests, DataStores, and client-local code. Credential-like values are redacted from findings. It never edits source or executes code.

A clean result is not a security certification. The scanner is lexical and heuristic; manually review every finding and test the actual experience. See [the V54 security audit guide](docs/ROBLOX_SECURITY_AUDIT.md).

V54 preserves the full V1–V53 toolkit and all 304 native Codex skills. It adds no duplicate skill folders and does not change the inherited registry.
