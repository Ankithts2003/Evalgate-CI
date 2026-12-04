from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from evalgate_core.calibration import (
    CalibrationDataset,
    CalibrationReport,
    calibrate,
    load_calibration,
)
from evalgate_core.config import Settings, dataset_path, get_settings

router = APIRouter(tags=["calibrations"])


class CalibrationRequest(BaseModel):
    labels_path: str | None = None
    labels: CalibrationDataset | None = None


@router.post("/calibrations", response_model=CalibrationReport)
async def create_calibration(
    request: CalibrationRequest,
    settings: Settings = Depends(get_settings),
) -> CalibrationReport:
    if request.labels is not None:
        dataset = request.labels
    elif request.labels_path:
        dataset = load_calibration(dataset_path(settings, request.labels_path))
    else:
        dataset = load_calibration(dataset_path(settings, "calibration/judge-calibration.example.yaml"))
    return calibrate(dataset)
