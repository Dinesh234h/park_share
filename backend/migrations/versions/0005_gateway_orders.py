"""Persist Razorpay test orders and verified capture/review state.

Revision ID: 0005_gateway_orders
Revises: 0004_maintenance_indexes
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_gateway_orders"
down_revision = "0004_maintenance_indexes"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "gateway_orders",
        sa.Column("group_id", sa.String(36), primary_key=True),
        sa.Column("booking_id", sa.String(36), sa.ForeignKey("bookings.id"), nullable=False, unique=True),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("order_id", sa.String(80), nullable=True, unique=True),
        sa.Column("payment_id", sa.String(80), nullable=True, unique=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("reason", sa.String(160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0"),
        sa.CheckConstraint("currency = 'INR'"),
        sa.CheckConstraint("status IN ('CREATING','OPEN','CREATE_UNCERTAIN','CAPTURED','REVIEW_REQUIRED','REFUNDED_UNFULFILLED')"),
    )
    op.create_index("ix_gateway_orders_status_updated", "gateway_orders", ["status", "updated_at"])


def downgrade():
    # Do not silently discard provider IDs, reconciliation state or evidence.
    count = op.get_bind().scalar(sa.text("SELECT count(*) FROM gateway_orders"))
    if count:
        raise RuntimeError("Cannot downgrade while gateway order records exist.")
    op.drop_index("ix_gateway_orders_status_updated", table_name="gateway_orders")
    op.drop_table("gateway_orders")
