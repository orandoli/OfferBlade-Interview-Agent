---
name: Interview QA Agent
description: A premium AI-powered Mock Interview and Q&A assistant utilizing Advanced RAG.
colors:
  primary: "#38bdf8"
  primary-light: "#e2e8f0"
  neutral-bg: "#080b16"
  neutral-sidebar: "#0d1124"
  accent: "#4f46e5"
  accent-glow: "#6366f1"
  danger: "#f43f5e"
  success: "#10b981"
  warning: "#f59e0b"
typography:
  display:
    fontFamily: "Outfit, Inter, -apple-system, BlinkMacSystemFont, sans-serif"
    fontSize: "1.8rem"
    fontWeight: 800
    lineHeight: 1.3
  body:
    fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 400
    lineHeight: 1.6
rounded:
  sm: "6px"
  md: "10px"
  lg: "12px"
  xl: "16px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  xxl: "30px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "#ffffff"
    rounded: "{rounded.lg}"
    padding: "12px 24px"
  button-primary-hover:
    backgroundColor: "{colors.accent-glow}"
---

# Design System: Interview QA Agent

## 1. Overview

**Creative North Star: "The Cyber Coach's Terminal"**

The Interview QA Agent interface is styled as a premium, high-focus environment resembling an advanced developer terminal. It blends a deep dark background palette with high-contrast glowing indigo-neon accents. This setup fosters absolute clarity and concentration, matching the mental state required for challenging software engineering interviews. 

To prevent cognitive fatigue during long study sessions, the system explicitly rejects cluttered SaaS layout structures and raw, citation-less chat boxes. Instead, it organizes controls into modular panels, utilizing clean border lines and a consistent grid. Translucent overlay drawers keep the main panel visible, retaining context at all times.

**Key Characteristics:**
- **High-Density Focus**: Minimal decorative gaps, maximizing screen area for code blocks and rich evaluations.
- **Glassmorphic Tonal Layers**: Translucent panels overlaying smooth backing gradients.
- **High-Contrast Readability**: Text elements strictly follow WCAG AA guidelines to prevent strain.

## 2. Colors

The color palette is built on deep space-navy tones with vibrant indigo and sky-blue highlights. It supports a full light-mode alternative using clean slate grays.

### Primary
- **Neon Sky Blue** (#38bdf8 / dark, #4f46e5 / light): Used as the primary brand color for active badges, highlights, and borders.
- **Accent Gradient** (linear-gradient(135deg, #38bdf8 0%, #6366f1 100%) / dark, linear-gradient(135deg, #4f46e5 0%, #3b82f6 100%) / light): Used on primary actions and brand logos.

### Neutral
- **Deep Space Background** (#080b16 / dark, #f1f5f9 / light): The base canvas color.
- **Sidebar Navy** (#0d1124 / dark, #e2e8f0 / light): Grouping containers and navigational headers.
- **Primary Ink** (#f8fafc / dark, #0f172a / light): High-contrast text reading layer.
- **Secondary Ink** (#cbd5e1 / dark, #334155 / light): Paragraphs and metadata.
- **Muted Ink** (#64748b): Labels and inactive selectors.

### Named Rules
**The Rarity of Neon Rule.** Saturated primary accents or gradients must never occupy more than 10% of any given viewport. Accent colors denote interactive priority, never decoration.

## 3. Typography

The type system pairs a modern geometric display font with a clean, highly readable grotesque sans-serif for body text.

**Display Font:** Outfit (fallback: Inter, system-ui, sans-serif)
**Body Font:** Inter (fallback: system-ui, sans-serif)

### Hierarchy
- **Display** (800 weight, 1.8rem, 1.3 line-height): Main headers and welcome page titles.
- **Headline** (700 weight, 1.25rem, 1.4 line-height): Sidebar title, panel headings.
- **Title** (600 weight, 1.1rem, 1.4 line-height): Session headers, card headings.
- **Body** (400 weight, 0.95rem, 1.6 line-height): Message bubbles, system documentation, and prompt text. Maximum line length is constrained to 75ch.
- **Label** (500 weight, 0.78rem, normal letter-spacing): Badges, timestamps, and button labels.

### Named Rules
**The No-Orphan Rule.** Display headings (H1–H3) must utilize `text-wrap: balance` to prevent single-word wrap lines. Paragraph prose must use `text-wrap: pretty` to reduce awkward breaks.

## 4. Elevation

The system relies on a flat, tonal layering model with translucent backgrounds (`backdrop-filter: blur(10px)`) and thin, semi-transparent borders rather than heavy ambient drop shadows.

### Shadow Vocabulary
- **Interactive Hover Glow** (`0 4px 20px rgba(56, 189, 248, 0.2)` / dark, `0 4px 20px rgba(99, 102, 241, 0.15)` / light): Applied exclusively to primary buttons and active list items on hover.
- **Container Shadow** (`0 10px 25px -5px rgba(0, 0, 0, 0.5)` / dark, `0 10px 25px -5px rgba(15, 23, 42, 0.1)` / light): Structural shadow applied to drawers and modals to separate them from the underlying workspace.

### Named Rules
**State-Linked Lift Rule.** Box shadows are not decorative constants. Containers must remain flat at rest; shadows appear only as hover responses or overlay states.

## 5. Components

### Buttons
- **Shape:** Softly curved corners (12px radius).
- **Primary:** Neon accent gradient with high-contrast text (#0f172a in dark, #ffffff in light), featuring a 0.2s smooth cubic-bezier transitions.
- **Hover / Focus:** Lifts slightly (`transform: translateY(-2px)`) with glowing shadows.

### Chips
- **Style:** Flat semitransparent background (`rgba(56, 189, 248, 0.08)`), thin border (1px), neon label text.
- **State:** Active chips apply a solid outline; disabled chips fade opacity to 50%.

### Cards / Containers
- **Corner Style:** Rounded (12px / 16px radius).
- **Background:** Translucent deep-navy fills (`rgba(20, 27, 54, 0.6)`) with subtle glass backing blur.
- **Border:** Thin borders (`rgba(56, 189, 248, 0.15)`).

### Inputs / Fields
- **Style:** Dark solid background matching panels, sharp borders, 10px rounded corners.
- **Focus:** Border transitions to active accent blue with a minor inset shadow.

### Navigation
- **Style:** Vertical sidebar navigation items with background highlights on active selection, coupled with high-contrast text transitions.

## 6. Do's and Don'ts

### Do:
- **Do** maintain a strict contrast ratio of 4.5:1 for body and code snippets.
- **Do** wrap all output code segments in marked and syntax-highlighted blocks (`highlight.js`).
- **Do** display citation metadata with source names, line numbers, and confidence ratings for every AI response.

### Don't:
- **Don't** use border-left / border-right greater than 1px as a colored accent strip on feedback cards (this is an amateur AI trope).
- **Don't** combine both a 1px border and a soft wide shadow on static elements (avoid the "ghost-card" visual error).
- **Don't** use overly rounded corners (radii >= 32px) on rectangular interface containers.
- **Don't** deploy neon accents or gradients for body text or primary structural headers.
