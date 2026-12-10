"""Keep a short-lived, hostname-only snapshot from the Chrome extension."""

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic_ns
from typing import Callable

from gesturepc.storage.integrations import site_identity


STALE_NS = 1_800_000_000


def chrome_state_dir() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "GesturePC" / "chrome"


def foreground_window() -> Callable[[], int | None]:
    window = ctypes.WinDLL("user32", use_last_error=True).GetForegroundWindow
    window.argtypes = []
    window.restype = wintypes.HWND
    return window


class ChromeSiteSnapshot:
    def __init__(self, path: Path, active_window: Callable[[], int | None], clock_ns: Callable[[], int] = monotonic_ns) -> None:
        self._path, self._window, self._clock = path, active_window, clock_ns

    def publish(self, hostname: str | None) -> None:
        document = {
            "host": site_identity(hostname) if hostname is not None else None,
            "window": self._window(),
            "time": self._clock(),
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", dir=self._path.parent, suffix=".tmp", encoding="utf-8", delete=False) as output:
            temporary = Path(output.name)
            json.dump(document, output, separators=(",", ":"))
        try:
            temporary.replace(self._path)
        finally:
            temporary.unlink(missing_ok=True)

    def __call__(self) -> str | None:
        try:
            with self._path.open("rb") as snapshot:
                contents = snapshot.read(1025)
            if len(contents) > 1024:
                return None
            document = json.loads(contents)
            host, window, timestamp = document["host"], document["window"], document["time"]
            if window and window == self._window() and isinstance(timestamp, int) and 0 <= self._clock() - timestamp <= STALE_NS:
                return site_identity(host) if isinstance(host, str) else None
        except (KeyError, OSError, TypeError, ValueError):
            pass
        return None
