"""GesturePC development entry point."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    parser = ArgumentParser(prog="gesturepc", description="GesturePC development tools")
    parser.add_argument("--check-tracker", type=Path, metavar="MODEL", help="Run a CPU model smoke check")
    args = parser.parse_args(argv)
    if args.check_tracker is None:
        parser.print_help()
        return 0

    from gesturepc.camera.model import check_model

    try:
        check_model(args.check_tracker)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Tracker check failed: {error}\n")
    print("MediaPipe CPU tracker initialized and processed a blank frame.")
    return 0
