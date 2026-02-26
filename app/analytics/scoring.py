from __future__ import annotations

import datetime
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.analytics.comparables import get_comparable_listings
from app.config import settings
from app.db.models.listing import Listing


class ScoringEngine:
    """Investment scoring engine — Steps 1–7."""

    def __init__(self, db: Session):
        self.db = db
        self.weights = {
            "developer": settings.SCORE_WEIGHT_DEVELOPER,
            "project": settings.SCORE_WEIGHT_PROJECT,
            "location": settings.SCORE_WEIGHT_LOCATION,
            "price": settings.SCORE_WEIGHT_PRICE,
            "liquidity": settings.SCORE_WEIGHT_LIQUIDITY,
        }

    def calculate_scores(self, listing: Listing) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        contradictions: List[Dict[str, Any]] = []

        scores["developer"] = self._calc_developer_score(listing, contradictions)
        scores["project"] = self._calc_project_score(listing, contradictions)
        scores["location"] = self._calc_location_score(listing, contradictions)
        scores["price"] = self._calc_price_score(listing, contradictions)
        scores["liquidity"] = self._calc_liquidity_score(listing, contradictions)

        self._detect_contradictions(listing, contradictions)

        total = sum(float(scores.get(k) or 0.0) * float(self.weights.get(k) or 0.0) for k in self.weights)

        for contr in contradictions:
            severity = contr.get("severity", "minor")
            if severity == "critical":
                total -= settings.CONTRADICTION_CRITICAL_PENALTY
            elif severity == "major":
                total -= settings.CONTRADICTION_MAJOR_PENALTY
            else:
                total -= settings.CONTRADICTION_MINOR_PENALTY

        total = max(0.0, min(100.0, total))
        scores["total"] = round(total, 2)

        recommendation = self._generate_recommendation(scores, contradictions)

        return {"scores": scores, "contradictions": contradictions, "recommendation": recommendation}

    def _calc_developer_score(self, listing: Listing, contradictions: List[Dict[str, Any]]) -> float:
        score = 50.0

        if listing.enrichment_data:
            dev = listing.enrichment_data.get("developer", {})
            rating = dev.get("rating")
            if rating is not None:
                try:
                    score = float(rating) * 10
                except Exception:
                    pass

            years = dev.get("years_in_business")
            if years is not None:
                try:
                    years_i = int(years)
                    if years_i > 10:
                        score += 10
                    elif years_i > 5:
                        score += 5
                    elif years_i < 2:
                        score -= 10
                        contradictions.append(
                            {
                                "field": "developer",
                                "issue": "new_developer",
                                "severity": "minor",
                                "message": f"Developer only {years_i} years in business",
                            }
                        )
                except Exception:
                    pass

            completed = dev.get("completed_projects")
            if completed is not None:
                try:
                    completed_i = int(completed)
                    if completed_i > 50:
                        score += 10
                    elif completed_i > 20:
                        score += 5
                    elif completed_i < 5:
                        score -= 5
                except Exception:
                    pass

            if listing.bank_accreditation:
                score += 10

        return max(0.0, min(100.0, score))

    def _calc_project_score(self, listing: Listing, contradictions: List[Dict[str, Any]]) -> float:
        score = 50.0

        if listing.enrichment_data:
            project = listing.enrichment_data.get("project", {})
            progress = project.get("construction_progress", 0)
            try:
                progress_f = float(progress)
            except Exception:
                progress_f = 0.0

            if progress_f >= 90:
                score += 15
            elif progress_f >= 50:
                score += 5
            elif progress_f < 20:
                score -= 10

            amenities = project.get("amenities", []) or []
            if isinstance(amenities, list):
                score += min(len(amenities) * 2, 10)

            if project.get("delayed"):
                score -= 20
                contradictions.append(
                    {
                        "field": "project",
                        "issue": "construction_delayed",
                        "severity": "major",
                        "message": "Project construction is delayed",
                    }
                )

            permits = project.get("permits_status", "unknown")
            if permits == "all_approved":
                score += 10
            elif permits == "partial":
                score -= 5
            elif permits == "missing":
                score -= 20
                contradictions.append(
                    {
                        "field": "project",
                        "issue": "missing_permits",
                        "severity": "critical",
                        "message": "Critical permits missing",
                    }
                )

        if listing.land_status:
            if listing.land_status == "freehold":
                score += 10
            elif listing.land_status == "leasehold":
                score -= 5

        return max(0.0, min(100.0, score))

    def _calc_location_score(self, listing: Listing, contradictions: List[Dict[str, Any]]) -> float:
        score = 50.0

        if not listing.city:
            contradictions.append(
                {"field": "location", "issue": "missing_city", "severity": "major", "message": "City information missing"}
            )
            return 20.0

        if listing.latitude and listing.longitude:
            score += 10

        if listing.enrichment_data:
            location = listing.enrichment_data.get("location", {})

            rating = location.get("district_rating")
            if rating is not None:
                try:
                    rating_f = float(rating)
                    score += (rating_f - 5) * 5
                except Exception:
                    pass

            infra = location.get("infrastructure", {}) or {}
            dist = infra.get("metro_distance_m")
            if dist is not None:
                try:
                    dist_f = float(dist)
                    if dist_f < 500:
                        score += 15
                    elif dist_f < 1000:
                        score += 10
                    elif dist_f > 2000:
                        score -= 5
                except Exception:
                    pass

            try:
                if float(infra.get("school_distance_m") or 9999) < 1000:
                    score += 5
            except Exception:
                pass

            try:
                if float(infra.get("shopping_distance_m") or 9999) < 500:
                    score += 5
            except Exception:
                pass

            crime = location.get("crime_index")
            if crime is not None:
                try:
                    crime_f = float(crime)
                    if crime_f > 70:
                        score -= 15
                        contradictions.append(
                            {
                                "field": "location",
                                "issue": "high_crime_area",
                                "severity": "major",
                                "message": f"High crime index: {crime_f}",
                            }
                        )
                    elif crime_f > 50:
                        score -= 5
                except Exception:
                    pass
                    return max(0.0, min(100.0, score))

    def _calc_price_score(self, listing: Listing, contradictions: List[Dict[str, Any]]) -> float:
        if not listing.price or not listing.square_meters:
            contradictions.append(
                {"field": "price", "issue": "missing_price_data", "severity": "critical", "message": "Price or square meters missing"}
            )
            return 30.0

        try:
            price_per_sqm = float(listing.price) / float(listing.square_meters)
        except (ValueError, ZeroDivisionError, TypeError):
            return 30.0

        comparables = get_comparable_listings(
            self.db,
            city=listing.city,
            property_type=listing.property_type,
            square_meters=float(listing.square_meters),
            exclude_id=listing.id,
            limit=10,
        )

        market_prices: List[float] = []
        for comp in comparables:
            if comp.price and comp.square_meters:
                try:
                    market_prices.append(float(comp.price) / float(comp.square_meters))
                except (ValueError, ZeroDivisionError, TypeError):
                    continue

        if not market_prices:
            return 50.0

        avg_market = sum(market_prices) / len(market_prices)
        if avg_market == 0:
            return 50.0

        ratio = price_per_sqm / avg_market

        if ratio <= 0.7:
            score = 95.0
        elif ratio <= 0.8:
            score = 85.0
        elif ratio <= 0.9:
            score = 75.0
        elif ratio <= 1.0:
            score = 65.0
        elif ratio <= 1.1:
            score = 50.0
        elif ratio <= 1.2:
            score = 35.0
        else:
            score = 20.0

        if listing.description:
            desc = listing.description.lower()
            if ("urgent sale" in desc or "must sell" in desc) and ratio > 1.0:
                contradictions.append(
                    {"field": "price", "issue": "urgent_sale_high_price", "severity": "major", "message": "Urgent sale mentioned but price above market"}
                )

        return score

    def _calc_liquidity_score(self, listing: Listing, contradictions: List[Dict[str, Any]]) -> float:
        score = 50.0

        liquid_types = ["apartment", "condo", "flat", "studio"]
        illiquid_types = ["land", "commercial", "industrial"]

        pt = (listing.property_type or "").lower()
        if any(t in pt for t in liquid_types):
            score += 15
        elif any(t in pt for t in illiquid_types):
            score -= 15

        if listing.price is not None:
            try:
                price_f = float(listing.price)
                if 50000 <= price_f <= 300000:
                    score += 15
                elif price_f > 1000000:
                    score -= 10
            except (ValueError, TypeError):
                pass

        if listing.contract_type:
            if listing.contract_type == "sale":
                score += 5
            elif listing.contract_type == "leasehold":
                score -= 5

        if listing.enrichment_data:
            dom = listing.enrichment_data.get("days_on_market")
            if dom is not None:
                try:
                    dom_i = int(dom)
                    if dom_i < 30:
                        score += 10
                    elif dom_i > 180:
                        score -= 15
                        contradictions.append(
                            {
                                "field": "liquidity",
                                "issue": "long_days_on_market",
                                "severity": "minor",
                                "message": f"Listed for {dom_i} days, possible liquidity issue",
                            }
                        )
                except Exception:
                    pass

        return max(0.0, min(100.0, score))


    def _detect_contradictions(self, listing: Listing, contradictions: List[Dict[str, Any]]) -> None:
        if listing.price and listing.square_meters:
            try:
                ppsm = float(listing.price) / float(listing.square_meters)
                if ppsm < 100:
                    contradictions.append(
                        {
                            "field": "price",
                            "issue": "suspiciously_low_price_per_sqm",
                            "severity": "critical",
                            "message": f"Price per sqm ${ppsm:.2f} is suspiciously low",
                        }
                    )
            except (ValueError, ZeroDivisionError, TypeError):
                pass

        if listing.year_built and listing.enrichment_data:
            try:
                age = datetime.datetime.now().year - int(listing.year_built)
                condition = float(listing.enrichment_data.get("condition_rating", 5))
                if age < 2 and condition < 7:
                    contradictions.append(
                        {
                            "field": "condition",
                            "issue": "new_but_poor_condition",
                            "severity": "major",
                            "message": f"Building is only {age} years old but condition rating is {condition}",
                        }
                    )
            except Exception:
                pass

        if listing.description and listing.city:
            desc = listing.description.lower()
            city_lower = listing.city.lower()
            common_cities = ["dubai", "istanbul", "bangkok", "phuket", "london", "paris"]
            for city in common_cities:
                if city in desc and city != city_lower:
                    contradictions.append(
                        {
                            "field": "location",
                            "issue": "location_mismatch",
                            "severity": "critical",
                            "message": f"Description mentions {city} but listing city is {listing.city}",
                        }
                    )
                    break

    def _generate_recommendation(self, scores: Dict[str, float], contradictions: List[Dict[str, Any]]) -> str:
        total = scores.get("total", 0)
        critical_count = sum(1 for c in contradictions if c.get("severity") == "critical")
        major_count = sum(1 for c in contradictions if c.get("severity") == "major")

        if critical_count > 0:
            return "AVOID"
        if major_count >= 2:
            return "AVOID"

        if total >= 80:
            return "BUY"
        if total >= 65:
            return "CONSIDER" if major_count > 0 else "BUY"
        if total >= 50:
            return "CONSIDER"
        if total >= 35:
            return "PASS"
        return "AVOID"

    def calculate_confidence(self, listing: Listing, scores_data: Dict[str, Any]) -> str:
        factors: List[float] = []

        required = [listing.price, listing.square_meters, listing.city, listing.property_type, listing.contract_type]
        completeness = sum(1 for f in required if f is not None) / len(required)
        factors.append(completeness * 0.4)

        if listing.enrichment_data:
            has_dev = "developer" in listing.enrichment_data
            has_project = "project" in listing.enrichment_data
            has_location = "location" in listing.enrichment_data
            enrichment_quality = (sum([has_dev, has_project, has_location]) / 3) if 3 else 0.0
            factors.append(0.3 * enrichment_quality)
        else:
            factors.append(0.0)

        comparables = get_comparable_listings(
            self.db,
            city=listing.city,
            property_type=listing.property_type,
            square_meters=float(listing.square_meters or 0),
            exclude_id=listing.id,
            limit=5,
        )
        if len(comparables) >= 5:
            factors.append(0.2)
        elif len(comparables) >= 3:
            factors.append(0.12)
        elif len(comparables) >= 1:
            factors.append(0.05)
        else:
            factors.append(0.0)

        contradiction_list = scores_data.get("contradictions", []) or []
        contradiction_penalty = len(contradiction_list) * 0.02
        factors.append(max(0.0, 0.1 - contradiction_penalty))

        confidence_score = sum(factors)

        # base confidence from thresholds
        if confidence_score >= settings.CONFIDENCE_HIGH_THRESHOLD:
            confidence = "high"
        elif confidence_score >= settings.CONFIDENCE_MEDIUM_THRESHOLD:
            confidence = "medium"
        else:
            confidence = "low"

        # ---- FIX (required by tests): contradictions must downgrade confidence ----
        severities = [
            c.get("severity")
            for c in contradiction_list
            if isinstance(c, dict) and c.get("severity") is not None
        ]
        has_critical = "critical" in severities
        has_any = len(severities) > 0

        if has_any:
            # at least downgrade one level
            if confidence == "high":
                confidence = "medium"
            elif confidence == "medium":
                confidence = "low"

        if has_critical and confidence == "medium":
            # critical contradictions should not allow medium
            confidence = "low"
        # ----------------------------------------------------------------------

        return confidence