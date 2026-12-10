"""Store gesture and workflow bindings with exact application precedence."""

import ntpath
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from gesturepc.gestures.features import PoseMode
from gesturepc.gestures.trigger import TriggerKey


def app_identity(executable: str) -> str:
    return ntpath.normcase(ntpath.normpath(executable.strip()))


def canonical_trigger(gesture_ids: TriggerKey) -> TriggerKey:
    if len(gesture_ids) not in (1, 2) or min(gesture_ids) < 1 or len(set(gesture_ids)) != len(gesture_ids):
        raise ValueError("An integration requires one pose or two distinct single-hand poses")
    return tuple(sorted(gesture_ids))


@dataclass(frozen=True)
class Integration:
    id: int
    trigger: TriggerKey
    workflow_id: int
    app: str | None


class IntegrationStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        with closing(self._connect()) as db, db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS integrations (
                    id INTEGER PRIMARY KEY,
                    gesture_a INTEGER NOT NULL REFERENCES gestures(id),
                    gesture_b INTEGER REFERENCES gestures(id),
                    workflow_id INTEGER NOT NULL REFERENCES workflows(id),
                    app TEXT NOT NULL,
                    CHECK (gesture_b IS NULL OR gesture_a < gesture_b)
                );
                CREATE UNIQUE INDEX IF NOT EXISTS unique_integration ON integrations (
                    gesture_a, COALESCE(gesture_b, 0), app
                );
                """
            )

    def create(self, gesture_ids: TriggerKey, workflow_id: int, executable: str | None = None) -> Integration:
        trigger = canonical_trigger(gesture_ids)
        app = app_identity(executable) if executable and executable.strip() else ""
        first, second = self._columns(trigger)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT mode FROM gestures WHERE id IN (?, ?)", (first, second)).fetchall()
            if len(rows) != len(trigger):
                raise ValueError("Selected gesture no longer exists")
            if second is not None and {row[0] for row in rows} != {PoseMode.LEFT.value, PoseMode.RIGHT.value}:
                raise ValueError("A pair must contain one left-hand pose and one right-hand pose")
            if db.execute("SELECT 1 FROM workflows WHERE id = ?", (workflow_id,)).fetchone() is None:
                raise ValueError("Selected workflow no longer exists")
            duplicate = db.execute(
                "SELECT 1 FROM integrations WHERE gesture_a = ? AND gesture_b IS ? AND app = ?", (first, second, app),
            ).fetchone()
            if duplicate:
                raise ValueError("An integration already uses this gesture and context")
            cursor = db.execute(
                "INSERT INTO integrations (gesture_a, gesture_b, workflow_id, app) VALUES (?, ?, ?, ?)",
                (first, second, workflow_id, app),
            )
            integration_id = cursor.lastrowid
        assert integration_id is not None
        return Integration(integration_id, trigger, workflow_id, app or None)

    def list_all(self) -> tuple[Integration, ...]:
        with closing(self._connect()) as db:
            rows = db.execute("SELECT id, gesture_a, gesture_b, workflow_id, app FROM integrations ORDER BY id").fetchall()
        return tuple(self._decode(row) for row in rows)

    def resolve(self, gesture_ids: TriggerKey, executable: str | None) -> Integration | None:
        first, second = self._columns(canonical_trigger(gesture_ids))
        app = app_identity(executable) if executable and executable.strip() else ""
        with closing(self._connect()) as db:
            row = db.execute(
                """
                SELECT id, gesture_a, gesture_b, workflow_id, app FROM integrations
                WHERE gesture_a = ? AND gesture_b IS ? AND app IN (?, '')
                ORDER BY (app != '') DESC LIMIT 1
                """,
                (first, second, app),
            ).fetchone()
        return self._decode(row) if row else None

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _columns(trigger: TriggerKey) -> tuple[int, int | None]:
        return trigger[0], trigger[1] if len(trigger) == 2 else None

    @staticmethod
    def _decode(row: tuple[int, int, int | None, int, str]) -> Integration:
        key, first, second, workflow_id, app = row
        return Integration(key, (first, second) if second is not None else (first,), workflow_id, app or None)
