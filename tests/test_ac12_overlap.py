# -*- coding: utf-8 -*-
"""AC1：同工位两条重叠 active 租约被数据库拒绝
   AC2：一条 terminated + 一条 active 重叠时允许插入"""
import uuid
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

CTX = {"org": "org-t", "site": "site-t", "by": "test"}


def _unit(c):
    uid = str(uuid.uuid4())
    c.execute(text("""INSERT INTO sales_space_units
        (id,org_id,site_id,building,floor,unit_no,unit_type,product_type,
         workstation_count,area_sqm,rentable,created_by)
        VALUES (:id,:org,:site,'T',9,:no,'suite','suite',1,40,true,:by)"""),
        dict(CTX, id=uid, no="T%04d" % (hash(uid) % 9999)))
    return uid


def _ws(c, uid):
    wid = str(uuid.uuid4())
    c.execute(text("""INSERT INTO sales_workstations
        (id,org_id,site_id,unit_id,code,rentable,created_by)
        VALUES (:id,:org,:site,:uid,:code,true,:by)"""),
        dict(CTX, id=wid, uid=uid, code="W-%s" % wid[:8]))
    return wid


def _lease(c, uid, status="active"):
    lid = str(uuid.uuid4())
    c.execute(text("""INSERT INTO sales_leases
        (id,org_id,site_id,contract_id,unit_id,start_date,end_date,status,created_by)
        VALUES (:id,:org,:site,:cid,:uid,'2026-01-01','2026-12-31',:st,:by)"""),
        dict(CTX, id=lid, cid="C-%s" % lid[:8], uid=uid, st=status))
    return lid


def _lw(c, lid, wid, status="active", s="2026-01-01", e="2026-12-31"):
    c.execute(text("""INSERT INTO sales_lease_workstations
        (id,org_id,site_id,lease_id,workstation_id,start_date,end_date,status,created_by)
        VALUES (:id,:org,:site,:lid,:wid,:s,:e,:st,:by)"""),
        dict(CTX, id=str(uuid.uuid4()), lid=lid, wid=wid, s=s, e=e, st=status))


def test_overlap_active_rejected(conn):
    uid = _unit(conn); wid = _ws(conn, uid)
    l1 = _lease(conn, uid); _lw(conn, l1, wid)
    l2 = _lease(conn, uid)
    with pytest.raises(IntegrityError) as ei:
        _lw(conn, l2, wid)
    msg = str(ei.value)
    assert "ex_lw_no_overlap" in msg or "conflicting key" in msg.lower() or "gist" in msg.lower(), msg[:300]


def test_overlap_after_terminate_allowed(conn):
    """AC2：因租约终止，其工位行状态变为 terminated，新 active 可插入"""
    uid = _unit(conn); wid = _ws(conn, uid)
    l1 = _lease(conn, uid, status="active"); _lw(conn, l1, wid, status="active")
    # 终止第一条：触发器把工位行同步成 terminated
    conn.execute(text("UPDATE sales_leases SET status='terminated', "
                      "terminated_at=now(), terminate_reason='客户退租' WHERE id=:i"),
                 {"i": l1})
    st = conn.execute(text("SELECT status FROM sales_lease_workstations WHERE lease_id=:i"),
                      {"i": l1}).scalar()
    assert st == "terminated", "触发器未同步状态：%s" % st
    # 插入第二条 active，时间完全重叠，应当允许
    l2 = _lease(conn, uid)
    _lw(conn, l2, wid)          # 不应抛错
    n = conn.execute(text("SELECT count(*) FROM sales_lease_workstations WHERE workstation_id=:w"),
                     {"w": wid}).scalar()
    assert n == 2, n


def test_non_overlapping_active_allowed(conn):
    uid = _unit(conn); wid = _ws(conn, uid)
    l1 = _lease(conn, uid); _lw(conn, l1, wid, s="2026-01-01", e="2026-03-31")
    l2 = _lease(conn, uid); _lw(conn, l2, wid, s="2026-04-01", e="2026-06-30")
    n = conn.execute(text("SELECT count(*) FROM sales_lease_workstations WHERE workstation_id=:w"),
                     {"w": wid}).scalar()
    assert n == 2, n


def test_same_day_boundary_overlaps(conn):
    """边界：daterange '[]' 含端点，同一天结束与开始必须算重叠"""
    uid = _unit(conn); wid = _ws(conn, uid)
    l1 = _lease(conn, uid); _lw(conn, l1, wid, s="2026-01-01", e="2026-03-31")
    l2 = _lease(conn, uid)
    with pytest.raises(IntegrityError):
        _lw(conn, l2, wid, s="2026-03-31", e="2026-06-30")


def test_different_workstation_not_blocked(conn):
    uid = _unit(conn); w1 = _ws(conn, uid); w2 = _ws(conn, uid)
    l1 = _lease(conn, uid); _lw(conn, l1, w1)
    l2 = _lease(conn, uid); _lw(conn, l2, w2)   # 不同工位，不应被拦
    assert conn.execute(text("SELECT count(*) FROM sales_lease_workstations")).scalar() >= 2
