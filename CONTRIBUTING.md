# Contributing

Thanks for contributing to `html-deck-to-pdf`!

## Engineering Principles

- Keep the core package **zero-dependency** (Python stdlib only; `pymupdf` stays optional under `[verify]`).
- Keep code compatible with **Python 3.10–3.13** (`from __future__ import annotations`, no runtime `X | Y` unions in `isinstance()`).
- Keep unit tests **100% offline** with no hardcoded local paths or network access.
- Never silently mutate user files; destructive operations must require explicit flags (e.g., `--in-place`, `--force`).

## Local Setup

```bash
git clone https://github.com/supereric918/html-deck-to-pdf.git
cd html-deck-to-pdf
python3 -m pip install -e ".[dev]"
```

Optional system tools for full local verification:

- **Poppler (`pdftotext`)**: `brew install poppler` (macOS) / `sudo apt install poppler-utils` (Debian/Ubuntu)
- **Headless browser**: `chrome-headless-shell` (recommended on macOS for zero Dock bounce), Chromium, Google Chrome, or Microsoft Edge

## Running Checks

```bash
python3 -m unittest discover -s tests -v
ruff check src tests
python3 -m html_deck_to_pdf --version
python3 -m html_deck_to_pdf check examples/demo-deck.html
python3 -m html_deck_to_pdf lint --selftest
```

## Pull Request Checklist

- Add or update unit tests in `tests/` for behavior changes.
- Verify no temporary PDFs, fonts, or personal paths are staged.
- Update `README.md`, `README.zh-CN.md`, and `SKILL.md` if CLI flags or exit codes change.

## Contribution License (Inbound = Outbound)

By submitting a pull request or patch, you agree that your contribution is licensed under the repository's [MIT License](LICENSE).
You confirm that you have the right to submit the contribution and that it contains no conflicting third-party or confidential code.
