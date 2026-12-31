"""Maintain the PostgreSQL overlap exclusion and active-bay constraint.

Revision ID: 0002_postgres_reservations
Revises: 0001_initial_schema
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_postgres_reservations"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    # Previous releases created these objects at startup. Adopt them if present.
    existing_constraint = bind.execute(sa.text("""
        SELECT pg_get_constraintdef(oid), convalidated
        FROM pg_constraint
        WHERE conname = 'parkshare_no_overlap' AND conrelid = 'bookings'::regclass
    """)).first()
    if existing_constraint is None:
        op.execute("""
            ALTER TABLE bookings ADD CONSTRAINT parkshare_no_overlap
            EXCLUDE USING gist (space_id WITH =, tstzrange(start, "end", '[)') WITH &&)
            WHERE (status IN ('HELD','CONFIRMED','ACTIVE'))
        """)
    else:
        definition, validated = existing_constraint
        # Verify the canonical PostgreSQL definition of the old constraint before
        # recording the migration. Unknown definitions require manual review.
        expected = (
            "EXCLUDE USING gist (space_id WITH =, tstzrange(start, \"end\", '[)'::text) WITH &&) "
            "WHERE (((status)::text = ANY ((ARRAY['HELD'::character varying, "
            "'CONFIRMED'::character varying, 'ACTIVE'::character varying])::text[])))"
        )
        if definition != expected or not validated:
            raise RuntimeError("Existing parkshare_no_overlap constraint differs from the expected definition.")
    existing_index = bind.execute(sa.text("""
        SELECT i.indisunique, i.indisvalid, pg_get_indexdef(i.indexrelid),
               pg_get_expr(i.indpred, i.indrelid)
        FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
        WHERE i.indrelid = 'bookings'::regclass AND c.relname = 'parkshare_one_active_bay'
    """)).first()
    if existing_index is None:
        op.execute("""
            CREATE UNIQUE INDEX parkshare_one_active_bay ON bookings(space_id)
            WHERE status = 'ACTIVE'
        """)
    else:
        unique, valid, definition, predicate = existing_index
        if (not unique or not valid or "USING btree (space_id) WHERE " not in definition
                or predicate != "((status)::text = 'ACTIVE'::text)"):
            raise RuntimeError("Existing parkshare_one_active_bay index differs from the expected definition.")


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP INDEX parkshare_one_active_bay")
        op.execute("ALTER TABLE bookings DROP CONSTRAINT parkshare_no_overlap")
        # btree_gist may be shared by other tables. Leave the extension installed.
