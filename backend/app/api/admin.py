"""Admin/demo endpoints: seed, reset, re-run analysis, activate a batch, import CSV.

Every endpoint is **admin-only**, requires explicit confirmation for destructive actions and
is recorded in the audit log.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_active_batch
from app.core.config import settings
from app.core.deps import get_client_ip, require_admin
from app.core.errors import ErrorCode, bad_request, conflict, forbidden, not_found
from app.db.session import get_db
from app.models.dataset import DatasetBatch
from app.models.user import User
from app.schemas import (
    AnalysisRunOut,
    ConfirmRequest,
    DatasetInfo,
    ImportResponse,
    ResetResponse,
    SeedRequest,
    SeedResponse,
)
from app.services import analysis_service, import_service, seed_service
from app.services.audit_service import AuditAction
from app.services.generator import GeneratorConfig

router = APIRouter(prefix="/admin", tags=["admin"])


def _config_from(request: SeedRequest) -> GeneratorConfig:
    return GeneratorConfig(
        seed=request.seed if request.seed is not None else settings.default_seed,
        business_count=request.business_count,
        transaction_count=request.transaction_count,
        window_months=request.window_months,
    )


@router.post("/seed", response_model=SeedResponse, summary="Seed and activate a new dataset")
def seed(
    payload: SeedRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> SeedResponse:
    if not payload.confirm:
        raise bad_request("Seeding replaces the active dataset; send confirm=true to proceed.")

    ip = get_client_ip(request)
    batch = seed_service.create_dataset(db, config=_config_from(payload), actor=user, ip_address=ip)
    run = (
        analysis_service.run_analysis(db, batch=batch, actor=user, ip_address=ip)
        if payload.run_analysis
        else None
    )
    return SeedResponse(
        dataset=DatasetInfo.model_validate(batch),
        analysis=AnalysisRunOut.model_validate(run) if run is not None else None,
        message=(
            f"Seeded dataset {batch.label} with seed {batch.seed}."
            + (" Analysis complete." if run is not None else "")
        ),
    )


@router.post(
    "/import-csv",
    response_model=ImportResponse,
    summary="Import synthetic data from a CSV file",
)
async def import_csv(
    request: Request,
    file: UploadFile = File(
        ..., description="UTF-8 CSV with business, transaction and return rows."
    ),
    confirm: bool = Form(False),
    run_analysis: bool = Form(True),
    replace: bool = Form(False),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> ImportResponse:
    """Validate an uploaded CSV, persist it as a new active batch and analyse it.

    The file is parsed and fully validated before anything is written, so an invalid file
    leaves the current dataset untouched. If the file reuses references that already exist,
    ``replace`` must be set: the previous synthetic data is cleared and this file becomes the
    dataset (a two-step, user-confirmed replace rather than a silent failure). Only
    synthetic/demo data should be uploaded.
    """
    if not confirm:
        raise bad_request("Importing replaces the active dataset; send confirm=true to proceed.")

    content = await file.read()
    dataset = import_service.build_dataset_from_csv(content)
    ip = get_client_ip(request)

    # business_ref/transaction_ref/return_ref are globally unique. A re-import (or an import
    # of overlapping data) collides with existing rows, so ask the caller to confirm; only
    # then do we clear the previous synthetic data and import.
    conflicts = import_service.find_conflicting_refs(db, dataset)
    if conflicts and not replace:
        raise conflict(
            f"This file reuses {len(conflicts)} reference(s) that already exist in the current "
            "data. Confirm to replace the existing synthetic dataset with this file.",
            conflicts[:50],
            code=ErrorCode.IMPORT_CONFLICTS,
        )
    if conflicts:
        seed_service.reset_data(db, actor=user, ip_address=ip)

    filename = file.filename or "upload.csv"
    batch = seed_service.create_dataset(
        db,
        config=dataset.config,
        generated=dataset,
        label=import_service.build_import_label(filename, datetime.now(UTC)),
        audit_action=AuditAction.DATASET_IMPORTED,
        extra_metadata={
            "source_filename": filename,
            "imported_by": user.username,
            "businesses": len(dataset.businesses),
            "transactions": len(dataset.transactions),
        },
        actor=user,
        ip_address=ip,
    )
    run = (
        analysis_service.run_analysis(db, batch=batch, actor=user, ip_address=ip)
        if run_analysis
        else None
    )
    return ImportResponse(
        dataset=DatasetInfo.model_validate(batch),
        analysis=AnalysisRunOut.model_validate(run) if run is not None else None,
        message=(
            f"Imported {len(dataset.businesses)} businesses and "
            f"{len(dataset.transactions)} transactions as {batch.label}."
            + (" Analysis complete." if run is not None else "")
        ),
    )


@router.post(
    "/reset-demo-data",
    response_model=ResetResponse,
    summary="Remove synthetic data and re-seed the demo defaults",
)
def reset_demo_data(
    payload: ConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> ResetResponse:
    if not settings.allow_demo_reset:
        raise forbidden("Demo reset is disabled in this environment.")
    if not payload.confirm:
        raise bad_request("This removes all synthetic data; send confirm=true to proceed.")

    ip = get_client_ip(request)
    removed = seed_service.reset_data(db, actor=user, ip_address=ip)
    batch = seed_service.create_dataset(db, actor=user, ip_address=ip)
    analysis_service.run_analysis(db, batch=batch, actor=user, ip_address=ip)
    return ResetResponse(
        message=f"Demo data reset and re-seeded as {batch.label}.", removed=removed
    )


@router.post(
    "/analyze", response_model=AnalysisRunOut, summary="Re-run analysis on the active dataset"
)
def analyze(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
    batch: DatasetBatch | None = Depends(get_active_batch),
) -> AnalysisRunOut:
    if batch is None:
        raise bad_request("No active dataset to analyse. Seed a dataset first.")
    run = analysis_service.run_analysis(
        db, batch=batch, actor=user, ip_address=get_client_ip(request)
    )
    return AnalysisRunOut.model_validate(run)


@router.post(
    "/batches/{batch_id}/activate",
    response_model=DatasetInfo,
    summary="Activate an existing dataset batch",
)
def activate(
    batch_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> DatasetInfo:
    batch = db.get(DatasetBatch, batch_id)
    if batch is None:
        raise not_found("Dataset batch not found.")
    seed_service.activate_batch(db, batch, actor=user, ip_address=get_client_ip(request))
    return DatasetInfo.model_validate(batch)
