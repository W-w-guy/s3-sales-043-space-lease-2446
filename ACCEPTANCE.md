# 验收证据 · S3-SALES-043 空间单元 / 工位 / 租约 / 预留 数据模型与迁移

全部样例数据虚构：单元号形如 301 / 401，工位编号形如 W-301-01，合同号形如 C-xxxxxxxx，
无任何真实企业或个人；交付物不含客户名称（见 DATA_PROVENANCE.md 的扫描读数）。

环境：Windows 侧 PostgreSQL 16.2（pgserver 内嵌，固定端口 55495）+ Python 3.11；
Ubuntu 24.04 侧 PostgreSQL 16.15 + Python 3.12.3，日志见 report/ubuntu_verify.log。

【验收证据（四元组）】

AC1 原文：同一工位插入两条时间重叠的 active 租约被数据库拒绝（测试用例）
判定方式：同一工位插入两条时间重叠的 active 租约——建 1 个单元 1 个工位，先插第一条 active 租约的工位行，再插第二条同工位、同为 2026-01-01~2026-12-31 的 active 工位行，断言 SQLAlchemy 抛 IntegrityError 且异常文本含 ex_lw_no_overlap；两条反向对照证明不是一律拒绝——不同工位各插一条必须成功、同工位前后不重叠的时段各插一条必须成功。
复核命令：python -m pytest tests/test_ac12_overlap.py -v
实际输出原文：
tests/test_ac12_overlap.py::test_overlap_active_rejected PASSED          [  9%]
tests/test_ac12_overlap.py::test_non_overlapping_active_allowed PASSED   [ 27%]
tests/test_ac12_overlap.py::test_different_workstation_not_blocked PASSED [ 45%]
============================= 11 passed in 18.07s =============================
[PASS] [AC1] V04 EXCLUDE 约束按 workstation_id 相等 + daterange 重叠 + 仅 active 生效 约束定义=EXCLUDE USING gist (workstation_id WITH =, daterange(start_date, end_date, '[]'::text) WITH &&) WHERE (((status)::text = 'active'::text))

AC2 原文：两条租约一条 terminated、一条 active 且时间重叠时允许插入（测试用例）
判定方式：两条租约一条 terminated、一条 active 且时间重叠时允许插入——第一条 active 租约把工位行置为 active 后，UPDATE sales_leases 把该租约改成 terminated，先断言触发器已把工位行同步成 terminated（不同步则说明状态没传导），再插第二条 active 且时段完全重叠的工位行必须成功，最后数该工位行数恰为 2。边界：daterange '[]' 含端点，前一条 end_date 与后一条 start_date 同为 2026-03-31 时仍必须判重叠并被拒绝。
复核命令：python -m pytest tests/test_ac12_overlap.py -v
实际输出原文：
tests/test_ac12_overlap.py::test_overlap_after_terminate_allowed PASSED  [ 18%]
tests/test_ac12_overlap.py::test_same_day_boundary_overlaps PASSED       [ 36%]
============================= 11 passed in 18.07s =============================
[PASS] [AC2] V05 租约状态变更会同步到工位行（触发器存在，否则 terminated 仍被拦） trg_lease_status_sync 数=1（须 1）

AC3 原文：样例数据脚本执行后工位数不少于 200（测试断言）
判定方式：样例数据脚本执行后工位数不少于 200——scripts/seed.py 建 2 层 × 15 单元 = 30 单元，每单元 7 工位 = 210，脚本自身 assert n_ws >= 200；测试另查 sales_workstations 实际行数、单元数与楼层组合数，并用「单元声明的 workstation_count 之和 == 实际工位行数」做反证，防止只灌够总数而与单元声明对不上。
复核命令：python -m pytest tests/test_ac3_seed.py -v
实际输出原文：
tests/test_ac3_seed.py::test_seed_gives_at_least_200_workstations PASSED [ 54%]
tests/test_ac3_seed.py::test_seed_idempotent_guard PASSED                [ 63%]
============================= 11 passed in 18.07s =============================
[PASS] [AC3] V06 样例数据脚本执行成功 seed.py rc=0
[PASS] [AC3] V07 工位数不少于 200（工单硬指标） sales_workstations 实测=210（阈值 >=200）
[PASS] [AC3] V08 空间单元恰 30 个、楼层组合恰 2 个（工单点名 2 楼层 30 单元） 单元=30（须 30）楼层组合=2（须 2）
[PASS] [AC3] V09 单元声明的 workstation_count 之和与实际工位数一致（反证：不是只灌够数就对不上） sum(workstation_count)=210 实际行数=210 max/单元=7

AC4 原文：alembic upgrade / downgrade 往返成功，alembic check 无漂移
判定方式：alembic upgrade / downgrade 往返成功，alembic check 无漂移——对全新库 upgrade head 后 downgrade base，断言 5 张 sales_* 业务表残留为 0；再 upgrade head，断言 5 张表全部重建且 alembic_version 回到 0001_space_units；最后跑 alembic check，断言无待生成迁移（模型与迁移一致）。测试用独立数据库，每条用例一个事务并回滚。
复核命令：python -m pytest tests/test_ac4_migration.py -v 与 python tools/verify.py
实际输出原文：
tests/test_ac4_migration.py::test_roundtrip_upgrade_downgrade_upgrade PASSED [ 72%]
tests/test_ac4_migration.py::test_alembic_version_at_head PASSED         [ 81%]
tests/test_ac4_migration.py::test_alembic_check_no_drift PASSED          [ 90%]
tests/test_ac4_migration.py::test_exclude_constraint_exists PASSED       [100%]
============================= 11 passed in 18.07s =============================
[PASS] [AC4] V10 downgrade 到 base 成功且 5 张业务表全被删除 downgrade rc=0 残留 sales_* 表=0（须 0）
[PASS] [AC4] V11 再 upgrade head 成功，5 张表重建、版本号回到 head upgrade rc=0 表数=5 alembic_version=0001_space_units
[PASS] [AC4] V12 alembic check 无漂移（模型与迁移一致） check rc=0 输出=INFO  [alembic.runtime.plugins] setting up autogenerate plugin alembic.autogenerate.comments

## 变异测试：改坏规则后测试必须变红

7 处故意改坏（EXCLUDE 失去 active 过滤 / 重叠判断改成严格包含 / 不建 btree_gist / 每单元工位 7 改 6 /
状态同步触发器失效 / downgrade 不删 holds 表 / 单元唯一键少了 unit_no），每处都在临时副本里做，交付树只读。

[CAUGHT] M1 EXCLUDE 失去 active 过滤（终止后仍被拦） -> 测试正确地变红了（2 条失败）
[CAUGHT] M2 重叠判断从相交改成严格包含 -> 测试正确地变红了（23 条失败）
[CAUGHT] M3 不建 btree_gist（EXCLUDE 应失败） -> 测试正确地变红了（23 条失败）
[CAUGHT] M4 每单元工位从 7 改成 6（总数不足 200） -> 测试正确地变红了（1 条失败）
[CAUGHT] M5 状态同步触发器失效（终止后工位行仍 active） -> 测试正确地变红了（23 条失败）
[CAUGHT] M6 downgrade 不删 holds 表（往返应失败） -> 测试正确地变红了（3 条失败）
[CAUGHT] M7 单元唯一键少了 unit_no（同层能插重号） -> 测试正确地变红了（3 条失败）

MUTATION SUMMARY: CAUGHT 7 / MISSED 0 / INVALID 0（共 7）

## 自检读数

Windows：SUMMARY 12/12 PASS / 11 passed in 18.07s / MUTATION SUMMARY: CAUGHT 7 / MISSED 0 / INVALID 0（共 7）
Ubuntu 24.04：11 passed in 11.37s，alembic check 输出 No new upgrade operations detected，SEED units=30 workstations=210 floors=2（见 report/ubuntu_verify.log）。

## 双平台复核

| 项 | Windows（PostgreSQL 16.2 / Python 3.11） | Ubuntu 24.04（PostgreSQL 16.15 / Python 3.12.3） |
| --- | --- | --- |
| `sha256sum -c SHA256SUMS` | 22/22 OK（全新解压目录） | 22/22 OK（全新 `git clone`） |
| `tools/verify.py` | SUMMARY 12/12 PASS | SUMMARY 12/12 PASS |
| `pytest` | 11 passed in 19.90s | 11 passed in 12.21s |
| `tools/mutate.py` | CAUGHT 7 / MISSED 0 / INVALID 0 | CAUGHT 7 / MISSED 0 / INVALID 0 |
| `tools/pii_scan.py` | scanned=20 skipped=5 hits=0 | scanned=20 skipped=7 hits=0 |

两侧日志：`report/verify_win.log`、`report/pytest_win.log`、`report/mutate_win.log`、`report/pii_win.log`、`report/ubuntu_verify.log`。

`scanned` 在两侧是同一个数（20）、`skipped` 不同（5 vs 7），原因是跳过的是缓存目录与本地 PG 数据目录，两侧文件数不同属正常；
判据是 `hits=0`，`scanned` 不作契约。

Ubuntu 日志由 commit `36f4210` 的全新 clone 产出。它之后的提交只新增本日志文件，交付代码未变，
可用 `git diff 36f4210..HEAD --stat` 核对只有 `report/ubuntu_verify.log` 一个文件。

### Ubuntu 侧暴露并已修复的一处真实缺陷

Debian/Ubuntu 的 PostgreSQL 编译时把默认 `unix_socket_directories` 设为 `/var/run/postgresql`，
普通用户写不进去，`tools/pgdev.py` 第一版在 Ubuntu 启动时直接
`FATAL: could not create lock file "/var/run/postgresql/.PGSQL.55495.lock": Permission denied`。
Windows 没有 unix socket 这个概念，所以同一份代码在 Windows 全绿、在 Ubuntu 起不来。
修法是仅在非 Windows 上传 `-k <仓库内 _pgsock>`（该目录已在 `.gitignore` 里）。修后两侧均 `PG started`。
