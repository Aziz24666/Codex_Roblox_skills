---
name: roblox-task-decomposition-and-skill-routing
description: Decompose Roblox game-development requests into dependency-aware implementation tasks and route each task to relevant installed Codex skills.
---

# Task decomposition and skill routing

Convert a requested outcome into a sequence of small, testable tasks tied to the project that was actually inspected. Use the cumulative toolkit as a coordinated library, not a pile of unrelated prompt files.

## Define the requested outcome

Capture:
- User-visible behavior and acceptance criteria.
- Server/client ownership and relevant data contracts.
- Existing systems to reuse.
- Out-of-scope changes and prohibited side effects.
- Platform/device requirements.
- Tests and release evidence needed to accept the work.

Ask for a missing essential constraint rather than silently inventing a game rule. Keep assumptions visible in the plan.

## Build a dependency graph

Use stable task IDs and a directed acyclic graph. A typical sequence is reconnaissance, design, implementation, verification, and handoff. Break implementation into vertical slices when several independent services are involved.

Each task needs:
- A single outcome and bounded scope.
- Required upstream tasks.
- Affected project areas and interfaces.
- Relevant installed skills and why they apply.
- Acceptance checks and expected evidence.
- A status and human-review requirement.

Reject duplicate IDs, missing dependencies, cycles, unknown skill references, and tasks that can overwrite unrelated data.

## Route to skills

Route from the request and inspected architecture. Prefer the narrowest useful skills, then add cross-cutting skills for security, persistence, performance, accessibility, testing, and release. Confirm that selected skill files are actually installed in the target Codex environment.

The V50 CLI uses deterministic keyword matching as a transparent starter router. Its suggestions are not semantic proof, and keyword matches may be incomplete. The developer or user must confirm the selected skills and scope. Do not label a deterministic heuristic as an autonomous AI decision.

## Plan quality

A useful plan has a small number of meaningful tasks, explicit prerequisites, verifiable outputs, and clear stop conditions. Avoid creating dozens of empty microtasks or one enormous implement-everything task.

Do not use task ordering to imply that external services have been checked. The plan is a proposal until a human accepts it.

## Change-impact rules

For each affected system, identify callers, data owners, remote contracts, migration dependencies, user-facing surfaces, tests, and release gates. Include adjacent systems only when evidence shows they are affected.

## Output

Produce a machine-readable task graph and a human-readable summary. Keep the original request, routing categories, selected skills, plan fingerprint, assumptions, and unresolved questions together so later execution can be resumed against the same plan.
