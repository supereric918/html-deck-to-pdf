"""Unified command-line interface for html-deck-to-pdf."""

from __future__ import annotations

import argparse
import json
import sys
from importlib import resources
from pathlib import Path
from typing import Optional, Sequence

from . import __version__
from .browser import find_browser, macos_dock_tip
from .checker import CheckResult, check_html
from .fonts import localize_html_fonts
from .layout_lint import format_report, lint_pages, read_pages, selftest
from .renderer import render_pdf, verify_pdf


def _symbols() -> dict[str, str]:
    encoding = (sys.stdout.encoding or "").lower()
    if "utf" in encoding:
        return {"ok": "  ✓", "warn": "  ⚠", "error": "  ✗"}
    return {"ok": "  [OK]", "warn": "  [WARN]", "error": "  [FAIL]"}


def _print_results(title: str, items: Sequence[CheckResult]) -> int:
    syms = _symbols()
    print(f"\n[{title}]")
    errors = 0
    for item in items:
        print(f"{syms[item.level]} {item.message}")
        if item.level == "error":
            errors += 1
    return errors


def load_bundled_css() -> str:
    """Read the bundled `print-169.css` stylesheet from package data."""
    return resources.files("html_deck_to_pdf.data").joinpath("print-169.css").read_text(encoding="utf-8")


def _cmd_render(args: argparse.Namespace) -> int:
    if args.out and len(args.html) > 1:
        print(
            "Error: --out can only be used with a single input file; use --outdir for batches.",
            file=sys.stderr,
        )
        return 2

    total_errors = 0
    verify_skipped = False
    browser = None
    tip_shown = False

    for raw_path in args.html:
        src = Path(raw_path).expanduser().resolve()
        if not src.exists():
            print(f"\n[{src}]\n{_symbols()['error']} File not found")
            total_errors += 1
            continue

        checks, slide_count = check_html(src)
        total_errors += _print_results(f"Static check: {src.name}", checks)
        if args.strict_warnings:
            total_errors += sum(1 for item in checks if item.level == "warn")

        if args.check_only:
            continue

        if browser is None:
            try:
                browser = find_browser(args.chrome)
            except RuntimeError as exc:
                print(f"\n[Browser]\n{_symbols()['error']} {exc}", file=sys.stderr)
                return 1
            tip = macos_dock_tip(browser)
            if tip and not tip_shown:
                print(f"\n[Browser]\n{_symbols()['warn']} {tip}")
                tip_shown = True

        out_dir = Path(args.outdir).expanduser() if args.outdir else src.parent
        pdf_path = Path(args.out).expanduser() if args.out else out_dir / f"{src.stem}.pdf"
        rc, err = render_pdf(
            src,
            pdf_path,
            browser.path,
            budget_ms=args.budget_ms,
            timeout_s=args.timeout,
        )
        if rc != 0 or not pdf_path.exists():
            print(f"\n[Render]\n{_symbols()['error']} Failed (exit {rc}): {err[:300]}")
            total_errors += 1
            continue

        size_mb = pdf_path.stat().st_size / (1024 * 1024)
        print(f"\n[Render]\n{_symbols()['ok']} {pdf_path} ({size_mb:.2f} MB)")
        if err.strip():
            print(f"{_symbols()['warn']} Browser stderr: {err.splitlines()[0][:160]}")

        verify_items, info = verify_pdf(pdf_path, slide_count)
        if any(item.code == "VERIFY_SKIPPED" for item in verify_items):
            verify_skipped = True
        total_errors += _print_results(f"Verify: {pdf_path.name}", verify_items)

        if (
            any(item.code == "DYNAMIC_PAGE" for item in checks)
            and not info.get("size_ok", True)
        ):
            print(
                f"{_symbols()['error']} Dynamic @page injection detected and PDF aspect ratio drifted "
                f"({info.get('w')}x{info.get('h')}pt). Replace dynamic JS sizing with static "
                "`@page { size: 1920px 1080px; margin: 0; }`."
            )

        if args.offline_check:
            alt_pdf = pdf_path.with_name(f"{pdf_path.stem}.offline.pdf")
            try:
                rc2, err2 = render_pdf(
                    src,
                    alt_pdf,
                    browser.path,
                    offline=True,
                    budget_ms=args.budget_ms,
                    timeout_s=args.timeout,
                )
                if rc2 == 0 and alt_pdf.exists():
                    _, info2 = verify_pdf(alt_pdf, slide_count)
                    online_pages = info.get("pages")
                    offline_pages = info2.get("pages")
                    online_ink = info.get("ink_min")
                    offline_ink = info2.get("ink_min")
                    if online_pages is None or offline_pages is None:
                        online_bytes = pdf_path.stat().st_size
                        offline_bytes = alt_pdf.stat().st_size
                        size_note = (
                            "identical byte size"
                            if online_bytes == offline_bytes
                            else "byte sizes differ — check external fonts/assets"
                        )
                        print(
                            f"\n[Offline check]\n{_symbols()['warn']} Skipping page-count/ink diff "
                            f"(PyMuPDF is not installed). Online {online_bytes:,} B vs offline "
                            f"{offline_bytes:,} B ({size_note}). Install `pymupdf` for full comparison."
                        )
                    elif online_ink is None or offline_ink is None:
                        if online_pages != offline_pages:
                            print(
                                f"\n[Offline check]\n{_symbols()['warn']} Mismatch: online "
                                f"{online_pages}p vs offline {offline_pages}p (ink coverage unavailable). "
                                "Localize external fonts/assets."
                            )
                        else:
                            print(
                                f"\n[Offline check]\n{_symbols()['warn']} Skipping ink diff "
                                f"(coverage unavailable; both renders have {online_pages}p)."
                            )
                    else:
                        same_pages = online_pages == offline_pages
                        ink_delta = abs(online_ink - offline_ink)
                        if same_pages and ink_delta < 3.0:
                            print(
                                f"\n[Offline check]\n{_symbols()['ok']} Online {online_pages}p / "
                                f"min ink {online_ink}% vs offline {offline_pages}p / "
                                f"min ink {offline_ink}% (consistent)"
                            )
                        else:
                            print(
                                f"\n[Offline check]\n{_symbols()['warn']} Mismatch: online "
                                f"{online_pages}p / min ink {online_ink}% vs offline "
                                f"{offline_pages}p / min ink {offline_ink}%. "
                                "Localize external fonts/assets."
                            )
                else:
                    print(f"\n[Offline check]\n{_symbols()['warn']} Offline render failed: {err2[:160]}")
            finally:
                alt_pdf.unlink(missing_ok=True)

    print()
    if total_errors == 0:
        if verify_skipped:
            print("PASS (partial: page-count/ink checks skipped — install [verify] extra)")
        else:
            print("PASS: All checks succeeded.")
        return 0
    print(f"FAIL: {total_errors} blocking issue(s) found.")
    return 1


def _cmd_lint(args: argparse.Namespace) -> int:
    if args.selftest:
        try:
            print(selftest())
            return 0
        except (AssertionError, RuntimeError) as exc:
            print(f"selftest FAILED: {exc}", file=sys.stderr)
            return 1

    if not args.pdf:
        print("Error: PDF path is required (or pass --selftest).", file=sys.stderr)
        return 2
    pdf_path = Path(args.pdf).expanduser()
    if not pdf_path.is_file():
        print(f"Error: file not found: {pdf_path}", file=sys.stderr)
        return 2

    try:
        pages = read_pages(pdf_path)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    issues = lint_pages(pages)
    if args.json:
        print(
            json.dumps(
                {
                    "pdf": str(pdf_path),
                    "pages": len(pages),
                    "issues": [issue.to_dict() for issue in issues],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(format_report(pdf_path, len(pages), issues))

    return 1 if (args.strict and issues) else 0


def _cmd_localize_fonts(args: argparse.Namespace) -> int:
    if args.in_place and args.out:
        print("Error: --in-place and --out are mutually exclusive.", file=sys.stderr)
        return 2
    if args.backup and not args.in_place:
        print("Error: --backup only applies when --in-place is set.", file=sys.stderr)
        return 2

    src = Path(args.html).expanduser().resolve()
    if not src.exists():
        print(f"Error: file not found: {src}", file=sys.stderr)
        return 1

    out_path = Path(args.out).expanduser().resolve() if args.out else None
    try:
        summary = localize_html_fonts(
            src,
            fonts_dir_rel=args.dir,
            dry_run=args.dry_run,
            keep_all=args.keep_all,
            in_place=args.in_place,
            backup=args.backup,
            out_path=out_path,
            on_warn=lambda msg: print(f"{_symbols()['warn']} {msg}", file=sys.stderr),
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if summary.links_found == 0:
        print("No Google Fonts CSS2 links found; nothing to localize.")
        return 0

    if summary.dry_run:
        print(
            f"[Dry run] {summary.links_found} link(s), {summary.total_faces} @font-face rule(s) "
            f"-> {summary.kept_faces} slice(s) kept; target dir: {summary.fonts_dir}"
        )
        return 0

    size_mb = summary.total_bytes / 1_000_000.0
    if summary.failed:
        failed_list = (
            ", ".join(summary.failed_files) if summary.failed_files else f"{summary.failed} slice(s)"
        )
        print(
            f"{_symbols()['error']} Partial font download failure ({summary.downloaded} ok, "
            f"{summary.failed} failed: {failed_list}). HTML was left untouched.",
            file=sys.stderr,
        )
        return 1

    print(
        f"Localized {summary.links_found} link(s): {summary.total_faces} -> {summary.kept_faces} slice(s), "
        f"downloaded {summary.downloaded} file(s) ({size_mb:.2f} MB) into {summary.fonts_dir}"
    )
    if summary.backup_path:
        print(f"Backup saved to: {summary.backup_path}")
    print(f"Updated HTML written to: {summary.output_html}")
    return 0


def _cmd_init_css(args: argparse.Namespace) -> int:
    dest = Path(args.dest).expanduser()
    if dest.exists() and not args.force:
        print(f"Error: {dest} already exists. Pass --force to overwrite.", file=sys.stderr)
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(load_bundled_css(), encoding="utf-8")
    print(f"Wrote bundled 16:9 print stylesheet to: {dest}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="html-deck-to-pdf",
        description="Render 16:9 HTML slide decks to exact full-bleed PDFs.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # render
    p_render = sub.add_parser("render", help="Static-check, render to PDF, and verify 16:9 geometry.")
    p_render.add_argument("html", nargs="+", help="Path(s) to HTML slide deck(s).")
    p_render.add_argument("--out", help="Output PDF path (single input only).")
    p_render.add_argument("--outdir", help="Output directory for batch rendering.")
    p_render.add_argument(
        "--check-only",
        action="store_true",
        help="Run static checks without launching a browser.",
    )
    p_render.add_argument(
        "--offline-check",
        action="store_true",
        help="Also render offline and compare results.",
    )
    p_render.add_argument(
        "--chrome",
        help="Explicit path to chrome-headless-shell / Chromium / Chrome / Edge.",
    )
    p_render.add_argument("--budget-ms", type=int, default=20000, help="Chromium virtual time budget in ms.")
    p_render.add_argument("--timeout", type=int, default=180, help="Per-render timeout in seconds.")
    p_render.add_argument(
        "--strict-warnings",
        action="store_true",
        help="Treat static check warnings as errors.",
    )
    p_render.set_defaults(func=_cmd_render)

    # check (ergonomic alias for render --check-only)
    p_check = sub.add_parser("check", help="Run static pre-flight checks only (no browser required).")
    p_check.add_argument("html", nargs="+", help="Path(s) to HTML slide deck(s).")
    p_check.add_argument("--strict-warnings", action="store_true", help="Treat warnings as errors.")
    p_check.set_defaults(
        func=_cmd_render,
        out=None,
        outdir=None,
        check_only=True,
        offline_check=False,
        chrome=None,
        budget_ms=20000,
        timeout=180,
    )

    # lint
    p_lint = sub.add_parser("lint", help="Run Poppler-based layout lint on a rendered PDF.")
    p_lint.add_argument("pdf", nargs="?", help="Path to PDF file.")
    p_lint.add_argument("--json", action="store_true", help="Output findings as JSON.")
    p_lint.add_argument("--strict", action="store_true", help="Exit 1 when any issue is reported.")
    p_lint.add_argument("--selftest", action="store_true", help="Run built-in synthetic PDF self-test.")
    p_lint.set_defaults(func=_cmd_lint)

    # localize-fonts
    p_fonts = sub.add_parser("localize-fonts", help="Subset and download Google Fonts CSS2 assets locally.")
    p_fonts.add_argument("html", help="Path to HTML slide deck.")
    p_fonts.add_argument(
        "--dir",
        default="assets/fonts",
        help="Output directory for woff2 files & fonts.css.",
    )
    p_fonts.add_argument("--dry-run", action="store_true", help="Report slice counts without downloading.")
    p_fonts.add_argument(
        "--keep-all",
        action="store_true",
        help="Download all font slices (skip subsetting).",
    )
    p_fonts.add_argument("--in-place", action="store_true", help="Rewrite the source HTML file in place.")
    p_fonts.add_argument("--backup", action="store_true", help="Create a .bak copy when using --in-place.")
    p_fonts.add_argument("--out", help="Write rewritten HTML to a specific path.")
    p_fonts.set_defaults(func=_cmd_localize_fonts)

    # init-css
    p_css = sub.add_parser("init-css", help="Export the bundled 16:9 full-bleed print stylesheet.")
    p_css.add_argument("dest", nargs="?", default="print-169.css", help="Destination CSS file path.")
    p_css.add_argument("--force", action="store_true", help="Overwrite destination file if it exists.")
    p_css.set_defaults(func=_cmd_init_css)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
