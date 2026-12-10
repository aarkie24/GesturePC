"""Definitions for the approved desktop action catalog."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PureWindowsPath
from urllib.parse import urlsplit


class ActionKind(StrEnum):
    MINIMIZE_ALL = "minimize_all"
    SNAP_LEFT = "snap_left"
    SNAP_RIGHT = "snap_right"
    MEDIA_PLAY_PAUSE = "media_play_pause"
    OPEN_CHROME_URL = "open_chrome_url"
    LAUNCH_APP = "launch_app"


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    url: str | None = None
    app_id: str | None = None
    executable: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ActionKind):
            raise ValueError(f"Unknown action type: {self.kind!r}")
        if self.kind is ActionKind.OPEN_CHROME_URL:
            object.__setattr__(self, "url", validate_web_url(self.url))
        elif self.url is not None:
            raise ValueError(f"{self.kind} does not accept a URL")
        if self.kind is ActionKind.LAUNCH_APP:
            if self.app_id is not None and self.executable is None:
                object.__setattr__(self, "app_id", validate_app_id(self.app_id))
            elif self.executable is not None and self.app_id is None:
                object.__setattr__(self, "executable", validate_executable(self.executable))
            else:
                raise ValueError("Choose one installed app or one executable")
        elif self.app_id is not None or self.executable is not None:
            raise ValueError(f"{self.kind} does not accept an app target")

    @classmethod
    def from_fields(cls, kind: str, parameters: Mapping[str, object] | None = None) -> "Action":
        action_kind = ActionKind(kind)
        if action_kind is ActionKind.OPEN_CHROME_URL:
            if not isinstance(parameters, Mapping) or set(parameters) != {"url"}:
                raise ValueError("Open URL in Chrome requires one URL")
            return cls(action_kind, validate_web_url(parameters["url"]))
        if action_kind is ActionKind.LAUNCH_APP:
            if isinstance(parameters, Mapping):
                if set(parameters) == {"app_id"}:
                    return cls(action_kind, app_id=validate_app_id(parameters["app_id"]))
                if set(parameters) == {"executable"}:
                    return cls(action_kind, executable=validate_executable(parameters["executable"]))
            raise ValueError("Choose one installed app or one executable")
        if parameters is not None and (not isinstance(parameters, Mapping) or parameters):
            raise ValueError(f"{action_kind} does not accept parameters")
        return cls(action_kind)

    def to_fields(self) -> dict[str, object]:
        parameters = {name: value for name, value in (
            ("url", self.url), ("app_id", self.app_id), ("executable", self.executable),
        ) if value is not None}
        return {"type": self.kind.value, "parameters": parameters}


def validate_app_id(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or any(ord(character) < 32 for character in value):
        raise ValueError("Select an app from the installed list")
    return value.strip()


def validate_executable(value: object) -> str:
    if not isinstance(value, str) or any(ord(character) < 32 or character == '"' for character in value):
        raise ValueError("Choose the full path to a Windows .exe file")
    path = PureWindowsPath(value.strip())
    if not path.is_absolute() or path.suffix.casefold() != ".exe":
        raise ValueError("Choose the full path to a Windows .exe file")
    return str(path)


def validate_web_url(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Enter an HTTP or HTTPS URL")
    url = value.strip()
    if any(character.isspace() or ord(character) < 32 or ord(character) == 127 or character in '\\"' for character in url):
        raise ValueError("URLs must not contain spaces, control characters, or backslashes")
    try:
        parts = urlsplit(url)
        _ = parts.port
        if parts.scheme in ("http", "https") and parts.hostname and parts.username is None and parts.password is None:
            return url
    except ValueError:
        pass
    raise ValueError("Enter a complete HTTP or HTTPS URL without sign-in information")


@dataclass(frozen=True)
class Workflow:
    id: int
    name: str
    actions: tuple[Action, ...]
