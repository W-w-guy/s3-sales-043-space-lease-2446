# -*- coding: utf-8 -*-
"""space units / workstations / leases / lease_workstations / holds

Revision ID: 0001_space_units
Revises:
Create Date: 2026-12-08
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_space_units"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # btree_gist：EXCLUDE 约束里用 UUID 的 = 比较需要它
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "sales_space_units",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", sa.String(32), nullable=False, index=True),
        sa.Column("site_id", sa.String(32), nullable=False, index=True),
        sa.Column("building", sa.String(8), nullable=False),
        sa.Column("floor", sa.Integer, nullable=False),
        sa.Column("unit_no", sa.String(16), nullable=False),
        sa.Column("unit_type", sa.String(24), nullable=False),
        sa.Column("product_type", sa.String(32), nullable=False),
        sa.Column("workstation_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("area_sqm", sa.Numeric(8, 2), nullable=False),
        sa.Column("rentable", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("plan_x", sa.Integer), sa.Column("plan_y", sa.Integer),
        sa.Column("plan_w", sa.Integer), sa.Column("plan_h", sa.Integer),
        sa.Column("remark", sa.Text),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime),
        sa.UniqueConstraint("site_id", "building", "floor", "unit_no", name="uq_space_unit"),
        sa.CheckConstraint("unit_type IN ('private_office','suite','fixed_desk_zone','flex_desk_zone')",
                           name="ck_unit_type"),
        sa.CheckConstraint("floor >= 1", name="ck_floor_positive"),
        sa.CheckConstraint("area_sqm > 0", name="ck_area_positive"),
    )

    op.create_table(
        "sales_workstations",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", sa.String(32), nullable=False, index=True),
        sa.Column("site_id", sa.String(32), nullable=False, index=True),
        sa.Column("unit_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("sales_space_units.id"), nullable=False, index=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("rentable", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime),
        sa.UniqueConstraint("unit_id", "code", name="uq_workstation_code"),
    )

    op.create_table(
        "sales_leases",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", sa.String(32), nullable=False, index=True),
        sa.Column("site_id", sa.String(32), nullable=False, index=True),
        sa.Column("contract_id", sa.String(64), nullable=False, index=True),
        sa.Column("unit_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("sales_space_units.id"), nullable=False, index=True),
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("end_date", sa.Date, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("terminated_at", sa.DateTime),
        sa.Column("terminate_reason", sa.String(200)),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime),
        sa.CheckConstraint("status IN ('active','terminated','expired')", name="ck_lease_status"),
        sa.CheckConstraint("end_date >= start_date", name="ck_lease_dates"),
    )

    op.create_table(
        "sales_lease_workstations",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", sa.String(32), nullable=False, index=True),
        sa.Column("site_id", sa.String(32), nullable=False, index=True),
        sa.Column("lease_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("sales_leases.id"), nullable=False, index=True),
        sa.Column("workstation_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("sales_workstations.id"), nullable=False, index=True),
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("end_date", sa.Date, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime),
        sa.UniqueConstraint("lease_id", "workstation_id", name="uq_lease_ws"),
        sa.CheckConstraint("status IN ('active','terminated','expired')", name="ck_lw_status"),
        sa.CheckConstraint("end_date >= start_date", name="ck_lw_dates"),
    )

    # 工单点名的核心约束：同一工位不允许两条时间重叠的 active 租约
    op.execute("""
        ALTER TABLE sales_lease_workstations
        ADD CONSTRAINT ex_lw_no_overlap
        EXCLUDE USING gist (
            workstation_id WITH =,
            daterange(start_date, end_date, '[]') WITH &&
        ) WHERE (status = 'active')
    """)

    op.create_table(
        "sales_space_holds",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", sa.String(32), nullable=False, index=True),
        sa.Column("site_id", sa.String(32), nullable=False, index=True),
        sa.Column("lead_id", sa.String(64), nullable=False, index=True),
        sa.Column("quote_id", sa.String(64)),
        sa.Column("unit_id", postgresql.UUID(as_uuid=False),
                  sa.ForeignKey("sales_space_units.id"), nullable=False, index=True),
        sa.Column("workstation_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=False))),
        sa.Column("held_by", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("release_reason", sa.String(200)),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime),
        sa.CheckConstraint("status IN ('active','released','converted','expired')",
                           name="ck_hold_status"),
    )

    # 租约状态变更时把冗余状态同步到工位行，让 EXCLUDE 只对 active 生效
    op.execute("""
        CREATE OR REPLACE FUNCTION sync_lw_status() RETURNS trigger AS $$
        BEGIN
            UPDATE sales_lease_workstations
               SET status = NEW.status, updated_at = now()
             WHERE lease_id = NEW.id AND status IS DISTINCT FROM NEW.status;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_lease_status_sync
        AFTER UPDATE OF status ON sales_leases
        FOR EACH ROW EXECUTE FUNCTION sync_lw_status()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_lease_status_sync ON sales_leases")
    op.execute("DROP FUNCTION IF EXISTS sync_lw_status()")
    op.drop_table("sales_space_holds")
    op.execute("ALTER TABLE sales_lease_workstations DROP CONSTRAINT IF EXISTS ex_lw_no_overlap")
    op.drop_table("sales_lease_workstations")
    op.drop_table("sales_leases")
    op.drop_table("sales_workstations")
    op.drop_table("sales_space_units")
