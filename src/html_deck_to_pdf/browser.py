"""Cross-platform headless browser discovery.

Priority order:
  1. Explicit `--chrome` path
  2. `CHROME_BIN` environment variable
  3. `chrome-headless-shell` (preferred: pure headless binary with **0 Dock bounce** on macOS)
  4. System Chromium / Google Chrome / Microsoft Edge binaries

macOS note on Dock bouncing:
  Launching `Google Chrome.app` with `--headless` still registers a foreground
  LaunchServices instance on macOS, causing the Dock icon to bounce in and out
  on every render call. Using `chrome-headless-shell` avoids LaunchServices
  registration completely (**0 Dock bounces**) with identical PDF output.

  Important: when installing `chrome-headless-shell` manually, do NOT name its
  parent runtime directory `chrome-headless-shell` — if the directory name
  matches the executable name, LaunchServices can treat the folder like an app
  bundle and still flash the Dock.
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional


@dataclass(frozen=True)
class BrowserInfo:
    """Resolved headless browser executable and metadata."""

    path: str
    is_headless_shell: bool
    source: str  # "arg" | "env" | "auto"


def _is_headless_shell_path(path: str) -> bool:
    return "chrome-headless-shell" in Path(path).name.lower()


def _is_executable_file(path: str) -> bool:
    return os.path.isfile(path) and os.access(path, os.X_OK)


def _platform_candidates(platform_name: str, env: Mapping[str, str]) -> list[str]:
    """Return ordered executable candidates for the given platform."""
    home = Path.home()
    candidates: list[str] = [
        str(home / ".local" / "bin" / "chrome-headless-shell"),
        "chrome-headless-shell",
    ]

    if platform_name == "darwin":
        candidates.extend(
            [
                "chromium",
                "google-chrome",
                "microsoft-edge",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            ]
        )
    elif platform_name == "win32":
        candidates.extend(
            [
                "chrome-headless-shell.exe",
                "chromium.exe",
                "chrome.exe",
                "msedge.exe",
            ]
        )
        roots = [
            env.get("PROGRAMFILES", r"C:\Program Files"),
            env.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            env.get("LOCALAPPDATA", ""),
        ]
        rel_paths = [
            r"Chromium\Application\chrome.exe",
            r"Google\Chrome\Application\chrome.exe",
            r"Microsoft\Edge\Application\msedge.exe",
        ]
        for root in roots:
            if not root:
                continue
            for rel in rel_paths:
                candidates.append(str(Path(root) / rel))
    else:
        candidates.extend(
            [
                "chromium",
                "chromium-browser",
                "google-chrome",
                "google-chrome-stable",
                "microsoft-edge",
                "microsoft-edge-stable",
                "/usr/bin/chromium",
                "/usr/bin/chromium-browser",
                "/usr/bin/google-chrome",
                "/snap/bin/chromium",
            ]
        )

    return candidates


def _resolve_candidate(candidate: str) -> Optional[str]:
    expanded = os.path.expanduser(candidate)
    if _is_executable_file(expanded):
        return expanded
    return shutil.which(expanded)


def find_browser(
    explicit: Optional[str] = None,
    *,
    platform_name: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> BrowserInfo:
    """Locate a headless Chromium-family browser across macOS, Linux, and Windows.

    Raises RuntimeError with actionable instructions if no usable executable is found.
    """
    active_platform = platform_name or sys.platform
    active_env = env if env is not None else os.environ

    if explicit:
        resolved = _resolve_candidate(explicit)
        if not resolved:
            raise RuntimeError(
                f"Explicit --chrome binary not found or not executable: {explicit}"
            )
        return BrowserInfo(
            path=resolved,
            is_headless_shell=_is_headless_shell_path(resolved),
            source="arg",
        )

    env_bin = (active_env.get("CHROME_BIN") or "").strip()
    if env_bin:
        resolved = _resolve_candidate(env_bin)
        if not resolved:
            raise RuntimeError(
                f"CHROME_BIN binary not found or not executable: {env_bin}"
            )
        return BrowserInfo(
            path=resolved,
            is_headless_shell=_is_headless_shell_path(resolved),
            source="env",
        )

    for cand in _platform_candidates(active_platform, active_env):
        resolved = _resolve_candidate(cand)
        if resolved:
            return BrowserInfo(
                path=resolved,
                is_headless_shell=_is_headless_shell_path(resolved),
                source="auto",
            )

    raise RuntimeError(
        "No usable headless browser found. "
        "Install `chrome-headless-shell` (recommended on macOS for 0 Dock bounce), "
        "Chromium, Google Chrome, or Microsoft Edge — or pass `--chrome <path>` / set `CHROME_BIN`."
    )


def macos_dock_tip(browser: BrowserInfo, *, platform_name: Optional[str] = None) -> Optional[str]:
    """Return a friendly hint when macOS falls back from chrome-headless-shell to a .app bundle."""
    active_platform = platform_name or sys.platform
    if active_platform == "darwin" and not browser.is_headless_shell and ".app/" in browser.path:
        return (
            "macOS tip: using a .app bundle with --headless may briefly bounce the Dock icon. "
            "Install `chrome-headless-shell` (keeping its runtime folder name distinct from "
            "`chrome-headless-shell`) for 0 Dock bounces."
        )
    return None
