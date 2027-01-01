from __future__ import annotations

import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from html_deck_to_pdf.browser import BrowserInfo, find_browser, macos_dock_tip  # noqa: E402


def _make_exec(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


class TestBrowserDiscovery(unittest.TestCase):
    def test_explicit_arg_wins_over_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            arg_bin = _make_exec(Path(tmp) / "custom-chrome")
            env_bin = _make_exec(Path(tmp) / "env-chrome")
            info = find_browser(explicit=arg_bin, env={"CHROME_BIN": env_bin})
            self.assertEqual(info.path, arg_bin)
            self.assertEqual(info.source, "arg")
            self.assertFalse(info.is_headless_shell)

    def test_env_bin_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shell_bin = _make_exec(Path(tmp) / "chrome-headless-shell")
            info = find_browser(env={"CHROME_BIN": shell_bin})
            self.assertEqual(info.path, shell_bin)
            self.assertEqual(info.source, "env")
            self.assertTrue(info.is_headless_shell)

    def test_missing_browser_raises_actionable_error(self) -> None:
        with mock.patch("html_deck_to_pdf.browser.shutil.which", return_value=None), mock.patch(
            "html_deck_to_pdf.browser._is_executable_file", return_value=False
        ):
            with self.assertRaises(RuntimeError) as ctx:
                find_browser(platform_name="linux", env={})
        self.assertIn("CHROME_BIN", str(ctx.exception))

    def test_invalid_explicit_chrome_raises_without_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_bin = _make_exec(Path(tmp) / "env-chrome")
            missing = str(Path(tmp) / "does-not-exist-chrome")
            with self.assertRaises(RuntimeError) as ctx:
                find_browser(explicit=missing, env={"CHROME_BIN": env_bin})
            self.assertIn("--chrome", str(ctx.exception))

    def test_invalid_env_chrome_raises_without_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "bad-env-chrome")
            with mock.patch("html_deck_to_pdf.browser._platform_candidates") as mock_cands:
                with self.assertRaises(RuntimeError) as ctx:
                    find_browser(env={"CHROME_BIN": missing})
            self.assertIn("CHROME_BIN", str(ctx.exception))
            mock_cands.assert_not_called()

    def test_macos_dock_tip_only_for_app_bundles(self) -> None:
        chrome_app = BrowserInfo(
            path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            is_headless_shell=False,
            source="auto",
        )
        headless = BrowserInfo(
            path="/opt/runtime/chrome-headless-shell",
            is_headless_shell=True,
            source="auto",
        )
        self.assertIsNotNone(macos_dock_tip(chrome_app, platform_name="darwin"))
        self.assertIsNone(macos_dock_tip(headless, platform_name="darwin"))
        self.assertIsNone(macos_dock_tip(chrome_app, platform_name="linux"))


if __name__ == "__main__":
    unittest.main()
