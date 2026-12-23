# ApexFlow UI Theme

`theme/` is the single source of truth for the ApexFlow visual language. Both the
production UI and the preview sheets in `theme/preview/` are generated from these
files, so the app and the brand assets never drift apart.

## Folder contents

| Path | Purpose |
| --- | --- |
| `tokens.css` | CSS custom properties for light and dark mode (RGB triples, gradients, radii, shadows, fonts). Imported by `frontend/src/index.css` via `@import '../../theme/tokens.css'`. |
| `tailwind.config.js` | Tailwind theme extension. Every `af-*` colour reads an RGB token, so utilities adapt automatically when `.dark` is on `<html>`. Imported by `frontend/tailwind.config.js`. |
| `preview.html` | Self-contained showcase page (no build step). Open directly in a browser; add `?mode=dark` for dark mode. |
| `preview/apexflow-theme-light.png` | Rendered light-mode theme sheet (1440 × 1780). |
| `preview/apexflow-theme-dark.png` | Rendered dark-mode theme sheet (1440 × 1780). |
| `logo/` | Source SVG brand assets (see [Logo system](#logo-system)). |

## Brand direction

- **Personality:** focused, technical, calm confidence — built for engineering,
  IT and QA teams who live in their tracker all day.
- **Signature:** a geometric **“A” apex** with a **flow wave** beneath it on a
  rounded indigo → cyan gradient tile. The gradient is the only saturated brand
  element; everything else is neutral so tickets, statuses and data stay legible.
- **Surfaces:** cool off-white (`#f5f7fb`) in light mode, deep navy (`#070b16`)
  in dark mode. Borders are low-contrast and cards rely on soft, layered shadows.
- **Density:** generous page padding, 14–24 px radii on interactive and container
  elements, compact 11–12 px metadata, and tight display tracking for headings.

## Design tokens

All colours are stored as space-separated RGB triples (`--af-<name>-rgb`) so
Tailwind can apply opacity modifiers (`bg-af-primary/10`).

| Token | Light | Dark | Notes |
| --- | --- | --- | --- |
| `--af-primary-rgb` | `79 70 229` `#4f46e5` | `129 140 248` `#818cf8` | Primary actions, links, active nav |
| `--af-primary-strong-rgb` | `67 56 202` | `99 102 241` | Button hover |
| `--af-on-primary-rgb` | `255 255 255` | `8 15 30` | Text on primary (stays high-contrast in both modes) |
| `--af-accent-rgb` | `6 182 212` | `34 211 238` | Cyan accent |
| `--af-grad-from-rgb` / `--af-grad-to-rgb` | `99 102 241` → `6 182 212` | `129 140 248` → `34 211 238` | Brand gradient |
| `--af-bg-rgb` | `245 247 251` | `7 11 22` | Page background |
| `--af-surface-rgb` | `255 255 255` | `15 23 42` | Cards, inputs, sidebar |
| `--af-surface-2-rgb` | `241 245 249` | `22 31 52` | Subtle panels, hover fills |
| `--af-ink-rgb` | `11 18 32` | `241 245 249` | Headings and primary text |
| `--af-body-rgb` | `71 85 105` | `203 213 225` | Body copy |
| `--af-muted-rgb` | `100 116 139` | `148 163 184` | Metadata and helper text |
| `--af-border-rgb` | `226 232 240` | `30 41 59` | Default borders |
| `--af-border-strong-rgb` | `203 213 225` | `51 65 85` | Input borders, dividers |
| `--af-success-rgb` | `16 185 129` | `52 211 153` | Done, positive deltas |
| `--af-warning-rgb` | `245 158 11` | `251 191 36` | Testing, medium attention |
| `--af-danger-rgb` | `239 68 68` | `248 113 113` | Bugs, destructive actions |
| `--af-info-rgb` | `59 130 246` | `96 165 250` | Informational highlights |

Composite tokens: `--af-grad` (135° indigo → cyan), `--af-grad-soft`, `--af-glow`,
`--af-shadow-sm/md/lg`, `--af-nav-bg`, `--af-input-bg`, `--af-ring`,
`--af-font-sans` (Inter), `--af-font-mono` (JetBrains Mono).

### Radius scale

| Tailwind | Value | Typical use |
| --- | --- | --- |
| `rounded-sm` | 6 px | Tiny chips |
| `rounded-md` | 8 px | Badges, type tags |
| `rounded-lg` | 12 px | Menu items, compact selects |
| `rounded-xl` | 14 px | Buttons, inputs, kanban cards |
| `rounded-2xl` | 18 px | Cards, panels, modals |
| `rounded-3xl` | 24 px | Hero surfaces, auth showcase |

### Elevation

- `shadow-af-sm` — resting cards.
- `shadow-af-md` — hovered cards, dropdowns.
- `shadow-af-lg` — hero product mock-up, dialogs.
- `shadow-af-glow` — highlighted pricing card / primary graphic accent.

### Typography

- **Inter** (300–900) for all UI and display text. Headings use
  `letter-spacing: -0.025em` to `-0.035em`.
- **JetBrains Mono** (400–600) for ticket IDs (`#204`), project keys (`CORE`),
  code and numeric metadata.
- Scale in practice: hero `text-4xl → text-6xl`, page titles `text-2xl`/`text-3xl`,
  section titles `text-3xl → text-5xl`, card titles `text-base`–`text-lg`,
  body `text-sm`/`text-base`, metadata `text-[11px]`/`text-xs`.

## Tailwind utilities

`frontend/tailwind.config.js` sets `darkMode: 'class'`, spreads the theme from
`theme/tailwind.config.js`, and adds content globs. Available helpers:

- Colours: `bg-af-bg`, `bg-af-surface`, `bg-af-surface-2`, `text-af-ink`,
  `text-af-body`, `text-af-muted`, `border-af-border`, `border-af-border-strong`,
  `bg-af-primary`, `text-af-primary`, `bg-af-primary-strong`, `text-af-on-primary`,
  `bg-af-accent`, `bg-af-grad`, `bg-af-grad-soft`, `bg/text/border-af-success`,
  `-warning`, `-danger`, `-info` — all support `/opacity` modifiers.
- Shadows: `shadow-af-sm`, `shadow-af-md`, `shadow-af-lg`, `shadow-af-glow`.
- Fonts: `font-sans` (Inter), `font-mono` (JetBrains Mono).
- Animations: `animate-af-fade-in`, `animate-af-blob`, `animate-af-float`.

## Component classes (`frontend/src/index.css`)

| Class | Description |
| --- | --- |
| `.btn-primary` | Gradient-free solid primary button with lift + glow on hover. |
| `.btn-outline` | Surface button with strong border and soft hover fill. |
| `.btn-ghost` | Borderless text button for low-emphasis actions. |
| `.card` | Rounded surface container with border and `shadow-af-sm`. |
| `.feature-card` | Card that lifts on hover with primary-tinted border. |
| `.section-title` / `.section-subtitle` | Marketing typography scale. |
| `.eyebrow` | Uppercase pill label with primary tint. |
| `.input` / `.label` | Form control with 4 px primary focus ring. |
| `.text-gradient` | Indigo → cyan clipped text. |
| `.icon-tile` | 44 px rounded icon container. |
| `.toggle-checkbox` + `.toggle-block` | Accessible pill toggle (see markup below). |
| `.bg-grid`, `.animate-fade-in`, `.animate-slide-up`, `.animate-blob`, `.animate-float`, `.hide-scrollbar` | Decorative/utility helpers. |

Toggle markup (Settings → Notifications):

```html
<span class="relative inline-flex h-6 w-11 shrink-0 items-center">
  <input id="notify-assigned" type="checkbox" class="toggle-checkbox" />
  <span class="toggle-block" aria-hidden="true"></span>
</span>
```

The checked state is driven purely by CSS (`.toggle-checkbox:checked` and
`:checked + .toggle-block`), so it works with controlled React checkboxes.

## Theme switching

- Preference is stored in `localStorage` under `apexflow_theme` with values
  `light`, `dark` or `system` (default).
- A tiny inline script in `frontend/index.html` applies the resolved theme before
  first paint, preventing a flash of the wrong theme.
- `ThemeProvider` (`frontend/src/context/ThemeContext.tsx`) toggles `dark` on
  `<html>`, sets `data-theme`, `color-scheme`, and listens to
  `prefers-color-scheme` changes while in `system` mode.
- `ThemeToggle` is available in the marketing navbar, auth pages, app sidebar and
  mobile top bar. Settings → Appearance exposes the full three-way choice.
- Users can preview the palette in Settings → Appearance.

## Logo system

| File | Size | Use |
| --- | --- | --- |
| `logo/apex-flow-icon.svg` | 64 × 64 | App mark, favicon source, auth/CTA tiles. |
| `logo/apex-flow-logo-light.svg` | 340 × 64 | Full wordmark for light surfaces. |
| `logo/apex-flow-logo-dark.svg` | 340 × 64 | Full wordmark for dark surfaces. |
| `logo/apex-flow-logo.svg` | 340 × 64 | Convenience alias of the light wordmark. |
| `logo/favicon.svg` | 64 × 64 | Simplified favicon without sparkle/gradient overlay. |

Copies served by the frontend live in `frontend/public/logos/`
(`apex-flow-icon.svg`, `apex-flow-logo-light.svg`, `apex-flow-logo-dark.svg`,
`apex-flow-logo.svg`, `favicon.svg`) and `frontend/public/favicon.svg`.
The in-app `Logo` / `LogoMark` React components redraw the same geometry with
unique gradient IDs (`useId`), so multiple logos can appear on one page safely.
Every `Logo` includes an `sr-only` “ApexFlow” label for screen readers.

## Viewing and regenerating previews

Open `theme/preview.html` in any browser, or append `?mode=dark`.

Headless Chrome/Edge render (run from the repository root):

```bash
chrome --headless=new --disable-gpu --hide-scrollbars \
  --virtual-time-budget=4000 --window-size=1440,1780 \
  --screenshot=theme/preview/apexflow-theme-light.png \
  "file:///$(pwd)/theme/preview.html?mode=light"

chrome --headless=new --disable-gpu --hide-scrollbars \
  --virtual-time-budget=4000 --window-size=1440,1780 \
  --screenshot=theme/preview/apexflow-theme-dark.png \
  "file:///$(pwd)/theme/preview.html?mode=dark"
```

On Windows, use `file:///E:/ApexFlow/theme/preview.html?mode=dark` and
`C:\Program Files\Google\Chrome\Application\chrome.exe`.
