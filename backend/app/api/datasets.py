"""Read-only dataset metadata endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_active_batch
from app.core.deps import require_any_role
from app.db.session import get_db
from app.models.dataset import DatasetBatch
from app.models.user import User
from app.schemas import AnalysisRunOut, DatasetInfo
from app.services import analysis_service, seed_service

router = APIRouter(prefix="/dataset", tags=["dataset"])


@router.get(
    "",
    response_model=DatasetInfo | None,
    summary="Active dataset (null when nothing has been seeded yet)",
)
def active_dataset(batch: DatasetBatch | None = Depends(get_active_batch)) -> DatasetInfo | None:
    return DatasetInfo.model_validate(batch) if batch is not None else None


@router.get("/batches", response_model=list[DatasetInfo], summary="Recent dataset batches")
def batches(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
) -> list[DatasetInfo]:
    return [DatasetInfo.model_validate(b) for b in seed_service.list_batches(db)]


@router.get(
    "/analysis-runs",
    response_model=list[AnalysisRunOut],
    summary="Recent analysis runs for the active dataset",
)
def analysis_runs(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> list[AnalysisRunOut]:
    return [AnalysisRunOut.model_validate(run) for run in analysis_service.list_runs(db, batch)]
