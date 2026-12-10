"""List and launch the applications Windows exposes in AppsFolder."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess

from gesturepc.workflows.actions import Action, validate_app_id, validate_executable


_APPS_FOLDER = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$folder = (New-Object -ComObject Shell.Application).NameSpace('shell:AppsFolder')
if ($null -eq $folder) { throw 'Windows AppsFolder is unavailable' }
"""

_LIST = _APPS_FOLDER + """
$apps = @(foreach ($item in $folder.Items()) {
    if ($item.Name -and $item.Path) { [pscustomobject]@{Name=$item.Name; Id=$item.Path} }
})
ConvertTo-Json -InputObject $apps -Compress
"""

_LAUNCH = _APPS_FOLDER + """
$item = $folder.Items() | Where-Object { $_.Path -ieq $env:GESTUREPC_LAUNCH_APP_ID } | Select-Object -First 1
if ($null -eq $item) { throw 'The selected app is no longer in Windows AppsFolder' }
$item.InvokeVerb('open')
"""


@dataclass(frozen=True)
class InstalledApp:
    id: str
    name: str


def _shell_apps(script: str, *, app_id: str | None = None) -> str:
    system = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    powershell = system / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    environment = None if app_id is None else {**os.environ, "GESTUREPC_LAUNCH_APP_ID": app_id}
    try:
        result = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-STA", "-Command", script],
            capture_output=True, encoding="utf-8", errors="replace", check=True, timeout=10,
            env=environment, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as error:
        message = "Unable to read installed apps" if app_id is None else "Windows could not open the selected app"
        raise RuntimeError(message) from error
    return result.stdout


def list_installed_apps() -> tuple[InstalledApp, ...]:
    try:
        entries = json.loads(_shell_apps(_LIST))
    except ValueError as error:
        raise RuntimeError("Windows returned an invalid installed-app list") from error
    if not isinstance(entries, list):
        raise RuntimeError("Windows returned an invalid installed-app list")
    apps: dict[str, InstalledApp] = {}
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("Name"), str) and entry["Name"].strip():
            try:
                app_id = validate_app_id(entry.get("Id"))
            except ValueError:
                continue
            apps.setdefault(app_id.casefold(), InstalledApp(app_id, entry["Name"].strip()))
    return tuple(sorted(apps.values(), key=lambda app: (app.name.casefold(), app.id.casefold())))


def launch_app(action: Action) -> None:
    if action.app_id is not None:
        _shell_apps(_LAUNCH, app_id=validate_app_id(action.app_id))
        return
    executable = Path(validate_executable(action.executable))
    if not executable.is_file():
        raise FileNotFoundError(f"Windows executable not found: {executable}")
    subprocess.Popen([str(executable)], cwd=executable.parent)
