# ADCS CubeSat HUD

Operate-mode instrument overlay on a dark space viewport. Classroom projector, 5–15 m. The 3D scene is the product; chrome is an instrument, not a dashboard.

## Users

A lecturer and students watching a CubeSat 2U ADCS demo. They need to read **mode**, **|ω|**, and **sun error** from across a room, then apply a disturbance and see the wheels respond.

## Principles

- Dark because the use scene is space on a projector, not because “tech UI is dark.”
- One primary read: the mode chip. Two teaching numbers: |ω| and sun error.
- Eclipse is a status pill, not a third hero. The 2-minute lesson is one cue card.
- Accent is solar-cell gold from the +Z face, not cyan-on-black HUD cliché.
- Portuguese leads; English appears on the mode chip and the key legend, not on every label.
- Density is earned. Duplicate bilingual captions, kickers, and nested cards do not.

## Color

| token | value | use |
|---|---|---|
| ink | `#f4f6f8` | primary text |
| muted | `#c8ced8` | labels, meta (≥4.5:1 on panel) |
| panel | `#12151c` / `rgba(18,21,28,0.92)` | HUD / controls |
| line | `rgba(244,246,248,0.12)` | hairline seams |
| gold | `#e8b84a` | accent, focus, sun |
| go | `#5dcea0` | healthy / sun-point |
| warn | `#f0a202` | disturbance |
| bad | `#e85d4c` | RW saturation |
| track | `#1c222c` | gauge well |
| btn | `#1a2030` | control face |
| axis-x | `#e85d4c` | body X (matches scene) |
| axis-y | `#5dcea0` | body Y |
| axis-z | `#7eb6e8` | body Z |

## Typography

Barlow (signage, projector) for chrome. IBM Plex Mono for measurements, keys, and uppercase labels.

| role | face | size | weight | tracking |
|---|---|---|---|---|
| label | IBM Plex Mono | 13px | 500 | 0.12em |
| body / button | Barlow | 14px | 600 | 0 |
| data / product title | IBM Plex Mono / Barlow | 16px | 500–600 | 0.04em on title |
| mode | Barlow | 20px | 700 | 0.04em |
| hero | IBM Plex Mono | 32px | 500 | 0 |

Functional floor: 13px. Tabular numerals on all telemetry.

## Shape

- 4px controls
- 8px panels
- 999px status pills

No 14px+ card radii. No nested cards. No kicker above the title.

## Spacing

4 / 8 / 12 / 16 / 24 / 32. Tight inside a group, generous between groups. More space above a heading than below it.

## Motion

150–200 ms opacity/border on control state. No pulse, no scanline, no entrance choreography.
