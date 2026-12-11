# S3-SALES-043 空间单元 / 工位 / 租约 / 预留 数据模型与迁移

全部样例数据虚构，不含真实企业与个人信息。

## 目录

```
app/models.py          SQLAlchemy 2 模型：5 张表 + 统一审计列 mixin
app/db.py              连接串规范化（强制 psycopg2）与引擎工厂
alembic/               迁移（含 downgrade、btree_gist、EXCLUDE 约束、状态同步触发器）
alembic.ini            纯 ASCII（Alembic 用系统 locale 读此文件，中文会 UnicodeDecodeError）
scripts/seed.py        虚构样例数据：2 楼层 / 30 空间单元 / 210 工位
tests/                 11 条用例，按四条 AC 分组
tools/pgdev.py         本地 PG 起停（固定端口 55495，CREATE_NO_WINDOW 不弹窗）
tools/verify.py        逐条 AC 断言器：连真库跑迁移与样例数据，打印带实测值的 [PASS]/[FAIL]
tools/mutate.py        变异测试：7 处故意改坏，断言测试必须变红（临时副本，交付树只读）
tools/pii_scan.py      虚构性扫描：手机号 / 身份证 / 邮箱 / 客户名称关键词，打印 skipped 逐个说明
tools/make_zip.py      生成 SHA256SUMS 与 dist/ 交付 zip，自带条目数自洽检查
ACCEPTANCE.md          四条 AC 的四元组（原文 / 判定方式 / 复核命令 / 实际输出原文）
DATA_PROVENANCE.md     数据来源与保密说明、虚构性扫描读数
report/                Windows 与 Ubuntu 两侧的运行日志（不进 SHA256SUMS，见下）
```

## 一键复核

需要 PostgreSQL 16（含 `btree_gist` 扩展，随 contrib 一起发布）。若本机已有 PostgreSQL，
**不必**跑 `tools/pgdev.py`，直接把 `RENT_DB_URL` 指向它即可。
`tools/pgdev.py` 只是给没有现成实例的机器准备的，它按这个顺序找 `initdb`：
环境变量 `PG_BIN` → PATH → 常见安装位置（Windows 的 `pgserver` 内嵌包 / Linux 的 `/usr/lib/postgresql/*/bin`）。
找不到会直接打印三种解法，不会静默失败。
在 Debian/Ubuntu 上它会给 `postgres` 传 `-k <仓库内 _pgsock>`：这些发行版把默认 unix socket 目录设在
`/var/run/postgresql`，普通用户写不进去，不指定就会在建锁文件时 FATAL。

```bash
python tools/pgdev.py start
export RENT_DB_URL=postgresql://postgres@127.0.0.1:55495/postgres   # Windows 用 set
python -m alembic upgrade head
python tools/verify.py        # 12 条断言，应输出 SUMMARY 12/12 PASS
python -m pytest -v           # 11 passed
python tools/mutate.py        # 7 处变异全部被抓到才返回 0
python tools/pii_scan.py      # 应输出 hits=0
```

关于校验和：`report/` 下的日志由上面这些命令覆写，所以它们**不进** `SHA256SUMS`（列进去的话，买家跑一遍复核就会看到校验和不一致）。
`SHA256SUMS` 覆盖的是代码、测试、文档与配置；`tools/make_zip.py` 结束时自检「zip 条目数 == 校验和条数 + report 条目数 + 1」，不通过即非零退出。

## 运行

```bash
# 1) 起本地 PostgreSQL（或自备，改 RENT_DB_URL）
python tools/pgdev.py start

# 2) 设置连接串（只从环境变量读）
set RENT_DB_URL=postgresql://postgres@127.0.0.1:55495/postgres   # Windows
export RENT_DB_URL=postgresql://postgres@127.0.0.1:55495/postgres # Linux/macOS

# 3) 迁移 + 样例数据
python -m alembic upgrade head
python scripts/seed.py

# 4) 测试
python -m pytest -v
```

## 五张表的字段说明

### sales_space_units（空间单元）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id / org_id / site_id | UUID / varchar / varchar | 主键与审计列（所有业务表统一） |
| building | varchar(8) | 楼栋代号，如 A |
| floor | integer | 楼层，>= 1 |
| unit_no | varchar(16) | 单元号，如 301 |
| unit_type | varchar(24) | private_office / suite / fixed_desk_zone / flex_desk_zone |
| product_type | varchar(32) | 对应价格规则表的产品类型 |
| workstation_count | integer | 该单元工位数 |
| area_sqm | numeric(8,2) | 面积，> 0 |
| rentable | boolean | 装修中或自用时为 false |
| plan_x / plan_y / plan_w / plan_h | integer | 平面网格坐标与尺寸，用于房态图布局 |
| remark | text | 备注 |

唯一键：`(site_id, building, floor, unit_no)`。

### sales_workstations（工位）

| 字段 | 说明 |
| --- | --- |
| unit_id | 所属空间单元 |
| code | 工位编号，如 W-301-01 |
| rentable | 是否可租 |

唯一键：`(unit_id, code)`。

### sales_leases（租约）

| 字段 | 说明 |
| --- | --- |
| contract_id | 合同编号 |
| unit_id | 租赁的空间单元 |
| start_date / end_date | 租期，end >= start |
| status | active / terminated / expired |
| terminated_at / terminate_reason | 终止时间与原因 |

### sales_lease_workstations（租约 × 工位）

| 字段 | 说明 |
| --- | --- |
| lease_id / workstation_id | 关联租约与工位 |
| start_date / end_date | 该工位的占用区间 |
| status | 冗余自租约状态，供 EXCLUDE 只对 active 生效 |

唯一键：`(lease_id, workstation_id)`。

**核心约束 `ex_lw_no_overlap`**：

```sql
EXCLUDE USING gist (
    workstation_id WITH =,
    daterange(start_date, end_date, '[]') WITH &&
) WHERE (status = 'active')
```

含义：同一 `workstation_id` 下，`daterange(...,'[]')` 相交的两条记录若 `status` 都是 `active`，数据库直接拒绝插入。`'[]'` 表示含端点，所以「上一条 3-31 结束、下一条 3-31 开始」算重叠——这是租约业务里最容易被忽略的边界。

依赖 `btree_gist` 扩展（提供 uuid 的 gist `=` 操作符类），迁移里第一句就 `CREATE EXTENSION IF NOT EXISTS btree_gist`。

### sales_space_holds（预留）

| 字段 | 说明 |
| --- | --- |
| lead_id / quote_id | 线索与报价（quote 可空） |
| unit_id / workstation_ids | 预留的单元与工位列表 |
| held_by | 预留人 |
| expires_at | 过期时间 |
| status | active / released / converted / expired |
| release_reason | 释放原因 |

## 状态同步触发器

`sales_lease_workstations.status` 是冗余列。租约状态变更时由触发器 `trg_lease_status_sync` 自动同步到工位行，这样「租约终止 → 工位行变 terminated → EXCLUDE 不再约束它」这条链路自动成立，不需要应用层记得改两处。AC2 测的正是这条链路。

## 对接点

- 房态图的坐标与尺寸直接取 `plan_x/y/w/h`，前端按网格渲染，不另建表。
- 预留（holds）与租约（leases）是两条独立链路：预留不写 `sales_lease_workstations`，转成租约时由业务侧写入并释放预留（`status='converted'`）。
- 依赖其他工单的接口（价格规则表、合同）本单不含，用 `product_type` / `contract_id` 字符串占位，不做外键。
