# Trade-mailer — Design System

A small, strict system so the dashboard reads as one deliberate product, not a loose
stack of boxes. Applied in `dashboard.py` (`_CSS`).

## Principles
1. **One accent per meaning.** Green = up / buy / profit. Red = down / sell / loss. Everything else is monochrome. No decorative colour.
2. **Density over air.** This is a data tool. Tight, consistent spacing beats generous padding.
3. **Numbers are monospaced and right-aligned** so figures line up and scan vertically.
4. **One measure.** Content is capped at a readable width; it never stretches edge-to-edge on desktop.
5. **Hairlines, not boxes-in-boxes.** Separation comes from 1px lines and a single surface, not nested cards.

## Tokens
| Group | Values |
|---|---|
| Space (8-pt) | `--s1 4` · `--s2 8` · `--s3 12` · `--s4 16` · `--s5 24` · `--s6 32` · `--s7 48` (px) |
| Radius | `--r 10px` (cards/panels), `5–6px` (chips/badges) |
| Max width | `--maxw 920px` |
| Type | xs 11 · sm 12.5 · base 14 · lg 16 · xl 19 (px); line-height 1.5 |
| Surface | bg `#0a0a0b` · surface `#141418` · line `rgba(255,255,255,.08)` |
| Text | fg `#ededef` · muted `#8a8a93` · faint `#5c5c66` |
| Semantic | green `#16c784` · red `#ea3943` |
| Mono | `ui-monospace, SF Mono, Menlo, Consolas` |

## Components
- **Header** — sticky, blurred, hairline bottom; brand dot + title + mode chip + timestamp.
- **Section heading (`h2`)** — uppercase micro-label + trailing hairline rule.
- **Trade card** — 2px side accent (green/buy / red/sell); plain lead sentence; three labelled groups **Timing / Prices / Money**; a muted "why" footer.
- **Direction chip** — `▲ UP` / `▼ DOWN` so a beginner reads intent instantly.
- **Guide / Glossary** — collapsible `<details>` so help is present but never in the way.
- **Data panel** — single surface, horizontal scroll on narrow screens; mono tabular cells.

## Responsive
Fluid down to ~320px. Cards reflow to one column; data tables scroll horizontally rather
than breaking. Type/space scale is fixed (not fluid `clamp`) to keep rhythm consistent —
only the container padding and card columns adapt.
