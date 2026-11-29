---
name: roblox-accessible-cross-device-onboarding
description: Make Roblox onboarding understandable and usable across touch, gamepad, and keyboard/mouse with accessible guidance, responsive presentation, and player control.
---

# Accessible cross-device onboarding

Design the first session for the full range of devices your experience supports. Roblox players may start on a phone or tablet and later return with a controller or keyboard/mouse. The core action should remain the same while its input hint, layout, focus behavior, and interaction target adapt to the current device.

## Build around actions, not hardware

Define gameplay actions such as Move, Interact, Confirm, Cancel, or Open Inventory. Map those actions to each supported input using Roblox's Input Action System where appropriate. Keep tutorial content tied to the action ID, not a hard-coded key string. Resolve and re-check the player's preferred input when showing hints. If the preferred input changes, update the prompt without resetting legitimate progress.

For touch, ensure the prompt does not overlap movement or action controls and that targets are large enough to tap reliably. For gamepad, preserve a visible focus indicator and an understandable navigation order. For keyboard/mouse, show concise key or pointer guidance and avoid requiring precise cursor movements for every onboarding milestone. Test orientation changes, safe-area insets, text wrapping, and small displays.

## Make information perceivable in more than one way

Do not make color, sound, or animation the only carrier of important guidance. Pair color with labels, icons, shapes, or text. Provide captions or text equivalents for spoken tutorial instructions. Keep interaction feedback understandable when audio is muted. Use brief motion, avoid unnecessary screen shake or flashing, and provide a reduced-motion choice for nonessential effects. Offer a text-size option when the UI layout can support it.

Use readable contrast, clear labels, stable placement, and simple language. Avoid dense multi-paragraph instructions during active play. Give players time to read without forcing them to stop playing for long periods. Avoid rapidly moving targets and information that depends on subtle animation timing. Use a consistent hierarchy for objective, action hint, and completion feedback.

## Preserve choice and continuity

Let players skip tutorial guidance, continue playing, and replay help later. Do not hide core controls behind an unskippable sequence. Keep the distinction between skipped guidance and completed gameplay objectives. Persist only stable milestone IDs and necessary settings through the server-owned player profile. A returning player should not be forced through first-time help again unless they explicitly choose replay.

Localize player-facing strings and test expansion for longer languages and right-to-left layouts when supported. Never build layout assumptions around English-only text or one screen aspect ratio. Test font scaling, focus order, touch targets, gamepad navigation, captions, reduced motion, and input switching.

## Avoid overstating platform support

The Input Action System and preferred-input guidance support cross-platform action design, but they do not automatically make a custom UI accessible. Treat captions, reduced motion, text-size controls, focus visibility, and non-color cues as design and implementation requirements to verify in your own UI. Do not claim that the game supports a particular assistive technology until it has been tested.

## Review before release

Run moderated or observed first-session tasks with new players on each supported input family. Ask players to complete tasks without coaching; observe rather than assume. Include reconnect, skip, replay, localization, smaller screens, muted audio, and reduced-motion scenarios. Keep notes aggregate and avoid recording private voice/chat content or unnecessary identifiers.

## Roblox references

- https://create.roblox.com/docs/input
- https://create.roblox.com/docs/input/gamepad
- https://create.roblox.com/docs/projects/cross-platform
- https://create.roblox.com/docs/production/game-design/onboarding
