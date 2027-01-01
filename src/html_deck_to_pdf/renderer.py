"""Headless Chromium rendering and optional PyMuPDF page verification."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Optional

from .checker import RATIO_TOL, TARGET_RATIO, CheckResult

CANONICAL_PT_W = 1440.0  # 1920 px @ 96 dpi
CANONICAL_PT_H = 810.0   # 1080 px @ 96 dpi
CANONICAL_TOL_PT = 1.0
MIN_INK_RATIO = 0.01     # Pages under 1% non-background pixels are flagged as blank

_BENIGN_STDERR_TOKENS = (
    "CVDisplayLink",
    "Trying to load the allocator",
    "Fontconfig",
    "ERROR:ui/display",
    "GetVSyncParametersIfAvailable",
    "GPU process",
    "google_apis/gcm",
    "DEPRECATED_ENDPOINT",
    "bytes written to file",
)


def _filter_stderr(stderr: str) -> str:
    lines = [
        line
        for line in stderr.strip().splitlines()
        if not any(token in line for token in _BENIGN_STDERR_TOKENS)
    ]
    return "\n".join(lines)


def render_pdf(
    html_path: Path,
    pdf_path: Path,
    browser_path: str,
    *,
    offline: bool = False,
    budget_ms: int = 20000,
    timeout_s: int = 180,
) -> tuple[int, str]:
    """Print an HTML deck to PDF via headless Chromium with a deterministic 1920x1080 viewport."""
    profile_dir = tempfile.mkdtemp(prefix="html-deck-to-pdf-")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        browser_path,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-background-networking",
        "--hide-scrollbars",
        f"--user-data-dir={profile_dir}",
        "--window-size=1920,1080",
        f"--virtual-time-budget={budget_ms}",
        "--run-all-compositor-stages-before-draw",
        f"--print-to-pdf={pdf_path}",
        "--print-to-pdf-no-header",
    ]
    if offline:
        cmd.append("--host-resolver-rules=MAP * ~NOTFOUND")
    cmd.append(html_path.resolve().as_uri())

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return 124, f"Render timed out after {timeout_s}s"
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)

    err = _filter_stderr(proc.stderr or "")
    if not pdf_path.exists():
        return proc.returncode or 1, err or "Browser exited without producing a PDF file"
    return proc.returncode, err


def verify_pdf(pdf_path: Path, expect_pages: Optional[int]) -> tuple[list[CheckResult], dict[str, Any]]:
    """Verify page count, 16:9 geometry, and non-blank ink ratio using optional PyMuPDF."""
    try:
        import fitz  # type: ignore[import-not-found]
    except ImportError:
        return (
            [
                CheckResult(
                    "warn",
                    "VERIFY_SKIPPED",
                    'PyMuPDF is not installed; skipping PDF geometry/ink checks. '
                    'Install with `pip install "html-deck-to-pdf[verify] @ '
                    'git+https://github.com/supereric918/html-deck-to-pdf.git"` '
                    '(or `pip install pymupdf`).',
                )
            ],
            {},
        )

    results: list[CheckResult] = []
    bad_sizes: list[str] = []
    blanks: list[str] = []
    ink_values: list[float] = []

    with fitz.open(pdf_path) as doc:
        page_count = len(doc)
        if page_count == 0:
            return (
                [CheckResult("error", "EMPTY_PDF", "Rendered PDF contains 0 pages.")],
                {"pages": 0, "size_ok": False, "pages_ok": False, "no_blank": False},
            )

        first_w = round(doc[0].rect.width)
        first_h = round(doc[0].rect.height)

        for idx, page in enumerate(doc, 1):
            rect = page.rect
            ratio = (rect.width / rect.height) if rect.height else 0.0
            ratio_ok = abs(ratio - TARGET_RATIO) <= RATIO_TOL
            canonical_ok = (
                abs(rect.width - CANONICAL_PT_W) <= CANONICAL_TOL_PT
                and abs(rect.height - CANONICAL_PT_H) <= CANONICAL_TOL_PT
            )
            if not (canonical_ok or ratio_ok):
                bad_sizes.append(f"P{idx}:{rect.width:.0f}x{rect.height:.0f}pt")

            ink = 0.0
            pix = page.get_pixmap(dpi=36)
            if pix.width * pix.height > 0:
                data = pix.samples
                step = pix.n
                counts = Counter(data[k : k + step] for k in range(0, len(data), step * 7))
                if counts:
                    _, bg_count = counts.most_common(1)[0]
                    total_samples = sum(counts.values())
                    ink = 1.0 - (bg_count / max(1, total_samples))
            if ink < MIN_INK_RATIO:
                blanks.append(f"P{idx}({ink * 100:.2f}%)")
            ink_values.append(round(ink * 100.0, 2))

    info: dict[str, Any] = {
        "pages": page_count,
        "w": first_w,
        "h": first_h,
        "ink": ink_values,
        "ink_min": min(ink_values) if ink_values else None,
        "ink_max": max(ink_values) if ink_values else None,
        "size_ok": not bad_sizes,
        "pages_ok": (expect_pages is None) or (page_count == expect_pages),
        "no_blank": not blanks,
    }

    if bad_sizes:
        results.append(
            CheckResult(
                "error",
                "PDF_RATIO",
                f"{len(bad_sizes)} page(s) are not 16:9: {', '.join(bad_sizes[:4])}",
            )
        )
    elif (
        abs(first_w - CANONICAL_PT_W) <= CANONICAL_TOL_PT
        and abs(first_h - CANONICAL_PT_H) <= CANONICAL_TOL_PT
    ):
        results.append(
            CheckResult(
                "ok",
                "PDF_SIZE",
                f"{page_count} page(s) at canonical 1920x1080px (1440x810pt, exact 16:9)",
            )
        )
    else:
        results.append(
            CheckResult(
                "ok",
                "PDF_SIZE",
                f"{page_count} page(s) at {first_w}x{first_h}pt (16:9 full-bleed)",
            )
        )

    if expect_pages is not None:
        if page_count != expect_pages:
            results.append(
                CheckResult(
                    "error",
                    "PDF_PAGE_COUNT",
                    f"PDF has {page_count} page(s), expected {expect_pages} slide(s): "
                    "check for overflow or duplicate page breaks.",
                )
            )
        else:
            results.append(
                CheckResult(
                    "ok",
                    "PDF_PAGE_COUNT",
                    f"Page count matches detected slides ({page_count} == {expect_pages})",
                )
            )

    if blanks:
        results.append(
            CheckResult(
                "error",
                "PDF_BLANK",
                f"{len(blanks)} near-blank page(s) detected: {', '.join(blanks[:4])}",
            )
        )
    elif info["ink_min"] is not None:
        results.append(
            CheckResult(
                "ok",
                "PDF_INK",
                f"Ink coverage {info['ink_min']}%–{info['ink_max']}% across all pages (no blank pages)",
            )
        )

    return results, info
