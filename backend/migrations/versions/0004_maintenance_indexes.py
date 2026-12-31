"""Index overdue booking scans and idempotent overstay audit checks.

Revision ID: 0004_maintenance_indexes
Revises: 0003_query_indexes
"""
from alembic import op

revision = "0004_maintenance_indexes"
down_revision = "0003_query_indexes"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_bookings_status_start", "bookings", ["status", "start"]),
    ("ix_bookings_status_end", "bookings", ["status", "end"]),
    ("ix_audit_log_action_target", "audit_log", ["action", "target"]),
)


def upgrade():
    for name, table, columns in INDEXES:
        op.create_index(name, table, columns)


def downgrade():
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
