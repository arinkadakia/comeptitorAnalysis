"""add enabled_stages to research_jobs and comprehensive to report_type enum

Revision ID: 001
Revises:
Create Date: 2026-03-19

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add enabled_stages column to research_jobs
    op.add_column(
        'research_jobs',
        sa.Column('enabled_stages', sa.JSON(), nullable=True)
    )

    # Add 'COMPREHENSIVE' to the report_type enum
    # SQLAlchemy uses member names (uppercase) for native PostgreSQL enums
    op.execute("ALTER TYPE report_type ADD VALUE IF NOT EXISTS 'COMPREHENSIVE'")


def downgrade() -> None:
    # Remove enabled_stages column
    op.drop_column('research_jobs', 'enabled_stages')

    # Note: PostgreSQL does not support removing enum values directly.
    # To downgrade the enum, you would need to recreate the type.
    # Skipping for now — run a manual migration if needed.
