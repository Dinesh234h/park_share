"""Account inbox and durable delivery state."""
from alembic import op
import sqlalchemy as sa

revision = "0007_notifications"
down_revision = "0006_auth_sessions"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("booking_id", sa.String(36), sa.ForeignKey("bookings.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("title", sa.String(100), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("mail_state", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("booking_id", "kind", "user_id", name="uq_notification_event"),
    )
    op.create_index("ix_inbox_user_id", "notifications", ["user_id", "id"])
    op.create_index("ix_inbox_unread", "notifications", ["user_id", "read_at"])
    op.create_index("ix_inbox_delivery", "notifications", ["mail_state", "next_attempt"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM notifications LIMIT 1")):
        raise RuntimeError("Cannot downgrade with stored notifications.")
    op.drop_table("notifications")
