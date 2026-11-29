---
name: roblox-first-session-onboarding-architecture
description: Design clear, player-first Roblox first-session experiences that teach the core loop, respect player agency, and connect onboarding to measurable milestones.
---

# First-session onboarding architecture

Treat onboarding as the first playable expression of the game's promise, not a slide deck or a mandatory sequence of popups. Define the single action that makes the experience understandable and enjoyable, then design the shortest path that lets a new player perform it successfully. A strong first session lets players act early, see a meaningful result, understand what to do next, and choose whether they want more guidance.

## Start with the player's first-session outcome

Write one observable outcome in plain language: what should a new player be able to do or understand after the first few minutes? Examples include completing one safe delivery, building one useful structure, rescuing one non-player character, or finishing one short cooperative objective. Do not start by listing every feature or every button. Separate the core loop from advanced systems and defer optional depth until the player has a reason to care.

Map the first session into a small number of meaningful milestones. Prefer three to six core milestones; a longer list needs evidence that each additional milestone reduces confusion rather than adding friction. Each milestone needs a stable ID, a player-facing title, a single objective, a completion signal, and a server-owned confirmation rule. Make the next action legible in the game world so the player is not dependent on reading a large instruction panel.

## Keep onboarding short, skippable, and recoverable

Introduce controls in context, immediately before they are useful. Let players perform the action instead of only reading about it. Do not stack multiple modal dialogs, interrupt a successful action with unrelated offers, or make the player wait through unskippable explanations. Guidance may be skipped or dismissed without locking access to the core game. Offer a way to replay help from a help menu, settings page, or contextual prompt.

Persist only the state needed to resume or replay guidance. Treat the server as authoritative for completed gameplay milestones and use the existing profile/session ownership system rather than creating a second persistence layer. Saves must be idempotent, tolerant of reconnects, and safe when two servers briefly observe a transition. Never mark a tutorial milestone complete just because a client closes a prompt or sends a remote request.

## Use simple, reliable state transitions

Model onboarding state explicitly: NotStarted, InProgress, Completed, and optionally Dismissed. Define when a step becomes available, what server-verified action completes it, and what happens if the player leaves halfway through. Avoid storing transient UI objects, Instances, or localized text in durable player data. Store stable step IDs and schema versions; derive labels and presentation from authored content.

Keep tutorial presentation separate from gameplay logic. A tutorial controller may display a hint or highlight an object, but it must not own currency, inventory, quest completion, rewards, or authority. Route gameplay actions through the established server-owned systems. Validate client requests on the server; never accept a client-provided seed or step payload as proof of a reward or progression event.

## Measure only useful milestones

Select a small number of events that describe genuine progress through the core loop. Use stable, sequential onboarding funnel steps and emit each event only after the server confirms the corresponding milestone. Do not log a funnel step when the player merely sees a prompt, presses Skip, or opens a menu. Roblox's onboarding funnel API can count intermediate steps as completed when later step numbers are logged, so keep numbers contiguous and design the sequence carefully.

Avoid collecting chat text, names, free-form input, or unrelated personal data. Use broad, approved breakdown dimensions only when they answer a defined product question. Analytics is a tool for diagnosing confusing experiences, not a reason to pressure players or optimize time spent without regard to player value.

## Validate with real new players

Prepare short tasks that do not reveal the intended answer. Observe where players hesitate, misunderstand a control, miss a target, or abandon the core action. Record aggregate observations and task outcomes, not private conversations or identifying details. Include people using touch, gamepad, and keyboard/mouse when those inputs are supported. Test a small screen, reconnect, skip, replay, localization expansion, and reduced-motion settings.

The V47 manifest validator checks declared design and test-plan consistency. It does not execute Luau, inspect live UI, write player data, run Studio, or prove retention. Require Studio playtests, published-experience analytics verification, device checks, and a human review before release.

## Roblox references

- https://create.roblox.com/docs/production/game-design/onboarding
- https://create.roblox.com/docs/production/analytics/funnel-events
