# First-session architecture

V47 treats the First-Time User Experience (FTUE) as a small, playable route to the core game loop. Creator Hub describes onboarding as the first few minutes in which the game introduces its interface and mechanics; Day 1 retention and onboarding goals are among the measures used to evaluate the experience.

## Define the one first-session promise

Write the primary outcome as an observable player action, not a feature list. A player should be able to answer: what is this game about, what can I do right now, and what is a satisfying next action? Choose a safe starting context, reduce initial decisions, and let the player experience the core loop before introducing optional systems.

## Recommended milestone outline

1. **Arrive:** establish a safe spawn, clear camera framing, and the first understandable objective.
2. **Act:** teach one core control just before it is needed.
3. **Succeed:** let the player complete a small but real gameplay action with clear feedback.
4. **Understand:** explain the reward or result in context.
5. **Continue:** expose the next meaningful action without forcing a purchase or long tutorial.

Most experiences should begin with fewer steps. Add milestones only when playtests show that the player needs them.

## Architecture boundaries

- **Onboarding definition:** stable step IDs, localized copy keys, input hints, completion conditions, and test expectations.
- **Tutorial coordinator:** resolves the next eligible step and reacts to gameplay signals.
- **Presentation:** contextual hints, coachmarks, prompts, and practice interactions.
- **Gameplay systems:** own the real action, reward, quest, and progression result.
- **Persistence:** records server-verified milestones through the existing profile lifecycle.
- **Analytics:** observes milestone completion without becoming a dependency for gameplay.
- **QA:** checks device behavior, skip/replay, reconnect, accessibility options, and live analytics.

Keep the coordinator small. Do not create a parallel quest engine, profile system, remote protocol, or analytics transport just for onboarding.

## State and recovery

Persist stable IDs and the data needed to resume. Reconcile state from the server after joins and reconnects. Make writes idempotent; handle duplicates, stale client UI, server shutdown, and repeated completion events. A tutorial dismissal is not the same as a gameplay milestone completion.

## Keep player choice intact

The tutorial should support skip and replay, and core play should remain accessible after help is dismissed. It is reasonable to enforce genuine gameplay prerequisites in their owning system, but do not use a tutorial overlay to create an artificial progression lock.

## Further reading

- Roblox Creator Hub: https://create.roblox.com/docs/production/game-design/onboarding
- Roblox cross-platform development: https://create.roblox.com/docs/projects/cross-platform
