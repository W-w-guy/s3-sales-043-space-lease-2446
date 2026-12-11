# -*- coding: utf-8 -*-
"""生成 SHA256SUMS 与交付 zip。
规则（与 DATA_PROVENANCE.md 第 3 节一致）：
- 运行缓存与本地 PG 数据目录一律不进包；
- 以 _ 开头的临时/私有件不进包（__init__.py / __main__.py 例外）；
- report/ 进 zip 但不进 SHA256SUMS：日志每次运行都会重写，列进校验和会让买家跑一遍测试就 mismatch；
- SHA256SUMS 不列自身。
自洽判据：zip 条目数 == SUMS 条数 + report 条目数 + 1（只读校验和清单自身）。
"""
import hashlib, os, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DIST = os.path.join(ROOT, "dist")
ZIPNAME = "rent2446_s3-sales-043.zip"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import packcfg as P                      # noqa: E402
SKIP_DIRS = P.SKIP_DIRS                  # 排除清单唯一定义处，见 packcfg.py
SKIP_EXT = P.SKIP_EXT
KEEP_NAMES = P.KEEP_NAMES
SUMS_SKIP_DIRS = P.SUMS_SKIP_DIRS
SUMS_NAME = P.SUMS_NAME


def walk():
    out = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(P.TMP_PREFIX))
        for f in sorted(files):
            rel = os.path.relpath(os.path.join(root, f), ROOT).replace(os.sep, "/")
            if f in KEEP_NAMES:
                out.append(rel)
                continue
            if f.startswith(P.TMP_PREFIX):
                continue
            if os.path.splitext(f)[1].lower() in SKIP_EXT:
                continue
            if rel == SUMS_NAME:      # 清单自身由 main() 单独追加，避免 zip 里出现重复条目
                continue
            out.append(rel)
    return sorted(out)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    files = walk()
    sums = [r for r in files if r.split("/")[0] not in SUMS_SKIP_DIRS and r != SUMS_NAME]
    lines = ["%s  %s" % (sha256(os.path.join(ROOT, r)), r) for r in sums]
    open(os.path.join(ROOT, SUMS_NAME), "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    os.makedirs(DIST, exist_ok=True)
    zp = os.path.join(DIST, ZIPNAME)
    entries = 0
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for r in files + [SUMS_NAME]:
            zi = zipfile.ZipInfo(r, date_time=(2026, 12, 11, 0, 0, 0))
            zi.external_attr = 0o644 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(os.path.join(ROOT, r), "rb").read())
            entries += 1
    n_report = len([r for r in files if r.split("/")[0] in SUMS_SKIP_DIRS])
    print("FILES %d  SHA256SUMS %d  report %d  ZIP %d bytes  sha256 %s"
          % (len(files), len(lines), n_report, os.path.getsize(zp), sha256(zp)))
    ok = entries == len(lines) + n_report + 1
    print("SELFCHECK zip条目=%d 须 == SUMS %d + report %d + 1 = %d -> %s"
          % (entries, len(lines), n_report, len(lines) + n_report + 1, "OK" if ok else "MISMATCH"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
