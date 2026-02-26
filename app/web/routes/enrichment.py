from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models.listing import Listing
from app.db.session import get_db
from app.services.score_cache_service import ScoreCacheService

router = APIRouter(tags=["enrichment"])


class EnrichmentUpdate(BaseModel):
    contract_type: Optional[str] = None
    land_status: Optional[str] = None
    bank_accreditation: Optional[bool] = None
    enrichment_data: Optional[Dict[str, Any]] = None


class EnrichmentResponse(BaseModel):
    listing_id: str
    updated_fields: list
    cache_invalidated: bool


class DataGapsResponse(BaseModel):
    listing_id: str
    total_gaps: int
    critical_count: int
    gaps: list
    confidence_impact: str


@router.patch("/listings/{listing_id}/enrichment", response_model=EnrichmentResponse)
def update_enrichment(listing_id: str, data: EnrichmentUpdate, invalidate_cache: bool = True, db: Session = Depends(get_db)):
    from uuid import UUID

    try:
        uuid_id = UUID(listing_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid listing ID")

    listing = db.query(Listing).filter(Listing.id == uuid_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    updated_fields = []

    if data.contract_type is not None:
        listing.contract_type = data.contract_type
        updated_fields.append("contract_type")

    if data.land_status is not None:
        listing.land_status = data.land_status
        updated_fields.append("land_status")

    if data.bank_accreditation is not None:
        listing.bank_accreditation = data.bank_accreditation
        updated_fields.append("bank_accreditation")

    if data.enrichment_data is not None:
        current = listing.enrichment_data or {}
        current.update(data.enrichment_data)
        listing.enrichment_data = current
        listing.enrichment_version = "1.0"
        listing.enrichment_date = datetime.now(timezone.utc)
        updated_fields.append("enrichment_data")

    cache_invalidated = False
    if updated_fields:
        if invalidate_cache:
            ScoreCacheService(db).invalidate_scores(str(listing_id))
            cache_invalidated = True
        db.commit()

    return EnrichmentResponse(listing_id=str(listing_id), updated_fields=updated_fields, cache_invalidated=cache_invalidated)


@router.get("/listings/{listing_id}/data-gaps", response_model=DataGapsResponse)
def get_data_gaps(listing_id: str, db: Session = Depends(get_db)):
    from app.services.report_service import ReportService

    gaps = ReportService(db).get_data_gaps(listing_id)
    if not gaps:
        raise HTTPException(status_code=404, detail="Listing not found")
    return DataGapsResponse(**gaps)
