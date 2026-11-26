"""API-level dependencies built on the shared core dependencies."""

from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.dataset import DatasetBatch
from app.services import seed_service


def get_active_batch(db: Session = Depends(get_db)) -> DatasetBatch | None:
    """The single active dataset batch, or ``None`` when no dataset has been seeded yet."""
    return seed_service.get_active_batch(db)


def get_active_batch_id(batch: DatasetBatch | None = Depends(get_active_batch)) -> int | None:
    return batch.id if batch is not None else None
