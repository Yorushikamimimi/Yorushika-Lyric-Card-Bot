"""夜鹿制作空间核对。按需运行，只读，不建索引或清理文件。"""
import argparse
import hashlib
import math
import os
import shutil
import stat
import time
from collections import Counter
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent / "output"
GB = 10**9
MEDIA = set(".png .jpg .jpeg .webp .gif .mp4 .mov .mkv .wav .m4a .blend .cube .ttf .otf .svg".split())


def files(folder):
    """Skip links and avoid loading project files into memory."""
    with os.scandir(folder) as entries:
        for entry in entries:
            if entry.name in (".git", ".ssh", ".aws") or entry.is_symlink():
                continue
            if entry.is_dir(follow_symlinks=False):
                yield from files(entry.path)
            elif entry.is_file(follow_symlinks=False):
                yield entry.path, entry.stat(follow_symlinks=False)


def digest(path):
    result = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.digest()


def matches(folder, sample):
    info = sample.lstat()
    if not stat.S_ISREG(info.st_mode) or sample.suffix.lower() not in MEDIA or not info.st_size:
        raise ValueError("请输入非空的素材文件，不能是链接")
    target = digest(sample)
    for path, s in files(folder):
        if (s.st_size == info.st_size and not os.path.samestat(info, s)
                and Path(path).suffix.lower() in MEDIA and digest(path) == target):
            yield path


def measure(folder, since):
    total = week = 0
    recent = Counter()
    seen = set()
    cutoff = time.time() - 7 * 86400
    for path, s in files(folder):
        if s.st_nlink > 1:
            key = s.st_dev, s.st_ino
            if key in seen:
                continue
            seen.add(key)
        size = s.st_blocks * 512
        total += size
        born = getattr(s, "st_birthtime", s.st_mtime)
        if born >= cutoff:
            week += size
        if born >= since:
            recent[Path(path).relative_to(folder).parts[0]] += size
    return total, week, recent


def estimate(unit_mb, count, extra_mb, block):
    if count < 1 or not math.isfinite(unit_mb) or not math.isfinite(extra_mb) or unit_mb <= 0 or extra_mb < 0:
        raise ValueError("单件体积和数量须为正，额外占用不能为负")
    return math.ceil(unit_mb * 10**6 / block) * block * count + math.ceil(extra_mb * 10**6)


def main(argv=None, folder=OUTPUT):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    plan = modes.add_parser("plan", help="按偏大的样本估算本批额外峰值，单位为十进制 MB")
    plan.add_argument("--unit-mb", type=float, required=True, help="同时保留的单件或整套样本大小")
    plan.add_argument("--count", type=int, required=True, help="批量件数或套数")
    plan.add_argument("--extra-mb", type=float, required=True, help="并发临时帧、转码、回滚、复核副本和余量")
    report = modes.add_parser("report", help="看当前占用，提供开工基线可算净变化")
    report.add_argument("--since", nargs=2, type=int, metavar=("开工时间戳", "原占用字节"))
    modes.add_parser("reuse", help="仅按大小和 SHA-256 查找现有同内容素材").add_argument("sample", type=Path)
    args = parser.parse_args(argv)
    if folder.is_symlink() or not folder.is_dir():
        parser.error("output 须为现有本地目录")
    if args.mode == "reuse":
        found = list(matches(folder, args.sample))
        print("\n".join(found) or "未找到相同内容，仍须查资产索引及历史版本")
        return 0
    started = int(time.time())
    baseline = getattr(args, "since", None)
    if baseline and not (0 < baseline[0] <= started and baseline[1] >= 0):
        parser.error("请使用 plan 输出的时间戳和字节数")
    peak = 0
    if args.mode == "plan":
        peak = estimate(args.unit_mb, args.count, args.extra_mb, os.statvfs(folder).f_frsize)
    total, week, recent = measure(folder, baseline[0] if baseline else started - 7 * 86400)
    free = shutil.disk_usage(folder).free
    print(f"output 占盘 {total/GB:.3f} GB，近七天新增留存 {week/GB:.3f} GB，可用 {free/GB:.3f} GB")
    if peak:
        print(f"预计额外峰值 {peak/GB:.3f} GB，峰值后可用 {(free-peak)/GB:.3f} GB")
        print(f"结束或中断时运行 python3 -B space_budget.py report --since {started} {total}")
    if baseline:
        print(f"同期全目录净变化 {(total-baseline[1])/GB:+.3f} GB，新增留存 {sum(recent.values())/GB:.3f} GB")
    print("同期新增占用前三", [(name, round(n/10**6, 2)) for name, n in recent.most_common(3)], "MB")
    if week > 5*GB or peak > 2*GB or (baseline and max(total-baseline[1], sum(recent.values())) > 2*GB):
        print("提醒本人并检查分批、复用和临时文件。统计包含其他并行任务。")
    if peak and peak >= free:
        print("预计空间不足，停止批量，先缩小规模")
        return 2
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, OverflowError) as error:
        raise SystemExit(f"核对失败，不能视为已通过。{error}")
