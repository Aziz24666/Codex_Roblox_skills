# V54 — Roblox Security and Trust-Boundary Audit

V54 adds a read-only, project-aware heuristic scanner for Roblox Luau source. It complements V28's server-authority guidance, V52's Studio workflow, and V53's analyzer/lint/build pipeline. It does not modify source, execute project code, access Roblox services, or prove that an experience is secure.

## Quick start

From the game project's root, initialize and inspect the local configuration:

~~~sh
python <toolkit-root>/v54/tools/security_audit.py --project-root . init
python <toolkit-root>/v54/tools/security_audit.py --project-root . doctor --json
~~~

Run a scan and inspect its structured report:

~~~sh
python <toolkit-root>/v54/tools/security_audit.py --project-root . scan
python <toolkit-root>/v54/tools/security_audit.py --project-root . scan --json
~~~

Run with strict exit behavior for CI or a release checklist:

~~~sh
python <toolkit-root>/v54/tools/security_audit.py --project-root . scan --json --strict
~~~

The tool creates .roblox-codex/security-audit.json without overwriting an existing file. Review source_paths, exclude_patterns, max_file_bytes, and disabled_rules before relying on the output.

## Rule catalogue

| Rule | Severity | What is reported |
|---|---|---|
| SEC001 | Critical | A credential-like variable assigned a non-placeholder string literal |
| EXEC001 | Critical | A call to loadstring |
| EXEC002 | High | A require() call with a literal numeric asset ID |
| EXEC003 | Review | Use of getfenv or setfenv |
| NET001 | Review | A server OnServerEvent or OnServerInvoke entry point |
| NET002 | Review | HttpService GET, POST, or request calls |
| DATA001 | Review | Common DataStore read/write/remove calls |
| CLIENT001 | Info | Use of LocalPlayer / client-local context |

SCAN001 and SCAN002 are scan-integrity findings: a source file exceeded the size limit or could not be read/decoded. Such a file was not scanned and must not be treated as clean.

### Interpretation

- **Critical / high:** inspect immediately. A credential-like string should be treated as exposed until proven to be a harmless placeholder. Rotate real credentials; deleting the line from a later commit does not invalidate an exposed key.
- **Review:** the scanner found a trust boundary or sensitive API use. This is an inventory and manual-review prompt, not a claim that the code is vulnerable.
- **Info:** context worth checking during architecture review, not a failure.
- **Passed:** no critical/high/review matches were found in the files that were actually scanned. It does not mean no vulnerability exists.

For OnServerEvent and OnServerInvoke, verify server-side type checks, ownership/permission checks, state transitions, numeric bounds, rate limits, and server-calculated outcomes. Client arguments are untrusted. A legitimate remote handler may still be reported.

For HTTP usage, review destinations, disclosure, response validation, credentials, and retry behavior. For DataStores, review protected calls, retries/backoff, session ownership, schema migration, idempotency, and recovery. The scanner cannot infer whether those protections are correct from a matching line.

## Scope and safety

- Scans .lua and .luau files under configured project-relative source paths.
- Ignores common generated/vendor/build folders and configured exclusion patterns.
- Rejects absolute paths, parent traversal, and symlink entries.
- Masks Lua comments before matching. Executable-pattern checks also mask quoted and long-bracket strings to reduce false positives.
- Limits individual source files to 1 MiB by default; the configurable maximum is 8 MiB.
- Sorts findings deterministically and includes path, line, rule, confidence, recommendation, and a bounded source excerpt.
- Redacts values matched by SEC001 before printing or serializing any source excerpt.
- Does not run shell commands, network requests, Studio sessions, Luau code, or external modules.
- Does not write project files during doctor or scan.

The scanner is heuristic text analysis, not a Luau parser, semantic analyzer, dependency provenance service, secret-management system, or exploit detector. It may miss obfuscated or indirect behavior and may produce false positives. Review the source and runtime context. Absence of a finding is not evidence of safety.

## CI behavior

scan returns:
- 0 for a pass or ordinary manual-review findings;
- 1 for critical/high findings, or for review findings when --strict is used;
- 2 for blocked configuration/source discovery or an unsafe path.

For a safe release workflow, run V54 alongside V53 analysis/lint/format/build checks and the approved V52 Studio tests. Do not publish an experience solely because this static scan passed.
