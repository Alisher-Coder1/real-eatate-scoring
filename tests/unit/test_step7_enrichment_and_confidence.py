"""Step 7 Test Suite: Enrichment Integration and Confidence Calculation"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone
from uuid import uuid4

from app.analytics.scoring import ScoringEngine
from app.services.score_cache_service import ScoreCacheService
from app.services.report_service import ReportService
from app.db.models.listing import Listing


@pytest.fixture
def mock_db():
    return MagicMock()


@pytest.fixture
def base_listing():
    listing = MagicMock(spec=Listing)
    listing.id = uuid4()
    listing.price = 150000
    listing.square_meters = 100
    listing.city = "Dubai"
    listing.property_type = "apartment"
    listing.contract_type = None
    listing.land_status = None
    listing.enrichment_data = None
    listing.bank_accreditation = False
    listing.year_built = None
    listing.scored_at = None
    listing.score_total = None
    return listing


@pytest.fixture
def enriched_listing():
    listing = MagicMock(spec=Listing)
    listing.id = uuid4()
    listing.price = 150000
    listing.square_meters = 100
    listing.city = "Dubai"
    listing.property_type = "apartment"
    listing.contract_type = "sale"
    listing.land_status = "freehold"
    listing.bank_accreditation = True
    listing.year_built = 2020

    listing.enrichment_data = {
        "developer": {"rating": 8.5, "years_in_business": 15, "completed_projects": 25},
        "project": {"construction_progress": 85, "amenities": ["pool", "gym", "parking"], "permits_status": "all_approved"},
        "location": {"district_rating": 8, "infrastructure": {"metro_distance_m": 400, "school_distance_m": 800}, "crime_index": 25},
    }

    listing.scored_at = datetime.now(timezone.utc)
    listing.score_total = 75.5
    return listing


class TestConfidenceCalculation:
    def test_high_confidence_with_full_data(self, mock_db, enriched_listing):
        engine = ScoringEngine(mock_db)
        with patch("app.analytics.scoring.get_comparable_listings") as mock_comp:
            mock_comp.return_value = [MagicMock() for _ in range(6)]
            scores_data = {"scores": {"total": 75}, "contradictions": []}
            confidence = engine.calculate_confidence(enriched_listing, scores_data)
            assert confidence == "high"

    def test_medium_confidence_with_partial_data(self, mock_db, base_listing):
        engine = ScoringEngine(mock_db)
        base_listing.enrichment_data = {"location": {"district_rating": 7}}

        with patch("app.analytics.scoring.get_comparable_listings") as mock_comp:
            mock_comp.return_value = [MagicMock() for _ in range(3)]
            scores_data = {"scores": {"total": 60}, "contradictions": []}
            confidence = engine.calculate_confidence(base_listing, scores_data)
            assert confidence == "medium"

    def test_low_confidence_with_minimal_data(self, mock_db, base_listing):
        engine = ScoringEngine(mock_db)
        with patch("app.analytics.scoring.get_comparable_listings") as mock_comp:
            mock_comp.return_value = []
            scores_data = {"scores": {"total": 50}, "contradictions": []}
            confidence = engine.calculate_confidence(base_listing, scores_data)
            assert confidence == "low"

    def test_confidence_penalty_for_contradictions(self, mock_db, enriched_listing):
        engine = ScoringEngine(mock_db)
        with patch("app.analytics.scoring.get_comparable_listings") as mock_comp:
            mock_comp.return_value = [MagicMock() for _ in range(6)]
            scores_data = {"scores": {"total": 70}, "contradictions": [{"severity": "major"}, {"severity": "major"}, {"severity": "critical"}]}
            confidence = engine.calculate_confidence(enriched_listing, scores_data)
            assert confidence in ["medium", "low"]


class TestEnrichmentIntegration:
    def test_enrichment_affects_developer_score(self, mock_db, enriched_listing):
        engine = ScoringEngine(mock_db)
        score = engine._calc_developer_score(enriched_listing, [])
        assert score > 70

    def test_missing_enrichment_reduces_scores(self, mock_db, base_listing):
        engine = ScoringEngine(mock_db)
        contradictions = []
        dev_score = engine._calc_developer_score(base_listing, contradictions)
        proj_score = engine._calc_project_score(base_listing, contradictions)
        assert 40 <= dev_score <= 60
        assert 40 <= proj_score <= 60


class TestCacheInvalidation:
    def test_invalidate_clears_all_scores(self, mock_db):
        listing = MagicMock()
        listing.id = uuid4()
        listing.score_developer = 80
        listing.score_project = 75
        listing.score_location = 70
        listing.score_price = 65
        listing.score_liquidity = 60
        listing.score_total = 70
        listing.scored_at = datetime.now(timezone.utc)
        listing.contradictions = []
        listing.recommendation = "BUY"

        mock_db.query.return_value.filter.return_value.first.return_value = listing

        service = ScoreCacheService(mock_db)
        result = service.invalidate_scores(str(listing.id))

        assert result is True
        assert listing.score_developer is None
        assert listing.score_total is None
        assert listing.scored_at is None
        assert listing.recommendation is None


class TestDataGapsDetection:
    def test_identifies_critical_gaps(self, mock_db):
        listing = MagicMock()
        listing.id = uuid4()
        listing.price = None
        listing.square_meters = None
        listing.city = "Dubai"
        listing.property_type = None
        listing.contract_type = None
        listing.enrichment_data = None

        mock_db.query.return_value.filter.return_value.first.return_value = listing

        gaps = ReportService(mock_db).get_data_gaps(str(listing.id))
        assert gaps["critical_count"] >= 2
        assert any(g["severity"] == "critical" for g in gaps["gaps"])

    def test_no_gaps_for_complete_data(self, mock_db, enriched_listing):
        mock_db.query.return_value.filter.return_value.first.return_value = enriched_listing

        gaps = ReportService(mock_db).get_data_gaps(str(enriched_listing.id))
        assert gaps["critical_count"] == 0


class TestEndToEndStep7:
    def test_full_workflow_cached_path(self, mock_db, enriched_listing):
        service = ScoreCacheService(mock_db)
        enriched_listing.scored_at = datetime.now(timezone.utc)
        enriched_listing.score_total = 75.0

        with patch.object(service, "_is_cache_valid", return_value=True):
            result, confidence, was_cached = service.get_cached(enriched_listing)
            assert was_cached is True
            assert "scores" in result
            assert confidence in ["high", "medium", "low"]

    def test_full_workflow_fresh_calculation(self, mock_db, enriched_listing):
        service = ScoreCacheService(mock_db)
        enriched_listing.scored_at = None

        with patch("app.analytics.scoring.get_comparable_listings") as mock_comp:
            mock_comp.return_value = [MagicMock() for _ in range(5)]
            result, confidence, was_cached = service.get_cached(enriched_listing)
            assert was_cached is False
            assert "scores" in result
            assert "contradictions" in result
            assert "recommendation" in result
            assert confidence in ["high", "medium", "low"]
