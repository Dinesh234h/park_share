"""Add composite indexes for discovery, booking lists, ratings and hold expiry.

Revision ID: 0003_query_indexes
Revises: 0002_postgres_reservations
"""
from alembic import op

revision = "0003_query_indexes"
down_revision = "0002_postgres_reservations"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_spaces_search_bounds", "spaces", ["status", "vehicle", "lat", "lon"]),
    ("ix_bookings_status_expires", "bookings", ["status", "expires"]),
    ("ix_bookings_driver_created", "bookings", ["driver_id", "created_at", "id"]),
    ("ix_bookings_created_id", "bookings", ["created_at", "id"]),
    ("ix_bookings_space_rating", "bookings", ["space_id", "rating"]),
)


def upgrade():
    for name, table, columns in INDEXES:
        op.create_index(name, table, columns)


def downgrade():
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
