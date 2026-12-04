from __future__ import annotations

from typing import Any

import yaml
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from evalgate_api.deps import get_db
from evalgate_core.config import Settings, dataset_path, get_settings
from evalgate_core.dataset import dataset_from_dict, load_dataset
from evalgate_core.policy import GatePolicy, evaluate_gate, result_from_json
from evalgate_core.runtime import create_runner
from evalgate_core.schemas import EvaluationDataset, EvaluationResult, GateReport
from evalgate_core.storage import repository
from evalgate_core.storage.db import DatabaseConnection

router = APIRouter(tags=["evaluations"])


class EvaluationRequest(BaseModel):
    dataset: EvaluationDataset | None = None
    dataset_yaml: str | None = None
    dataset_path: str | None = None
    target_url: str | None = None
    judge_mode: str | None = None
    concurrency: int | None = Field(default=None, ge=1, le=32)
    store: bool = True
    gate: bool = False
    baseline_run_id: str | None = None
    policy_path: str | None = None


class EvaluationResponse(BaseModel):
    run_id: str
    stored: bool
    result: EvaluationResult
    gate: GateReport | None = None


def _load_requested_dataset(request: EvaluationRequest, settings: Settings) -> EvaluationDataset:
    if request.dataset is not None:
        return request.dataset
    if request.dataset_yaml is not None:
        payload = yaml.safe_load(request.dataset_yaml)
        if isinstance(payload, list):
            return EvaluationDataset(name="inline", version="1", cases=payload)
        if isinstance(payload, dict) and "cases" not in payload and isinstance(payload.get("case"), dict):
            payload = {"name": payload.get("dataset", "inline"), "cases": [payload["case"]]}
        return dataset_from_dict(payload)
    if request.dataset_path is not None:
        return load_dataset(dataset_path(settings, request.dataset_path))
    return load_dataset(dataset_path(settings))


async def _close_runner(runner) -> None:
    await runner.client.aclose()
    judge = getattr(runner, "judge", None)
    cache = getattr(judge, "cache", None)
    if cache is not None and hasattr(cache, "aclose"):
        await cache.aclose()


@router.post("/evaluations", response_model=EvaluationResponse)
async def create_evaluation(
    request: EvaluationRequest,
    settings: Settings = Depends(get_settings),
    conn: DatabaseConnection = Depends(get_db),
) -> EvaluationResponse:
    dataset = _load_requested_dataset(request, settings)
    target_url = request.target_url or settings.rag_target_url
    runner = create_runner(
        settings,
        target_url=target_url,
        judge_mode=request.judge_mode,
        concurrency=request.concurrency,
    )
    try:
        result = await runner.run(dataset, target_url=target_url)
    finally:
        await _close_runner(runner)

    gate_report = None
    if request.gate:
        baseline = None
        policy = GatePolicy.load(request.policy_path or settings.policy_path)
        if request.baseline_run_id:
            baseline_payload = repository.get_run(conn, request.baseline_run_id)
            if baseline_payload is None:
                raise HTTPException(status_code=404, detail="baseline run not found")
            baseline = result_from_json(baseline_payload)
        elif request.store:
            baseline = repository.get_latest_run(
                conn,
                dataset_name=result.dataset_name,
                dataset_version=result.dataset_version,
                dataset_hash=result.dataset_hash,
            )
            if baseline is None and result.dataset_hash:
                baseline = repository.get_latest_run(
                    conn,
                    dataset_name=result.dataset_name,
                    dataset_version=result.dataset_version,
                )
        gate_report = evaluate_gate(result, baseline=baseline, policy=policy)
        result.gate = gate_report
        result.passed = gate_report.passed
        if baseline is not None:
            result.baseline_result_id = baseline.result_id

    stored = False
    if request.store:
        repository.save_result(conn, result)
        stored = True

    return EvaluationResponse(run_id=result.result_id, stored=stored, result=result, gate=gate_report)


@router.get("/evaluations", response_model=dict[str, list[dict[str, Any]]])
async def list_evaluations(
    limit: int = Query(default=50, ge=1, le=200),
    dataset_name: str | None = None,
    dataset_version: str | None = None,
    conn: DatabaseConnection = Depends(get_db),
) -> dict[str, list[dict[str, Any]]]:
    runs = repository.list_runs(
        conn,
        limit=limit,
        dataset_name=dataset_name,
        dataset_version=dataset_version,
    )
    return {"items": [run.model_dump(mode="json") for run in runs]}


@router.get("/evaluations/{run_id}")
async def get_evaluation(run_id: str, conn: DatabaseConnection = Depends(get_db)) -> dict[str, Any]:
    report = repository.get_run(conn, run_id)
    if report is None:
        raise HTTPException(status_code=404, detail="evaluation run not found")
    return report


@router.get("/metrics/trends")
async def metric_trends(
    dataset_name: str | None = None,
    metric: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    conn: DatabaseConnection = Depends(get_db),
) -> dict[str, list[dict[str, Any]]]:
    runs = repository.list_runs(conn, limit=limit, dataset_name=dataset_name)
    points: list[dict[str, Any]] = []
    for run in runs:
        report = repository.get_run(conn, run.id) or {}
        values = {**report.get("aggregate", {}), **{
            f"judge_{key}": value for key, value in report.get("judge_aggregate", {}).items()
        }}
        values.update({f"usage_{key}": value for key, value in report.get("usage", {}).items()})
        values.update({f"cost_{key}": value for key, value in report.get("cost", {}).items()})
        selected = {metric: values[metric]} if metric and metric in values else values
        for name, value in selected.items():
            points.append(
                {
                    "run_id": run.id,
                    "created_at": run.created_at.isoformat() if run.created_at else None,
                    "dataset_name": run.dataset_name,
                    "dataset_version": run.dataset_version,
                    "dataset_hash": run.dataset_hash,
                    "metric": name,
                    "value": value,
                }
            )
    return {"items": points}
