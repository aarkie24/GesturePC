"""Definitions for the approved desktop action catalog."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class ActionKind(StrEnum):
    MINIMIZE_ALL = "minimize_all"
    SNAP_LEFT = "snap_left"
    SNAP_RIGHT = "snap_right"
    MEDIA_PLAY_PAUSE = "media_play_pause"


@dataclass(frozen=True)
class Action:
    kind: ActionKind

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ActionKind):
            raise ValueError(f"Unknown action type: {self.kind!r}")

    @classmethod
    def from_fields(cls, kind: str, parameters: Mapping[str, object] | None = None) -> "Action":
        action_kind = ActionKind(kind)
        if parameters is not None and (not isinstance(parameters, Mapping) or parameters):
            raise ValueError(f"{action_kind} does not accept parameters")
        return cls(action_kind)

    def to_fields(self) -> dict[str, object]:
        return {"type": self.kind.value, "parameters": {}}


@dataclass(frozen=True)
class Workflow:
    id: int
    name: str
    actions: tuple[Action, ...]
