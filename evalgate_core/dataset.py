from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from evalgate_core.schemas import DatasetCase, EvaluationDataset


def _cases_to_dataset(cases: list[dict[str, Any]], name: str, version: str) -> EvaluationDataset:
    return EvaluationDataset(name=name, version=version, cases=[DatasetCase.model_validate(c) for c in cases])


def dataset_from_dict(payload: dict[str, Any]) -> EvaluationDataset:
    if "cases" in payload:
        return EvaluationDataset.model_validate(payload)
    if "dataset" in payload and "case" in payload:
        return _cases_to_dataset([payload["case"]], payload["dataset"], payload.get("version", "1"))
    raise ValueError("dataset payload must contain a 'cases' list")


def dataset_hash(dataset: EvaluationDataset) -> str:
    payload = json.dumps(
        dataset.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def load_dataset(source: str | Path) -> EvaluationDataset:
    path = Path(source)
    suffix = path.suffix.lower()

    if suffix in {".yaml", ".yml"}:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return _cases_to_dataset(payload, path.stem, "1")
        return dataset_from_dict(payload)

    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return _cases_to_dataset(payload, path.stem, "1")
        return dataset_from_dict(payload)

    if suffix == ".jsonl":
        cases: list[dict[str, Any]] = []
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            item = json.loads(line)
            if "case" in item:
                cases.append(item["case"])
            else:
                cases.append(item)
        return _cases_to_dataset(cases, path.stem, "1")

    raise ValueError(f"unsupported dataset format: {suffix or '<none>'}")
