from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Tuple

from sqlalchemy.orm import Session

from app.analytics.scoring import ScoringEngine
from app.config import settings
from app.db.models.listing import Listing


class ScoreCacheService:
    def __init__(self, db: Session):
        self.db = db
        self.engine = ScoringEngine(db)
        self.ttl_hours = settings.SCORE_CACHE_TTL_HOURS

    def get_cached(self, listing: Listing, force_refresh: bool = False) -> Tuple[Dict[str, Any], str, bool]:
        if not force_refresh and self._is_cache_valid(listing):
            scores_data = {
                "scores": {
                    "developer": listing.score_developer,
                    "project": listing.score_project,
                    "location": listing.score_location,
                    "price": listing.score_price,
                    "liquidity": listing.score_liquidity,
                    "total": listing.score_total,
                },
                "contradictions": listing.contradictions or [],
                "recommendation": listing.recommendation,
            }
            confidence = self.engine.calculate_confidence(listing, scores_data)
            return scores_data, confidence, True

        result = self.engine.calculate_scores(listing)
        confidence = self.engine.calculate_confidence(listing, result)
        self._update_cache(listing, result)
        return result, confidence, False

    def _is_cache_valid(self, listing: Listing) -> bool:
        if listing.scored_at is None or listing.score_total is None:
            return False
        expiry = listing.scored_at + timedelta(hours=self.ttl_hours)
        return datetime.now(timezone.utc) < expiry

    def _update_cache(self, listing: Listing, result: Dict[str, Any]) -> None:
        scores = result["scores"]
        listing.score_developer = scores.get("developer")
        listing.score_project = scores.get("project")
        listing.score_location = scores.get("location")
        listing.score_price = scores.get("price")
        listing.score_liquidity = scores.get("liquidity")
        listing.score_total = scores.get("total")
        listing.contradictions = result.get("contradictions", [])
        listing.recommendation = result.get("recommendation")
        listing.scored_at = datetime.now(timezone.utc)
        self.db.commit()

    def invalidate_scores(self, listing_id: str) -> bool:
        from uuid import UUID

        try:
            uuid_id = UUID(listing_id) if isinstance(listing_id, str) else listing_id
        except ValueError:
            return False

        listing = self.db.query(Listing).filter(Listing.id == uuid_id).first()
        if not listing:
            return False

        listing.score_developer = None
        listing.score_project = None
        listing.score_location = None
        listing.score_price = None
        listing.score_liquidity = None
        listing.score_total = None
        listing.contradictions = None
        listing.recommendation = None
        listing.scored_at = None

        self.db.commit()
        return True

    def batch_refresh(self, listing_ids: list, force: bool = False) -> Dict[str, int]:
        results = {"processed": 0, "refreshed": 0, "cached": 0, "failed": 0}
        from uuid import UUID

        for lid in listing_ids:
            try:
                uuid_id = UUID(lid) if isinstance(lid, str) else lid
                listing = self.db.query(Listing).filter(Listing.id == uuid_id).first()
                if not listing:
                    results["failed"] += 1
                    continue

                _, _, was_cached = self.get_cached(listing, force_refresh=force)
                results["processed"] += 1
                if was_cached:
                    results["cached"] += 1
                else:
                    results["refreshed"] += 1
            except Exception:
                results["failed"] += 1

        return results
