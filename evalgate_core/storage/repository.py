from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from evalgate_core.schemas import EvaluationResult, EvaluationRunSummary
from evalgate_core.storage.db import DatabaseConnection, placeholder


def _parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed
    return datetime.now(UTC)


def _optional_datetime(value: Any) -> datetime | None:
    return _parse_datetime(value) if value else None


def _row_value(row: Any, key: str, default: Any = None) -> Any:
    keys = row.keys() if hasattr(row, "keys") else {}
    if key not in keys:
        return default
    return row[key]


def _summary(row: Any) -> EvaluationRunSummary:
    return EvaluationRunSummary(
        id=row["id"],
        dataset_name=row["dataset_name"],
        dataset_version=row["dataset_version"],
        dataset_hash=_row_value(row, "dataset_hash"),
        target_url=row["target_url"],
        git_sha=row["git_sha"],
        judge_name=row["judge_name"],
        judge_version=row["judge_version"],
        status=row["status"],
        created_at=_parse_datetime(row["created_at"]),
        finished_at=_optional_datetime(row["finished_at"]),
    )


def save_result(connection: DatabaseConnection, result: EvaluationResult) -> str:
    report = result.model_dump(mode="json")
    params = (
        result.result_id,
        result.dataset_name,
        result.dataset_version,
        result.dataset_hash,
        result.target_url,
        result.git_sha,
        result.judge_name,
        result.judge_version,
        "completed",
        json.dumps(result.aggregate, sort_keys=True),
        json.dumps(report),
        (result.started_at or datetime.now(UTC)).isoformat(),
        result.finished_at.isoformat() if result.finished_at else None,
    )
    connection.execute(_insert_sql(connection), params)
    connection.commit()
    return result.result_id


def _insert_sql(connection: DatabaseConnection) -> str:
    mark = placeholder(connection)
    return f"""
        INSERT INTO evalgate_runs (
            id, dataset_name, dataset_version, dataset_hash, target_url, git_sha,
            judge_name, judge_version, status, aggregate_json, report_json,
            created_at, finished_at
        ) VALUES ({", ".join([mark] * 13)})
    """


def list_runs(
    connection: DatabaseConnection,
    *,
    limit: int = 50,
    dataset_name: str | None = None,
    dataset_version: str | None = None,
) -> list[EvaluationRunSummary]:
    clauses: list[str] = []
    params: list[Any] = []
    mark = placeholder(connection)
    if dataset_name:
        clauses.append(f"dataset_name = {mark}")
        params.append(dataset_name)
    if dataset_version:
        clauses.append(f"dataset_version = {mark}")
        params.append(dataset_version)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    rows = connection.execute(
        f"""
        SELECT id, dataset_name, dataset_version, dataset_hash, target_url, git_sha,
               judge_name, judge_version, status, created_at, finished_at
        FROM evalgate_runs
        {where}
        ORDER BY created_at DESC
        LIMIT {mark}
        """,
        params,
    ).fetchall()
    return [_summary(row) for row in rows]


def get_run(connection: DatabaseConnection, run_id: str) -> dict | None:
    row = connection.execute(
        "SELECT report_json FROM evalgate_runs WHERE id = ?".replace("?", placeholder(connection)),
        (run_id,),
    ).fetchone()
    if row is None:
        return None
    return json.loads(row["report_json"])


def get_latest_run(
    connection: DatabaseConnection,
    *,
    dataset_name: str,
    dataset_version: str,
    dataset_hash: str | None = None,
    exclude_id: str | None = None,
) -> EvaluationResult | None:
    mark = placeholder(connection)
    clauses = [f"dataset_name = {mark}", f"dataset_version = {mark}"]
    params: list[Any] = [dataset_name, dataset_version]
    if dataset_hash:
        clauses.append(f"dataset_hash = {mark}")
        params.append(dataset_hash)
    if exclude_id:
        clauses.append(f"id != {mark}")
        params.append(exclude_id)
    row = connection.execute(
        f"""
        SELECT report_json
        FROM evalgate_runs
        WHERE {' AND '.join(clauses)}
        ORDER BY created_at DESC
        LIMIT 1
        """,
        params,
    ).fetchone()
    if row is None:
        return None
    return EvaluationResult.model_validate(json.loads(row["report_json"]))
