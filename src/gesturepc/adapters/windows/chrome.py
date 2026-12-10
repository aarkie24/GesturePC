"""Open a validated web URL with an installed copy of Google Chrome."""

import os
from pathlib import Path
import subprocess

from gesturepc.workflows.actions import validate_web_url


def find_chrome() -> Path:
    import winreg

    app_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (0, winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(root, app_path, access=winreg.KEY_READ | view) as key:
                    raw, _ = winreg.QueryValueEx(key, "")
                if isinstance(raw, str):
                    candidate = Path(os.path.expandvars(raw.strip('"')))
                    if candidate.is_absolute() and candidate.name.lower() == "chrome.exe" and candidate.is_file():
                        return candidate
            except OSError:
                continue
    for variable in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
        if location := os.environ.get(variable):
            candidate = Path(location) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if candidate.is_file():
                return candidate
    raise RuntimeError("Google Chrome is not installed or could not be found")


def open_chrome_url(url: str | None) -> None:
    validated = validate_web_url(url)
    subprocess.Popen([str(find_chrome()), validated])
