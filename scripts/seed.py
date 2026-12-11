# -*- coding: utf-8 -*-
"""虚构样例数据：2 个楼层、30 个空间单元、不少于 200 个工位。
全部数据虚构，不含真实企业或个人。"""
import os, sys, uuid
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (ROOT,):
    if p not in sys.path:
        sys.path.insert(0, p)
from sqlalchemy import text
from app.db import make_engine

FLOORS = [3, 4]
UNITS_PER_FLOOR = 15
WS_PER_UNIT = 7          # 30 × 7 = 210 >= 200
UNIT_TYPES = ["private_office", "suite", "fixed_desk_zone", "flex_desk_zone"]
PRODUCTS = ["private_office", "suite", "fixed_desk", "flex_desk"]


def main():
    eng = make_engine()
    n_unit = n_ws = 0
    with eng.begin() as c:
        for fl in FLOORS:
            for i in range(1, UNITS_PER_FLOOR + 1):
                uid = str(uuid.uuid4())
                ut = UNIT_TYPES[(i - 1) % len(UNIT_TYPES)]
                c.execute(text("""
                    INSERT INTO sales_space_units
                    (id, org_id, site_id, building, floor, unit_no, unit_type,
                     product_type, workstation_count, area_sqm, rentable,
                     plan_x, plan_y, plan_w, plan_h, remark, created_by)
                    VALUES (:id,'org-demo','site-demo','A',:fl,:no,:ut,:pt,:wc,
                            :area,true,:px,:py,120,80,:rm,'seed')
                """), {"id": uid, "fl": fl, "no": "%d%02d" % (fl, i), "ut": ut,
                       "pt": PRODUCTS[(i - 1) % len(PRODUCTS)],
                       "wc": WS_PER_UNIT, "area": 30 + i * 2,
                       "px": (i - 1) * 130, "py": (fl - 3) * 100,
                       "rm": "虚构单元 %d 层-%02d" % (fl, i)})
                n_unit += 1
                for w in range(1, WS_PER_UNIT + 1):
                    c.execute(text("""
                        INSERT INTO sales_workstations
                        (id, org_id, site_id, unit_id, code, rentable, created_by)
                        VALUES (:id,'org-demo','site-demo',:uid,:code,true,'seed')
                    """), {"id": str(uuid.uuid4()), "uid": uid,
                           "code": "W-%d%02d-%02d" % (fl, i, w)})
                    n_ws += 1
    print("SEED units=%d workstations=%d floors=%d" % (n_unit, n_ws, len(FLOORS)))
    assert n_ws >= 200, "工位数 %d < 200" % n_ws
    return n_unit, n_ws


if __name__ == "__main__":
    main()
