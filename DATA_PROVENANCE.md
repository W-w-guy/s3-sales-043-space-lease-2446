# 数据来源与保密说明 · S3-SALES-043

## 1. 数据全部虚构，不落盘任何真实信息

本单交付的是数据模型、迁移、约束测试与样例数据脚本，随包不含任何数据文件。
所有样例行都由 scripts/seed.py 在买家自己的空库上现场生成，不进版本库、不进 zip。

## 2. 生成方式可复跑

生成脚本：scripts/seed.py
规模上限常量：FLOORS = [3, 4]、UNITS_PER_FLOOR = 15、WS_PER_UNIT = 7
产出规模：2 个楼层 × 15 单元 = 30 个空间单元；每单元 7 个工位 = 210 个工位（脚本内 assert n_ws >= 200）
编号规则：单元 unit_no = 楼层 + 两位序号（301..315、401..415）；工位 code = W-楼层两位序号-序号（W-301-01..W-301-07）
重跑命令：python tools/pgdev.py start && python -m alembic upgrade head && python scripts/seed.py
期望输出：SEED units=30 workstations=210 floors=2

主键 id 用 uuid4() 现场生成，每次运行不同。这一点是有意的：所有断言只看计数、编号规则与约束行为，
不依赖具体 id 值，所以换一台机器重跑结论一致，但 id 不会相同。需要逐字节复现的产物本单没有。

## 3. 虚构性扫描（可复核）

扫描脚本：tools/pii_scan.py
扫描规则：手机号（1[3-9] 开头的 11 位）、身份证（17 位 + 校验位）、邮箱、客户名称关键词
跳过名单（逐个打印，不静默跳过）：tools/pii_scan.py 自身（含正则字面量）、SHA256SUMS（纯十六进制哈希）、
report/ 目录（运行日志含本机路径，且日志本身随每次运行变化）、__pycache__ / .pytest_cache / _pgdata2446

本次运行读数：PII scanned=20 skipped=1 hits=0

注意：scanned 这个数字会随包内文本文件数量变化（本次 20 = 包内 21 个文本类文件减去被跳过的扫描器自身），
不作契约；判据是 hits=0。

## 4. 保密约定落实

工单要求「交付物中不出现客户名称」：pii_scan.py 的 client_name 规则直接扫描客户与平台名称关键词，
本次 hits=0，可自行复跑核验。README、ACCEPTANCE、迁移脚本、模型代码、日志中均未出现客户名称。
工单要求「本单信息仅用于完成本单」：交付件不含其它工单的内容，也不含平台侧信息（报价、投标记录等均不在包内）。
工单要求「只用虚构的测试数据」：见第 1、2 节。

## 5. 不经境外第三方 SDK

运行期依赖仅 sqlalchemy 2、psycopg2、alembic、pytest 与标准库，无任何向境外发送数据的第三方 SDK。
tools/pgdev.py 只拉起本机 127.0.0.1:55495 上的 PostgreSQL，不对外连接。

