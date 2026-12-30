#!/usr/bin/env python3
"""61702 验收台与 Vault 外派卡挂台防呆只读校验工具。

零外部依赖（仅用 Python 标准库；仅遇非常规图像格式时可选回退 ffprobe）。
用法：python3 -B tools/check_review_card.py <鹿号> [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VAULT_CARDS_DIR = Path(
    "/Users/yang/Vaults/Obsidian_repo/Vault/Personal_Archive/50-Workflow/外派卡"
)
REVIEW_JSON_PATH = REPO_ROOT / "output" / "publish-20261118" / "compare" / "review.json"
OUTPUT_ROOT = REPO_ROOT / "output"

REQUIRED_REVIEW_KEYS: tuple[str, ...] = (
    "id",
    "card",
    "status",
    "issued",
    "dir",
    "kind",
    "prefix",
    "title",
    "note",
)
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def parse_issued_ts(raw: str) -> float:
    """将 review.json 中多种 issued 时间格式解析为 Unix 时间戳（无时区时按本机时区）。"""
    s = raw.strip()
    local_tz = datetime.now().astimezone().tzinfo
    # 1. ISO-8601 (含 +0800 / +08:00 / Z)
    iso = s[:-1] + "+00:00" if s.endswith("Z") else s
    iso = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", iso)
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=local_tz)
        return dt.timestamp()
    except ValueError:
        pass
    # 2. 常见非 ISO 写法：YYYY-MM-DD HH:MM(:SS) 或 YYYY-MM-DD
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=local_tz)
            return dt.timestamp()
        except ValueError:
            continue
    raise ValueError(f"无法解析 issued 时间格式: '{raw}'")


def read_image_size(path: Path) -> tuple[int, int] | None:
    """零依赖读取 PNG / JPEG / GIF / WEBP 图像尺寸；失败时回退 ffprobe。"""
    try:
        with path.open("rb") as f:
            head = f.read(32)
            # PNG
            if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", head[16:24])
                return int(w), int(h)
            # GIF
            if len(head) >= 10 and head[:6] in (b"GIF87a", b"GIF89a"):
                w, h = struct.unpack("<HH", head[6:10])
                return int(w), int(h)
            # WEBP
            if len(head) >= 30 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                chunk = head[12:16]
                if chunk == b"VP8X" and len(head) >= 30:
                    w = 1 + int.from_bytes(head[24:27], "little")
                    h = 1 + int.from_bytes(head[27:30], "little")
                    return w, h
                if chunk == b"VP8 " and len(head) >= 30:
                    w, h = struct.unpack("<HH", head[26:30])
                    return w & 0x3FFF, h & 0x3FFF
                if chunk == b"VP8L" and len(head) >= 25:
                    b0, b1, b2, b3 = head[21:25]
                    w = 1 + (((b1 & 0x3F) << 8) | b0)
                    h = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
                    return w, h
            # JPEG
            if len(head) >= 2 and head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    byte = f.read(1)
                    if not byte:
                        break
                    if byte != b"\xff":
                        continue
                    marker = f.read(1)
                    while marker == b"\xff":
                        marker = f.read(1)
                    if not marker:
                        break
                    m = marker[0]
                    if m in (0xD8, 0xD9, 0x01) or (0xD0 <= m <= 0xD7):
                        continue
                    seg_len_bytes = f.read(2)
                    if len(seg_len_bytes) < 2:
                        break
                    seg_len = struct.unpack(">H", seg_len_bytes)[0]
                    if m in (
                        0xC0,
                        0xC1,
                        0xC2,
                        0xC3,
                        0xC5,
                        0xC6,
                        0xC7,
                        0xC9,
                        0xCA,
                        0xCB,
                        0xCD,
                        0xCE,
                        0xCF,
                    ):
                        sof = f.read(5)
                        if len(sof) == 5:
                            h, w = struct.unpack(">HH", sof[1:5])
                            return int(w), int(h)
                        break
                    f.seek(max(0, seg_len - 2), 1)
    except OSError:
        return None

    # 兜底 ffprobe
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "json",
                str(path),
            ],
            text=True,
        )
        s = (json.loads(out).get("streams") or [{}])[0]
        if s.get("width") and s.get("height"):
            return int(s["width"]), int(s["height"])
    except Exception:
        pass
    return None


def _fmt_ts(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def check_card(
    card_id: str,
    vault_dir: Path = VAULT_CARDS_DIR,
    review_json_path: Path = REVIEW_JSON_PATH,
    output_root: Path = OUTPUT_ROOT,
) -> dict[str, Any]:
    """只读执行四项挂台校验，返回结构化报告。"""
    cid = card_id.strip()
    checks: list[dict[str, Any]] = []

    def add_check(name: str, ok: bool, status: str, detail: str, extra: Any = None) -> None:
        item: dict[str, Any] = {
            "name": name,
            "ok": ok,
            "status": status,  # PASS / FAIL / SKIP
            "detail": detail,
        }
        if extra is not None:
            item["extra"] = extra
        checks.append(item)

    # ① Vault 外派卡及 .交回.md 检查
    vault_errors: list[str] = []
    main_cards: list[Path] = []
    return_cards: list[Path] = []
    if not vault_dir.is_dir():
        vault_errors.append(f"Vault 外派卡目录不存在: {vault_dir}")
    else:
        # 严格前缀匹配：<鹿号> 之后不能直接跟数字（避免 鹿48 匹配到 鹿482）
        pat = re.compile(rf"^{re.escape(cid)}(?![0-9]).*\.md$")
        matched = sorted(p for p in vault_dir.iterdir() if p.is_file() and pat.match(p.name))
        return_cards = [p for p in matched if p.name.endswith(".交回.md")]
        main_cards = [p for p in matched if not p.name.endswith(".交回.md")]

        if not main_cards:
            vault_errors.append(f"缺少主外派卡 {cid}*.md")
        else:
            for mp in main_cards:
                txt = mp.read_text(encoding="utf-8", errors="replace")
                hr_count = len(re.findall(r"^---\s*$", txt, re.M))
                if hr_count < 1:
                    vault_errors.append(f"主卡缺少 --- 分隔线: {mp.name}")

        if not return_cards:
            vault_errors.append(f"缺少交回卡 {cid}*.交回.md")
        else:
            for rp in return_cards:
                txt = rp.read_text(encoding="utf-8", errors="replace")
                has_wikilink = bool(re.search(r"\[\[.+?\]\]", txt))
                has_hr = bool(re.search(r"^---\s*$", txt, re.M))
                if not has_wikilink:
                    vault_errors.append(f"交回卡缺少 [[...]] 双向链接: {rp.name}")
                if not has_hr:
                    vault_errors.append(f"交回卡缺少 --- 分隔线: {rp.name}")

    add_check(
        "vault_cards",
        ok=len(vault_errors) == 0,
        status="PASS" if not vault_errors else "FAIL",
        detail=(
            f"主卡 {len(main_cards)} 份、交回卡 {len(return_cards)} 份，[[...]] 与 --- 完整"
            if not vault_errors
            else "; ".join(vault_errors)
        ),
        extra={
            "main_cards": [p.name for p in main_cards],
            "return_cards": [p.name for p in return_cards],
            "errors": vault_errors,
        },
    )

    # ② review.json 必填键检查
    entry: dict[str, Any] | None = None
    review_errors: list[str] = []
    if not review_json_path.is_file():
        review_errors.append(f"缺少 review.json: {review_json_path}")
    else:
        data = json.loads(review_json_path.read_text(encoding="utf-8"))
        cards = data.get("cards") if isinstance(data, dict) else None
        if not isinstance(cards, list):
            review_errors.append("review.json 结构异常：缺少 cards 列表")
        else:
            hits = [c for c in cards if isinstance(c, dict) and c.get("id") == cid]
            if not hits:
                review_errors.append(f"review.json 中未找到 id='{cid}' 的条目")
            else:
                if len(hits) > 1:
                    review_errors.append(f"review.json 中存在 {len(hits)} 条重复 id='{cid}'")
                entry = hits[0]
                missing_keys: list[str] = []
                empty_keys: list[str] = []
                for k in REQUIRED_REVIEW_KEYS:
                    if k not in entry:
                        missing_keys.append(k)
                    else:
                        v = entry[k]
                        if k == "prefix":
                            if not isinstance(v, str):
                                empty_keys.append(f"{k}(非字符串)")
                        else:
                            if not isinstance(v, str) or not v.strip():
                                empty_keys.append(k)
                if missing_keys:
                    review_errors.append(f"缺少必填键: {', '.join(missing_keys)}")
                if empty_keys:
                    review_errors.append(f"必填键为空或类型错误: {', '.join(empty_keys)}")

    add_check(
        "review_json",
        ok=len(review_errors) == 0,
        status="PASS" if not review_errors else "FAIL",
        detail=(
            f"条目完整（status={entry['status']}, issued={entry['issued']}, dir={entry['dir']}）"
            if not review_errors and entry
            else "; ".join(review_errors)
        ),
        extra={"entry": entry, "errors": review_errors},
    )

    # ③ dir 下成品图片数量与尺寸检查
    images: list[dict[str, Any]] = []
    dir_errors: list[str] = []
    target_dir: Path | None = None
    if entry and isinstance(entry.get("dir"), str) and entry["dir"].strip():
        target_dir = output_root / entry["dir"]
        if not target_dir.is_dir():
            dir_errors.append(f"成品目录不存在: {target_dir}")
        else:
            prefix = entry.get("prefix") if isinstance(entry.get("prefix"), str) else ""
            all_imgs = sorted(
                p
                for p in target_dir.iterdir()
                if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in IMAGE_EXTS
            )
            matched_imgs = [p for p in all_imgs if p.name.startswith(prefix)] if prefix else all_imgs
            if not matched_imgs:
                dir_errors.append(
                    f"目录下无符合前缀 '{prefix}' 的成品图（目录共有图片 {len(all_imgs)} 张）"
                )
            for p in matched_imgs:
                st = p.stat()
                wh = read_image_size(p)
                if wh is None:
                    dir_errors.append(f"无法读取图片尺寸: {p.name}")
                images.append(
                    {
                        "name": p.name,
                        "ext": p.suffix.lower(),
                        "width": wh[0] if wh else None,
                        "height": wh[1] if wh else None,
                        "bytes": st.st_size,
                        "mtime": st.st_mtime,
                        "mtime_iso": _fmt_ts(st.st_mtime),
                    }
                )
    else:
        dir_errors.append("跳过成品目录检查：review.json 条目缺失或 dir 为空")

    dims_summary = sorted(
        {f"{im['width']}x{im['height']}" for im in images if im["width"] and im["height"]}
    )
    add_check(
        "output_images",
        ok=len(dir_errors) == 0 and len(images) > 0,
        status="PASS" if (not dir_errors and images) else "FAIL",
        detail=(
            f"共 {len(images)} 张成品图，尺寸: {', '.join(dims_summary)}"
            if not dir_errors and images
            else "; ".join(dir_errors)
        ),
        extra={
            "dir": str(target_dir) if target_dir else None,
            "count": len(images),
            "dimensions": dims_summary,
            "images": images,
        },
    )

    # ④ 当 status == "待验收" 时，检查 issued 是否早于最新 PNG 的 mtime
    if entry and isinstance(entry.get("issued"), str) and entry["issued"].strip():
        status_val = entry.get("status", "")
        try:
            issued_ts = parse_issued_ts(entry["issued"])
        except ValueError as exc:
            add_check("issued_vs_mtime", ok=False, status="FAIL", detail=str(exc))
            issued_ts = None

        if issued_ts is not None:
            pngs = [im for im in images if im["ext"] == ".png"]
            target_set = pngs if pngs else images
            if not target_set:
                if status_val == "待验收":
                    add_check(
                        "issued_vs_mtime",
                        ok=False,
                        status="FAIL",
                        detail="status=待验收 但未找到任何成品图片可用于比对 mtime",
                    )
                else:
                    add_check(
                        "issued_vs_mtime",
                        ok=True,
                        status="SKIP",
                        detail=f"status={status_val}（非待验收，且无可比对图片）",
                    )
            else:
                latest_img = max(target_set, key=lambda im: im["mtime"])
                greyed = [im["name"] for im in target_set if im["mtime"] < issued_ts]
                kind_label = "PNG" if pngs else "图片"
                if status_val == "待验收":
                    ok_ts = issued_ts <= latest_img["mtime"]
                    if ok_ts:
                        warn = f"（注意：其中 {len(greyed)} 张早于 issued 会标灰）" if greyed else ""
                        add_check(
                            "issued_vs_mtime",
                            ok=True,
                            status="PASS",
                            detail=(
                                f"issued({_fmt_ts(issued_ts)}) <= 最新{kind_label} "
                                f"{latest_img['name']}({latest_img['mtime_iso']}){warn}"
                            ),
                            extra={"greyed_images": greyed},
                        )
                    else:
                        delta = round(issued_ts - latest_img["mtime"], 1)
                        add_check(
                            "issued_vs_mtime",
                            ok=False,
                            status="FAIL",
                            detail=(
                                f"issued({_fmt_ts(issued_ts)}) 晚于最新{kind_label} "
                                f"{latest_img['name']}({latest_img['mtime_iso']}) {delta}s，"
                                "61702 页面会将全部新图标灰当作旧图"
                            ),
                            extra={"delta_seconds": delta, "greyed_images": greyed},
                        )
                else:
                    add_check(
                        "issued_vs_mtime",
                        ok=True,
                        status="SKIP",
                        detail=(
                            f"status={status_val}（仅待验收强制校验；issued={_fmt_ts(issued_ts)}，"
                            f"最新{kind_label}={latest_img['name']} @ {latest_img['mtime_iso']}）"
                        ),
                    )
    else:
        add_check(
            "issued_vs_mtime",
            ok=False,
            status="FAIL",
            detail="缺少 review.json 条目或 issued 字段，无法校核时序",
        )

    overall_ok = all(c["ok"] for c in checks)
    return {
        "card_id": cid,
        "overall": "PASS" if overall_ok else "FAIL",
        "ok": overall_ok,
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="61702 验收台与 Vault 外派卡挂台只读防呆校验工具"
    )
    parser.add_argument("card_id", help="鹿号（例如 鹿482）")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = parser.parse_args(argv)

    report = check_card(args.card_id)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"=== 挂台防呆校验: {report['card_id']} ===")
        for idx, c in enumerate(report["checks"], 1):
            print(f"  {idx}. [{c['status']}] {c['name']}: {c['detail']}")
        print(f"OVERALL: {report['overall']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
