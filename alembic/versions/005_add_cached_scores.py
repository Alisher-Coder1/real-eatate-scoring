"""Add cached scores and enrichment fields

Revision ID: 005
Revises: 004
Create Date: 2024-01-15 12:00:00.000000+00:00

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("listings", sa.Column("contract_type", sa.String(length=50), nullable=True))
    op.add_column("listings", sa.Column("land_status", sa.String(length=50), nullable=True))
    op.add_column("listings", sa.Column("bank_accreditation", sa.Boolean(), nullable=True))
    op.add_column("listings", sa.Column("enrichment_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("listings", sa.Column("enrichment_version", sa.String(length=20), nullable=True))
    op.add_column("listings", sa.Column("enrichment_date", sa.DateTime(timezone=True), nullable=True))

    op.add_column("listings", sa.Column("score_developer", sa.Float(), nullable=True))
    op.add_column("listings", sa.Column("score_project", sa.Float(), nullable=True))
    op.add_column("listings", sa.Column("score_location", sa.Float(), nullable=True))
    op.add_column("listings", sa.Column("score_price", sa.Float(), nullable=True))
    op.add_column("listings", sa.Column("score_liquidity", sa.Float(), nullable=True))
    op.add_column("listings", sa.Column("score_total", sa.Float(), nullable=True))
    op.add_column("listings", sa.Column("scored_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("listings", sa.Column("contradictions", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("listings", sa.Column("recommendation", sa.String(length=20), nullable=True))

    op.create_index("ix_listings_contract_type", "listings", ["contract_type"])
    op.create_index("ix_listings_land_status", "listings", ["land_status"])
    op.create_index("ix_listings_bank_accreditation", "listings", ["bank_accreditation"])
    op.create_index("ix_listings_scored_at", "listings", ["scored_at"])
    op.create_index("ix_listings_recommendation", "listings", ["recommendation"])


def downgrade():
    op.drop_index("ix_listings_recommendation", table_name="listings")
    op.drop_index("ix_listings_scored_at", table_name="listings")
    op.drop_index("ix_listings_bank_accreditation", table_name="listings")
    op.drop_index("ix_listings_land_status", table_name="listings")
    op.drop_index("ix_listings_contract_type", table_name="listings")

    op.drop_column("listings", "recommendation")
    op.drop_column("listings", "contradictions")
    op.drop_column("listings", "scored_at")
    op.drop_column("listings", "score_total")
    op.drop_column("listings", "score_liquidity")
    op.drop_column("listings", "score_price")
    op.drop_column("listings", "score_location")
    op.drop_column("listings", "score_project")
    op.drop_column("listings", "score_developer")
    op.drop_column("listings", "enrichment_date")
    op.drop_column("listings", "enrichment_version")
    op.drop_column("listings", "enrichment_data")
    op.drop_column("listings", "bank_accreditation")
    op.drop_column("listings", "land_status")
    op.drop_column("listings", "contract_type")
