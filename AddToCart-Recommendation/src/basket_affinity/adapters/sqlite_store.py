"""Transactional SQLite serving adapter with versioned, atomic publication."""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from ..domain import Recommendation


class SqliteRecommendationStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def publish(self, recommendations: Sequence[Recommendation]) -> str:
        version = uuid.uuid4().hex
        with closing(sqlite3.connect(self._path)) as connection, connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            self._create_schema(connection)
            connection.executemany(
                """
                INSERT INTO recommendation_versions(version, generated_at, row_count)
                VALUES (?, ?, ?)
                """,
                [(version, self._generated_at(recommendations), len(recommendations))],
            )
            connection.executemany(
                """
                INSERT INTO recommendations(
                    version, tenant_id, location_id, item_id, related_item_id, rank,
                    cooccurrence_count, support, confidence, lift, generated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        version,
                        row.tenant_id,
                        row.location_id,
                        row.item_id,
                        row.related_item_id,
                        row.rank,
                        row.cooccurrence_count,
                        row.support,
                        row.confidence,
                        row.lift,
                        row.generated_at.isoformat(),
                    )
                    for row in recommendations
                ],
            )
            connection.execute(
                """
                INSERT INTO serving_pointer(name, version) VALUES ('current', ?)
                ON CONFLICT(name) DO UPDATE SET version = excluded.version
                """,
                (version,),
            )
        return version

    @staticmethod
    def _generated_at(recommendations: Sequence[Recommendation]) -> str:
        return recommendations[0].generated_at.isoformat() if recommendations else ""

    @staticmethod
    def _create_schema(connection: sqlite3.Connection) -> None:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS recommendation_versions (
                version TEXT PRIMARY KEY,
                generated_at TEXT NOT NULL,
                row_count INTEGER NOT NULL CHECK (row_count >= 0)
            );
            CREATE TABLE IF NOT EXISTS recommendations (
                version TEXT NOT NULL REFERENCES recommendation_versions(version),
                tenant_id TEXT NOT NULL,
                location_id TEXT NOT NULL,
                item_id TEXT NOT NULL,
                related_item_id TEXT NOT NULL,
                rank INTEGER NOT NULL CHECK (rank > 0),
                cooccurrence_count INTEGER NOT NULL CHECK (cooccurrence_count > 0),
                support REAL NOT NULL CHECK (support >= 0 AND support <= 1),
                confidence REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
                lift REAL NOT NULL CHECK (lift >= 0),
                generated_at TEXT NOT NULL,
                PRIMARY KEY (version, tenant_id, location_id, item_id, rank),
                UNIQUE (version, tenant_id, location_id, item_id, related_item_id)
            );
            CREATE TABLE IF NOT EXISTS serving_pointer (
                name TEXT PRIMARY KEY,
                version TEXT NOT NULL REFERENCES recommendation_versions(version)
            );
            CREATE INDEX IF NOT EXISTS recommendations_lookup
            ON recommendations(version, tenant_id, location_id, item_id, rank);
            CREATE VIEW IF NOT EXISTS current_recommendations AS
            SELECT r.* FROM recommendations r
            JOIN serving_pointer p ON p.name = 'current' AND p.version = r.version;
            """
        )
