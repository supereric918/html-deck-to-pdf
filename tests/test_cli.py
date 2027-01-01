from __future__ import annotations

import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from html_deck_to_pdf import __version__  # noqa: E402
from html_deck_to_pdf.cli import main  # noqa: E402


class TestCLI(unittest.TestCase):
    def test_version_flag(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf), self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn(__version__, buf.getvalue())

    def test_check_demo_deck_exit_zero(self) -> None:
        demo = Path(__file__).resolve().parents[1] / "examples" / "demo-deck.html"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["check", str(demo)])
        self.assertEqual(rc, 0)
        self.assertIn("PASS", buf.getvalue())

    def test_check_missing_file_exit_one(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["check", "/nonexistent/missing-deck-xyz.html"])
        self.assertEqual(rc, 1)

    def test_render_out_rejects_multiple_inputs(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["render", "a.html", "b.html", "--out", "out.pdf"])
        self.assertEqual(rc, 2)

    def test_init_css_writes_and_protects_existing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "print-169.css"
            out = io.StringIO()
            with redirect_stdout(out):
                rc1 = main(["init-css", str(dest)])
            self.assertEqual(rc1, 0)
            content = dest.read_text(encoding="utf-8")
            self.assertIn("@page", content)
            self.assertIn("1920px 1080px", content)

            err = io.StringIO()
            with redirect_stderr(err):
                rc2 = main(["init-css", str(dest)])
            self.assertEqual(rc2, 1)

            with redirect_stdout(io.StringIO()):
                rc3 = main(["init-css", str(dest), "--force"])
            self.assertEqual(rc3, 0)

    def test_localize_fonts_backup_requires_in_place(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["localize-fonts", "deck.html", "--backup"])
        self.assertEqual(rc, 2)

    def test_localize_fonts_partial_failure_returns_nonzero_without_rewrite(self) -> None:
        from unittest import mock

        from html_deck_to_pdf.fonts import LocalizeSummary

        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "deck.html"
            original = (
                '<html><head><link href="https://fonts.googleapis.com/css2?family=Inter" '
                'rel="stylesheet"></head><body>Hello 中</body></html>'
            )
            deck.write_text(original, encoding="utf-8")
            fake_summary = LocalizeSummary(
                links_found=1,
                total_faces=2,
                kept_faces=2,
                downloaded=1,
                failed=1,
                total_bytes=10,
                fonts_dir=Path(tmp) / "assets" / "fonts",
                output_html=None,
                backup_path=None,
                dry_run=False,
                failed_files=("NotoSansSC-italic-700-2.woff2",),
            )
            err = io.StringIO()
            with mock.patch("html_deck_to_pdf.cli.localize_html_fonts", return_value=fake_summary):
                with redirect_stderr(err):
                    rc = main(["localize-fonts", str(deck), "--in-place"])
            self.assertEqual(rc, 1)
            self.assertIn("NotoSansSC-italic-700-2.woff2", err.getvalue())
            self.assertEqual(deck.read_text(encoding="utf-8"), original)

    @unittest.skipUnless(shutil.which("pdftotext"), "poppler pdftotext not installed")
    def test_lint_selftest_exit_zero(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["lint", "--selftest"])
        self.assertEqual(rc, 0)
        self.assertIn("selftest OK", out.getvalue())

    def test_offline_check_without_pymupdf_warns_instead_of_false_consistent(self) -> None:
        from unittest import mock

        from html_deck_to_pdf.browser import BrowserInfo
        from html_deck_to_pdf.checker import CheckResult

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = root / "deck.html"
            deck.write_text(
                "<html><head><style>@page{size:1920px 1080px;margin:0}@media print{}</style>"
                '</head><body><section class="slide">Hi</section></body></html>',
                encoding="utf-8",
            )
            out_pdf = root / "deck.pdf"

            def fake_render(html_path, pdf_path, browser_path, *, offline=False, **kwargs):
                pdf_path.write_bytes(b"%PDF-1.4\n" + (b"OFFLINE" if offline else b"ONLINE"))
                return 0, ""

            skip_result = (
                [CheckResult("warn", "VERIFY_SKIPPED", "PyMuPDF is not installed")],
                {},
            )
            buf = io.StringIO()
            with mock.patch(
                "html_deck_to_pdf.cli.find_browser",
                return_value=BrowserInfo("/fake/chrome-headless-shell", True, "auto"),
            ), mock.patch(
                "html_deck_to_pdf.cli.render_pdf",
                side_effect=fake_render,
            ), mock.patch(
                "html_deck_to_pdf.cli.verify_pdf",
                return_value=skip_result,
            ), redirect_stdout(buf):
                rc = main(["render", str(deck), "--out", str(out_pdf), "--offline-check"])

            text = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("Skipping page-count/ink diff", text)
            self.assertNotIn("[WARN] [WARN]", text)
            self.assertNotIn("⚠ [WARN]", text)
            self.assertIn("PASS (partial: page-count/ink checks skipped — install [verify] extra)", text)
            self.assertNotIn("Nonep", text)
            self.assertNotIn("None%", text)
            self.assertNotIn("consistent", text)

    def test_offline_check_with_pymupdf_reports_consistent_and_mismatch(self) -> None:
        from unittest import mock

        from html_deck_to_pdf.browser import BrowserInfo
        from html_deck_to_pdf.checker import CheckResult

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = root / "deck.html"
            deck.write_text(
                "<html><head><style>@page{size:1920px 1080px;margin:0}@media print{}</style>"
                '</head><body><section class="slide">Hi</section></body></html>',
                encoding="utf-8",
            )
            out_pdf = root / "deck.pdf"

            def fake_render(html_path, pdf_path, browser_path, *, offline=False, **kwargs):
                pdf_path.write_bytes(b"%PDF-1.4\nDATA")
                return 0, ""

            ok_info = ([CheckResult("ok", "PDF_SIZE", "ok")], {"pages": 1, "ink_min": 42.0})
            same_info = ([CheckResult("ok", "PDF_SIZE", "ok")], {"pages": 1, "ink_min": 41.5})
            diff_info = ([CheckResult("ok", "PDF_SIZE", "ok")], {"pages": 1, "ink_min": 20.0})

            buf1 = io.StringIO()
            with mock.patch(
                "html_deck_to_pdf.cli.find_browser",
                return_value=BrowserInfo("/fake/chrome-headless-shell", True, "auto"),
            ), mock.patch("html_deck_to_pdf.cli.render_pdf", side_effect=fake_render), mock.patch(
                "html_deck_to_pdf.cli.verify_pdf", side_effect=[ok_info, same_info]
            ), redirect_stdout(buf1):
                main(["render", str(deck), "--out", str(out_pdf), "--offline-check"])
            self.assertIn("(consistent)", buf1.getvalue())

            buf2 = io.StringIO()
            with mock.patch(
                "html_deck_to_pdf.cli.find_browser",
                return_value=BrowserInfo("/fake/chrome-headless-shell", True, "auto"),
            ), mock.patch("html_deck_to_pdf.cli.render_pdf", side_effect=fake_render), mock.patch(
                "html_deck_to_pdf.cli.verify_pdf", side_effect=[ok_info, diff_info]
            ), redirect_stdout(buf2):
                main(["render", str(deck), "--out", str(out_pdf), "--offline-check"])
            self.assertIn("Mismatch:", buf2.getvalue())


if __name__ == "__main__":
    unittest.main()
