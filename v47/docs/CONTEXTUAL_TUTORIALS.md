# Contextual tutorial systems

Contextual guidance appears when the player can use it. It should teach one action, accept the player's actual input device, and disappear cleanly when the target or character lifecycle changes.

## Trigger design

Use explicit trigger types such as first join, reaching a named area, unlocking a feature, seeing an eligible objective, or attempting a relevant action. Avoid proximity-only spam: add cooldowns, eligibility checks, and a clear dismissal path. Never repeatedly interrupt a player who has already dismissed a hint.

## Presentation rules

- Keep one active guidance surface per priority layer.
- Use a short title, one objective, and one matching input hint.
- Keep the actual target visible and selectable.
- Provide text or icon context in addition to color, sound, or motion.
- Adapt input hints when the preferred input changes.
- Allow skip and replay without gating the core game.
- Localize copy and test longer text and right-to-left layouts.

## Client/server split

The client owns presentation, not completion authority. A client can request an interaction, but the server validates current state, player eligibility, ownership, range, cooldown, and the underlying gameplay action. Only a server-confirmed transition may update durable onboarding state or analytics.

Treat streamed Workspace descendants as temporary. Resolve the target when showing the hint, listen for its removal, and close or replace the hint safely if it streams out. Recreate presentation when PlayerGui or the character is replaced. Disconnect stale listeners.

## Testing matrix

Test join timing, respawn, reconnect, rapid trigger entry and exit, duplicate requests, late UI initialization, streamed-out targets, high latency, input switching, focus navigation, small-screen touch targets, skip, replay, and reduced-motion settings. A static plan cannot prove the behavior of a live GUI or replicated interaction.
