"""Freeze the original ParkShare schema and safely adopt matching legacy databases.

Revision ID: 0001_initial_schema
Revises: None
"""
import re

from alembic import op
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def baseline_metadata():
    # This is a frozen snapshot. Do not import the application's live ORM models.
    meta = sa.MetaData()
    roles = sa.Table('roles', meta,
        sa.Column('name', sa.String(length=20), nullable=False, primary_key=True),
    )
    users = sa.Table('users', meta,
        sa.Column('id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('email', sa.String(length=254), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('kyc_status', sa.String(length=20), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('consent_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('deletion_requested_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    sa.Index('ix_users_email', users.c['email'], unique=True)
    audit_log = sa.Table('audit_log', meta,
        sa.Column('id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('actor_id', sa.Integer(), nullable=True),
        sa.Column('action', sa.String(length=80), nullable=False),
        sa.Column('target', sa.String(length=120), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id']),
    )
    sa.Index('ix_audit_log_actor_id', audit_log.c['actor_id'], unique=False)
    configuration = sa.Table('configuration', meta,
        sa.Column('key', sa.String(length=80), nullable=False, primary_key=True),
        sa.Column('value', sa.JSON(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_by', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['updated_by'], ['users.id']),
    )
    guard_assignments = sa.Table('guard_assignments', meta,
        sa.Column('guard_id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('owner_id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('building', sa.String(length=80), nullable=False, primary_key=True),
        sa.ForeignKeyConstraint(['guard_id'], ['users.id']),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id']),
    )
    spaces = sa.Table('spaces', meta,
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('area', sa.String(length=80), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('building', sa.String(length=80), nullable=False),
        sa.Column('bay', sa.String(length=40), nullable=False),
        sa.Column('address', sa.String(length=200), nullable=False),
        sa.Column('lat', sa.Float(), nullable=False),
        sa.Column('lon', sa.Float(), nullable=False),
        sa.Column('vehicle', sa.String(length=20), nullable=False),
        sa.Column('covered', sa.Boolean(), nullable=False),
        sa.Column('rate', sa.Integer(), nullable=False),
        sa.Column('days', sa.JSON(), nullable=False),
        sa.Column('opens', sa.String(length=5), nullable=False),
        sa.Column('closes', sa.String(length=5), nullable=False),
        sa.Column('access', sa.String(length=120), nullable=False),
        sa.Column('evidence', sa.String(length=250), nullable=False),
        sa.Column('identity', sa.String(length=20), nullable=False),
        sa.Column('permission', sa.String(length=20), nullable=False),
        sa.Column('permission_expiry', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('reason', sa.String(length=250), nullable=False),
        sa.Column('blackouts', sa.JSON(), nullable=False),
        sa.CheckConstraint('rate > 0'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id']),
        sa.UniqueConstraint('owner_id', 'building', 'bay'),
    )
    sa.Index('ix_spaces_owner_id', spaces.c['owner_id'], unique=False)
    sa.Index('ix_spaces_status', spaces.c['status'], unique=False)
    user_roles = sa.Table('user_roles', meta,
        sa.Column('user_id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('role_id', sa.String(length=20), nullable=False, primary_key=True),
        sa.ForeignKeyConstraint(['role_id'], ['roles.name']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    )
    vehicles = sa.Table('vehicles', meta,
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('driver_id', sa.Integer(), nullable=False),
        sa.Column('label', sa.String(length=80), nullable=False),
        sa.Column('category', sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(['driver_id'], ['users.id']),
    )
    sa.Index('ix_vehicles_driver_id', vehicles.c['driver_id'], unique=False)
    bookings = sa.Table('bookings', meta,
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('group_id', sa.String(length=36), nullable=False),
        sa.Column('space_id', sa.String(length=36), nullable=False),
        sa.Column('driver_id', sa.Integer(), nullable=False),
        sa.Column('vehicle_id', sa.String(length=36), nullable=False),
        sa.Column('start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('payment', sa.String(length=20), nullable=False),
        sa.Column('rate', sa.Integer(), nullable=False),
        sa.Column('gross', sa.Integer(), nullable=False),
        sa.Column('commission', sa.Integer(), nullable=False),
        sa.Column('payout', sa.Integer(), nullable=False),
        sa.Column('policy', sa.JSON(), nullable=False),
        sa.Column('entry', sa.DateTime(timezone=True), nullable=True),
        sa.Column('exit', sa.DateTime(timezone=True), nullable=True),
        sa.Column('overstay', sa.Integer(), nullable=False),
        sa.Column('credential_version', sa.String(length=36), nullable=False),
        sa.Column('rating', sa.Integer(), nullable=True),
        sa.Column('review', sa.String(length=500), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('gross = commission + payout'),
        sa.CheckConstraint('start < "end"'),
        sa.ForeignKeyConstraint(['driver_id'], ['users.id']),
        sa.ForeignKeyConstraint(['space_id'], ['spaces.id']),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id']),
    )
    sa.Index('ix_bookings_driver_id', bookings.c['driver_id'], unique=False)
    sa.Index('ix_bookings_group_id', bookings.c['group_id'], unique=False)
    sa.Index('ix_bookings_space_id', bookings.c['space_id'], unique=False)
    sa.Index('ix_bookings_status', bookings.c['status'], unique=False)
    sa.Index('ix_reservation', bookings.c['space_id'], bookings.c['start'], bookings.c['end'], unique=False)
    disputes = sa.Table('disputes', meta,
        sa.Column('id', sa.String(length=36), nullable=False, primary_key=True),
        sa.Column('booking_id', sa.String(length=36), nullable=False),
        sa.Column('actor_id', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=500), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('resolution', sa.String(length=500), nullable=False),
        sa.ForeignKeyConstraint(['actor_id'], ['users.id']),
        sa.ForeignKeyConstraint(['booking_id'], ['bookings.id']),
    )
    sa.Index('ix_disputes_booking_id', disputes.c['booking_id'], unique=False)
    ledger = sa.Table('ledger', meta,
        sa.Column('id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('booking_id', sa.String(length=36), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('gross', sa.Integer(), nullable=False),
        sa.Column('commission', sa.Integer(), nullable=False),
        sa.Column('payout', sa.Integer(), nullable=False),
        sa.Column('time', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('gross = commission + payout'),
        sa.ForeignKeyConstraint(['booking_id'], ['bookings.id']),
        sa.UniqueConstraint('booking_id', 'kind'),
    )
    sa.Index('ix_ledger_booking_id', ledger.c['booking_id'], unique=False)
    return meta


def _include_object(obj, name, type_, reflected, compare_to):
    # Existing PostgreSQL installations may already have the revision 0002 index.
    return not (
        type_ == "index" and reflected and name == "parkshare_one_active_bay"
        and obj.table.name == "bookings"
    )


def _normalized_check(sql):
    # The old schema's three arithmetic/interval checks are reflected with
    # dialect-specific whitespace, quotes and parentheses.
    return re.sub(r'[\s"()]', '', str(sql)).lower()


def _verify_legacy_schema(connection, metadata):
    inspector = sa.inspect(connection)
    existing = set(inspector.get_table_names()) - {"alembic_version"}
    expected = set(metadata.tables)
    if existing != expected:
        raise RuntimeError(
            "Unversioned database does not match the ParkShare baseline. "
            f"Missing tables: {sorted(expected - existing)}; "
            f"unexpected tables: {sorted(existing - expected)}. "
            "Back up and repair the schema before migrating."
        )
    migration_context = MigrationContext.configure(
        connection, opts={"compare_type": True, "compare_server_default": True,
                          "include_object": _include_object}
    )
    # Alembic compares columns, types, nullability, foreign keys and indexes.
    differences = compare_metadata(migration_context, metadata)
    # Its autogenerate comparison does not cover all PKs and CHECK constraints.
    for table in metadata.sorted_tables:
        actual_pk = inspector.get_pk_constraint(table.name)["constrained_columns"]
        if list(actual_pk) != list(table.primary_key.columns.keys()):
            differences.append(("primary_key", table.name))
        actual_checks = {_normalized_check(c["sqltext"])
                         for c in inspector.get_check_constraints(table.name)}
        expected_checks = {_normalized_check(c.sqltext) for c in table.constraints
                           if isinstance(c, sa.CheckConstraint)}
        if actual_checks != expected_checks:
            differences.append(("check_constraints", table.name))
        actual_unique = {tuple(c["column_names"])
                         for c in inspector.get_unique_constraints(table.name)}
        expected_unique = {tuple(c.columns.keys()) for c in table.constraints
                           if isinstance(c, sa.UniqueConstraint)}
        if actual_unique != expected_unique:
            differences.append(("unique_constraints", table.name))
    if differences:
        raise RuntimeError(
            "Unversioned database schema differs from the ParkShare baseline. "
            "No legacy data was changed. Back up and review the schema differences: "
            + repr(differences)
        )


def upgrade():
    connection = op.get_bind()
    metadata = baseline_metadata()
    existing = set(sa.inspect(connection).get_table_names()) - {"alembic_version"}
    if existing:
        # Confirm this is the complete legacy schema before adopting it. Never
        # stamp partial or incompatible databases and never recreate their tables.
        _verify_legacy_schema(connection, metadata)
    else:
        # Table definitions are frozen in this revision, independent of future models.
        for table in metadata.sorted_tables:
            table.create(connection)


def downgrade():
    # Destructive by design; use only on disposable databases or after backup.
    connection = op.get_bind()
    for table in reversed(baseline_metadata().sorted_tables):
        table.drop(connection)
