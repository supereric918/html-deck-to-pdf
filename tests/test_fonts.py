from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from html_deck_to_pdf.fonts import (  # noqa: E402
    _compute_css_href,
    backup_file,
    doc_charset,
    extract_google_font_links,
    filter_font_blocks,
    localize_html_fonts,
    parse_unicode_ranges,
)

FAKE_GOOGLE_CSS = """
/* latin */
@font-face {
  font-family: 'Inter';
  font-style: normal;
  font-weight: 400;
  font-display: swap;
  src: url(https://fonts.gstatic.com/s/inter/v18/latin.woff2) format('woff2');
  unicode-range: U+0000-00FF, U+2014;
}
/* cyrillic */
@font-face {
  font-family: 'Inter';
  font-style: normal;
  font-weight: 400;
  font-display: swap;
  src: url(https://fonts.gstatic.com/s/inter/v18/cyrillic.woff2) format('woff2');
  unicode-range: U+0400-04FF;
}
/* cjk-wildcard */
@font-face {
  font-family: 'Noto Sans SC';
  font-style: italic;
  font-weight: 700;
  font-display: swap;
  src: url(https://fonts.gstatic.com/s/notosanssc/v37/cjk.woff2) format('woff2');
  unicode-range: U+4E??;
}
"""


class TestFontsSubsetting(unittest.TestCase):
    def test_extract_links_unescapes_amp_and_deduplicates(self) -> None:
        raw = (
            '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400'
            '&amp;family=JetBrains+Mono&amp;display=swap" rel="stylesheet">'
            '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400'
            '&family=JetBrains+Mono&display=swap" rel="stylesheet">'
        )
        links = extract_google_font_links(raw)
        self.assertEqual(len(links), 1)
        self.assertIn("&family=JetBrains+Mono", links[0])
        self.assertNotIn("&amp;", links[0])

    def test_parse_unicode_ranges(self) -> None:
        ranges = parse_unicode_ranges("U+4E00-9FFF, U+3000-303F, U+4??, U+0020")
        self.assertEqual(
            ranges,
            [
                (0x4E00, 0x9FFF),
                (0x3000, 0x303F),
                (0x0400, 0x04FF),
                (0x0020, 0x0020),
            ],
        )

    def test_parse_unicode_ranges_skips_invalid_hex(self) -> None:
        ranges = parse_unicode_ranges("U+ZZZZ, U+0020, U+12-XYZ, U+4?Z, U+0041-005A")
        self.assertEqual(ranges, [(0x0020, 0x0020), (0x0041, 0x005A)])

    def test_doc_charset_decodes_html_entities(self) -> None:
        chars = doc_charset("<p>Hello&mdash;World</p>")
        self.assertIn(ord("—"), chars)
        self.assertNotIn(ord("<"), chars)

    def test_filter_font_blocks_subsets_by_charset(self) -> None:
        charset = doc_charset("<p>Hello 中</p>")
        kept, total = filter_font_blocks(FAKE_GOOGLE_CSS, charset)
        self.assertEqual(total, 3)
        self.assertEqual(len(kept), 2)
        self.assertEqual([a.filename for a in kept], ["Inter-400-1.woff2", "NotoSansSC-italic-700-2.woff2"])
        self.assertNotIn("cyrillic", " ".join(a.url for a in kept))

        kept_all, _ = filter_font_blocks(FAKE_GOOGLE_CSS, charset, keep_all=True)
        self.assertEqual(len(kept_all), 3)

    def test_localize_dry_run_and_in_place_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = root / "deck.html"
            deck.write_text(
                '<html><head><link href="https://fonts.googleapis.com/css2?'
                'family=Inter:wght@400&amp;display=swap" rel="stylesheet">'
                "</head><body>Hello</body></html>",
                encoding="utf-8",
            )

            def fake_fetch(url: str, *, binary: bool = False):
                if binary:
                    return b"FAKEWOFF2"
                return FAKE_GOOGLE_CSS

            dry = localize_html_fonts(deck, dry_run=True, fetcher=fake_fetch)
            self.assertEqual(dry.links_found, 1)
            self.assertEqual(dry.total_faces, 3)
            self.assertEqual(dry.kept_faces, 1)
            self.assertFalse((root / "assets" / "fonts").exists())

            done = localize_html_fonts(deck, in_place=True, backup=True, fetcher=fake_fetch)
            self.assertEqual(done.downloaded, 1)
            self.assertIsNotNone(done.backup_path)
            self.assertTrue(done.backup_path.exists())
            self.assertIn("fonts.googleapis.com", done.backup_path.read_text(encoding="utf-8"))
            updated = deck.read_text(encoding="utf-8")
            self.assertIn('href="assets/fonts/fonts.css"', updated)
            self.assertNotIn("fonts.googleapis.com", updated)
            self.assertTrue((root / "assets" / "fonts" / "Inter-400-1.woff2").exists())
            self.assertTrue((root / "assets" / "fonts" / "fonts.css").exists())

    def test_backup_does_not_clobber_existing_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "deck.html"
            f.write_text("v1", encoding="utf-8")
            b1 = backup_file(f)
            f.write_text("v2", encoding="utf-8")
            b2 = backup_file(f)
            self.assertNotEqual(b1, b2)
            self.assertEqual(b1.read_text(encoding="utf-8"), "v1")
            self.assertEqual(b2.read_text(encoding="utf-8"), "v2")

    def test_all_downloads_fail_leaves_source_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "deck.html"
            original = (
                '<html><head><link href="https://fonts.googleapis.com/css2?family=Inter" '
                'rel="stylesheet"></head><body>Hi</body></html>'
            )
            deck.write_text(original, encoding="utf-8")

            def failing_fetch(url: str, *, binary: bool = False):
                if binary:
                    raise OSError("network offline")
                return FAKE_GOOGLE_CSS

            with self.assertRaises(RuntimeError):
                localize_html_fonts(deck, in_place=True, fetcher=failing_fetch)
            self.assertEqual(deck.read_text(encoding="utf-8"), original)

    def test_partial_download_failure_leaves_html_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "deck.html"
            original = (
                '<html><head><link href="https://fonts.googleapis.com/css2?family=Inter" '
                'rel="stylesheet"></head><body>Hello 中</body></html>'
            )
            deck.write_text(original, encoding="utf-8")
            warns: list[str] = []

            def partial_fetch(url: str, *, binary: bool = False):
                if binary:
                    if "notosanssc" in url:
                        raise OSError("503 unavailable")
                    return b"FAKEWOFF2"
                return FAKE_GOOGLE_CSS

            summary = localize_html_fonts(
                deck,
                in_place=True,
                backup=True,
                fetcher=partial_fetch,
                on_warn=warns.append,
            )
            self.assertEqual(summary.downloaded, 1)
            self.assertEqual(summary.failed, 1)
            self.assertEqual(summary.failed_files, ("NotoSansSC-italic-700-2.woff2",))
            self.assertIsNone(summary.output_html)
            self.assertIsNone(summary.backup_path)
            self.assertEqual(len(warns), 1)
            self.assertEqual(deck.read_text(encoding="utf-8"), original)
            self.assertFalse((Path(tmp) / "assets" / "fonts" / "fonts.css").exists())
            self.assertFalse((Path(tmp) / "deck.html.bak").exists())

    def test_compute_css_href_cross_drive_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_out = Path(tmp) / "deck.html"
            fonts_dir = Path(tmp) / "assets" / "fonts"
            with mock.patch("html_deck_to_pdf.fonts.os.path.relpath", side_effect=ValueError("diff drive")):
                href = _compute_css_href(html_out, fonts_dir)
            self.assertEqual(href, (fonts_dir / "fonts.css").resolve().as_posix())

    def test_multiple_google_font_links_keep_only_first_local_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = root / "deck.html"
            deck.write_text(
                "<html><head>\n"
                '  <link rel="preconnect" href="https://fonts.googleapis.com">\n'
                '  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
                'family=Inter:wght@400&amp;display=swap">\n'
                '  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
                'family=Noto+Sans+SC:wght@700&amp;display=swap">\n'
                '  <link\n    rel="stylesheet"\n'
                '    href="https://fonts.googleapis.com/css2?family=JetBrains+Mono&display=swap"\n'
                "  >\n"
                "</head><body>Hello 中</body></html>\n",
                encoding="utf-8",
            )

            def fake_fetch(url: str, *, binary: bool = False):
                if binary:
                    return b"FAKEWOFF2"
                return FAKE_GOOGLE_CSS

            summary = localize_html_fonts(deck, in_place=True, fetcher=fake_fetch)
            updated = deck.read_text(encoding="utf-8")
            self.assertEqual(summary.links_found, 3)
            self.assertEqual(updated.count('href="assets/fonts/fonts.css"'), 1)
            self.assertIn('rel="preconnect" href="https://fonts.googleapis.com"', updated)
            self.assertNotIn("fonts.googleapis.com/css2", updated)
            self.assertNotIn("JetBrains", updated)


if __name__ == "__main__":
    unittest.main()
