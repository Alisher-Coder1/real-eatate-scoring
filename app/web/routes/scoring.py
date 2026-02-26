from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models.listing import Listing
from app.db.session import get_db
from app.services.score_cache_service import ScoreCacheService

router = APIRouter(tags=["scoring"])


class ScoreResponse(BaseModel):
    listing_id: str
    scores: dict
    contradictions: List[dict]
    recommendation: str
    confidence: str
    cached: bool


class BatchComputeRequest(BaseModel):
    listing_ids: List[str] = Field(..., min_items=1, max_items=100)
    force_refresh: bool = False


class BatchComputeResponse(BaseModel):
    processed: int
    refreshed: int
    cached: int
    failed: int


@router.get("/listings/{listing_id}/score", response_model=ScoreResponse)
def get_listing_score(listing_id: str, force_refresh: bool = Query(default=False), db: Session = Depends(get_db)):
    from uuid import UUID

    try:
        uuid_id = UUID(listing_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid listing ID format")

    listing = db.query(Listing).filter(Listing.id == uuid_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    cache_service = ScoreCacheService(db)
    scores_data, confidence, was_cached = cache_service.get_cached(listing, force_refresh=force_refresh)

    return ScoreResponse(
        listing_id=str(listing_id),
        scores=scores_data["scores"],
        contradictions=scores_data.get("contradictions", []),
        recommendation=scores_data.get("recommendation", "UNKNOWN"),
        confidence=confidence,
        cached=was_cached,
    )


@router.post("/scores/batch-compute", response_model=BatchComputeResponse)
def batch_compute_scores(request: BatchComputeRequest, db: Session = Depends(get_db)):
    cache_service = ScoreCacheService(db)
    results = cache_service.batch_refresh(request.listing_ids, force=request.force_refresh)
    return BatchComputeResponse(**results)
