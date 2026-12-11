# -*- coding: utf-8 -*-
"""S3-SALES-043 空间单元 / 工位 / 租约 / 预留 数据模型（SQLAlchemy 2）"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import (Boolean, CheckConstraint, Column, Date, DateTime,
                        ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, text)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

def _uuid():
    return str(uuid.uuid4())

def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditMixin:
    """业务表统一审计列（工单要求）"""
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    org_id = Column(String(32), nullable=False, index=True)
    site_id = Column(String(32), nullable=False, index=True)
    created_at = Column(DateTime, default=_now, nullable=False)
    created_by = Column(String(64), nullable=False)
    updated_at = Column(DateTime, default=_now, onupdate=_now, nullable=False)
    deleted_at = Column(DateTime, nullable=True)


UNIT_TYPES = ("private_office", "suite", "fixed_desk_zone", "flex_desk_zone")
LEASE_STATUS = ("active", "terminated", "expired")
HOLD_STATUS = ("active", "released", "converted", "expired")


class SpaceUnit(Base, AuditMixin):
    __tablename__ = "sales_space_units"
    building = Column(String(8), nullable=False)
    floor = Column(Integer, nullable=False)
    unit_no = Column(String(16), nullable=False)
    unit_type = Column(String(24), nullable=False)
    product_type = Column(String(32), nullable=False)
    workstation_count = Column(Integer, nullable=False, default=0)
    area_sqm = Column(Numeric(8, 2), nullable=False)
    rentable = Column(Boolean, nullable=False, default=True)
    plan_x = Column(Integer, nullable=True)
    plan_y = Column(Integer, nullable=True)
    plan_w = Column(Integer, nullable=True)
    plan_h = Column(Integer, nullable=True)
    remark = Column(Text, nullable=True)
    __table_args__ = (
        UniqueConstraint("site_id", "building", "floor", "unit_no",
                         name="uq_space_unit"),
        CheckConstraint("unit_type IN ('private_office','suite','fixed_desk_zone','flex_desk_zone')",
                        name="ck_unit_type"),
        CheckConstraint("floor >= 1", name="ck_floor_positive"),
        CheckConstraint("area_sqm > 0", name="ck_area_positive"),
    )


class Workstation(Base, AuditMixin):
    __tablename__ = "sales_workstations"
    unit_id = Column(UUID(as_uuid=False), ForeignKey("sales_space_units.id"), nullable=False, index=True)
    code = Column(String(32), nullable=False)
    rentable = Column(Boolean, nullable=False, default=True)
    __table_args__ = (
        UniqueConstraint("unit_id", "code", name="uq_workstation_code"),
    )


class Lease(Base, AuditMixin):
    __tablename__ = "sales_leases"
    contract_id = Column(String(64), nullable=False, index=True)
    unit_id = Column(UUID(as_uuid=False), ForeignKey("sales_space_units.id"), nullable=False, index=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(String(16), nullable=False, default="active")
    terminated_at = Column(DateTime, nullable=True)
    terminate_reason = Column(String(200), nullable=True)
    __table_args__ = (
        CheckConstraint("status IN ('active','terminated','expired')", name="ck_lease_status"),
        CheckConstraint("end_date >= start_date", name="ck_lease_dates"),
    )


class LeaseWorkstation(Base, AuditMixin):
    """租约 × 工位。带 status 冗余列，供 EXCLUDE 约束只约束 active"""
    __tablename__ = "sales_lease_workstations"
    lease_id = Column(UUID(as_uuid=False), ForeignKey("sales_leases.id"), nullable=False, index=True)
    workstation_id = Column(UUID(as_uuid=False), ForeignKey("sales_workstations.id"),
                            nullable=False, index=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(String(16), nullable=False, default="active")
    __table_args__ = (
        UniqueConstraint("lease_id", "workstation_id", name="uq_lease_ws"),
        CheckConstraint("status IN ('active','terminated','expired')", name="ck_lw_status"),
        CheckConstraint("end_date >= start_date", name="ck_lw_dates"),
    )


class SpaceHold(Base, AuditMixin):
    __tablename__ = "sales_space_holds"
    lead_id = Column(String(64), nullable=False, index=True)
    quote_id = Column(String(64), nullable=True)
    unit_id = Column(UUID(as_uuid=False), ForeignKey("sales_space_units.id"), nullable=False, index=True)
    workstation_ids = Column(ARRAY(UUID(as_uuid=False)), nullable=True)
    held_by = Column(String(64), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    status = Column(String(16), nullable=False, default="active")
    release_reason = Column(String(200), nullable=True)
    __table_args__ = (
        CheckConstraint("status IN ('active','released','converted','expired')", name="ck_hold_status"),
    )
