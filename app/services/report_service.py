from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.analytics.comparables import calculate_price_statistics, get_comparable_listings
from app.db.models.listing import Listing
from app.services.score_cache_service import ScoreCacheService


class ReportService:
    def __init__(self, db: Session):
        self.db = db
        self.cache_service = ScoreCacheService(db)

    def generate_report_data(self, listing_id: str) -> Optional[Dict[str, Any]]:
        from uuid import UUID

        try:
            uuid_id = UUID(listing_id) if isinstance(listing_id, str) else listing_id
        except ValueError:
            return None

        listing = self.db.query(Listing).filter(Listing.id == uuid_id).first()
        if not listing:
            return None

        scores_data, confidence, was_cached = self.cache_service.get_cached(listing)

        comparables = get_comparable_listings(
            self.db,
            city=listing.city,
            property_type=listing.property_type,
            square_meters=float(listing.square_meters or 0),
            exclude_id=listing.id,
            limit=6,
        )

        price_stats = calculate_price_statistics(comparables)

        return {
            "listing": {
                "id": str(listing.id),
                "external_id": listing.external_id,
                "title": listing.title,
                "description": listing.description,
                "price": float(listing.price) if listing.price else None,
                "currency": listing.currency,
                "square_meters": float(listing.square_meters) if listing.square_meters else None,
                "price_per_sqm": self._calc_price_per_sqm(listing),
                "property_type": listing.property_type,
                "city": listing.city,
                "district": listing.district,
                "address": listing.address,
                "rooms": listing.rooms,
                "year_built": listing.year_built,
                "contract_type": listing.contract_type,
                "land_status": listing.land_status,
                "bank_accreditation": listing.bank_accreditation,
            },
            "scores": scores_data["scores"],
            "contradictions": scores_data.get("contradictions", []),
            "recommendation": scores_data.get("recommendation", "UNKNOWN"),
            "confidence": {"level": confidence, "was_cached": was_cached},
            "comparables": self._format_comparables(comparables),
            "market_data": price_stats,
            "enrichment": {
                "has_data": listing.enrichment_data is not None,
                "version": listing.enrichment_version,
                "date": listing.enrichment_date.isoformat() if listing.enrichment_date else None,
            },
        }

    def _calc_price_per_sqm(self, listing: Listing) -> Optional[float]:
        if listing.price and listing.square_meters:
            try:
                return float(listing.price) / float(listing.square_meters)
            except (ValueError, ZeroDivisionError, TypeError):
                return None
        return None

    def _format_comparables(self, comparables: list) -> list:
        out = []
        for comp in comparables:
            ppsm = None
            if comp.price and comp.square_meters:
                try:
                    ppsm = float(comp.price) / float(comp.square_meters)
                except (ValueError, ZeroDivisionError, TypeError):
                    pass

            out.append(
                {
                    "id": str(comp.id),
                    "external_id": comp.external_id,
                    "price": float(comp.price) if comp.price else None,
                    "square_meters": float(comp.square_meters) if comp.square_meters else None,
                    "price_per_sqm": ppsm,
                    "city": comp.city,
                    "district": comp.district,
                    "property_type": comp.property_type,
                    "score_total": comp.score_total,
                }
            )
        return out

    def get_data_gaps(self, listing_id: str) -> Optional[Dict[str, Any]]:
        from uuid import UUID

        try:
            uuid_id = UUID(listing_id) if isinstance(listing_id, str) else listing_id
        except ValueError:
            return None

        listing = self.db.query(Listing).filter(Listing.id == uuid_id).first()
        if not listing:
            return None

        gaps = []
        critical_fields = [
            ("price", listing.price, "Critical for scoring"),
            ("square_meters", listing.square_meters, "Critical for scoring"),
            ("city", listing.city, "Required for comparables"),
            ("property_type", listing.property_type, "Required for comparables"),
        ]

        recommended_fields = [
            ("contract_type", listing.contract_type, "Affects liquidity scoring"),
            ("land_status", listing.land_status, "Affects project scoring"),
            ("year_built", listing.year_built, "Affects condition estimation"),
            ("enrichment_data", listing.enrichment_data, "Improves all scores"),
        ]

        for field, value, reason in critical_fields:
            if value is None:
                gaps.append({"severity": "critical", "field": field, "reason": reason})

        for field, value, reason in recommended_fields:
            if value is None:
                gaps.append({"severity": "recommended", "field": field, "reason": reason})

        return {
            "listing_id": str(listing.id),
            "total_gaps": len(gaps),
            "critical_count": sum(1 for g in gaps if g["severity"] == "critical"),
            "gaps": gaps,
            "confidence_impact": "high" if any(g["severity"] == "critical" for g in gaps) else "medium",
        }
