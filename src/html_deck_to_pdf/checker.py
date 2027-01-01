"""Static pre-flight checks for 16:9 HTML slide decks."""

from __future__ import annotations

import os
import re
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

TARGET_RATIO = 16.0 / 9.0
RATIO_TOL = 0.004  # Allows minor rounding in mm/in equivalents (e.g. 423.33mm x 238.13mm)

UNIT_TO_PT = {
    "px": 0.75,            # 1 px = 0.75 pt @96dpi
    "pt": 1.0,
    "mm": 72.0 / 25.4,
    "cm": 72.0 / 2.54,
    "in": 72.0,
}

SLIDE_CLASS_PATTERNS: list[tuple[str, str]] = [
    ("slide", r'class\s*=\s*["\'][^"\']*(?<![\w-])slide(?![\w-])[^"\']*["\']'),
    ("frame", r'class\s*=\s*["\'][^"\']*(?<![\w-])frame(?![\w-])[^"\']*["\']'),
    ("s", r'class\s*=\s*["\'][^"\']*(?<![\w-])s(?![\w-])[^"\']*["\']'),
]

_LOCAL_ASSET_RE = re.compile(
    r'(?:href|src)\s*=\s*["\']'
    r'([^"\'#:?]+\.(?:css|js|png|jpe?g|webp|gif|svg|woff2?|ttf|otf))'
    r'(?:\?[^"\']*)?["\']',
    re.IGNORECASE,
)
_LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE | re.DOTALL)
_REL_ATTR_RE = re.compile(r"""\brel\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""", re.IGNORECASE)
_HREF_ATTR_RE = re.compile(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""", re.IGNORECASE)
_EXT_ATTR_RE = re.compile(r'(?:href|src)\s*=\s*["\'](https?://[^"\']+)["\']', re.IGNORECASE)
_EXT_IMPORT_RE = re.compile(r'@import\s+url\(\s*[\'"]?(https?://[^)\'"]+)', re.IGNORECASE)
_PAGE_RULE_RE = re.compile(r"@page\b[^{;@]*\{([^}]*)\}", re.IGNORECASE)
_PAGE_SIZE_RE = re.compile(
    r"size\s*:\s*([\d.]+)\s*(px|pt|mm|cm|in)\s+([\d.]+)\s*(px|pt|mm|cm|in)",
    re.IGNORECASE,
)
_MEDIA_PRINT_RE = re.compile(r"@media\s+print\b", re.IGNORECASE)
_MEDIA_HEADER_RE = re.compile(r"@media\s*([^{]+)\{", re.IGNORECASE)
_SCOPED_MEDIA_PREFIX_RE = re.compile(
    r"^(?:(?:only\s+)?(?:screen|print|speech)|not\s+print)\b",
    re.IGNORECASE,
)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.IGNORECASE | re.DOTALL)
_SCRIPT_BLOCK_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_CODE_BLOCK_RE = re.compile(r"<(pre|code)\b.*?</\1>", re.IGNORECASE | re.DOTALL)
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_JS_LINE_COMMENT_RE = re.compile(r"^\s*//.*$", re.MULTILINE)


Level = Literal["ok", "warn", "error"]


@dataclass(frozen=True)
class CheckResult:
    """Single static check or PDF verification finding."""

    level: Level
    code: str
    message: str


def _strip_comments_and_code(raw: str) -> str:
    cleaned = _HTML_COMMENT_RE.sub("", raw)
    return _CODE_BLOCK_RE.sub("", cleaned)


def _extract_css_text(scan_html: str, base_dir: Optional[Path] = None) -> str:
    without_scripts = _SCRIPT_BLOCK_RE.sub("", scan_html)
    chunks = list(_STYLE_BLOCK_RE.findall(without_scripts))
    if base_dir is not None:
        try:
            base_root = base_dir.resolve()
        except OSError:
            base_root = base_dir
        seen_paths: set[Path] = set()
        for tag in _LINK_TAG_RE.findall(without_scripts):
            rel_match = _REL_ATTR_RE.search(tag)
            href_match = _HREF_ATTR_RE.search(tag)
            if not rel_match or not href_match:
                continue
            rel_val = (rel_match.group(1) or rel_match.group(2) or rel_match.group(3) or "").lower()
            if "stylesheet" not in rel_val.split():
                continue
            raw_href = (href_match.group(1) or href_match.group(2) or href_match.group(3) or "").strip()
            if not raw_href or raw_href.startswith(("http://", "https://", "//", "data:")):
                continue
            clean_href = raw_href.split("#", 1)[0].split("?", 1)[0]
            if not clean_href.lower().endswith(".css"):
                continue
            unquoted_href = urllib.parse.unquote(clean_href)
            if os.path.isabs(unquoted_href) or unquoted_href.startswith(("/", "\\")):
                continue
            css_path = base_root / unquoted_href
            try:
                resolved = css_path.resolve()
            except OSError:
                continue
            try:
                if os.path.commonpath([str(base_root), str(resolved)]) != str(base_root):
                    continue
            except ValueError:
                continue
            if resolved in seen_paths or not resolved.is_file():
                continue
            seen_paths.add(resolved)
            chunks.append(resolved.read_text(encoding="utf-8", errors="replace"))
    css = "\n".join(chunks)
    return _CSS_COMMENT_RE.sub("", css)


def _find_naked_breakpoints(css_text: str) -> list[str]:
    hits: list[str] = []
    for raw_list in _MEDIA_HEADER_RE.findall(css_text):
        for branch in raw_list.split(","):
            normalized = " ".join(branch.strip().split())
            if "max-width" not in normalized.lower():
                continue
            if _SCOPED_MEDIA_PREFIX_RE.match(normalized):
                continue
            hits.append(f"@media {normalized}")
    return hits


def parse_page_size(rule_body: str) -> tuple[bool, str, Optional[tuple[float, float]]]:
    """Check whether a CSS `@page` body declares a 16:9 size (px/pt/mm/cm/in).

    Both dimensions are converted to points before comparing the aspect ratio so
    even mixed units (for example `1920px 810pt`) are evaluated accurately.
    """
    match = _PAGE_SIZE_RE.search(rule_body)
    if not match:
        return False, "", None

    w_val, w_unit = float(match.group(1)), match.group(2).lower()
    h_val, h_unit = float(match.group(3)), match.group(4).lower()
    w_pt = w_val * UNIT_TO_PT[w_unit]
    h_pt = h_val * UNIT_TO_PT[h_unit]
    ratio = (w_pt / h_pt) if h_pt > 0 else 0.0
    is_169 = abs(ratio - TARGET_RATIO) <= RATIO_TOL
    label = f"{match.group(1)}{w_unit} x {match.group(3)}{h_unit}"
    return is_169, label, (w_pt, h_pt)


def check_html_text(raw: str, base_dir: Optional[Path] = None) -> tuple[list[CheckResult], Optional[int]]:
    """Run all static checks on HTML content and return `(results, estimated_slide_count)`."""
    results: list[CheckResult] = []
    head = raw[: raw.lower().find("</head>") + 7] if "</head>" in raw.lower() else raw
    scan = _strip_comments_and_code(raw)
    css_text = _extract_css_text(scan, base_dir=base_dir)

    # 1) Explicit @page 16:9 sizing
    pages = _PAGE_RULE_RE.findall(css_text)
    parsed_pages = [parse_page_size(body) for body in pages]
    if not pages:
        results.append(
            CheckResult(
                "error",
                "PAGE_MISSING",
                "Missing @page rule: browsers will fall back to default paper size (A4/Letter) "
                "and leave dead margins. Add `@page { size: 1920px 1080px; margin: 0; }`.",
            )
        )
    elif any(ok for ok, _, _ in parsed_pages):
        _, label, _ = next(item for item in parsed_pages if item[0])
        results.append(CheckResult("ok", "PAGE_SIZE", f"@page locks a 16:9 canvas ({label})"))
    else:
        sample = pages[0].strip().replace("\n", " ")[:60]
        results.append(
            CheckResult(
                "error",
                "PAGE_RATIO",
                f"@page found but size is not 16:9 ({sample}). "
                "Use `@page { size: 1920px 1080px; margin: 0; }` or an equivalent pt/mm/in size.",
            )
        )

    # 2) @media print block
    if _MEDIA_PRINT_RE.search(css_text):
        results.append(CheckResult("ok", "MEDIA_PRINT", "@media print block present"))
    else:
        results.append(
            CheckResult(
                "warn",
                "MEDIA_PRINT_MISSING",
                "No @media print block found: interactive slide decks often print only the active slide.",
            )
        )

    # 3) Bare responsive breakpoints triggered by paper width during printing
    naked = _find_naked_breakpoints(css_text)
    if naked:
        sample = naked[0][:60]
        results.append(
            CheckResult(
                "error",
                "NAKED_BREAKPOINT",
                f"Found {len(naked)} unscoped max-width breakpoint(s) (e.g. `{sample}`). "
                "Scope them to `@media screen and (max-width: ...)` so printing does not "
                "collapse to mobile layout.",
            )
        )

    # 4) Dynamic @page injection via JS
    js_blocks = _SCRIPT_BLOCK_RE.findall(scan)
    js_page_hits = []
    for block in js_blocks:
        clean_js = _JS_LINE_COMMENT_RE.sub("", _CSS_COMMENT_RE.sub("", block))
        if "@page" in clean_js:
            js_page_hits.append(clean_js)
    if js_page_hits:
        results.append(
            CheckResult(
                "warn",
                "DYNAMIC_PAGE",
                f"{len(js_page_hits)} <script> block(s) reference @page at runtime: print size may drift "
                "with viewport dimensions. Prefer a static @page rule.",
            )
        )

    # 5) External network assets (fonts/scripts/CSS)
    external_urls = _EXT_ATTR_RE.findall(scan) + _EXT_IMPORT_RE.findall(scan)
    if external_urls:
        domains = sorted(
            {
                m.group(1)
                for url in external_urls
                for m in [re.match(r"https?://([^/]+)", url)]
                if m
            }
        )
        results.append(
            CheckResult(
                "warn",
                "EXTERNAL_ASSETS",
                f"{len(external_urls)} external URL(s) ({', '.join(domains[:5])}): offline printing may "
                "fall back to system fonts. Run `html-deck-to-pdf localize-fonts` for self-contained output.",
            )
        )

    # 6) Local asset existence check
    if base_dir is not None:
        local_refs = [
            rel
            for rel in _LOCAL_ASSET_RE.findall(scan)
            if not rel.startswith(("http", "//"))
        ]
        missing = [
            rel
            for rel in local_refs
            if not (base_dir / urllib.parse.unquote(rel)).exists()
        ]
        if missing:
            results.append(
                CheckResult(
                    "error",
                    "LOCAL_ASSET_MISSING",
                    f"Missing {len(missing)} local asset(s): {', '.join(missing[:4])}",
                )
            )
        elif local_refs:
            results.append(CheckResult("ok", "LOCAL_ASSETS", f"All {len(local_refs)} local asset(s) found"))

    # 7) Slide count detection
    counts: dict[str, int] = {}
    for label, pattern in SLIDE_CLASS_PATTERNS:
        hits = len(re.findall(pattern, scan))
        if hits > 0:
            counts[label] = hits
    slide_count = max(counts.values()) if counts else None
    if counts:
        best_class = max(counts, key=lambda key: counts[key])
        results.append(
            CheckResult(
                "ok",
                "SLIDE_COUNT",
                f"Detected {slide_count} slide(s) (via class=\"{best_class}\")",
            )
        )
    else:
        results.append(
            CheckResult(
                "warn",
                "SLIDE_COUNT_UNKNOWN",
                "Could not detect slide count (expected class slide/frame/s); "
                "PDF page count check will be skipped.",
            )
        )

    # 8) Viewport meta hint
    if "width=device-width" in head.lower():
        results.append(
            CheckResult(
                "warn",
                "VIEWPORT_META",
                "`width=device-width` found in <head>: harmless alone, but combined with bare breakpoints "
                "it can distort desktop slide prints.",
            )
        )

    return results, slide_count


def check_html(path: Path) -> tuple[list[CheckResult], Optional[int]]:
    """Run static checks against an HTML file on disk."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    return check_html_text(raw, base_dir=path.parent)
