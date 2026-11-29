# Accessible cross-device onboarding

Roblox supports touch, keyboard/mouse, gamepad, and VR input. V47's manifest focuses on touch, gamepad, and keyboard/mouse as common onboarding pathways; projects should add further support deliberately rather than assuming it is automatic.

## Action-first mapping

Define actions such as Move, Interact, Confirm, Cancel, and OpenMenu. Use the Input Action System where appropriate to map each action across hardware inputs. Keep tutorial references tied to action IDs. Detect the preferred input and update hints when a player switches devices.

## Adapt presentation

- **Touch:** avoid overlap with movement controls, use reliable tap targets, and test portrait/landscape and safe areas.
- **Gamepad:** show focus clearly, maintain predictable navigation order, and ensure every action can be reached without a pointer.
- **Keyboard/mouse:** show concise key or pointer hints and avoid relying on tiny click targets.
- **All platforms:** use readable text, stable hierarchy, text equivalents for spoken instructions, and signals that do not depend on color alone.

## Sensory and layout choices

Offer reduced motion for nonessential effects and adjustable text size when the layout supports it. Important guidance should remain understandable with audio muted. Avoid excessive motion, flashing, long text blocks, and timing-based instructions that punish slower readers. Test larger text, longer translations, and right-to-left languages where supported.

These are implementation requirements, not automatic Roblox platform capabilities. Do not claim assistive-technology compatibility without testing the actual UI.

## References

- Input: https://create.roblox.com/docs/input
- Gamepad input: https://create.roblox.com/docs/input/gamepad
- Cross-platform development: https://create.roblox.com/docs/projects/cross-platform
