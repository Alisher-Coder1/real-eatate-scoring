from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.sql import func

from app.db.base_class import Base


class Listing(Base):
    __tablename__ = "listings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_id = Column(String(255), unique=True, nullable=False, index=True)
    source = Column(String(50), nullable=False)

    title = Column(String(500))
    description = Column(Text)
    price = Column(Numeric(15, 2))
    currency = Column(String(3), default="USD")
    square_meters = Column(Numeric(10, 2))

    country = Column(String(100))
    city = Column(String(100))
    district = Column(String(100))
    address = Column(Text)
    latitude = Column(Numeric(10, 8))
    longitude = Column(Numeric(11, 8))

    property_type = Column(String(50))
    rooms = Column(Integer)
    floor = Column(Integer)
    total_floors = Column(Integer)
    year_built = Column(Integer)

    listing_url = Column(String(1000))
    image_urls = Column(JSONB)

    listing_date = Column(DateTime(timezone=True))
    raw_data = Column(JSONB)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Step 4
    contract_type = Column(String(50))
    land_status = Column(String(50))
    bank_accreditation = Column(Boolean, default=False)

    enrichment_data = Column(JSONB)
    enrichment_version = Column(String(20))
    enrichment_date = Column(DateTime(timezone=True))

    # Step 6
    score_developer = Column(Float)
    score_project = Column(Float)
    score_location = Column(Float)
    score_price = Column(Float)
    score_liquidity = Column(Float)
    score_total = Column(Float)
    scored_at = Column(DateTime(timezone=True))

    contradictions = Column(JSONB)
    recommendation = Column(String(20))

    def __repr__(self) -> str:
        return f"<Listing {self.external_id} ({self.source})>"
