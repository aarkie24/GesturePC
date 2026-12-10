"""GesturePC development entry point."""

from argparse import ArgumentParser
from pathlib import Path
import sys
from typing import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments and arguments[0].startswith("chrome-extension://"):
        from gesturepc.adapters.windows.native_host import run_native

        return run_native(arguments[0])
    parser = ArgumentParser(prog="gesturepc", description="GesturePC development tools")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-tracker", type=Path, metavar="MODEL", help="Run a CPU model smoke check")
    mode.add_argument("--inspect-camera", type=Path, metavar="MODEL", help="Show live hand observations for 30 seconds")
    parser.add_argument("--model", type=Path, default=Path(".models/hand_landmarker.task"), help="Tracker model for the desktop window")
    parser.add_argument("--camera-index", type=int, default=0, help="OpenCV camera index for inspection")
    args = parser.parse_args(arguments)
    if args.camera_index < 0:
        parser.error("camera index must be nonnegative")
    if args.check_tracker is None and args.inspect_camera is None:
        from gesturepc.ui.desktop import run_desktop

        return run_desktop(args.model, args.camera_index)

    try:
        if args.inspect_camera is not None:
            from gesturepc.camera.diagnostics import inspect_camera

            inspect_camera(args.inspect_camera, args.camera_index)
        else:
            from gesturepc.camera.model import check_model

            check_model(args.check_tracker)
            print("MediaPipe CPU tracker initialized and processed a blank frame.")
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Tracker check failed: {error}\n")
    return 0
