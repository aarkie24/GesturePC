"""Owner-run smoke check for one Windows action at a time."""

from argparse import ArgumentParser
from threading import Event, Lock

from gesturepc.adapters.windows.actions import WindowsActions
from gesturepc.adapters.windows.hotkey import GlobalStopHotkey
from gesturepc.runtime.controller import RuntimeController
from gesturepc.workflows.actions import Action, ActionKind, Workflow
from gesturepc.workflows.runner import RunStatus, WorkflowRunner


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=[kind.value for kind in ActionKind])
    parser.add_argument("--url", help="HTTP or HTTPS URL for open_chrome_url")
    parser.add_argument("--app-id", help="Installed Windows app identifier for launch_app")
    parser.add_argument("--executable", help="Full path to an .exe for launch_app")
    args = parser.parse_args()
    try:
        parameters = {name: value for name, value in vars(args).items() if name != "action" and value is not None}
        requested = Action.from_fields(args.action, parameters)
    except ValueError as error:
        parser.error(str(error))
    cancelled = Event()
    admission = Lock()
    with WorkflowRunner(WindowsActions()) as runner:
        runtime = RuntimeController(runner)

        def stop() -> None:
            with admission:
                cancelled.set()
                runtime.emergency_stop()

        with GlobalStopHotkey(stop, runtime.set_stop_available):
            print("Focus the target window within 5 seconds. Ctrl+Alt+Shift+X cancels.", flush=True)
            cancelled.wait(timeout=5.0)
            with admission:
                if cancelled.is_set():
                    print("Action cancelled before dispatch.")
                    return 0
                result = runtime.run_manual(Workflow(0, "Owner smoke check", (requested,)))
            if result is None:
                parser.exit(1, "Action was not admitted.\n")
            status = result.result(timeout=5).status
    print(f"Action dispatch {status.value}. Check the visible Windows effect.")
    return 0 if status != RunStatus.FAILED else 1


if __name__ == "__main__":
    raise SystemExit(main())
