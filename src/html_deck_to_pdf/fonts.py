"""Subset and localize Google Fonts stylesheets so HTML decks print deterministically offline."""

from __future__ import annotations

import html as html_lib
import os
import re
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Optional

CHROME_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_GOOGLE_CSS2_RE = re.compile(r'https://fonts\.googleapis\.com/css2\?[^"\'\s>]+')
_LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.IGNORECASE | re.DOTALL)
_FONT_FACE_SPLIT_RE = re.compile(r"(?=@font-face\b)", re.IGNORECASE)
_GSTATIC_URL_RE = re.compile(r"""url\(\s*['"]?(https://fonts\.gstatic\.com/[^)'"]+)['"]?\s*\)""")
_UNICODE_RANGE_RE = re.compile(r"unicode-range\s*:\s*([^;}]+)", re.IGNORECASE)
_FONT_FAMILY_RE = re.compile(r"font-family\s*:\s*['\"]?([^;'\"]+)", re.IGNORECASE)
_FONT_WEIGHT_RE = re.compile(r"font-weight\s*:\s*(\d+)", re.IGNORECASE)
_FONT_STYLE_RE = re.compile(r"font-style\s*:\s*([a-zA-Z]+)", re.IGNORECASE)
_SRC_DECL_RE = re.compile(r"src\s*:\s*[^;]+;", re.IGNORECASE)


@dataclass(frozen=True)
class FontAsset:
    """Single retained `@font-face` slice and its download URL."""

    url: str
    filename: str
    css_block: str


@dataclass(frozen=True)
class LocalizeSummary:
    """Result summary returned by `localize_html_fonts`."""

    links_found: int
    total_faces: int
    kept_faces: int
    downloaded: int
    failed: int
    total_bytes: int
    fonts_dir: Optional[Path]
    output_html: Optional[Path]
    backup_path: Optional[Path]
    dry_run: bool
    failed_files: tuple[str, ...] = ()


def default_fetch(url: str, *, binary: bool = False, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": CHROME_UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    return data if binary else data.decode("utf-8", "replace")


def extract_google_font_links(raw_html: str) -> list[str]:
    """Return deduplicated, HTML-unescaped Google Fonts CSS2 URLs preserving order."""
    seen: set[str] = set()
    links: list[str] = []
    for match in _GOOGLE_CSS2_RE.findall(raw_html):
        unescaped = html_lib.unescape(match)
        if unescaped not in seen:
            seen.add(unescaped)
            links.append(unescaped)
    return links


def doc_charset(raw_html: str) -> set[int]:
    """Collect Unicode code points appearing in document text (HTML tags stripped, entities decoded)."""
    text = re.sub(r"<[^>]+>", " ", raw_html)
    decoded = html_lib.unescape(text)
    return {ord(ch) for ch in decoded}


def parse_unicode_ranges(spec: str) -> list[tuple[int, int]]:
    """Parse CSS `unicode-range` specs such as `U+4E00-9FFF, U+3000-303F, U+4??, U+0020`."""
    ranges: list[tuple[int, int]] = []
    for token in spec.split(","):
        cleaned = token.strip().lower().replace("u+", "")
        if not cleaned:
            continue
        try:
            if "?" in cleaned:
                lo = int(cleaned.replace("?", "0"), 16)
                hi = int(cleaned.replace("?", "f"), 16)
            elif "-" in cleaned:
                start, end = cleaned.split("-", 1)
                lo, hi = int(start, 16), int(end, 16)
            else:
                lo = hi = int(cleaned, 16)
        except ValueError:
            continue
        if lo > hi:
            lo, hi = hi, lo
        ranges.append((lo, hi))
    return ranges


def _range_hits_charset(ranges: list[tuple[int, int]], charset: set[int]) -> bool:
    if not ranges:
        return True
    for codepoint in charset:
        for lo, hi in ranges:
            if lo <= codepoint <= hi:
                return True
    return False


def filter_font_blocks(
    css: str,
    charset: set[int],
    *,
    keep_all: bool = False,
    start_index: int = 1,
) -> tuple[list[FontAsset], int]:
    """Filter `@font-face` blocks by `unicode-range` overlap with `charset`.

    Returns `(kept_assets, total_faces_seen)`.
    """
    assets: list[FontAsset] = []
    total_faces = 0
    counter = start_index

    for block in _FONT_FACE_SPLIT_RE.split(css):
        if "@font-face" not in block.lower():
            continue
        total_faces += 1
        urls = _GSTATIC_URL_RE.findall(block)
        if not urls:
            continue

        if not keep_all:
            range_match = _UNICODE_RANGE_RE.search(block)
            if range_match:
                ranges = parse_unicode_ranges(range_match.group(1))
                if not _range_hits_charset(ranges, charset):
                    continue

        fam_match = _FONT_FAMILY_RE.search(block)
        wgt_match = _FONT_WEIGHT_RE.search(block)
        style_match = _FONT_STYLE_RE.search(block)

        family = re.sub(r"[^A-Za-z0-9]+", "", fam_match.group(1) if fam_match else "font") or "font"
        style = (style_match.group(1).lower() if style_match else "normal")
        weight = wgt_match.group(1) if wgt_match else "400"
        style_part = "" if style == "normal" else f"-{style}"
        filename = f"{family}{style_part}-{weight}-{counter}.woff2"
        counter += 1

        rewritten = _SRC_DECL_RE.sub(f"src: url({filename}) format('woff2');", block).strip()
        assets.append(FontAsset(url=urls[0], filename=filename, css_block=rewritten))

    return assets, total_faces


def backup_file(path: Path) -> Path:
    """Create a non-clobbering `.bak` copy alongside `path`."""
    candidate = path.with_name(path.name + ".bak")
    idx = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.{idx}.bak")
        idx += 1
    shutil.copy2(path, candidate)
    return candidate


def _rewrite_html_links(raw_html: str, css_href: str) -> str:
    """Rewrite the first Google Fonts CSS2 `<link>` to `css_href` and remove duplicate `<link>` tags."""
    replaced_link = False
    drop_spans: list[tuple[int, int]] = []

    for match in _LINK_TAG_RE.finditer(raw_html):
        tag = match.group(0)
        if not _GOOGLE_CSS2_RE.search(tag):
            continue
        if not replaced_link:
            replaced_link = True
            continue
        start, end = match.span()
        # Drop the entire line when a duplicate <link> sits alone on it.
        line_start = raw_html.rfind("\n", 0, start) + 1
        line_end = raw_html.find("\n", end)
        if line_end == -1:
            line_end = len(raw_html)
        if not raw_html[line_start:start].strip() and not raw_html[end:line_end].strip():
            drop_spans.append((line_start, min(line_end + 1, len(raw_html))))
        else:
            drop_spans.append((start, end))

    if not replaced_link:
        return _GOOGLE_CSS2_RE.sub(lambda _m: css_href, raw_html)

    # Remove duplicate <link> spans from back to front so offsets stay valid.
    parts = raw_html
    for start, end in reversed(drop_spans):
        parts = parts[:start] + parts[end:]

    def _rewrite_first(match: re.Match[str]) -> str:
        tag = match.group(0)
        if _GOOGLE_CSS2_RE.search(tag):
            return _GOOGLE_CSS2_RE.sub(lambda _m: css_href, tag)
        return tag

    parts = _LINK_TAG_RE.sub(_rewrite_first, parts)
    return _GOOGLE_CSS2_RE.sub(lambda _m: css_href, parts)


def _compute_css_href(html_out: Path, fonts_dir: Path) -> str:
    css_path = fonts_dir / "fonts.css"
    try:
        rel = os.path.relpath(css_path, start=html_out.parent)
    except ValueError:
        return css_path.resolve().as_posix()
    return PurePosixPath(Path(rel).as_posix()).as_posix()


def localize_html_fonts(
    src_path: Path,
    *,
    fonts_dir_rel: str = "assets/fonts",
    dry_run: bool = False,
    keep_all: bool = False,
    in_place: bool = False,
    backup: bool = False,
    out_path: Optional[Path] = None,
    fetcher: Callable[..., object] = default_fetch,
    on_warn: Optional[Callable[[str], None]] = None,
) -> LocalizeSummary:
    """Download subsetted Google Fonts locally and rewrite CSS2 references in an HTML deck."""
    raw_html = src_path.read_text(encoding="utf-8", errors="replace")
    links = extract_google_font_links(raw_html)
    if not links:
        return LocalizeSummary(
            links_found=0,
            total_faces=0,
            kept_faces=0,
            downloaded=0,
            failed=0,
            total_bytes=0,
            fonts_dir=None,
            output_html=None,
            backup_path=None,
            dry_run=dry_run,
        )

    charset = doc_charset(raw_html)
    dir_path = Path(fonts_dir_rel)
    fonts_dir = dir_path if dir_path.is_absolute() else (src_path.parent / dir_path)

    assets: list[FontAsset] = []
    total_faces = 0
    for link in links:
        css_text = str(fetcher(link, binary=False))
        kept, seen = filter_font_blocks(
            css_text,
            charset,
            keep_all=keep_all,
            start_index=len(assets) + 1,
        )
        assets.extend(kept)
        total_faces += seen

    if dry_run:
        return LocalizeSummary(
            links_found=len(links),
            total_faces=total_faces,
            kept_faces=len(assets),
            downloaded=0,
            failed=0,
            total_bytes=0,
            fonts_dir=fonts_dir,
            output_html=None,
            backup_path=None,
            dry_run=True,
        )

    fonts_dir.mkdir(parents=True, exist_ok=True)
    downloaded = 0
    failed = 0
    failed_files: list[str] = []
    total_bytes = 0
    saved_assets: list[FontAsset] = []

    for asset in assets:
        dest = fonts_dir / asset.filename
        try:
            payload = fetcher(asset.url, binary=True)
            data = payload if isinstance(payload, (bytes, bytearray)) else bytes(payload)
            dest.write_bytes(data)
            downloaded += 1
            total_bytes += len(data)
            saved_assets.append(asset)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            failed_files.append(asset.filename)
            if on_warn:
                on_warn(f"Failed to download {asset.filename}: {exc}")

    if assets and downloaded == 0:
        raise RuntimeError(
            "All font downloads failed; source HTML was left untouched. "
            "Check network connectivity and retry."
        )

    if failed > 0:
        return LocalizeSummary(
            links_found=len(links),
            total_faces=total_faces,
            kept_faces=len(assets),
            downloaded=downloaded,
            failed=failed,
            total_bytes=total_bytes,
            fonts_dir=fonts_dir,
            output_html=None,
            backup_path=None,
            dry_run=False,
            failed_files=tuple(failed_files),
        )

    (fonts_dir / "fonts.css").write_text(
        "\n".join(asset.css_block for asset in saved_assets) + "\n",
        encoding="utf-8",
    )

    if in_place:
        target_html = src_path
        bak = backup_file(src_path) if backup else None
    elif out_path is not None:
        target_html = out_path
        target_html.parent.mkdir(parents=True, exist_ok=True)
        bak = None
    else:
        target_html = src_path.with_name(f"{src_path.stem}.localized.html")
        bak = None

    css_href = _compute_css_href(target_html, fonts_dir)
    rewritten_html = _rewrite_html_links(raw_html, css_href)
    target_html.write_text(rewritten_html, encoding="utf-8")

    return LocalizeSummary(
        links_found=len(links),
        total_faces=total_faces,
        kept_faces=len(assets),
        downloaded=downloaded,
        failed=failed,
        total_bytes=total_bytes,
        fonts_dir=fonts_dir,
        output_html=target_html,
        backup_path=bak,
        dry_run=False,
    )
