from __future__ import annotations

import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from html_deck_to_pdf.layout_lint import PageLayout, Word, lint_pages, selftest  # noqa: E402


def _make_page(
    num: int,
    *,
    w: float = 960.0,
    h: float = 540.0,
    title_y: float = 60.0,
    body_h: float = 18.0,
    extra: list[Word] | None = None,
) -> PageLayout:
    words = [Word(60, title_y, 180, title_y + 36, f"Title{num}")]
    for k in range(8):
        x = 60 + 80 * (k % 4)
        y = 200 + 40 * (k // 4)
        words.append(Word(x, y, x + 50, y + body_h, f"word{k}"))
    words.append(Word(900, 500, 915, 514, str(num)))
    if extra:
        words.extend(extra)
    return PageLayout(width=w, height=h, words=words)


class TestLayoutLintRules(unittest.TestCase):
    def test_clean_deck_zero_issues(self) -> None:
        pages = [_make_page(i) for i in range(1, 6)]
        self.assertEqual(lint_pages(pages), [])

    def test_detects_all_rules(self) -> None:
        pages = [
            _make_page(1),
            _make_page(2),
            _make_page(3, title_y=120),                                # BASELINE
            _make_page(4, extra=[Word(900, 20, 915, 34, "4")]),        # PAGENUM
            _make_page(5, extra=[Word(920, 300, 958, 318, "OVER")]),   # EDGE right
            _make_page(6, extra=[Word(200, 2, 260, 18, "TOP")]),       # EDGE top
            _make_page(7, body_h=4.0),                                 # TINY
            PageLayout(960, 540, [Word(60, 60, 70, 80, "x")]),         # SPARSE
        ]
        got = {(i.page, i.rule) for i in lint_pages(pages)}
        for expected in [
            (3, "BASELINE"),
            (4, "PAGENUM"),
            (5, "EDGE"),
            (6, "EDGE"),
            (7, "TINY"),
            (8, "SPARSE"),
        ]:
            self.assertIn(expected, got)

    def test_ratio_and_notext(self) -> None:
        raster_43 = [PageLayout(800, 600, []), PageLayout(800, 600, [])]
        issues = lint_pages(raster_43)
        rules = {(i.page, i.rule) for i in issues}
        self.assertIn((0, "NOTEXT"), rules)
        self.assertIn((1, "RATIO"), rules)
        self.assertIn((2, "RATIO"), rules)

    @unittest.skipUnless(shutil.which("pdftotext"), "poppler pdftotext not installed")
    def test_pdftotext_selftest(self) -> None:
        msg = selftest()
        self.assertIn("selftest OK", msg)

    @unittest.skipUnless(shutil.which("pdftotext"), "poppler pdftotext not installed")
    def test_read_pages_handles_leading_dash_filename(self) -> None:
        import os
        import tempfile

        from html_deck_to_pdf.layout_lint import _sample_body_page, build_sample_pdf, read_pages

        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "-leading-dash.pdf"
            build_sample_pdf(pdf, [_sample_body_page(1)])
            prev_cwd = os.getcwd()
            try:
                os.chdir(tmp)
                pages = read_pages("-leading-dash.pdf")
            finally:
                os.chdir(prev_cwd)
            self.assertEqual(len(pages), 1)
            self.assertGreater(len(pages[0].words), 0)


if __name__ == "__main__":
    unittest.main()
