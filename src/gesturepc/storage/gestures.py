"""Persist static templates and reject same-mode duplicates atomically."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np

from gesturepc.gestures.features import Feature, PoseMode
from gesturepc.gestures.pose_distance import PoseGeometry, template_comparison
from gesturepc.gestures.registration import GestureTemplate, validate_averages


FEATURE_VERSION = 1


class DuplicateGestureError(ValueError):
    """The name or pose conflicts with a saved gesture."""


class GestureStore:
    def __init__(self, database: Path, duplicate_cutoff: float = 0.90) -> None:
        if not 0 < duplicate_cutoff <= 1:
            raise ValueError("Duplicate cutoff must be between zero and one")
        self._database = database
        self._duplicate_cutoff = duplicate_cutoff
        with closing(sqlite3.connect(database)) as db, db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS gestures (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    name_key TEXT NOT NULL UNIQUE,
                    mode TEXT NOT NULL,
                    feature_version INTEGER NOT NULL,
                    samples_json TEXT NOT NULL
                )
                """
            )

    def create(self, name: str, mode: PoseMode, samples: tuple[Feature, Feature, Feature]) -> GestureTemplate:
        name = self._clean_name(name)
        samples = validate_averages(mode, samples)
        geometry = tuple(PoseGeometry.from_feature(sample) for sample in samples)
        encoded = json.dumps([sample.tolist() for sample in samples], separators=(",", ":"), allow_nan=False)
        with closing(sqlite3.connect(self._database)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM gestures WHERE name_key = ?", (name.casefold(),)).fetchone():
                raise DuplicateGestureError("A gesture with this name already exists")
            compatible = db.execute(
                "SELECT id, name, mode, feature_version, samples_json FROM gestures WHERE mode = ?", (mode.value,),
            )
            for row in compatible:
                existing = self._decode(row)
                reference = tuple(PoseGeometry.from_feature(sample) for sample in existing.samples)
                comparisons = [template_comparison(sample, reference) for sample in geometry]
                if sum(not result.contact_conflict and result.score >= self._duplicate_cutoff for result in comparisons) >= 2:
                    raise DuplicateGestureError(f"Pose is too similar to '{existing.name}'")
            cursor = db.execute(
                "INSERT INTO gestures (name, name_key, mode, feature_version, samples_json) VALUES (?, ?, ?, ?, ?)",
                (name, name.casefold(), mode.value, FEATURE_VERSION, encoded),
            )
            gesture_id = cursor.lastrowid
        assert gesture_id is not None
        return self.get(gesture_id)

    def get(self, gesture_id: int) -> GestureTemplate:
        with closing(sqlite3.connect(self._database)) as db:
            row = db.execute(
                "SELECT id, name, mode, feature_version, samples_json FROM gestures WHERE id = ?", (gesture_id,),
            ).fetchone()
        if row is None:
            raise KeyError(gesture_id)
        return self._decode(row)

    def list_all(self) -> tuple[GestureTemplate, ...]:
        with closing(sqlite3.connect(self._database)) as db:
            rows = db.execute("SELECT id, name, mode, feature_version, samples_json FROM gestures ORDER BY id").fetchall()
        return tuple(self._decode(row) for row in rows)

    def rename(self, gesture_id: int, name: str) -> GestureTemplate:
        name = self._clean_name(name)
        with closing(sqlite3.connect(self._database)) as db, db:
            try:
                changed = db.execute(
                    "UPDATE gestures SET name = ?, name_key = ? WHERE id = ?", (name, name.casefold(), gesture_id),
                ).rowcount
            except sqlite3.IntegrityError as error:
                raise DuplicateGestureError("A gesture with this name already exists") from error
            if not changed:
                raise KeyError(gesture_id)
        return self.get(gesture_id)

    @staticmethod
    def _clean_name(name: str) -> str:
        cleaned = name.strip()
        if not cleaned:
            raise ValueError("Gesture name is required")
        return cleaned

    @staticmethod
    def _decode(row: tuple[int, str, str, int, str]) -> GestureTemplate:
        gesture_id, name, mode_text, version, encoded = row
        if version != FEATURE_VERSION:
            raise ValueError(f"Unsupported feature version {version} for {name}")
        mode = PoseMode(mode_text)
        samples = tuple(np.array(values, dtype=np.float64) for values in json.loads(encoded))
        if len(samples) != 3 or any(sample.shape != (mode.feature_size,) for sample in samples):
            raise ValueError(f"Invalid saved pose data for {name}")
        for sample in samples:
            sample.flags.writeable = False
        return GestureTemplate(gesture_id, name, mode, (samples[0], samples[1], samples[2]))
