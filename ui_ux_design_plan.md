# 💎 WealthGraph: UI/UX Design Guide v2

> **Design Direction:** "Obsidian Finance" — a high-density financial dashboard with dual light/dark theme support, glassmorphism overlays, distinct desktop and mobile layouts. The dark mode delivers a premium charcoal glass feel; light mode delivers a warm off-white paper feel. Both share the same component architecture and semantic token system.

---

## 1. Design Language: "Obsidian Finance"

### Philosophy
Two distinct feels unified by the same token system:
- **Desktop:** Data-dense, sidebar-anchored, information-rich dashboard (neters desktop reference)
- **Mobile:** Large-type, gesture-forward, pill-tab driven single-column experience (neters mobile reference)
- **Shared DNA:** Themed cards, green accent for growth, bold display numbers, colored category dots
- **Theme toggle:** User can switch between dark and light at runtime. Active theme is applied via `:root` (dark, default) vs `:root.light` (light). Both themes use the same semantic CSS variables — no separate component class trees needed.

---

## 2. Design Tokens

### 🎨 Color System

All tokens are CSS custom properties set on `:root` (dark) and overridden by `:root.light`. **Always use the semantic variable, never hardcode a hex for surfaces or text.**

#### Dark Mode (`:root` default)
```
Backgrounds
  --bg-base:       #1a1a1a   Deep charcoal (page base)
  --bg-surface:    #222222   Card / panel surface
  --bg-elevated:   #2a2a2a   Slightly elevated inner cards
  --bg-input:      #2d2d2d   Inputs, table rows, hover states
  --bg-sidebar:    #1e1e1e   Sidebar panel

Glass layer
  --glass-card:    rgba(255,255,255,0.04)
  --glass-hover:   rgba(255,255,255,0.07)
  --glass-border:  rgba(255,255,255,0.08)

Text
  --text-primary:  #f5f5f5
  --text-secondary:#a3a3a3
  --text-dimmed:   #6b7280

Gain / loss chips
  --chip-pos-bg / --chip-pos-text / --chip-pos-border   green tones
  --chip-neg-bg / --chip-neg-text / --chip-neg-border   red tones
  --color-gain:    #6dcc96
  --color-loss:    #d4978f
```

#### Light Mode (`:root.light`)
```
Backgrounds
  --bg-base:       #f0efea   Warm off-white (page base)
  --bg-surface:    #ffffff   Card surface
  --bg-elevated:   #f5f4ef   Slightly off-white cards
  --bg-input:      #eeede8   Input fields
  --bg-sidebar:    #f8f7f2   Sidebar panel

Glass layer
  --glass-card:    rgba(0,0,0,0.03)
  --glass-hover:   rgba(0,0,0,0.04)
  --glass-border:  rgba(0,0,0,0.09)

Text
  --text-primary:  #111111
  --text-secondary:#555555
  --text-dimmed:   #888888

Gain / loss chips
  --chip-pos-text: #1a7a40   dark green
  --chip-neg-text: #7a3030   dark red
  --color-gain:    #1a7a40
  --color-loss:    #7a3030
```

#### Accent — always the same in both themes
```
  --green-primary: #4ade80   Category bars, positive badges, score bars
  --green-dim:     #22c55e   Bar fills
  --green-txt:     #86efac   Display text
  --red-primary:   #f87171
  --red-txt:       #fca5a5

  --cat-blue:      #3b82f6
  --cat-cyan:      #67e8f9
  --cat-teal:      #2dd4bf
  --cat-purple:    #a855f7
  --cat-violet:    #818cf8
  --cat-red:       #f87171
```

#### "Add" / primary action button — inverted in both themes
```
  Dark:  bg #ffffff  text #111111
  Light: bg #111111  text #ffffff
  Both:  rounded-full, font-semibold, text-sm
```

### 🔡 Typography

```
Font family: "Inter", system-ui, sans-serif
Weights: 400 (regular), 500 (medium), 600 (semibold), 700 (bold)

Display (Net Worth hero):
  font-size: 48px / 56px (mobile: 40px)
  font-weight: 700
  letter-spacing: -0.03em
  color: --text-primary

Section title (Cards):
  font-size: 16px
  font-weight: 600
  color: --text-primary

Label / caption:
  font-size: 12px
  font-weight: 500
  color: --text-secondary
  letter-spacing: 0.06em
  text-transform: uppercase

Table value:
  font-size: 14px
  font-weight: 500
  font-variant-numeric: tabular-nums
  color: --text-primary
```

### 📐 Border Radii & Spacing

```
Cards / panels:       rounded-2xl  (16px)
Inner elements:       rounded-xl   (12px)
Pills / buttons:      rounded-full
Badge chips:          rounded-full
Inputs:               rounded-lg   (10px)
Sidebar nav items:    rounded-xl

Spacing scale:        4 / 8 / 12 / 16 / 20 / 24 / 32px
Card padding:         p-5 (desktop), p-4 (mobile)
Card gap:             gap-4 (desktop), gap-3 (mobile)
```

---

## 3. Desktop Layout (≥ 1024px)

### Shell Structure
```
┌──────────────┬──────────────────────────────────────────────┐
│   Sidebar    │                  Main Content                  │
│  220px fixed │  padding: 24px, overflow-y-auto               │
│              │                                                │
│  Logo        │  ┌──────────────────────┐  ┌───────────────┐ │
│  Nav items   │  │  Net Worth Hero Card  │  │  Categories   │ │
│  (icon+text) │  │  + Bar Chart          │  │  + Score      │ │
│              │  └──────────────────────┘  └───────────────┘ │
│              │                                                │
│  ─────────── │  ┌──────────────────────┐  ┌───────────────┐ │
│  Get Pro CTA │  │  Assets Table         │  │  Transactions │ │
│              │  │  (grouped sections)   │  │  Feed         │ │
└──────────────┴──────────────────────────────────────────────┘
```

### Sidebar Specs
- **Width:** 220px, `position: fixed, height: 100vh`
- **Background:** `--bg-sidebar` + glass border right: `rgba(255,255,255,0.06)`
- **Logo:** App icon + "WealthGraph" text, 16px semibold, top padding 24px
- **Nav items:** `flex items-center gap-3 px-4 py-3 rounded-xl mx-2`
  - Inactive: `text-neutral-400`, `hover:bg-white/5 hover:text-white`
  - **Active:** `bg-white/10 text-white font-medium` + `border border-white/10`
  - Icon: 18px, Label: 14px medium
- **Nav entries:** Dashboard (LayoutDashboard), Insights (TrendingUp), Reports (FileBarChart), Settings (Settings)
- **Pro CTA card:** Bottom of sidebar, `bg-gradient-to-br from-purple-900/60 to-blue-900/60 glass border`, small close button, "Start Now" pill button

### Dashboard Cards — Desktop

**Net Worth Hero Card** (60% width, left)
- Card: `bg-[#222] border border-white/8 rounded-2xl p-6`
- Glassmorphism layer: `backdrop-blur-xl` on card
- "Total Net Worth" label: 12px uppercase dimmed
- Amount: 48px bold display `-tracking-wider` `text-white`
- Trend badge: `bg-emerald-950/80 text-emerald-400 text-xs font-medium px-2.5 py-1 rounded-full` with ↑ arrow
- Time period selectors: pill row, active = `bg-white/10 border border-white/15 text-white`, inactive = `text-neutral-500 hover:text-neutral-300`
- Bar chart: vertical green bars (`--green-dim`), 1px gap, tooltip on hover

**Categories Card** (40% width, right)
- Section title "Categories" 14px semibold
- Stacked horizontal bar: `h-2.5 rounded-full flex overflow-hidden`  segments colored per `--cat-*`
- Legend: dot + name + % in 2-column grid, 12px

**Diversification Score** (below categories)
- Score label + large number right-aligned (`text-emerald-400`)
- Segmented bar: `flex gap-0.5`, colored segments `w-4 h-2 rounded-sm`

**Assets Table Card** (60% width, left)
- Section header "Assets" + "View All →" link
- Group header: "ACCOUNTS", "STOCKS" — 11px uppercase, `text-neutral-500`, `tracking-widest`
- Row: `flex items-center gap-3 py-3 border-b border-white/5`
  - Logo circle: 32px `rounded-full bg-white/8`
  - Name (14px medium) + account number (11px dimmed) stacked
  - **CHANGE badge:** `px-2 py-0.5 rounded-full text-xs font-semibold` — green bg/text or red bg/text
  - COST column: right-aligned, 13px, dimmed
  - VALUE column: right-aligned, 13px bold, white

**Transactions Card** (40% width, right)
- Row: colored arrow icon circle (green ↑ or red ↓) + amount (bold) + description + date/time right

**"Add" Button (global)**
- `bg-white text-black font-semibold text-sm px-4 py-2 rounded-full flex items-center gap-1.5`
- Icon: `✦` or `+` at 14px
- Position: top-right of main header bar

---

## 4. Mobile Layout (< 1024px)

### Shell Structure
```
┌─────────────────────────────────────┐
│  Page Title (large)    [ + Add ]    │
│                         [Y:(0.18%)] │
├─────────────────────────────────────┤
│  Total Net Worth                    │
│  $ 728,510  (56px bold)             │
├─────────────────────────────────────┤
│  [ Chart ] [●Categories] [Scoring]  │  ← Pill tabs
├─────────────────────────────────────┤
│  ████████████████ (stacked bar)     │
│  ● Accounts 38%  ● Stocks 17%       │
│  ● Real Est 11%  ● Crypto 14%       │
├─────────────────────────────────────┤
│  Assets ─────────────────────────── │
│  [icon] Barclays         $87,582    │
│  [icon] Santander        $11,144    │
│        [ View All ···· ]            │
├─────────────────────────────────────┤
│                                     │
│  ┌──── Floating Bottom Nav ────┐    │
│  │  ⬤  🏠   📊   🔔   ⚙️  📋 │    │
│  └─────────────────────────────┘    │
└─────────────────────────────────────┘
```

### Mobile Header
- No traditional navbar — page owns its header area
- Page title: 32px bold left, `text-white`
- "Add" button: `bg-white text-black rounded-full px-3 py-1.5 text-sm font-semibold` — top right
- Trend badge: `bg-emerald-950/80 text-emerald-400 text-xs rounded-full px-2 py-0.5` — below Add button

### Net Worth Hero — Mobile
- Label: 13px `text-neutral-400` uppercase
- Amount: `text-5xl font-bold tracking-tight text-white`
- No chart — replaced by pill tab system

### Pill Tabs — Mobile
- `flex gap-2 overflow-x-auto no-scrollbar py-1`
- Inactive: `px-4 py-1.5 rounded-full text-sm text-neutral-400 border border-transparent`
- Active: `px-4 py-1.5 rounded-full text-sm text-white border border-white/20 bg-white/8`

### Stacked Category Bar — Mobile
- Full width, `h-3 rounded-full flex overflow-hidden gap-px`
- 6-color segments (match desktop palette)
- Below: 2-column legend grid, dot + name + %

### Asset List Items — Mobile
- No table columns — single row per asset
- `flex items-center gap-3 py-3.5`
- Logo circle 36px, name + account stacked, value right-aligned bold
- Subtle `border-b border-white/5`
- "View All" button: centered pill, `border border-white/15 text-neutral-300`

### Floating Bottom Nav — Mobile (Keep + Enhance)
- Pill shape: `bg-white/8 backdrop-blur-xl border border-white/12 rounded-full px-5 py-3.5`
- Active icon: white circle background (`bg-white text-black rounded-full p-2`)
- Inactive: `text-neutral-500 hover:text-neutral-300`
- Watchlist toggle on right end (List icon)
- `fixed bottom-6 left-1/2 -translate-x-1/2` — unchanged position

---

## 5. Component Design Specs

### Glass Card (reusable base)
```tsx
// ✅ Theme-aware — uses CSS vars, works in both light and dark
// className pattern (Tailwind + inline style)
className="rounded-2xl backdrop-blur-xl shadow-sm"
style={{
  backgroundColor: 'var(--bg-surface)',
  border: '1px solid var(--glass-border)',
}}

// or use the .finance-card utility class defined in index.css
className="finance-card"

// ❌ Avoid hardcoding bg-[#222222] — breaks light mode
```

### Change Badge
```tsx
// ✅ Theme-aware — use CSS vars, not hardcoded Tailwind colors
// Positive
style={{
  backgroundColor: 'var(--chip-pos-bg)',
  color: 'var(--chip-pos-text)',
  border: '1px solid var(--chip-pos-border)',
}}
// Negative
style={{
  backgroundColor: 'var(--chip-neg-bg)',
  color: 'var(--chip-neg-text)',
  border: '1px solid var(--chip-neg-border)',
}}
// Both: className="px-2 py-0.5 rounded-full text-xs font-semibold tabular"
```

### Section Header with "View All"
```tsx
<div className="flex justify-between items-center mb-4">
  <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Assets</h2>
  <button className="text-xs flex items-center gap-1 transition-colors"
          style={{ color: 'var(--text-dimmed)' }}
          onMouseEnter={e => (e.currentTarget.style.color = 'var(--text-primary)')}
          onMouseLeave={e => (e.currentTarget.style.color = 'var(--text-dimmed)')}
  >
    View All <ArrowRight className="w-3 h-3" />
  </button>
</div>
```

### Group Sub-header (Tables)
```tsx
<div className="text-[11px] tracking-widest uppercase pt-4 pb-2"
     style={{ color: 'var(--text-dimmed)' }}>
  Accounts
</div>
```

### Time Period Pills
```tsx
// Container
"flex gap-1 flex-wrap"
// Active pill
"px-3 py-1 rounded-full bg-white/10 border border-white/15 text-white text-xs font-medium"
// Inactive pill  
"px-3 py-1 rounded-full text-neutral-500 text-xs hover:text-neutral-300 transition-colors"
```

### Vertical Bar Chart
- Library: `recharts` (BarChart + Bar)
- Bar fill: `#4ade80` (green), radius top: 3px
- Grid: `stroke="#2a2a2a"` 1px horizontal lines only
- Axis: 11px `text-neutral-500`, no axis line
- Tooltip: `bg-[#2a2a2a] border border-white/10 rounded-xl px-3 py-2 text-white`
- Responsive container fills card width

---

## 6. Responsive Breakpoints

```
Mobile first:  default (< 1024px) — single column, pill tabs
Desktop:       lg: (≥ 1024px)     — sidebar + multi-column grid

Layout switch points:
  < 640px   xs:  compact spacing, sm font sizes
  640-1023  sm:  still mobile layout, slightly wider cards
  ≥ 1024    lg:  sidebar appears, grid columns enabled
  ≥ 1280    xl:  wider sidebar (240px), more card columns possible
```

---

## 6b. Theme Toggle Implementation

- Theme state lives in a Zustand store or `localStorage` key `"theme"`.
- On mount: read `localStorage`, apply class to `document.documentElement` (`root.light` or nothing for dark).
- Toggle button: top-right of AppLayout header / sidebar, `Sun` icon → light, `Moon` icon → dark.
- All components use **CSS vars only** for color — no conditional Tailwind `dark:` classes needed.
- The `transition: background-color 0.3s ease` on `body` already gives a smooth crossfade.
- Login/Register pages use the same token system so they also theme-switch correctly.

---

## 7. Implementation Plan

### Phase 1 — Design Token Foundation *(done)*
- [x] **P1.1** CSS custom properties for all `--bg-*`, `--cat-*`, `--green-*` tokens in `index.css`
- [x] **P1.2** `tailwind.config.js` extended with `surface`, `cat`, `finance` color maps
- [x] **P1.3** `.tabular` utility class and `font-feature-settings: "tnum"` globally applied
- [x] **P1.4** `.no-scrollbar` utility class
- [x] **P1.5** Light mode token overrides via `:root.light` (warm off-white palette)
- [x] **P1.6** Shimmer skeleton utility with theme-aware vars

### Phase 2 — Desktop Sidebar Layout *(replaces current header-only layout on lg+)*
- [ ] **P2.1** Create `DesktopSidebar.tsx` component with logo, 4 nav items (active glass pill state), Pro CTA card
- [ ] **P2.2** Update `AppLayout.tsx`: render `DesktopSidebar` on `lg:` screen, shift main content with `lg:ml-[220px]`
- [ ] **P2.3** Hide mobile header (`<header>`) on `lg:` (sidebar takes its role), hide `BottomNav` on `lg:`
- [ ] **P2.4** Add "Add" button to both sidebar header area (desktop) and mobile page header (mobile)

### Phase 3 — Dashboard Redesign *(biggest visual impact)*
- [ ] **P3.1** Rewrite `DashboardPage` with desktop 2-column CSS grid (`lg:grid-cols-[3fr_2fr]`)
- [ ] **P3.2** Build `NetWorthHeroCard` — display number, trend badge, time period pills, placeholder chart area
- [ ] **P3.3** Build `CategoriesCard` — stacked color bar + legend dots with %
- [ ] **P3.4** Build `AssetsTableCard` — grouped table rows (ACCOUNTS / STOCKS sections), CHANGE badge, COST + VALUE columns
- [ ] **P3.5** Build `TransactionsCard` — colored arrow circles, amount, description, timestamp
- [ ] **P3.6** Wire up `recharts` BarChart with real snapshot history data for the hero chart
- [ ] **P3.7** Mobile dashboard: single column, pill tabs (Chart / Categories / Scoring), stacked bar replaces chart on mobile

### Phase 4 — Asset Cards & Mobile Optimization
- [ ] **P4.1** Update `AssetList` cards to match new table row style (no more white cards)
- [ ] **P4.2** Add CHANGE badge to asset rows using `gain_pct` from `currentValues`
- [ ] **P4.3** Mobile asset rows: logo circle, stacked name/account, right-aligned value (no table columns)
- [ ] **P4.4** Desktop asset rows: full table with CHANGE / COST / VALUE columns

### Phase 5 — Polish & Motion
- [ ] **P5.1** `framer-motion` number counter on net worth display (count up on load/refresh)
- [ ] **P5.2** Bar chart animate-in on mount (`animationBegin`, `animationDuration` in recharts)
- [ ] **P5.3** Category stacked bar: animate width from 0 on mount
- [ ] **P5.4** Sidebar nav active item: `layoutId="sidebar-active"` spring animation
- [ ] **P5.5** Change badge: pulse glow on first render if value is fresh

### Phase 6 — Pro CTA & Settings
- [ ] **P6.1** `ProUpgradeCard` in sidebar bottom (desktop) and as a card in settings page (mobile)
- [ ] **P6.2** Settings page skeleton following same dark card design

---

## 8. File Structure (New/Changed)

```
frontend/src/
  components/
    layout/
      AppLayout.tsx          ← update: sidebar branch for lg
      BottomNav.tsx          ← keep + enhance active state
      DesktopSidebar.tsx     ← NEW
      WatchlistDrawer.tsx    ← keep
  pages/
    DashboardPage.tsx        ← full rewrite
    AssetsPage.tsx           ← update cards
  features/
    assets/
      components/
        AssetList.tsx        ← update to table rows
        AssetTableRow.tsx    ← NEW (desktop row)
        AssetMobileRow.tsx   ← NEW (mobile row)
    dashboard/
      components/
        NetWorthHeroCard.tsx ← NEW
        CategoriesCard.tsx   ← NEW
        AssetsTableCard.tsx  ← NEW
        TransactionsCard.tsx ← NEW
        BarChart.tsx         ← NEW (recharts wrapper)
  styles/
    index.css                ← add CSS custom properties
```

---

## 9. Quick Reference — Key Classes

```
Dark glass card:
  bg-[#222222] border border-white/[0.08] rounded-2xl backdrop-blur-xl

Sidebar active nav:
  bg-white/10 border border-white/10 text-white rounded-xl

Add button:
  bg-white text-black font-semibold text-sm px-4 py-2 rounded-full

Change badge positive:
  bg-emerald-950/80 text-emerald-400 border border-emerald-900/50
  px-2 py-0.5 rounded-full text-xs font-semibold

Net worth display:
  text-5xl lg:text-6xl font-bold tracking-tight text-white

Category dot:
  w-2 h-2 rounded-full inline-block (bg via inline style: var(--cat-blue) etc.)

Pill tab active:
  px-4 py-1.5 rounded-full bg-white/10 border border-white/20 text-white text-sm

Group header:
  text-[11px] tracking-widest uppercase   (color: var(--text-dimmed))
```

### Change Badge
```tsx
// ✅ Theme-aware — use CSS vars, not hardcoded Tailwind colors
// Positive
style={{
  backgroundColor: 'var(--chip-pos-bg)',
  color: 'var(--chip-pos-text)',
  border: '1px solid var(--chip-pos-border)',
}}
// Negative
style={{
  backgroundColor: 'var(--chip-neg-bg)',
  color: 'var(--chip-neg-text)',
  border: '1px solid var(--chip-neg-border)',
}}
// Both: className="px-2 py-0.5 rounded-full text-xs font-semibold tabular"
```

### Net worth display:
  text-5xl lg:text-6xl font-bold tracking-tight   (color: var(--text-primary))

Category dot:
  w-2 h-2 rounded-full inline-block   (bg via inline style: var(--cat-blue) etc.)

Pill tab active (dark):  px-4 py-1.5 rounded-full bg-white/10 border border-white/20 text-sm   (color: var(--text-primary))
Pill tab active (light): px-4 py-1.5 rounded-full bg-black/8  border border-black/15  text-sm   (color: var(--text-primary))
  → Use dynamic style based on resolved theme or keep bg-white/10 which is subtle in light too

Group header:
  text-[11px] tracking-widest uppercase   (color: var(--text-dimmed))
