"""Definitions for the approved desktop action catalog."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlsplit


class ActionKind(StrEnum):
    MINIMIZE_ALL = "minimize_all"
    SNAP_LEFT = "snap_left"
    SNAP_RIGHT = "snap_right"
    MEDIA_PLAY_PAUSE = "media_play_pause"
    OPEN_CHROME_URL = "open_chrome_url"


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    url: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ActionKind):
            raise ValueError(f"Unknown action type: {self.kind!r}")
        if self.kind is ActionKind.OPEN_CHROME_URL:
            object.__setattr__(self, "url", validate_web_url(self.url))
        elif self.url is not None:
            raise ValueError(f"{self.kind} does not accept a URL")

    @classmethod
    def from_fields(cls, kind: str, parameters: Mapping[str, object] | None = None) -> "Action":
        action_kind = ActionKind(kind)
        if action_kind is ActionKind.OPEN_CHROME_URL:
            if not isinstance(parameters, Mapping) or set(parameters) != {"url"}:
                raise ValueError("Open URL in Chrome requires one URL")
            return cls(action_kind, validate_web_url(parameters["url"]))
        if parameters is not None and (not isinstance(parameters, Mapping) or parameters):
            raise ValueError(f"{action_kind} does not accept parameters")
        return cls(action_kind)

    def to_fields(self) -> dict[str, object]:
        return {"type": self.kind.value, "parameters": {"url": self.url} if self.url is not None else {}}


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
