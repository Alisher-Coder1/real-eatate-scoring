import pytest
from unittest.mock import MagicMock, patch
from sqlalchemy.orm import Session

from app.analytics.comparables import get_comparable_listings, calculate_price_statistics, find_price_outliers
from app.db.models.listing import Listing


@pytest.fixture
def mock_db():
    return MagicMock(spec=Session)


@pytest.fixture
def sample_listings():
    listings = []
    for i in range(5):
        listing = MagicMock(spec=Listing)
        listing.id = f"uuid-{i}"
        listing.price = 100000 + (i * 10000)
        listing.square_meters = 100.0
        listing.city = "Dubai"
        listing.property_type = "apartment"
        listing.created_at = MagicMock()
        listings.append(listing)
    return listings


class TestGetComparableListings:
    def test_basic_filtering(self, mock_db, sample_listings):
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value.all.return_value = sample_listings[:3]

        result = get_comparable_listings(mock_db, city="Dubai", property_type="apartment")

        assert len(result) == 3
        mock_db.query.assert_called_once_with(Listing)

    def test_size_filtering(self, mock_db):
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value.all.return_value = []

        get_comparable_listings(mock_db, city="Dubai", square_meters=100.0, radius_percent=0.2)
        assert mock_query.filter.called

    def test_exclude_id(self, mock_db, sample_listings):
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value.all.return_value = sample_listings

        _ = get_comparable_listings(mock_db, city="Dubai", exclude_id="uuid-1")
        assert mock_query.filter.called


class TestCalculatePriceStatistics:
    def test_empty_list(self):
        result = calculate_price_statistics([])
        assert result["count"] == 0
        assert result["avg_price_per_sqm"] is None

    def test_basic_calculation(self):
        listings = []
        for price, size in [(100000, 100), (120000, 100), (90000, 90)]:
            l = MagicMock(); l.price = price; l.square_meters = size
            listings.append(l)

        result = calculate_price_statistics(listings)
        assert result["count"] == 3
        assert result["avg_price_per_sqm"] == 1000.0
        assert result["min_price_per_sqm"] == 1000.0
        assert result["max_price_per_sqm"] == 1200.0

    def test_missing_data_handling(self):
        listings = []
        l1 = MagicMock(); l1.price = 100000; l1.square_meters = 100
        l2 = MagicMock(); l2.price = None; l2.square_meters = 100
        l3 = MagicMock(); l3.price = 100000; l3.square_meters = None
        listings.extend([l1, l2, l3])

        result = calculate_price_statistics(listings)
        assert result["count"] == 1
        assert result["avg_price_per_sqm"] == 1000.0


class TestFindPriceOutliers:
    def test_no_outliers(self, mock_db):
        with patch("app.analytics.comparables.get_comparable_listings") as mock_get:
            listings = []
            for i in range(10):
                l = MagicMock(); l.price = 100000 + (i * 1000); l.square_meters = 100
                listings.append(l)
            mock_get.return_value = listings

            result = find_price_outliers(mock_db, "Dubai", "apartment")
            assert len(result) == 0

    def test_finds_outliers(self, mock_db):
        with patch("app.analytics.comparables.get_comparable_listings") as mock_get:
            listings = []
            for _ in range(8):
                l = MagicMock(); l.price = 100000; l.square_meters = 100
                listings.append(l)

            outlier = MagicMock(); outlier.price = 500000; outlier.square_meters = 100
            listings.append(outlier)

            mock_get.return_value = listings

            result = find_price_outliers(mock_db, "Dubai", "apartment")
            assert len(result) == 1
            assert result[0]["direction"] == "high"
