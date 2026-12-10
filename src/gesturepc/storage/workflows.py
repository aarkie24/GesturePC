"""Store canonical workflow definitions and enforce uniqueness in SQLite."""

import json
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from gesturepc.workflows.actions import Action, Workflow


class DuplicateWorkflowError(ValueError):
    """A name or ordered action sequence already exists."""


class WorkflowStore:
    def __init__(self, database: Path) -> None:
        self._database = database
        with closing(sqlite3.connect(self._database)) as db, db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS workflows (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    name_key TEXT NOT NULL UNIQUE,
                    actions_json TEXT NOT NULL UNIQUE
                )
                """
            )

    def create(self, name: str, actions: Iterable[Action]) -> Workflow:
        name, steps, encoded = self._prepare(name, actions)
        with closing(sqlite3.connect(self._database)) as db, db:
            try:
                row = db.execute(
                    "INSERT INTO workflows (name, name_key, actions_json) VALUES (?, ?, ?) RETURNING id",
                    (name, name.casefold(), encoded),
                ).fetchone()
            except sqlite3.IntegrityError as error:
                raise DuplicateWorkflowError("A workflow with this name or action sequence already exists") from error
        return Workflow(row[0], name, steps)

    def update(self, workflow_id: int, name: str, actions: Iterable[Action]) -> Workflow:
        name, steps, encoded = self._prepare(name, actions)
        with closing(sqlite3.connect(self._database)) as db, db:
            try:
                changed = db.execute(
                    "UPDATE workflows SET name = ?, name_key = ?, actions_json = ? WHERE id = ?",
                    (name, name.casefold(), encoded, workflow_id),
                ).rowcount
            except sqlite3.IntegrityError as error:
                raise DuplicateWorkflowError("A workflow with this name or action sequence already exists") from error
            if not changed:
                raise KeyError(workflow_id)
        return Workflow(workflow_id, name, steps)

    def list_all(self) -> tuple[Workflow, ...]:
        with closing(sqlite3.connect(self._database)) as db:
            rows = db.execute("SELECT id, name, actions_json FROM workflows ORDER BY id").fetchall()
        return tuple(self._decode(row) for row in rows)

    def get(self, workflow_id: int) -> Workflow:
        with closing(sqlite3.connect(self._database)) as db:
            row = db.execute(
                "SELECT id, name, actions_json FROM workflows WHERE id = ?", (workflow_id,),
            ).fetchone()
        if row is None:
            raise KeyError(workflow_id)
        return self._decode(row)

    @staticmethod
    def _prepare(name: str, actions: Iterable[Action]) -> tuple[str, tuple[Action, ...], str]:
        name = name.strip()
        steps = tuple(actions)
        if not name:
            raise ValueError("Workflow name is required")
        if not steps or any(not isinstance(action, Action) for action in steps):
            raise ValueError("A workflow requires at least one valid action")
        encoded = json.dumps([action.to_fields() for action in steps], sort_keys=True, separators=(",", ":"))
        return name, steps, encoded

    @staticmethod
    def _decode(row: tuple[int, str, str]) -> Workflow:
        workflow_id, name, contents = row
        steps = tuple(Action.from_fields(fields["type"], fields["parameters"]) for fields in json.loads(contents))
        return Workflow(workflow_id, name, steps)
