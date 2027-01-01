---
name: html-deck-to-pdf
description: Convert 16:9 HTML slide decks into exact full-bleed PDFs with static pre-flight checks, headless rendering (0 Dock bounce on macOS via chrome-headless-shell), Google Fonts subsetting, and Poppler layout linting. Use whenever generating, fixing, verifying, or printing HTML presentations/decks to PDF.
---

# html-deck-to-pdf

Turn HTML slide decks into deterministic, full-bleed **16:9 (1920×1080 px / 1440×810 pt)** PDFs — and catch pagination, overflow, font-fallback, and duplicate page-number bugs before delivery.

## The Three Iron Laws (Enforce on Every HTML Deck)

1. **Explicit `@page` dimensions** — Always declare `@page { size: 1920px 1080px; margin: 0; }` (or an equivalent 16:9 `pt`/`mm`/`in` size). Never write only `size: landscape`.
2. **Never mutate `@page` via JavaScript** — Do not compute print page dimensions from `window.innerWidth` or `window.innerHeight`.
3. **Scope responsive breakpoints to screen** — Write `@media screen and (max-width: 860px)`. A bare `@media (max-width: 860px)` triggers against paper width when printing and collapses slides into a mobile column.

Export the ready-made override stylesheet and place it in the **last** `<style>` block of your HTML deck:

```bash
html-deck-to-pdf init-css print-169.css
```

## CLI Workflow

```bash
# Install as a skill
mkdir -p ~/.claude/skills/html-deck-to-pdf && cp SKILL.md ~/.claude/skills/html-deck-to-pdf/SKILL.md
# or per-project:
mkdir -p .claude/skills/html-deck-to-pdf && cp SKILL.md .claude/skills/html-deck-to-pdf/SKILL.md

# 1. Static pre-flight check (no browser required)
html-deck-to-pdf check deck.html

# 2. Render to PDF + verify page count, 16:9 geometry, and ink coverage
html-deck-to-pdf render deck.html --out deck.pdf --offline-check

# 3. Read-only Poppler layout lint (exit 1 on any issue with --strict)
html-deck-to-pdf lint deck.pdf --strict

# 4. Subset Google Fonts CSS2 locally so offline prints match online renders
html-deck-to-pdf localize-fonts deck.html --dry-run
html-deck-to-pdf localize-fonts deck.html --in-place --backup
```

`python -m html_deck_to_pdf ...` works identically to `html-deck-to-pdf ...`.

## Pass Criteria & Exit Codes

- `render` / `check` exit `0` when all blocking checks pass:
  - Explicit 16:9 `@page` size (`px`, `pt`, `mm`, `cm`, or `in`, ±0.4% ratio tolerance)
  - Zero unscoped `@media (max-width: ...)` rules
  - Local assets resolve on disk
  - PDF page count equals detected slide count (`class="slide"`, `"frame"`, or `"s"`)
  - Every page has > 1% non-background ink coverage (when `pymupdf` is installed)
- `lint --strict` exits `1` when any rule triggers:
  - `RATIO`: page aspect ratio deviates >1% from 16:9
  - `EDGE`: text crosses or sits within 1.2% of any page edge
  - `PAGENUM`: ≥2 tokens matching the page number appear in header/footer bands
  - `BASELINE`: inner-slide title top edge drifts >1.2% from the majority baseline (heuristic — confirm visually)
  - `TINY`: median word height drops below readability floor (7pt @ 540pt height)
  - `SPARSE`: page has fewer than 5 words
  - `NOTEXT`: PDF lacks a text layer (rasterized PDF; only `RATIO` applies)

## Browser Discovery & macOS Zero Dock Bounce

Discovery priority: `--chrome` → `CHROME_BIN` → `chrome-headless-shell` → Chromium / Google Chrome / Microsoft Edge.

On macOS, prefer `chrome-headless-shell` instead of `Google Chrome.app` to eliminate Dock icon bouncing (**0 bounces**). Keep its runtime directory name distinct from `chrome-headless-shell` so LaunchServices does not treat the folder as an app bundle.

## Dependencies

- Core CLI (`check`, `init-css`, `localize-fonts`, `render`): Python 3.10+ stdlib only.
- Optional PDF geometry/ink verification: `pip install "html-deck-to-pdf[verify] @ git+https://github.com/supereric918/html-deck-to-pdf.git"` (or `pip install pymupdf`).
- Layout linter (`lint`): Poppler `pdftotext` (`brew install poppler` / `apt install poppler-utils`).
