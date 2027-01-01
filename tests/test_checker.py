from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from html_deck_to_pdf.checker import check_html, check_html_text, parse_page_size  # noqa: E402


class TestPageSizeParsing(unittest.TestCase):
    def test_169_units_px_pt_mm_in_cm(self) -> None:
        cases = [
            "size: 1920px 1080px; margin: 0;",
            "size: 1440pt 810pt; margin: 0;",
            "size: 423.33mm 238.13mm; margin: 0;",
            "size: 20in 11.25in; margin: 0;",
            "size: 32cm 18cm; margin: 0;",
            "size: 1920px 810pt; margin: 0;",  # mixed units (exact 16:9)
        ]
        for rule in cases:
            with self.subTest(rule=rule):
                ok, label, dims = parse_page_size(rule)
                self.assertTrue(ok, f"Expected 16:9 for {rule}, got {label} / {dims}")
                self.assertIsNotNone(dims)

    def test_non_169_and_landscape_only_rejected(self) -> None:
        for rule in [
            "size: landscape; margin: 0;",
            "size: 1024px 768px; margin: 0;",
            "size: 297mm 210mm; margin: 0;",   # A4 landscape
            "size: 11in 8.5in; margin: 0;",    # US Letter landscape
            "size: 1920px 1080pt; margin: 0;", # mixed units that are NOT 16:9
        ]:
            with self.subTest(rule=rule):
                ok, _, _ = parse_page_size(rule)
                self.assertFalse(ok, f"Expected rejection for {rule}")


class TestHtmlChecker(unittest.TestCase):
    def test_valid_deck_zero_errors_zero_warnings(self) -> None:
        html = """<!DOCTYPE html>
<html>
<head>
<style>
  @page { size: 1920px 1080px; margin: 0; }
  @media screen and (max-width: 860px) { .grid { display: block; } }
  @media print { .slide { break-after: page; } }
</style>
</head>
<body>
  <section class="slide">One</section>
  <section class="slide">Two</section>
</body>
</html>"""
        results, count = check_html_text(html)
        self.assertEqual(count, 2)
        self.assertEqual([r for r in results if r.level in ("error", "warn")], [])

    def test_detects_missing_page_and_naked_breakpoint_and_dynamic_js(self) -> None:
        html = """<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  @media (max-width: 860px) { .grid { display: block; } }
  /* @page { size: 1920px 1080px; margin: 0; } */
</style>
</head>
<body>
  <div class='frame'>A</div>
  <div class='frame'>B</div>
  <script>document.head.insertAdjacentHTML("beforeend", "<style>@page{size:100px 100px}</style>");</script>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter&display=swap">
</body>
</html>"""
        results, count = check_html_text(html)
        codes = {r.code for r in results}
        self.assertEqual(count, 2)
        self.assertIn("PAGE_MISSING", codes)
        self.assertIn("NAKED_BREAKPOINT", codes)
        self.assertIn("MEDIA_PRINT_MISSING", codes)
        self.assertIn("DYNAMIC_PAGE", codes)
        self.assertIn("EXTERNAL_ASSETS", codes)
        self.assertIn("VIEWPORT_META", codes)

    def test_ignores_code_examples_and_js_comments(self) -> None:
        html = """<html><head><style>
@page { size: 423.33mm 238.13mm; margin: 0; }
@media print { .slide { display: block; } }
</style></head><body>
<div class="slide"><code>&lt;img src="missing.png"&gt;</code><pre>https://example.com/a.js</pre></div>
<script>
  // Never dynamically inject @page here
  /* Also ignore @page in block comments */
  console.log("ok");
</script>
</body></html>"""
        results, count = check_html_text(html)
        codes = {r.code for r in results}
        self.assertEqual(count, 1)
        self.assertNotIn("DYNAMIC_PAGE", codes)
        self.assertNotIn("EXTERNAL_ASSETS", codes)

    def test_local_asset_verification_with_query_string(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "style.css").write_text("body {}", encoding="utf-8")
            deck = root / "deck.html"
            deck.write_text(
                """<html><head>
<link rel="stylesheet" href="style.css?v=2">
<img src="missing-hero.png">
<style>@page{size:1920px 1080px;margin:0}@media print{}</style>
</head><body><section class="slide">1</section></body></html>""",
                encoding="utf-8",
            )
            results, _ = check_html(deck)
            missing = [r for r in results if r.code == "LOCAL_ASSET_MISSING"]
            self.assertEqual(len(missing), 1)
            self.assertIn("missing-hero.png", missing[0].message)
            self.assertNotIn("style.css", missing[0].message)

    def test_demo_deck_passes_cleanly(self) -> None:
        demo = Path(__file__).resolve().parents[1] / "examples" / "demo-deck.html"
        results, count = check_html(demo)
        self.assertEqual(count, 3)
        self.assertEqual([r for r in results if r.level == "error"], [])
        self.assertEqual([r for r in results if r.level == "warn"], [])

    def test_linked_local_stylesheet_included_in_page_and_media_checks(self) -> None:
        css_src = (
            Path(__file__).resolve().parents[1]
            / "src"
            / "html_deck_to_pdf"
            / "data"
            / "print-169.css"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "print-169.css").write_text(css_src.read_text(encoding="utf-8"), encoding="utf-8")
            deck = root / "deck.html"
            deck.write_text(
                '<html><head><link rel="stylesheet" href="print-169.css?v=1"></head>'
                '<body><section class="slide">One</section></body></html>',
                encoding="utf-8",
            )
            results, count = check_html(deck)
            self.assertEqual(count, 1)
            codes = {r.code for r in results}
            self.assertIn("PAGE_SIZE", codes)
            self.assertIn("MEDIA_PRINT", codes)
            self.assertIn("LOCAL_ASSETS", codes)
            self.assertEqual([r for r in results if r.level in ("error", "warn")], [])

    def test_compound_media_query_detected_as_naked_breakpoint(self) -> None:
        html = """<html><head><style>
@page { size: 1920px 1080px; margin: 0; }
@media print { .slide { display: block; } }
@media (min-width: 100px) and (max-width: 860px) { .grid { display: block; } }
@media screen and (min-width: 100px) and (max-width: 860px) { .ok { display: block; } }
@media screen and (max-width: 600px), (max-width: 860px) { .mix { display: block; } }
</style></head><body><section class="slide">1</section></body></html>"""
        results, _ = check_html_text(html)
        naked = [r for r in results if r.code == "NAKED_BREAKPOINT"]
        self.assertEqual(len(naked), 1)
        self.assertIn("Found 2 unscoped max-width breakpoint(s)", naked[0].message)

    def test_page_pseudo_classes_accepted_without_page_missing(self) -> None:
        html_size = """<html><head><style>
@page :first { size: 1920px 1080px; margin: 0; }
@page :left { margin: 0; }
@media print { .slide { display: block; } }
</style></head><body><section class="slide">1</section></body></html>"""
        results, _ = check_html_text(html_size)
        codes = {r.code for r in results}
        self.assertNotIn("PAGE_MISSING", codes)
        self.assertIn("PAGE_SIZE", codes)

        html_margin_only = """<html><head><style>
@page :first { margin: 0; }
@media print { .slide { display: block; } }
</style></head><body><section class="slide">1</section></body></html>"""
        results2, _ = check_html_text(html_margin_only)
        codes2 = {r.code for r in results2}
        self.assertNotIn("PAGE_MISSING", codes2)
        self.assertIn("PAGE_RATIO", codes2)

    def test_stylesheet_path_traversal_and_absolute_paths_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp)
            secret_css = outer / "secret.css"
            secret_css.write_text("@page { size: 1920px 1080px; margin: 0; }", encoding="utf-8")
            deck_dir = outer / "deck-dir"
            deck_dir.mkdir()
            deck = deck_dir / "deck.html"
            deck.write_text(
                f'<html><head>'
                f'<link rel="stylesheet" href="../secret.css">'
                f'<link rel="stylesheet" href="{secret_css.resolve()}">'
                f'</head><body><section class="slide">One</section></body></html>',
                encoding="utf-8",
            )
            results, _ = check_html(deck)
            codes = {r.code for r in results}
            self.assertIn("PAGE_MISSING", codes)
            self.assertNotIn("PAGE_SIZE", codes)


if __name__ == "__main__":
    unittest.main()
