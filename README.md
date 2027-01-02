<div align="center">

**English** &nbsp;|&nbsp; **[👉 简体中文文档 (Chinese)](README.zh-CN.md)**

# `html-deck-to-pdf`

**Use what AI does best—HTML—and ship client-ready 16:9 PDFs on the first pass.**

*Python stdlib core · `init-css` 16:9 print boilerplate · Pixel-exact `1440×810 pt` full-bleed · Poppler page-by-page layout lint · CJK/Latin font subsetting for offline delivery · Zero macOS Dock bounce · Bundled `SKILL.md`.*

[![CI](https://github.com/supereric918/html-deck-to-pdf/actions/workflows/ci.yml/badge.svg)](https://github.com/supereric918/html-deck-to-pdf/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Zero Core Dependencies](https://img.shields.io/badge/core%20deps-zero%20(stdlib)-brightgreen.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-black.svg)](LICENSE)

<br>

<img src="assets/hero-en.jpg" alt="html-deck-to-pdf — Build decks in HTML, ship exact 16:9 PDFs" width="900">

<br><br>

<img src="assets/demo-en.gif" alt="html-deck-to-pdf animated workflow: exact 1440x810 pt full-bleed lock, Poppler lint, and offline CJK font subsetting" width="900">

</div>

---

**AI models are naturally much better at HTML/CSS than `.pptx`**—so if you want executive-grade client decks and proposals out of an AI agent, the strongest workflow is HTML first, then offline PDF.

The catch is the last mile. The moment you press Print in a browser, everything breaks:

- `@page { size: landscape }` drops back to A4/Letter, shrinking your 16:9 slide to **79.6%** with a dead band at the bottom.
- Bare `@media (max-width: 860px)` triggers against paper width and collapses desktop slides into a mobile column.
- Google Fonts silently fall back offline, turning a finished presentation into a completely different document.
- Calling `Google Chrome.app --headless` on macOS hammers LaunchServices and makes your Dock icon jump like a pinball machine on every single render.

**`html-deck-to-pdf`** nails that final mile in one deterministic CLI pipeline: **static pre-flight check → headless render → pixel/geometry verify → Poppler layout lint → offline font subsetting**.

<p align="center">
  <img src="assets/before-after-en.jpg" width="900" alt="3-step comparison: AI direct .pptx vs. HTML browser print vs. html-deck-to-pdf exact 16:9 full-bleed offline PDF" />
</p>

---

## The Three Iron Laws of 16:9 HTML-to-PDF

Every production failure traces back to three CSS/JS mistakes. `html-deck-to-pdf check` catches all three before a browser even starts:

| Law | Broken (fails in print) | Correct (deterministic 16:9) |
| --- | --- | --- |
| **1. Explicit `@page` size** | `@page { size: landscape; }` | `@page { size: 1920px 1080px; margin: 0; }` *(or equivalent `pt`/`mm`/`in`)* |
| **2. Static `@page` rule** | JS computes `@page` from `window.innerWidth` | Lock dimensions in CSS; render with fixed `--window-size=1920,1080` |
| **3. Screen-scoped breakpoints** | `@media (max-width: 860px) { ... }` | `@media screen and (max-width: 860px) { ... }` |

Want the ready-made override stylesheet? Export it in one command and paste it into the **last** `<style>` block of your deck:

```bash
html-deck-to-pdf init-css print-169.css
```

---

## 30-Second Quick Start

> **No terminal? Let your AI agent install and run it for you.**  
> Paste this into Claude Code, Cursor, Antigravity, or OpenCode:  
> `Read https://github.com/supereric918/html-deck-to-pdf, install the CLI and SKILL.md for my environment, and render my HTML deck into an exact 16:9 offline PDF with layout lint passing.`

> **Try this right after installing (see the payoff in 30 seconds):**  
> Ask your agent: `Draft a 5-slide quarterly review in HTML, then run html-deck-to-pdf to export an exact 16:9 offline PDF with layout lint clean.` You get a full-bleed, client-ready PDF with zero A4 white bands and zero missing fonts offline.

Requires **Python 3.10+**. Core CLI uses the Python standard library only.

### Option A — One-line trial (direct from GitHub; PyPI release planned)

```bash
# Run once without installing globally (requires uv)
uvx --from "git+https://github.com/supereric918/html-deck-to-pdf.git" \
  html-deck-to-pdf check path/to/deck.html

# Or install as an isolated CLI via pipx
pipx install "git+https://github.com/supereric918/html-deck-to-pdf.git"

# Optional: install with PyMuPDF for PDF geometry & ink-coverage checks
pipx install "html-deck-to-pdf[verify] @ git+https://github.com/supereric918/html-deck-to-pdf.git"
```

### Option B — Clone and run the bundled examples

```bash
git clone https://github.com/supereric918/html-deck-to-pdf.git
cd html-deck-to-pdf
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -e .          # add ".[verify]" to enable PyMuPDF checks

# 1. Static check the included 3-slide demo deck (no browser needed)
html-deck-to-pdf check examples/demo-deck.html

# 2. Render to exact 1920×1080 (1440×810 pt) PDF + verify online vs offline
html-deck-to-pdf render examples/demo-deck.html --out demo-deck.pdf --offline-check

# 3. Run Poppler layout lint (exit 1 on any finding with --strict)
html-deck-to-pdf lint demo-deck.pdf --strict

# 4. Subset Google Fonts CSS2 locally on your own deck with external fonts
#    (examples/demo-deck.html has no external Google Fonts links, so it exits cleanly as a no-op)
html-deck-to-pdf localize-fonts path/to/deck.html --dry-run
html-deck-to-pdf localize-fonts path/to/deck.html --in-place --backup
```

> **macOS note:** System `/usr/bin/python3` is Python 3.9 with pip 21.2.4, which fails PEP 660 editable installs (`pip install -e .`). Use Python 3.10+ (e.g., `python3.12 -m venv .venv` or `uv`) and upgrade `pip` first.

Sample output of `render examples/demo-deck.html --out demo-deck.pdf --offline-check` without `[verify]` (`pymupdf`):

```text
[Static check: demo-deck.html]
  ✓ @page locks a 16:9 canvas (1920px x 1080px)
  ✓ @media print block present
  ✓ Detected 3 slide(s) (via class="slide")

[Render]
  ✓ demo-deck.pdf (0.34 MB)

[Verify: demo-deck.pdf]
  ⚠ PyMuPDF is not installed; skipping PDF geometry/ink checks. Install with `pip install "html-deck-to-pdf[verify] @ git+https://github.com/supereric918/html-deck-to-pdf.git"` (or `pip install pymupdf`).

[Offline check]
  ⚠ Skipping page-count/ink diff (PyMuPDF is not installed). Online 354,895 B vs offline 354,895 B (identical byte size). Install `pymupdf` for full comparison.

PASS (partial: page-count/ink checks skipped — install [verify] extra)
```

You can also run everything via `python -m html_deck_to_pdf ...`.

---

## What It Checks

### Stage 1 — Static Pre-Flight (`check` / `render --check-only`)
- Verifies `@page` aspect ratio across `px`, `pt`, `mm`, `cm`, and `in` (even mixed units, converted to points, ±0.4% tolerance)
- Flags missing `@media print` blocks and unscoped `@media (max-width: ...)` rules
- Detects runtime `@page` injection inside `<script>` tags
- Lists external `http(s)://` URLs that can break offline prints
- Validates local `.css/.js/.png/.jpg/.webp/.svg/.woff2/.ttf/.otf` asset paths on disk
- Counts slides (`class="slide"`, `"frame"`, `"s"`) to cross-check PDF page count

### Stage 2 — Deterministic Render & Verify (`render`)
- Locks `--window-size=1920,1080`, `--print-to-pdf-no-header`, and an isolated temporary profile
- Optional `--offline-check` re-renders with `--host-resolver-rules=MAP * ~NOTFOUND` and compares page count & ink coverage
- Optional `PyMuPDF` (`[verify]`) checks every page's aspect ratio, exact page count, and non-blank ink coverage (> 1%)

### Stage 3 — Layout Lint (`lint`, requires Poppler `pdftotext`)

| Rule | Catches |
| --- | --- |
| `RATIO` | Page aspect ratio deviates > 1% from 16:9 |
| `EDGE` | Text overflows or hugs the page edge (< 1.2% margin) |
| `PAGENUM` | ≥ 2 tokens matching the page number in header/footer bands |
| `BASELINE` | Inner-slide title top edge drifts > 1.2% from majority baseline *(heuristic)* |
| `TINY` | Median word height drops below readability floor (7pt @ 540pt height) |
| `SPARSE` | Near-blank page (< 5 words) |
| `NOTEXT` | Image-only PDF with no text layer (falls back to `RATIO` only) |

Run the built-in self-test anytime: `html-deck-to-pdf lint --selftest`.

### Stage 4 — Offline Font Subsetting (`localize-fonts`)
- Parses Google Fonts CSS2 links (including `&amp;`-escaped multi-family URLs)
- Collects Unicode code points actually used by your HTML (decoding HTML entities like `&mdash;` and `&copy;`)
- Downloads **only** the matching `unicode-range` `.woff2` slices and writes a local `fonts.css`
- Safe by default: writes `<stem>.localized.html` unless `--out` or `--in-place` is given (pair with `--backup` for non-clobbering `.bak` copies)

---

## Cross-Platform Browser Discovery & Zero Dock Bounce (macOS)

Browser lookup order:

1. `--chrome <path>`
2. `CHROME_BIN` environment variable
3. `chrome-headless-shell` (`~/.local/bin/chrome-headless-shell` or `PATH`)
4. System Chromium, Google Chrome, or Microsoft Edge (macOS / Linux / Windows)

> **Why `chrome-headless-shell` matters on macOS:**
> `Google Chrome.app --headless` still registers a foreground LaunchServices instance, bouncing the Dock icon on every render. `chrome-headless-shell` runs purely headless with **0 Dock bounces** and identical PDF output.
>
> **Gotcha:** when placing `chrome-headless-shell` manually, do **not** name its runtime directory `chrome-headless-shell`. If the parent directory name matches the binary name, LaunchServices treats the folder like an app bundle and still flashes the Dock.

Install Poppler for `lint`:
- **macOS:** `brew install poppler`
- **Ubuntu/Debian:** `sudo apt install poppler-utils`
- **Windows:** `winget install oschwartz10612.Poppler`

---

## CLI Reference

Global flag: `--version` (prints installed version).

| Command | Positional / Flags | Default | Description |
| --- | --- | --- | --- |
| `render` | `html...` | required | One or more HTML slide deck paths |
| | `--out <path>` | `<stem>.pdf` | Output PDF path (single input only) |
| | `--outdir <dir>` | input dir | Output directory for batch rendering |
| | `--check-only` | off | Run static checks without launching a browser |
| | `--offline-check` | off | Also render offline and compare pages & ink coverage |
| | `--chrome <path>` | auto | Explicit path to `chrome-headless-shell` / Chromium / Chrome / Edge |
| | `--budget-ms <int>` | `20000` | Chromium virtual time budget in ms |
| | `--timeout <int>` | `180` | Per-render timeout in seconds |
| | `--strict-warnings` | off | Treat static check warnings as errors |
| `check` | `html...` | required | Alias for `render --check-only` (no browser required) |
| | `--strict-warnings` | off | Treat static check warnings as errors |
| `lint` | `[pdf]` | optional | Path to rendered PDF file (required unless `--selftest`) |
| | `--json` | off | Output findings as JSON |
| | `--strict` | off | Exit `1` when any layout issue is reported |
| | `--selftest` | off | Run built-in synthetic PDF self-test |
| `localize-fonts` | `html` | required | Path to HTML slide deck |
| | `--dir <rel_or_abs>` | `assets/fonts` | Output directory for `.woff2` files & `fonts.css` |
| | `--dry-run` | off | Report slice counts without downloading |
| | `--keep-all` | off | Download all font slices (skip subsetting) |
| | `--in-place` | off | Rewrite source HTML in place (mutually exclusive with `--out`) |
| | `--backup` | off | Create a non-clobbering `.bak` copy (requires `--in-place`) |
| | `--out <path>` | `<stem>.localized.html` | Write rewritten HTML to a specific path |
| `init-css` | `[dest]` | `print-169.css` | Export bundled 16:9 full-bleed print stylesheet |
| | `--force` | off | Overwrite destination file if it exists |

---

## Use as an AI Agent Skill

Drop [`SKILL.md`](SKILL.md) into your Claude Code, OpenCode, Cursor, or Antigravity skills folder so your agent enforces the Three Iron Laws and runs `check` + `render` + `lint --strict` automatically whenever it builds an HTML deck:

```bash
# Global install (Claude Code / OpenCode / compatible skill folders)
mkdir -p ~/.claude/skills/html-deck-to-pdf && cp SKILL.md ~/.claude/skills/html-deck-to-pdf/SKILL.md

# Or per-project
mkdir -p .claude/skills/html-deck-to-pdf && cp SKILL.md .claude/skills/html-deck-to-pdf/SKILL.md
```

---

## How It Compares

| Dimension | Asking AI for `.pptx` Directly | Browser `Cmd+P` Print to PDF | DIY Puppeteer Script | **`html-deck-to-pdf`** |
|---|---|---|---|---|
| **Design quality** | Stiff layouts & text collisions | Keeps HTML design, breaks pagination | Requires hand-fixing print CSS & fonts | **Full AI HTML/CSS design power + exact 16:9 full-bleed** |
| **Page geometry & QA** | Shifts across PowerPoint versions | Falls back to A4 (20.3% white band) | No automated layout verification | **Exact `1440×810 pt` + page-by-page overflow/overlap lint** |
| **Offline CJK/Latin fonts** | Breaks when recipients lack fonts | Drops web fonts offline | Manual font-bundling work | **Subsets only characters actually used in the deck** |
| **Dependencies & macOS UX** | Needs Office/Keynote | Manual clicks, non-repeatable | Heavy Node graph + Dock bounce | **Python stdlib core + silent `chrome-headless-shell`** |

---

## FAQ

**Why build HTML slides with AI and convert to PDF instead of generating `.pptx` directly?**  
LLMs control HTML/CSS grids, typography, spacing, and inline SVGs far more accurately than PowerPoint XML coordinates. Generating HTML first and locking the PDF export with `html-deck-to-pdf` consistently produces sharper, client-ready decks.

**Why does Chrome leave a white band at the bottom when printing a 16:9 HTML deck?**  
`@page { size: landscape }` defaults to A4/Letter aspect ratios, scaling 16:9 slides down to 79.6% height. Locking `@page { size: 1920px 1080px; margin: 0; }` fixes it—and `html-deck-to-pdf check` / `init-css` enforces this automatically.

**How do I make sure custom Chinese or English fonts render identically when a client opens the PDF offline?**  
Use the built-in font subsetter to slice local fonts down to only the glyphs actually appearing in your deck before rendering, keeping files small while preserving exact typography offline.

**How do I stop macOS Chrome from bouncing in the Dock during automated PDF exports?**  
`html-deck-to-pdf` prefers `chrome-headless-shell` over `Google Chrome.app`, keeping headless exports completely silent.

---

## Support the Project

If `html-deck-to-pdf` just saved you from another round of broken print previews, **give it a ⭐ Star on GitHub** — it helps other builders and AI-agent authors find it!

---

## SuperEric · 赛博大表哥 (supereric918) Open-Source Series

**[Follow SuperEric · 赛博大表哥 (@supereric918)](https://github.com/supereric918)** for upcoming drops · Built by **SuperEric · 赛博大表哥** (`supereric918@gmail.com`) · MIT License

### Wave 1 — Live Now
| Repository | What it does |
| --- | --- |
| [**html-deck-to-pdf**](https://github.com/supereric918/html-deck-to-pdf) | Exact 16:9 HTML slide deck → PDF renderer, Poppler layout linter & CJK/Latin font subsetter |
| [**visual-qa**](https://github.com/supereric918/visual-qa) | 4-viewport visual QA contact sheet & 9 deterministic DOM/optical checks in ~2.5s warm |
| [**mcp-http-gateway**](https://github.com/supereric918/mcp-http-gateway) | Zero-dependency lazy-start HTTP gateway for `stdio` MCP servers — idles down to **0 MB RAM** |
| [**nomos**](https://github.com/supereric918/nomos) | ~9 KB agent-native operating protocol: 8 red lines, CTO stop gate & self-built user profile |
| [**amber**](https://github.com/supereric918/amber) | Multi-agent shared memory & registry MCP server (PostgreSQL 17 + pgvector) with DB-enforced tamper resistance · `AGPL-3.0 + Commercial` |

### Next Drops
**`bbridge`** · `camera-tuner` · `quota-widget` · `mic-pause` · `macos-cu`

---

## License

[MIT](LICENSE) © 2026-2027 SuperEric · 赛博大表哥
