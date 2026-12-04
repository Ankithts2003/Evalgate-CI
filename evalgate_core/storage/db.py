from __future__ import annotations

import sqlite3
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

DatabaseConnection = sqlite3.Connection | psycopg.Connection

_SCHEMA = """
CREATE TABLE IF NOT EXISTS evalgate_runs (
    id TEXT PRIMARY KEY,
    dataset_name TEXT NOT NULL,
    dataset_version TEXT NOT NULL,
    dataset_hash TEXT,
    target_url TEXT NOT NULL,
    git_sha TEXT NOT NULL,
    judge_name TEXT NOT NULL,
    judge_version TEXT NOT NULL,
    status TEXT NOT NULL,
    aggregate_json TEXT NOT NULL,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_evalgate_runs_dataset
    ON evalgate_runs(dataset_name, dataset_version, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_evalgate_runs_git
    ON evalgate_runs(git_sha);
"""


def _sqlite_path(database_url: str) -> str:
    if database_url in {"sqlite://", "sqlite:///"}:
        return ":memory:"
    path = database_url.split("sqlite:///", 1)[1]
    if path == ":memory:":
        return ":memory:"
    return path


def connect(database_url: str) -> DatabaseConnection:
    if database_url.startswith("sqlite"):
        path = _sqlite_path(database_url)
        if path != ":memory:":
            Path(path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
    if database_url.startswith(("postgresql://", "postgres://", "postgresql+psycopg://")):
        url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        url = url.replace("postgres://", "postgresql://", 1)
        return psycopg.connect(url, row_factory=dict_row)
    raise ValueError(f"unsupported database URL scheme: {database_url.split(':', 1)[0]}")


def init_schema(connection: DatabaseConnection) -> None:
    for statement in _SCHEMA.split(";"):
        statement = statement.strip()
        if statement:
            connection.execute(statement)
    _ensure_dataset_hash_column(connection)
    connection.commit()


def _ensure_dataset_hash_column(connection: DatabaseConnection) -> None:
    if isinstance(connection, sqlite3.Connection):
        columns = {row[1] for row in connection.execute("PRAGMA table_info(evalgate_runs)")}
        if "dataset_hash" not in columns:
            connection.execute("ALTER TABLE evalgate_runs ADD COLUMN dataset_hash TEXT")
        return
    connection.execute("ALTER TABLE evalgate_runs ADD COLUMN IF NOT EXISTS dataset_hash TEXT")


def placeholder(connection: DatabaseConnection) -> str:
    return "?" if isinstance(connection, sqlite3.Connection) else "%s"
