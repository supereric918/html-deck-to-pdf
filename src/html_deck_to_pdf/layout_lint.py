"""Read-only PDF layout linter powered by Poppler's `pdftotext -bbox`.

Catches layout defects that are easy to miss until someone flips through the PDF:
  RATIO     Page aspect ratio deviates from 16:9 (tolerance: 1%)
  EDGE      Text overflows or hugs the page edge (<1.2% margin on any side)
  PAGENUM   Same page renders >=2 tokens matching the page number in header/footer bands
  BASELINE  Inner-slide title top edge jumps relative to the majority baseline (>1.2% height)
  TINY      Median word height is too small for comfortable reading (<7pt at 540pt height)
  SPARSE    Near-blank page (<5 words)
  NOTEXT    Entire PDF has no text layer (image-only PDF); only RATIO applies
"""

from __future__ import annotations

import html
import os
import re
import statistics
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Union

EDGE_FRAC = 0.012
BASELINE_FRAC = 0.012
BASELINE_MAJORITY = 0.6
TARGET_RATIO = 16.0 / 9.0
RATIO_TOL = 0.01
TINY_PT_AT_540 = 7.0

_PAGE_RE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', re.DOTALL)
_WORD_RE = re.compile(
    r'<word xMin="([\d.\-]+)" yMin="([\d.\-]+)" xMax="([\d.\-]+)" yMax="([\d.\-]+)">(.*?)</word>',
    re.DOTALL,
)
_PAGENUM_RE = re.compile(r"^(?:[Pp]\.?\s*)?(?:第)?(\d{1,3})(?:页|/\d{1,3})?$")


@dataclass(frozen=True)
class Word:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str


@dataclass(frozen=True)
class PageLayout:
    width: float
    height: float
    words: list[Word]


@dataclass(frozen=True)
class LintIssue:
    page: int
    rule: str
    detail: str

    def to_dict(self) -> dict[str, Union[int, str]]:
        return asdict(self)


def read_pages(pdf_path: Union[str, Path]) -> list[PageLayout]:
    """Extract per-page dimensions and word bounding boxes via `pdftotext -bbox`."""
    try:
        proc = subprocess.run(
            ["pdftotext", "-bbox", str(Path(pdf_path).resolve()), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "`pdftotext` (Poppler) is required for layout linting. "
            "Install via `brew install poppler` (macOS), `sudo apt install poppler-utils` (Ubuntu/Debian), "
            "or `winget install oschwartz10612.Poppler` (Windows)."
        ) from exc

    if proc.returncode != 0:
        raise RuntimeError(f"pdftotext failed: {proc.stderr.strip()[:240]}")

    pages: list[PageLayout] = []
    for match in _PAGE_RE.finditer(proc.stdout):
        w, h = float(match.group(1)), float(match.group(2))
        words = [
            Word(
                x0=float(x0),
                y0=float(y0),
                x1=float(x1),
                y1=float(y1),
                text=html.unescape(text).strip(),
            )
            for x0, y0, x1, y1, text in _WORD_RE.findall(match.group(3))
        ]
        pages.append(PageLayout(width=w, height=h, words=words))
    return pages


def lint_pages(pages: list[PageLayout]) -> list[LintIssue]:
    """Evaluate all layout rules against extracted page word boxes."""
    issues: list[LintIssue] = []

    def add(page_num: int, rule: str, detail: str) -> None:
        issues.append(LintIssue(page=page_num, rule=rule, detail=detail))

    total_pages = len(pages)
    if total_pages and sum(len(page.words) for page in pages) == 0:
        add(
            0,
            "NOTEXT",
            f"All {total_pages} page(s) lack a text layer (likely rasterized PDF); "
            "only RATIO checks apply.",
        )
        for idx, page in enumerate(pages, 1):
            if page.height and abs(page.width / page.height - TARGET_RATIO) / TARGET_RATIO > RATIO_TOL:
                add(
                    idx,
                    "RATIO",
                    f"Page is {page.width:.0f}x{page.height:.0f}pt (ratio {page.width / page.height:.3f}, "
                    "expected 16:9)",
                )
        return issues

    title_tops: dict[int, float] = {}
    for idx, page in enumerate(pages, 1):
        w, h, words = page.width, page.height, page.words
        if h and abs(w / h - TARGET_RATIO) / TARGET_RATIO > RATIO_TOL:
            add(
                idx,
                "RATIO",
                f"Page is {w:.0f}x{h:.0f}pt (ratio {w / h:.3f}, expected 16:9)",
            )
        if len(words) < 5:
            add(idx, "SPARSE", f"Only {len(words)} word(s); page looks nearly blank")
            continue

        # EDGE: text touching or crossing the 1.2% margin on any side
        mx, my = w * EDGE_FRAC, h * EDGE_FRAC
        edge_words = [
            word
            for word in words
            if word.x1 > w - mx or word.x0 < mx or word.y1 > h - my or word.y0 < my
        ]
        if edge_words:
            sample = ", ".join(word.text[:14] for word in edge_words[:3])
            add(idx, "EDGE", f"{len(edge_words)} word(s) cross or hug page edge (e.g. {sample})")

        # PAGENUM: duplicate page numbers inside top 12% or bottom 12% bands
        band_words = [word for word in words if word.y0 >= 0.88 * h or word.y1 <= 0.12 * h]
        matched_nums: list[Word] = []
        for word in band_words:
            match = _PAGENUM_RE.match(word.text)
            if match and int(match.group(1)) == idx:
                matched_nums.append(word)
        if len(matched_nums) >= 2:
            coords = ", ".join(f"{word.text}(y={word.y0:.0f})" for word in matched_nums[:4])
            add(idx, "PAGENUM", f"{len(matched_nums)} duplicate page-number tokens found: {coords}")

        # TINY: median word bounding-box height scaled to page height
        median_h = statistics.median(word.y1 - word.y0 for word in words)
        min_expected = TINY_PT_AT_540 * h / 540.0
        if median_h < min_expected:
            add(
                idx,
                "TINY",
                f"Median word height is {median_h:.1f}pt (below {min_expected:.1f}pt readability floor)",
            )

        # BASELINE candidate: top edge of largest text inside top 30%
        top_words = [word for word in words if word.y0 < 0.30 * h]
        if top_words:
            max_h = max(word.y1 - word.y0 for word in top_words)
            title_words = [word for word in top_words if (word.y1 - word.y0) >= 0.75 * max_h]
            title_tops[idx] = min(word.y0 for word in title_words)

    # BASELINE: inner slides (excluding cover and closing slide)
    inner = {idx: y for idx, y in title_tops.items() if 1 < idx < total_pages}
    if len(inner) >= 3:
        ref_h = pages[0].height
        median_y = statistics.median(inner.values())
        tol = BASELINE_FRAC * ref_h
        agree = [idx for idx, y in inner.items() if abs(y - median_y) <= tol]
        if len(agree) / float(len(inner)) >= BASELINE_MAJORITY:
            for idx, y in sorted(inner.items()):
                if abs(y - median_y) > tol:
                    add(
                        idx,
                        "BASELINE",
                        f"Title top edge at y={y:.0f}pt deviates by {abs(y - median_y):.0f}pt "
                        f"from majority baseline (y~{median_y:.0f}pt)",
                    )

    return sorted(issues, key=lambda issue: (issue.page, issue.rule))


def format_report(pdf_path: Union[str, Path], page_count: int, issues: list[LintIssue]) -> str:
    """Format a human-readable lint report."""
    name = os.path.basename(str(pdf_path))
    if not issues:
        return f"{name}: {page_count} page(s), 0 layout issues found."
    lines = [f"{name}: {page_count} page(s), {len(issues)} issue(s) found:"]
    for issue in issues:
        lines.append(f"  Page {issue.page:>2}  [{issue.rule}] {issue.detail}")
    lines.append("Note: BASELINE is heuristic (confirm visually); all other rules are strict.")
    return "\n".join(lines)


def build_sample_pdf(
    path: Union[str, Path],
    pages: list[list[tuple[float, float, float, str]]],
    width: int = 960,
    height: int = 540,
) -> None:
    """Write a minimal Type1/Helvetica PDF for offline testing and `--selftest`."""
    objs: list[str] = []
    n = len(pages)
    kids = " ".join(f"{4 + 2 * k} 0 R" for k in range(n))
    objs.append("<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>")
    objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for k, items in enumerate(pages):
        stream_lines = []
        for x, y_top, size, text in items:
            escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream_lines.append(f"BT /F1 {size} Tf {x} {height - y_top - size} Td ({escaped}) Tj ET\n")
        content = "".join(stream_lines)
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
            f"/Contents {5 + 2 * k} 0 R /Resources << /Font << /F1 3 0 R >> >> >>"
        )
        byte_len = len(content.encode("latin-1"))
        objs.append(f"<< /Length {byte_len} >>\nstream\n{content}endstream")

    body = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for idx, obj in enumerate(objs, 1):
        offsets.append(len(body))
        body.extend(f"{idx} 0 obj\n{obj}\nendobj\n".encode("latin-1"))

    xref_pos = len(body)
    body.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for offset in offsets:
        body.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))
    body.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    Path(path).write_bytes(bytes(body))


def _sample_body_page(
    num: int,
    title_y: float = 60,
    extra: Union[list[tuple[float, float, float, str]], None] = None,
    size: float = 18,
) -> list[tuple[float, float, float, str]]:
    items: list[tuple[float, float, float, str]] = [(60, title_y, 36, f"Title{num}")]
    for k in range(8):
        items.append((60 + 70 * (k % 4), 200 + 40 * (k // 4), size, f"word{k}"))
    items.append((900, 500, 14, str(num)))
    if extra:
        items.extend(extra)
    return items


def selftest() -> str:
    """Run built-in end-to-end verification against synthetic PDFs (requires `pdftotext`)."""
    with tempfile.TemporaryDirectory() as tmp:
        good = Path(tmp) / "good.pdf"
        build_sample_pdf(good, [_sample_body_page(i) for i in range(1, 6)])
        good_issues = lint_pages(read_pages(good))
        if good_issues:
            raise AssertionError(f"Expected 0 issues on valid PDF, got: {good_issues}")

        bad = Path(tmp) / "bad.pdf"
        bad_pages = [
            _sample_body_page(1),
            _sample_body_page(2),
            _sample_body_page(3, title_y=120),                       # BASELINE jump
            _sample_body_page(4, extra=[(900, 30, 14, "4")]),        # Duplicate PAGENUM
            _sample_body_page(5, extra=[(900, 300, 18, "OVERFLOWWORD")]),  # EDGE overflow
            _sample_body_page(6),
            _sample_body_page(7, size=4),                            # TINY text
            [(60, 60, 20, "x")],                                     # SPARSE page
        ]
        build_sample_pdf(bad, bad_pages)
        got = {(issue.page, issue.rule) for issue in lint_pages(read_pages(bad))}
        for expected in [(3, "BASELINE"), (4, "PAGENUM"), (5, "EDGE"), (7, "TINY"), (8, "SPARSE")]:
            if expected not in got:
                raise AssertionError(f"Expected {expected} in {sorted(got)}")

        ratio_bad = Path(tmp) / "ratio.pdf"
        build_sample_pdf(ratio_bad, [_sample_body_page(1)], width=800, height=600)
        if not any(issue.rule == "RATIO" for issue in lint_pages(read_pages(ratio_bad))):
            raise AssertionError("Expected RATIO finding on 4:3 PDF")

    return "selftest OK (clean deck: 0 issues; defective deck caught BASELINE/PAGENUM/EDGE/TINY/SPARSE/RATIO)"
