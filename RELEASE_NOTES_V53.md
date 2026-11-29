# V53.0.0 — Luau Engineering and Build Automation

## Added
- Project-aware CLI for Luau analysis, Selene linting, StyLua formatting checks, and Rojo builds.
- Project-local configuration and JSON schema.
- Project-root path validation, traversal protection, and symlink boundaries.
- Subprocess execution with argument arrays, shell execution disabled, and bounded timeouts.
- Explicit formatting write and build overwrite switches.
- Machine-readable reports with passed, failed, blocked, and timeout states.
- Rojo artifact verification and cross-platform unit tests.
- Cumulative V1–V53 package patching, skill-registry preservation, archive parity, and checksum gates.

## Compatibility
Preserves V1–V52 and all 304 native Codex skills. No duplicate skill folders are introduced and the inherited registry is unchanged.

## Verification boundary
The CI workflow tests orchestration with deterministic fake executables. Actual Luau analysis, linting, formatting, and Rojo builds must be run locally with the binaries installed for the user's project. A successful Rojo build is not a Studio playtest, runtime proof, or production publish.
