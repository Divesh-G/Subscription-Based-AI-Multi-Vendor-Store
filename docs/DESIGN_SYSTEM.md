# Design system: "Atelier"

Editorial, calm, premium marketplace for Nepal. Warm ivory ground, forest ink, one terracotta accent. Looks like a printed catalogue, not a SaaS template.

## Tokens (also in design/tokens.css and design/tailwind.config.js)
| Token | Value | Use |
|---|---|---|
| forest | #20251F | text, dark sections, primary buttons |
| moss | #2E382F | dark surface variant |
| ivory | #F4F1E9 | page background |
| terra | #AE563C | actions and one-word emphasis only (darkened from #B65E43 for white-text contrast) |
| terra-lt | #E59B80 | accent on dark |
| sand | #B6A58A | muted accents, borders on warm |
| sand-lt | #E6DFCE | selected rows, tags |
| white | #FFFFFF | cards, inputs |
| line | #D8D1C0 | hairlines |
| mute | #656759 | secondary text |
Status: green #2d5a3d, amber #8a5a14, red #a3342a (text on tinted background).

## Type
Display: Instrument Serif (headings, big numbers, wordmark; italic for one emphasised word). UI and body: Manrope 400 to 800. Nepali labels: Noto Sans Devanagari. Eyebrows: 11 to 12 px, 800, uppercase, letter-spacing .14em. Body 15 to 16 px.

## Rules
- Corners 0 to 4 px. Almost no shadows. No gradients on surfaces. No glassmorphism.
- Terracotta is for buttons and a single italic word per heading. Never as large fills except the Plus/vendor call-outs.
- Structure with hairline rules and spacing, not boxed cards, except forms and summary panels.
- Each page section has its own composition (hero offset, mosaic, staggered rail, ruled rows, ranked list). Do not repeat three equal cards in a row.
- Product rail: 4 columns, every second card offset down 56 px.
- Photos: 4:5 portrait for products, real photography. The prototype uses tonal two-plane placeholders with a caption saying which shot is needed; replace with real `<img>`, keep the aspect ratio.
- Trust Score shown as a small bordered number badge with band colour (green 80+, amber 60 to 79, red below 60).
- Focus rings visible (2 px forest, 2 px offset). Minimum 44 px touch targets on mobile. Contrast AA.

## Components (build once, reuse)
Header (announcement bar, logo, search, wishlist, account, bag, Sell on SBMVS, category nav), Footer (big wordmark), Button (solid, ghost, dark, sm, full), Link, Badge, ProductCard (+wishlist, quick add), TrustBadge, StatusChip (g, a, r, n, t), Field/Input/Select/Textarea, Segmented control, Chip, Stepper, Tabs, DataTable, StatStrip, ScoreBar, Breadcrumb, Note (info strip), DropZone, DashShell (left nav for vendor and admin), PlanOption (radio row), FAQ accordion, Pagination.

## Responsive
Breakpoints 1100 px and 720 px. Rail collapses to 2 columns then horizontal scroll; dashboards stack the left nav on top.

## Wireframe mode
The prototype toggles `body.wf` to grey tokens, crossed photo boxes and a sans heading font. Use it to review structure with the supervisor.
