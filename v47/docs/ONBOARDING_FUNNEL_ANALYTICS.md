# Onboarding funnel analytics

Roblox Creator Hub provides a dedicated onboarding funnel event API. Use it to describe genuine progress through the first-session core loop, not to count every instructional UI interaction.

## API contract

Use AnalyticsService:LogOnboardingFunnelStepEvent(player, step, stepName, customFields). The documented step range is 1–100. Keep step numbers stable and contiguous. Roblox notes that if intermediate step numbers are skipped, those intermediate steps are considered completed; therefore do not emit step 3 if the player did not complete the milestone represented by step 2.

Call the API from server code after the corresponding gameplay milestone has been verified. Do not call it from the client. Events are available in published experiences and cannot be sent from Studio. Studio can test that the server code reaches the intended call site; verify actual delivery in a published test experience and Creator Hub.

## Instrumentation pattern

1. Define a small number of milestones.
2. Give each milestone one stable step number and an interpretable name.
3. Validate the real gameplay condition on the server.
4. Record durable state idempotently where required.
5. Emit the corresponding funnel step after confirmation.
6. Make telemetry failure non-fatal to gameplay.
7. Review aggregate funnel changes with observed playtest evidence.

Do not log a tutorial step as completed because it was displayed, dismissed, or skipped. Keep help usage separate from verified core-loop progress.

## Data minimization

V47's example plan deliberately disables custom fields. Add custom breakdowns only when they answer a reviewed question and use allowed, low-cardinality values. Do not attach chat content, usernames, free text, exact location trails, or unrelated personal information. Do not build high-cardinality combinations.

## Interpretation

Funnel analytics identifies where players stop progressing; it does not explain why. Combine it with structured, privacy-conscious playtesting and release context. Compare like-for-like cohorts, avoid conclusions from tiny samples, and measure whether players understand and reach the core loop—not only session duration or spending.

## Official references

- AnalyticsService reference: https://create.roblox.com/docs/reference/engine/classes/AnalyticsService
- Funnel events: https://create.roblox.com/docs/production/analytics/funnel-events
- Onboarding design: https://create.roblox.com/docs/production/game-design/onboarding
