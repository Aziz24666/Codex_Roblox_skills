# Task decomposition and skill routing

The planner turns one feature request into a five-stage task graph: reconnaissance, decomposition, implementation, verification, and handoff. Dependencies form a strict chain in the example so work cannot be marked complete out of order.

Skill routing combines request keywords with installed skill directory names. This deliberately transparent router is not a semantic model; inspect and adjust its suggestions before implementation. A routed skill must exist under .agents/skills or the V50 source skill directory.

## Acceptance criteria

A plan is usable when each task has a stable unique ID, clear objective, prerequisite list, affected areas, relevant skills, verification steps, and human-review requirement. The validator rejects missing dependencies, cycles, duplicate task IDs, unavailable skills, unsafe execution-policy flags, and secret-bearing fields.

The plan generator does not edit the project and does not decide that a design is correct. A human confirms gameplay rules, scope, APIs, and acceptance criteria.
