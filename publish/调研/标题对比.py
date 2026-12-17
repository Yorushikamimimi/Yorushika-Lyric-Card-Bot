#!/usr/bin/env python3
"""新标题帖 vs 旧标题帖：从发布台账读 d3 / d7 数据并分组打印。

运行：python3 publish/调研/标题对比.py [--since 2026-12-17] [--ledger 路径]

只用标准库，只读台账，只打印数字，不打印「涨了」「有效」之类的判断。

口径
- 只看 platform 为「小红书」「抖音」的行；按平台分开比。
- 分组：date >= --since 为「新标题」，之前为「旧标题」。date 按 YYYY-MM-DD 字符串比。
- 空值、NA、非数字一律当缺数据，不当 0；某项缺数据的帖不计入该项，打印该项有效 n。
- 每格给中位数。藏/赞、评/赞 = 逐帖算比值（赞 > 0 且藏或评有数据的帖）再取中位数。
- 某格有效 n < 3 时标「样本不足」，不给数。
- 同题材对照：按台账 note 把帖子分成三类，单独列行：
    实况 = note 含「实况」两字（苹果实况图／实况帖）
    静图 = note 不含「实况」，且含「<数字> 张」或「<数字> 组」（如「11 张图」「9 张 3:4」）
    未知 = 其余（note 为空，或两条都对不上）
  新、旧两个组各自拆出这三类的子行；旧标题·静图 就是「同题材对照」那一行。
"""
import argparse
import csv
import re
import statistics
import sys
from collections import OrderedDict

PLATFORMS = ["小红书", "抖音"]
MIN_N = 3
METRICS = [("views", "浏览"), ("likes", "赞"), ("saves", "藏"), ("comments", "评")]
WINDOWS = ["d3", "d7"]


def num(v):
    """数字返回 float；空值、NA、非数字返回 None（缺数据）。"""
    if v is None:
        return None
    s = v.strip().replace(",", "")
    if s == "" or s.upper() == "NA":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def kind(note):
    if "实况" in note:
        return "实况"
    if re.search(r"\d+\s*[张组]", note):
        return "静图"
    return "未知"


def fmt(x):
    return f"{x:.0f}" if abs(x - round(x)) < 1e-9 else f"{x:.1f}"


def cell(vals):
    """vals: 有效值列表。返回 '中位数(n=有效数)' 或 '样本不足(n=..)'。"""
    n = len(vals)
    if n < MIN_N:
        return f"样本不足(n={n})"
    return f"{fmt(statistics.median(vals))}(n={n})"


def ratio_cell(rows, win, top):
    vals = []
    for r in rows:
        likes = num(r[f"{win}_likes"])
        part = num(r[f"{win}_{top}"])
        if likes and likes > 0 and part is not None:
            vals.append(part / likes)
    n = len(vals)
    if n < MIN_N:
        return f"样本不足(n={n})"
    return f"{statistics.median(vals):.2f}(n={n})"


def line(label, rows, win):
    cells = [cell([v for v in (num(r[f"{win}_{m}"]) for r in rows) if v is not None]) for m, _ in METRICS]
    cells.append(ratio_cell(rows, win, "saves"))
    cells.append(ratio_cell(rows, win, "comments"))
    return f"  {label:<14} 帖数={len(rows):<3} " + "  ".join(
        f"{name}={c}" for name, c in zip([n for _, n in METRICS] + ["藏/赞", "评/赞"], cells)
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-12-17", help="date >= 此日期的帖算新标题（YYYY-MM-DD）")
    ap.add_argument("--ledger", default=None, help="台账路径，默认 publish/ledger.csv（相对本脚本）")
    a = ap.parse_args()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.since):
        sys.exit(f"--since 格式应为 YYYY-MM-DD，收到：{a.since}")
    path = a.ledger
    if path is None:
        import os
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ledger.csv")
    with open(path, encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["platform"] in PLATFORMS]

    print(f"台账：{path}")
    print(f"分界日：{a.since}（date >= 此日为新标题）；样本不足阈值：有效 n < {MIN_N}")
    for plat in PLATFORMS:
        pr = [r for r in rows if r["platform"] == plat]
        groups = OrderedDict()
        groups["新标题"] = [r for r in pr if r["date"] >= a.since]
        groups["旧标题"] = [r for r in pr if r["date"] < a.since]
        print(f"\n===== {plat} =====")
        for win in WINDOWS:
            print(f"[{win}]")
            for gname, grows in groups.items():
                print(line(gname, grows, win))
                for k in ("静图", "实况", "未知"):
                    sub = [r for r in grows if kind(r["note"]) == k]
                    tag = f"  └{gname}·{k}"
                    if k == "静图" and gname == "旧标题":
                        tag += "（同题材对照）"
                    print(line(tag.strip(), sub, win))
        for gname, grows in groups.items():
            ks = {k: sum(1 for r in grows if kind(r["note"]) == k) for k in ("静图", "实况", "未知")}
            print(f"{gname}类型分布：{ks}")


if __name__ == "__main__":
    main()
