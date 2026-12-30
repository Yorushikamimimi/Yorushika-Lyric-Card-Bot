#!/usr/bin/env python3
"""夜鹿五场 Live 媒体检索、章节查询与统一 HLG->SDR 抽帧工具。

零外部依赖（仅使用 Python 标准库 + 本机 ffmpeg / ffprobe）。
只读访问本机 5 部 4K MKV 原片、统一 65 阶 3D LUT 及五场章节索引 TSV。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MOVIES_DIR = Path("/Users/yang/Movies/Bili23-Downloader/Yorushika_Live/视频 IINA")
CHAPTERS_TSV = REPO_ROOT / "docs" / "五场Live章节与旧实况索引.tsv"
LUT_PATH = REPO_ROOT / "output" / "song-wide-zense-v1" / "hlg-1000nit-65.cube"
LUT_SHA256 = "409915d818a2b4ddf07e25737c56cf1ac70399233290afecf6467b3be279ad78"

TOURS: tuple[dict[str, Any], ...] = (
    {
        "id": "2021-zense",
        "name_cn": "前世2021",
        "title": "ヨルシカ Live「前世」(2021)",
        "year": 2021,
        "code": "Z21",
        "mkv_name": "2021 前世 Zense LIVE.mkv",
        "refs_dir": "output/live-refs/zense2021",
        "aliases": ("2021-zense", "zense2021", "z21", "前世2021", "前世21", "2021"),
    },
    {
        "id": "2022-gekkou",
        "name_cn": "月光2022",
        "title": "ヨルシカ LIVE TOUR 2022「月光 再演」",
        "year": 2022,
        "code": "G22",
        "mkv_name": "2022 月光 LIVE.mkv",
        "refs_dir": "output/live-refs/gekkou2022",
        "aliases": ("2022-gekkou", "gekkou2022", "g22", "月光2022", "月光22", "2022"),
    },
    {
        "id": "2024-zense",
        "name_cn": "前世2024",
        "title": "ヨルシカ LIVE TOUR 2024「前世」（音乐纯享版）",
        "year": 2024,
        "code": "Z24",
        "mkv_name": "2024 前世 Zense LIVE（音乐纯享版）.mkv",
        "refs_dir": "output/live-refs/zense2024",
        "aliases": ("2024-zense", "zense2024", "z24", "前世2024", "前世24"),
    },
    {
        "id": "2024-tsukineko",
        "name_cn": "月猫2024",
        "title": "ヨルシカ LIVE 2024「月と猫のダンス」（音乐纯享版）",
        "year": 2024,
        "code": "T24",
        "mkv_name": "2024 月と猫のダンス LIVE（音乐纯享版）.mkv",
        "refs_dir": "output/live-refs/tsukineko2024",
        "aliases": (
            "2024-tsukineko",
            "tsukineko2024",
            "t24",
            "月猫2024",
            "月猫24",
            "月と猫のダンス",
            "月与猫之舞",
        ),
    },
    {
        "id": "2025-tousaku",
        "name_cn": "盗作2025",
        "title": "ヨルシカ LIVE TOUR 2025「盗作 再演」",
        "year": 2025,
        "code": "D25",
        "mkv_name": "2025 盗作 LIVE.mkv",
        "refs_dir": "output/live-refs/tousaku2025",
        "aliases": ("2025-tousaku", "tousaku2025", "d25", "盗作2025", "盗作25", "2025"),
    },
)

_ALIAS_INDEX: dict[str, dict[str, Any]] = {}
for _t in TOURS:
    for _a in _t["aliases"]:
        _ALIAS_INDEX[_a.lower()] = _t


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_tour(tour: str) -> dict[str, Any]:
    """将各种场次代号/中文名解析为规范场次定义。"""
    key = tour.strip().lower()
    if key in _ALIAS_INDEX:
        t = dict(_ALIAS_INDEX[key])
        t["mkv_path"] = str(MOVIES_DIR / t["mkv_name"])
        return t
    valid = ", ".join(f"{t['id']}({t['name_cn']})" for t in TOURS)
    raise KeyError(f"未知场次 '{tour}'，可选：{valid}")


def verify_lut(
    lut_path: Path = LUT_PATH, expected_sha256: str = LUT_SHA256
) -> dict[str, Any]:
    """核对统一 65 阶 HLG->SDR 3D LUT 存在性与 SHA-256。"""
    exists = lut_path.is_file()
    actual = sha256_file(lut_path) if exists else None
    size = lut_path.stat().st_size if exists else 0
    return {
        "path": str(lut_path),
        "exists": exists,
        "bytes": size,
        "sha256": actual,
        "expected_sha256": expected_sha256,
        "ok": bool(exists and actual == expected_sha256),
    }


def list_tours(check_files: bool = True) -> list[dict[str, Any]]:
    """列出五场 Live 信息及本机 MKV/参考帧目录状态。"""
    rows: list[dict[str, Any]] = []
    for t in TOURS:
        mkv = MOVIES_DIR / t["mkv_name"]
        refs = REPO_ROOT / t["refs_dir"]
        item: dict[str, Any] = {
            "id": t["id"],
            "name_cn": t["name_cn"],
            "code": t["code"],
            "year": t["year"],
            "title": t["title"],
            "mkv_path": str(mkv),
            "refs_dir": t["refs_dir"],
        }
        if check_files:
            exists = mkv.is_file()
            item["mkv_exists"] = exists
            item["mkv_size_gb"] = round(mkv.stat().st_size / (1024**3), 3) if exists else 0.0
            item["refs_exists"] = refs.is_dir()
        rows.append(item)
    return rows


def load_chapters(tsv_path: Path = CHAPTERS_TSV) -> list[dict[str, Any]]:
    """读取 docs/五场Live章节与旧实况索引.tsv。"""
    if not tsv_path.is_file():
        raise FileNotFoundError(f"缺少章节索引表: {tsv_path}")
    records: list[dict[str, Any]] = []
    with tsv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            tour_cn = (row.get("场次") or "").strip()
            if not tour_cn:
                continue
            tour_info = resolve_tour(tour_cn)
            other_raw = (row.get("同名章节所在其他场次") or "").strip()
            other_tours = (
                []
                if other_raw in ("", "—", "-")
                else [x.strip() for x in re.split(r"[、,，/]+", other_raw) if x.strip()]
            )
            records.append(
                {
                    "tour": tour_info["id"],
                    "tour_cn": tour_cn,
                    "chapter_id": (row.get("章号") or "").strip(),
                    "title": (row.get("原片章节名") or "").strip(),
                    "start": (row.get("起点") or "").strip(),
                    "end": (row.get("终点") or "").strip(),
                    "other_tours": other_tours,
                    "old_candidates_count": int((row.get("旧实况候选数") or "0").strip() or 0),
                    "old_candidates": (row.get("鹿231候选编号及原片起止") or "").strip(),
                    "old_rank": (row.get("鹿266旧精选排名") or "").strip(),
                    "note": (row.get("上轮未选原因（旧记录，未复判）") or "").strip(),
                }
            )
    return records


def get_chapters(tour: str) -> list[dict[str, Any]]:
    """按场次返回章节列表。"""
    t = resolve_tour(tour)
    return [c for c in load_chapters() if c["tour"] == t["id"]]


def _norm_text(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def find_song(keyword: str, exact: bool = False) -> list[dict[str, Any]]:
    """按歌名关键词检索在五场中的所有出现场次与精确起止时码。"""
    kw = _norm_text(keyword)
    if not kw:
        raise ValueError("关键词不能为空")
    hits: list[dict[str, Any]] = []
    for ch in load_chapters():
        if ch["chapter_id"] == "未分章":
            continue
        title_norm = _norm_text(ch["title"])
        matched = (title_norm == kw) if exact else (kw in title_norm)
        if matched:
            hits.append(ch)
    return hits


def build_song_matrix(min_tours: int = 2) -> list[dict[str, Any]]:
    """构建跨场同曲对照表（按原片章节名聚合，过滤未分章条目）。"""
    by_song: dict[str, list[dict[str, Any]]] = {}
    for ch in load_chapters():
        if ch["chapter_id"] == "未分章":
            continue
        by_song.setdefault(ch["title"], []).append(ch)

    tour_order = {t["id"]: idx for idx, t in enumerate(TOURS)}
    matrix: list[dict[str, Any]] = []
    for title, entries in by_song.items():
        unique_tours = sorted(
            {e["tour"] for e in entries}, key=lambda tid: tour_order.get(tid, 99)
        )
        if len(unique_tours) < min_tours:
            continue
        ordered_entries = sorted(
            entries, key=lambda e: (tour_order.get(e["tour"], 99), e["start"])
        )
        matrix.append(
            {
                "title": title,
                "tour_count": len(unique_tours),
                "tours": unique_tours,
                "tours_cn": [resolve_tour(tid)["name_cn"] for tid in unique_tours],
                "appearances": [
                    {
                        "tour": e["tour"],
                        "tour_cn": e["tour_cn"],
                        "chapter_id": e["chapter_id"],
                        "start": e["start"],
                        "end": e["end"],
                    }
                    for e in ordered_entries
                ],
            }
        )
    matrix.sort(key=lambda item: (-item["tour_count"], item["title"]))
    return matrix


def normalize_timestamp(ts: str | int | float) -> str:
    """校验并规范化时间码（支持 HH:MM:SS(.xxx)、MM:SS(.xxx) 或秒数）。"""
    if isinstance(ts, (int, float)):
        if ts < 0:
            raise ValueError(f"时间码不能为负: {ts}")
        total = float(ts)
        h = int(total // 3600)
        m = int((total % 3600) // 60)
        s = total - h * 3600 - m * 60
        return f"{h:02d}:{m:02d}:{s:06.3f}"
    raw = str(ts).strip()
    if re.fullmatch(r"\d+(?:\.\d+)?", raw):
        return normalize_timestamp(float(raw))
    m2 = re.fullmatch(r"(\d{1,2}):(\d{2}(?:\.\d+)?)", raw)
    if m2:
        mm, ss = int(m2.group(1)), float(m2.group(2))
        if ss >= 60:
            raise ValueError(f"非法秒数: {raw}")
        return f"00:{mm:02d}:{ss:06.3f}"
    m3 = re.fullmatch(r"(\d{1,2}):(\d{2}):(\d{2}(?:\.\d+)?)", raw)
    if m3:
        hh, mm, ss = int(m3.group(1)), int(m3.group(2)), float(m3.group(3))
        if mm >= 60 or ss >= 60:
            raise ValueError(f"非法分/秒数: {raw}")
        return f"{hh:02d}:{mm:02d}:{ss:06.3f}"
    raise ValueError(f"不支持的时间码格式: '{raw}'（请使用 HH:MM:SS.xx、MM:SS.xx 或秒数）")


def _escape_ffmpeg_filter_path(path: Path) -> str:
    s = str(path)
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def probe_image(path: Path) -> dict[str, Any]:
    """使用 ffprobe 获取导出图像的宽高、像素格式与字节数。"""
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,pix_fmt,codec_name",
            "-of",
            "json",
            str(path),
        ],
        text=True,
    )
    data = json.loads(out)
    stream = (data.get("streams") or [{}])[0]
    return {
        "width": int(stream.get("width", 0)),
        "height": int(stream.get("height", 0)),
        "pix_fmt": stream.get("pix_fmt"),
        "codec_name": stream.get("codec_name"),
        "bytes": path.stat().st_size,
    }


def extract_frame(
    tour: str,
    timestamp: str | int | float,
    out_path: str | Path,
    width: int | None = None,
    verify_lut_hash: bool = True,
    jpeg_quality: int = 2,
    overwrite: bool = True,
) -> dict[str, Any]:
    """使用统一 65 阶 3D LUT 从原片抽取 HLG->SDR 准确校色帧（支持 PNG/JPG）。"""
    tour_info = resolve_tour(tour)
    mkv = Path(tour_info["mkv_path"])
    if not mkv.is_file():
        raise FileNotFoundError(f"未找到本机 MKV 原片: {mkv}")

    lut_check = verify_lut()
    if verify_lut_hash and not lut_check["ok"]:
        raise RuntimeError(
            f"统一 LUT 核验失败: path={lut_check['path']} "
            f"actual={lut_check['sha256']} expected={lut_check['expected_sha256']}"
        )
    if not lut_check["exists"]:
        raise FileNotFoundError(f"缺少统一 LUT 文件: {LUT_PATH}")

    ts_norm = normalize_timestamp(timestamp)
    out = Path(out_path)
    suffix = out.suffix.lower()
    if suffix not in (".png", ".jpg", ".jpeg"):
        raise ValueError(f"仅支持 PNG / JPG 输出，收到: {out.suffix or '(无后缀)'}")
    if out.exists() and not overwrite:
        raise FileExistsError(f"目标文件已存在且未允许覆盖: {out}")
    if width is not None and width <= 0:
        raise ValueError(f"width 须为正整数，收到: {width}")

    out.parent.mkdir(parents=True, exist_ok=True)
    escaped_lut = _escape_ffmpeg_filter_path(LUT_PATH)

    if width:
        scale_part = (
            f"scale={width}:-2:flags=lanczos:in_color_matrix=bt2020:in_range=tv:out_range=pc"
        )
    else:
        scale_part = "scale=in_color_matrix=bt2020:in_range=tv:out_range=pc"

    if suffix == ".png":
        vf = (
            f"{scale_part},"
            f"format=gbrpf32le,lut3d=file='{escaped_lut}':interp=tetrahedral,"
            "format=rgb24,setparams=range=full:color_primaries=bt709:"
            "color_trc=iec61966-2-1:colorspace=gbr"
        )
        extra_args: list[str] = []
    else:
        vf = (
            f"{scale_part},"
            f"format=gbrpf32le,lut3d=file='{escaped_lut}':interp=tetrahedral,"
            "format=yuvj420p,setparams=range=full:color_primaries=bt709:"
            "color_trc=iec61966-2-1:colorspace=bt709"
        )
        extra_args = ["-q:v", str(jpeg_quality)]

    def _run_ffmpeg(use_hwaccel: bool) -> subprocess.CompletedProcess[str]:
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y" if overwrite else "-n"]
        if use_hwaccel:
            cmd += ["-hwaccel", "videotoolbox"]
        cmd += [
            "-threads",
            "3",
            "-ss",
            ts_norm,
            "-i",
            str(mkv),
            "-an",
            "-sn",
            "-frames:v",
            "1",
            "-vf",
            vf,
            *extra_args,
            str(out),
        ]
        return subprocess.run(cmd, capture_output=True, text=True)

    proc = _run_ffmpeg(use_hwaccel=True)
    used_hwaccel = True
    if proc.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
        proc = _run_ffmpeg(use_hwaccel=False)
        used_hwaccel = False
        if proc.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
            raise RuntimeError(
                f"ffmpeg 抽帧失败 (rc={proc.returncode}): {proc.stderr.strip()}"
            )

    meta = probe_image(out)
    return {
        "tour": tour_info["id"],
        "tour_cn": tour_info["name_cn"],
        "mkv": str(mkv),
        "time": ts_norm,
        "out": str(out.resolve()),
        "width": meta["width"],
        "height": meta["height"],
        "pix_fmt": meta["pix_fmt"],
        "bytes": meta["bytes"],
        "lut_path": str(LUT_PATH),
        "lut_sha256": lut_check["sha256"],
        "hwaccel": "videotoolbox" if used_hwaccel else "software",
    }


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="夜鹿五场 Live 媒体检索、章节查询与统一 HLG->SDR 抽帧工具"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list-tours", help="列出 5 场 Live 原片与参考帧目录状态")
    p_list.add_argument("--json", action="store_true", help="输出 JSON")

    p_lut = sub.add_parser("verify-lut", help="核对统一 65 阶 HLG->SDR LUT 路径与 SHA-256")
    p_lut.add_argument("--json", action="store_true", help="输出 JSON")

    p_ch = sub.add_parser("chapters", help="列出指定场次全部章节起止时码")
    p_ch.add_argument("tour", help="场次（如 2024-zense / 前世2024 / Z24）")
    p_ch.add_argument("--json", action="store_true", help="输出 JSON")

    p_find = sub.add_parser("find-song", help="按关键词查找某曲在五场的所有出现场次与时码")
    p_find.add_argument("keyword", help="歌曲关键词（如 春泥棒 / 雨とカプチーノ）")
    p_find.add_argument("--exact", action="store_true", help="精确匹配原片章节名")
    p_find.add_argument("--json", action="store_true", help="输出 JSON")

    p_ext = sub.add_parser("extract", help="用统一 65 阶 LUT 执行 HLG->SDR 抽帧（PNG/JPG）")
    p_ext.add_argument("--tour", required=True, help="场次（如 2024-zense / 前世2024）")
    p_ext.add_argument("--time", required=True, help="时码（HH:MM:SS.xx / MM:SS.xx / 秒数）")
    p_ext.add_argument("--out", required=True, help="输出文件路径（.png / .jpg）")
    p_ext.add_argument("--width", type=int, default=None, help="可选等比缩放宽度（如 2560；省略则保留 4K 原尺寸）")
    p_ext.add_argument("--jpg-quality", type=int, default=2, help="JPG 质量参数 -q:v（默认 2，越小越清晰）")
    p_ext.add_argument("--json", action="store_true", help="输出 JSON")

    args = parser.parse_args(argv)

    if args.cmd == "list-tours":
        rows = list_tours(check_files=True)
        lut = verify_lut()
        if args.json:
            _print_json({"tours": rows, "lut": lut})
            return 0
        print(f"{'TOUR ID':<16} {'场次':<8} {'代号':<4} {'MKV':<5} {'大小(GB)':>8}  {'参考目录':<28}  原片路径")
        print("-" * 112)
        for r in rows:
            mark = "OK" if r["mkv_exists"] else "MISS"
            refs_mark = f"{r['refs_dir']}{'' if r['refs_exists'] else ' (无)'}"
            print(
                f"{r['id']:<16} {r['name_cn']:<8} {r['code']:<4} {mark:<5} "
                f"{r['mkv_size_gb']:>8.3f}  {refs_mark:<28}  {r['mkv_path']}"
            )
        print(
            f"\nLUT: {'OK' if lut['ok'] else 'FAIL'} | {lut['path']} | SHA-256: {lut['sha256']}"
        )
        return 0 if lut["ok"] and all(r["mkv_exists"] for r in rows) else 1

    if args.cmd == "verify-lut":
        lut = verify_lut()
        if args.json:
            _print_json(lut)
        else:
            status = "PASS" if lut["ok"] else "FAIL"
            print(f"[{status}] LUT: {lut['path']}")
            print(f"  expected: {lut['expected_sha256']}")
            print(f"  actual:   {lut['sha256']} ({lut['bytes']} bytes)")
        return 0 if lut["ok"] else 1

    if args.cmd == "chapters":
        rows = get_chapters(args.tour)
        if args.json:
            _print_json(rows)
            return 0
        t = resolve_tour(args.tour)
        print(f"=== {t['name_cn']} ({t['id']}) 共 {len(rows)} 章 ===")
        for r in rows:
            other = f" | 同曲:{'、'.join(r['other_tours'])}" if r["other_tours"] else ""
            print(f"  {r['chapter_id']:<6} {r['start']} -> {r['end']}  {r['title']}{other}")
        return 0

    if args.cmd == "find-song":
        hits = find_song(args.keyword, exact=args.exact)
        if args.json:
            _print_json(hits)
            return 0
        if not hits:
            print(f"未找到包含 '{args.keyword}' 的章节。")
            return 1
        print(f"共找到 {len(hits)} 条记录（关键词: {args.keyword}）：")
        for h in hits:
            print(
                f"  {h['tour']:<15} {h['tour_cn']:<6} {h['chapter_id']:<6} "
                f"{h['start']} -> {h['end']}  {h['title']}"
            )
        return 0

    if args.cmd == "extract":
        res = extract_frame(
            tour=args.tour,
            timestamp=args.time,
            out_path=args.out,
            width=args.width,
            jpeg_quality=args.jpg_quality,
        )
        if args.json:
            _print_json(res)
        else:
            print(
                f"[OK] {res['tour_cn']} @ {res['time']} -> {res['out']} "
                f"({res['width']}x{res['height']}, {res['bytes'] // 1024} KB, {res['hwaccel']})"
            )
        return 0

    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        raise SystemExit(1)
