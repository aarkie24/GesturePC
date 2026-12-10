"""Register and run the Chrome native messaging host for GesturePC."""

from argparse import ArgumentParser
from collections.abc import Callable
import json
from pathlib import Path
import re
import struct
import sys
from typing import BinaryIO

from gesturepc.adapters.windows.chrome_context import ChromeSiteSnapshot, chrome_state_dir, foreground_window


HOST_NAME = "com.gesturepc.context"
MAX_MESSAGE_BYTES = 1024


def native_manifest(launcher: Path, extension_id: str) -> dict[str, object]:
    if not re.fullmatch(r"[a-p]{32}", extension_id):
        raise ValueError("Copy the 32-character extension ID from chrome://extensions")
    return {
        "name": HOST_NAME,
        "description": "GesturePC active Chrome hostname",
        "path": str(launcher.resolve()),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{extension_id}/"],
    }


def install(extension_id: str) -> Path:
    import winreg

    launcher = Path(sys.executable).with_name("gesturepc.exe")
    if not launcher.is_file():
        raise ValueError("Install GesturePC in the active virtual environment first")
    manifest = native_manifest(launcher, extension_id)
    target = chrome_state_dir() / f"{HOST_NAME}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    key_path = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(target))
    return target


def serve(reader: BinaryIO, writer: BinaryIO, publish: Callable[[str | None], None]) -> int:
    while header := reader.read(4):
        if len(header) != 4:
            return 1
        length = struct.unpack("=I", header)[0]
        if not 0 < length <= MAX_MESSAGE_BYTES:
            return 1
        payload = reader.read(length)
        if len(payload) != length:
            return 1
        try:
            document = json.loads(payload)
            if not isinstance(document, dict) or set(document) != {"hostname"}:
                raise ValueError("Expected only a hostname")
            hostname = document["hostname"]
            if hostname is not None and not isinstance(hostname, str):
                raise ValueError("Expected a hostname or null")
            publish(hostname)
            response = b'{"ok":true}'
        except (OSError, ValueError):
            response = b'{"ok":false}'
        writer.write(struct.pack("=I", len(response)) + response)
        writer.flush()
    return 0


def run_native(origin: str) -> int:
    if not re.fullmatch(r"chrome-extension://[a-p]{32}/?", origin):
        return 1
    try:
        manifest = json.loads((chrome_state_dir() / f"{HOST_NAME}.json").read_text(encoding="utf-8"))
        if origin.rstrip("/") + "/" not in manifest["allowed_origins"]:
            return 1
    except (OSError, ValueError, KeyError, TypeError):
        return 1
    snapshot = ChromeSiteSnapshot(chrome_state_dir() / "active-site.json", foreground_window())
    return serve(sys.stdin.buffer, sys.stdout.buffer, snapshot.publish)


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("extension_id", help="Extension ID shown in chrome://extensions after Load unpacked")
    options = parser.parse_args()
    try:
        target = install(options.extension_id)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Chrome setup failed: {error}\n")
    print(f"Chrome native host registered for this Windows user. Reload the extension.\n{target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
