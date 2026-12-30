#!/usr/bin/env python3
"""夜鹿素材资产检索、人物母版半场服装防错查询、跨场同曲表与 Blender 写实母版实扫工具。

零外部依赖（仅使用 Python 标准库 + 本机 Blender）。
只读访问人物母版索引、章节索引 TSV 及 8 个写实主工程 .blend（仅 --rescan-blender 写入 tools/blender_master_registry.json）。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# 允许直接以 `python3 -B tools/asset_lookup.py` 或 `import tools.asset_lookup` 运行
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools import live_media  # noqa: E402

REPO_ROOT = _REPO_ROOT
SPRITES_BASE = REPO_ROOT / "output" / "三方向试做-20261215"
SPRITES_INDEX_PATH = SPRITES_BASE / "人物母版" / "索引.json"
BLENDER_BIN = Path("/Applications/Blender.app/Contents/MacOS/Blender")
BLENDER_REGISTRY_PATH = _THIS_DIR / "blender_master_registry.json"

# 依据 docs/人物总设定/人物总设定.md 第 2 层：五场上下半场精准服装映射（防止穿错半场衣服）
TOUR_OUTFIT_MAP: dict[str, dict[str, Any]] = {
    "2021-zense": {
        "tour_cn": "前世2021",
        "has_half_change": False,
        "switch_time": None,
        "note": "全场单一造型，无中场换装",
        "suis": {
            "A": {"outfit": "前世21-蓝裙", "detail": "过腰波浪长发＋宝蓝泡泡肩长连衣裙＋赤脚（全场）"},
            "B": {"outfit": "前世21-蓝裙", "detail": "过腰波浪长发＋宝蓝泡泡肩长连衣裙＋赤脚（全场）"},
        },
        "n-buna": {
            "A": {"outfit": "通用-无帽西装", "detail": "无帽深色造型（通用无帽西装，非单场复原）"},
            "B": {"outfit": "通用-无帽西装", "detail": "无帽深色造型（通用无帽西装，非单场复原）"},
        },
    },
    "2022-gekkou": {
        "tour_cn": "月光2022",
        "has_half_change": False,
        "switch_time": None,
        "note": "全场单一造型，无中场换装",
        "suis": {
            "A": {"outfit": "月光22-白裙", "detail": "齐下巴短发＋象牙白多层蕾丝长裙＋赤脚（全场）"},
            "B": {"outfit": "月光22-白裙", "detail": "齐下巴短发＋象牙白多层蕾丝长裙＋赤脚（全场）"},
        },
        "n-buna": {
            "A": {"outfit": "通用-无帽西装", "detail": "无帽深色衬衫/西装推定（通用无帽西装，非单场复原）"},
            "B": {"outfit": "通用-无帽西装", "detail": "无帽深色衬衫/西装推定（通用无帽西装，非单场复原）"},
        },
    },
    "2024-zense": {
        "tour_cn": "前世2024",
        "has_half_change": True,
        "switch_time": "00:30:45",
        "note": "上半场 Z24-01～Z24-07 为红裙；下半场 00:30:45（Z24-08《嘘月》起）换白纱长裙",
        "suis": {
            "A": {
                "outfit": "前世24-红裙",
                "detail": "上半场（00:00–00:30:45）：暗纹红裙＋白灯笼袖衬衫＋白围裙（腰后白结）＋头顶红缎蝴蝶结＋白厚底鞋",
            },
            "B": {
                "outfit": "前世24-白纱",
                "detail": "下半场（00:30:45 起）：象牙白多层薄纱及地长裙＋短泡泡袖蕾丝＋赤脚",
            },
        },
        "n-buna": {
            "A": {"outfit": "通用-无帽西装", "detail": "无帽蓬松短发推定（通用无帽西装，非单场复原）"},
            "B": {"outfit": "通用-无帽西装", "detail": "无帽蓬松短发推定（通用无帽西装，非单场复原）"},
        },
    },
    "2024-tsukineko": {
        "tour_cn": "月猫2024",
        "has_half_change": True,
        "switch_time": "00:41:12–00:45:32",
        "note": "前半 T24-01～T24-09 为深藏青西装；00:41:12–00:45:32 换装；后半 T24-11《雪国》起换米白薄纱衬衫＋深色长褶裙",
        "suis": {
            "A": {
                "outfit": "月猫24-西装",
                "detail": "上半场（00:00–00:41:12）：深藏青宽松西装外套＋同色阔腿裤＋后脑低小揪",
            },
            "B": {
                "outfit": "月猫24-衬衫",
                "detail": "下半场（00:45:32 起）：米白薄纱方领喇叭袖罩衫＋深色长褶裙＋散肩短发",
            },
        },
        "n-buna": {
            "A": {"outfit": "通用-无帽西装", "detail": "深色西装推定（通用无帽西装，非单场复原）"},
            "B": {"outfit": "通用-无帽西装", "detail": "深色西装推定（通用无帽西装，非单场复原）"},
        },
    },
    "2025-tousaku": {
        "tour_cn": "盗作2025",
        "has_half_change": True,
        "switch_time": "01:14:00",
        "note": "主段 D25-01～D25-18 主段为黑裙；约 01:14 起后段（D25-18 尾～D25-19）外披深梅紫宽袖羽织长袍",
        "suis": {
            "A": {
                "outfit": "盗作25-黑裙",
                "detail": "上半场/主装（00:00–01:14）：透光黑蕾丝喇叭袖长裙＋黑色短鲍伯＋黑色厚底短靴",
            },
            "B": {
                "outfit": "盗作25-羽织",
                "detail": "后段（约 01:14 起）：深梅紫宽袖长外袍（二创统一色，灯光下紫/赭随变）",
            },
        },
        "n-buna": {
            "A": {"outfit": "盗作25-戴帽西装", "detail": "软布宽檐帽＋长刘海遮眼＋深藏青宽松西装＋红身白护板偏置短琴"},
            "B": {"outfit": "盗作25-戴帽西装", "detail": "软布宽檐帽＋长刘海遮眼＋深藏青宽松西装＋红身白护板偏置短琴"},
        },
    },
}

# docs/资产索引.md 3.1 节列出的全部 8 个写实主工程 .blend
BLENDER_MASTER_SPECS: tuple[dict[str, str], ...] = (
    {
        "id": "鹿403",
        "tour": "2021-zense",
        "tour_cn": "前世2021",
        "scene_name": "前世 2021 · 八景岛大水槽",
        "blend_path": "output/Blender写实壁纸-20261224/鹿403-前世2021大水槽/工程/鹿403.blend",
        "note": "鹿442 返修2 另有场馆新机位脚本",
    },
    {
        "id": "鹿410",
        "tour": "2022-gekkou",
        "tour_cn": "月光2022",
        "scene_name": "月光 2022 · 洋楼街灯雨夜",
        "blend_path": "output/Blender写实壁纸-20261224/鹿410-月光2022洋楼街灯/场景/鹿410-月光2022洋楼街灯.blend",
        "note": "东京花园剧场看台版见 鹿442/返修2/410/",
    },
    {
        "id": "鹿411",
        "tour": "2024-tsukineko",
        "tour_cn": "月猫2024",
        "scene_name": "月猫 2024 · 画室樱花洋楼",
        "blend_path": "output/Blender写实壁纸-20261224/鹿411-月猫2024画室樱花/场景/鹿411-月猫2024画室樱花.blend",
        "note": "有明竞技场看台版见 鹿442/返修2/411/",
    },
    {
        "id": "鹿418",
        "tour": "2024-zense",
        "tour_cn": "前世2024",
        "scene_name": "前世 2024 · 多幕剧场基础",
        "blend_path": "output/Blender写实壁纸-20261224/鹿418-前世2024多幕剧场场景/场景/鹿418-前世2024剧场基础.blend",
        "note": "剧场多幕底模",
    },
    {
        "id": "鹿406",
        "tour": "2025-tousaku",
        "tour_cn": "盗作2025",
        "scene_name": "盗作 2025 · 满月提灯夏祭",
        "blend_path": "output/Blender写实壁纸-20261224/鹿406-盗作2025满月提灯/工程/鹿406.blend",
        "note": "K-Arena 看台版见 鹿442/返修1/",
    },
    {
        "id": "鹿417-01",
        "tour": "2025-tousaku",
        "tour_cn": "盗作2025",
        "scene_name": "盗作 2025 · 花人局蓝扇光束",
        "blend_path": "output/Blender写实壁纸-20261224/鹿417-盗作2025多舞美场景/场景/01-花人局-蓝色扇面光束舞台.blend",
        "note": "舞美细分场景",
    },
    {
        "id": "鹿417-02",
        "tour": "2025-tousaku",
        "tour_cn": "盗作2025",
        "scene_name": "盗作 2025 · 彩纸星爆屋台",
        "blend_path": "output/Blender写实壁纸-20261224/鹿417-盗作2025多舞美场景/场景/02-盗作-彩纸星爆与夏日屋台.blend",
        "note": "舞美细分场景",
    },
    {
        "id": "鹿417-03",
        "tour": "2025-tousaku",
        "tour_cn": "盗作2025",
        "scene_name": "盗作 2025 · 青白雾光极简台",
        "blend_path": "output/Blender写实壁纸-20261224/鹿417-盗作2025多舞美场景/场景/03-レプリカント-青白雾光极简舞台.blend",
        "note": "舞美细分场景",
    },
)

STYLE_ALIASES: dict[str, str] = {
    "gen1": "一代迷你",
    "1": "一代迷你",
    "一代": "一代迷你",
    "一代迷你": "一代迷你",
    "gen2": "二代迷你",
    "2": "二代迷你",
    "二代": "二代迷你",
    "二代迷你": "二代迷你",
    "closeup": "特写",
    "close": "特写",
    "特写": "特写",
}

PERSON_ALIASES: dict[str, str] = {
    "suis": "suis",
    "n-buna": "n-buna",
    "nbuna": "n-buna",
    "拿不拿": "n-buna",
}

HALF_ALIASES: dict[str, str] = {
    "a": "A",
    "first": "A",
    "upper": "A",
    "上": "A",
    "上半": "A",
    "上半场": "A",
    "前": "A",
    "前半": "A",
    "b": "B",
    "second": "B",
    "lower": "B",
    "下": "B",
    "下半": "B",
    "下半场": "B",
    "后": "B",
    "后半": "B",
}

_BLENDER_INTROSPECT_PY = r"""
import bpy, json, math

scene = bpy.context.scene
render = scene.render
active_cam = scene.camera.name if scene.camera else None

def walk_col(col, depth=0):
    items = [{
        "name": col.name,
        "depth": depth,
        "objects_direct": len(col.objects),
        "objects_total": len(col.all_objects),
        "children": [c.name for c in col.children],
    }]
    for child in col.children:
        items.extend(walk_col(child, depth + 1))
    return items

collections = walk_col(scene.collection)

cameras = []
for obj in bpy.data.objects:
    if obj.type == 'CAMERA':
        cam = obj.data
        rot = [round(math.degrees(a), 2) for a in obj.rotation_euler]
        loc = [round(float(v), 3) for v in obj.location]
        cameras.append({
            "name": obj.name,
            "is_active": obj.name == active_cam,
            "location": loc,
            "rotation_deg": rot,
            "lens_mm": round(float(cam.lens), 2),
            "camera_type": cam.type,
            "clip_start": round(float(cam.clip_start), 4),
            "clip_end": round(float(cam.clip_end), 2),
        })

lights_by_type = {}
lights_count = 0
mesh_count = 0
for obj in bpy.data.objects:
    if obj.type == 'LIGHT':
        lights_count += 1
        lt = obj.data.type
        lights_by_type[lt] = lights_by_type.get(lt, 0) + 1
    elif obj.type == 'MESH':
        mesh_count += 1

materials = sorted([m.name for m in bpy.data.materials])

result = {
    "blender_version": ".".join(str(x) for x in bpy.app.version),
    "scene_title": scene.name,
    "engine": render.engine,
    "render_resolution": {
        "width": int(render.resolution_x),
        "height": int(render.resolution_y),
        "percentage": int(render.resolution_percentage),
    },
    "active_camera": active_cam,
    "objects_count": len(bpy.data.objects),
    "mesh_count": mesh_count,
    "lights_count": lights_count,
    "lights_by_type": lights_by_type,
    "materials_count": len(materials),
    "materials": materials,
    "collections": collections,
    "cameras": cameras,
}
print("__BLENDER_SCAN_JSON__" + json.dumps(result, ensure_ascii=False))
"""


def _norm_person(person: str) -> str:
    key = person.strip().lower()
    if key not in PERSON_ALIASES:
        raise ValueError(f"未知人物 '{person}'，可选：suis / n-buna")
    return PERSON_ALIASES[key]


def _norm_half(half: str | None) -> str | None:
    if half is None or half.strip().lower() in ("", "all"):
        return None
    key = half.strip().lower()
    if key not in HALF_ALIASES:
        raise ValueError(f"未知半场 '{half}'，可选：A / B / all")
    return HALF_ALIASES[key]


def _norm_style(style: str | None) -> str | None:
    if style is None or style.strip().lower() in ("", "all"):
        return None
    key = style.strip().lower()
    if key not in STYLE_ALIASES:
        raise ValueError(f"未知画风规格 '{style}'，可选：gen1(一代迷你) / gen2(二代迷你) / closeup(特写) / all")
    return STYLE_ALIASES[key]


def load_sprites_index(index_path: Path = SPRITES_INDEX_PATH) -> list[dict[str, Any]]:
    if not index_path.is_file():
        raise FileNotFoundError(f"缺少人物母版索引: {index_path}")
    return json.loads(index_path.read_text(encoding="utf-8"))


def lookup_sprites(
    person: str,
    tour: str | None = None,
    half: str | None = None,
    style: str | None = None,
    action: str | None = None,
) -> dict[str, Any]:
    """按人物、场次、上下半场与画风规格查询人物母版透明 PNG。"""
    p = _norm_person(person)
    h = _norm_half(half)
    st = _norm_style(style)
    act_kw = (action or "").strip().lower()

    allowed_outfits: set[str] | None = None
    outfit_context: dict[str, Any] = {}
    if tour:
        t = live_media.resolve_tour(tour)
        t_cfg = TOUR_OUTFIT_MAP[t["id"]]
        p_cfg = t_cfg[p]
        if h:
            allowed_outfits = {p_cfg[h]["outfit"]}
            outfit_context = {
                "tour": t["id"],
                "tour_cn": t["name_cn"],
                "half": h,
                "has_half_change": t_cfg["has_half_change"],
                "switch_time": t_cfg["switch_time"],
                "outfit": p_cfg[h]["outfit"],
                "detail": p_cfg[h]["detail"],
                "tour_note": t_cfg["note"],
            }
        else:
            allowed_outfits = {p_cfg["A"]["outfit"], p_cfg["B"]["outfit"]}
            outfit_context = {
                "tour": t["id"],
                "tour_cn": t["name_cn"],
                "half": "all",
                "has_half_change": t_cfg["has_half_change"],
                "switch_time": t_cfg["switch_time"],
                "outfits": sorted(allowed_outfits),
                "tour_note": t_cfg["note"],
            }

    items: list[dict[str, Any]] = []
    for row in load_sprites_index():
        if row.get("person") != p:
            continue
        if allowed_outfits is not None and row.get("outfit") not in allowed_outfits:
            continue
        if st is not None and row.get("type") != st:
            continue
        if act_kw and act_kw not in (row.get("action") or "").lower():
            continue
        abs_path = SPRITES_BASE / row["file"]
        rel_repo = abs_path.relative_to(REPO_ROOT)
        items.append(
            {
                "person": row["person"],
                "outfit": row["outfit"],
                "type": row["type"],
                "action": row["action"],
                "path": str(rel_repo),
                "abs_path": str(abs_path),
                "exists": abs_path.is_file(),
                "sha256": row.get("sha256"),
            }
        )

    return {
        "query": {
            "person": p,
            "tour": outfit_context.get("tour") if tour else None,
            "half": h or "all",
            "style": st or "all",
            "action": action,
        },
        "outfit_context": outfit_context,
        "count": len(items),
        "items": items,
    }


def scan_single_blend(spec: dict[str, str], blender_bin: Path = BLENDER_BIN) -> dict[str, Any]:
    """调用本机 Blender --background 只读实扫单个 .blend 的真实结构元数据。"""
    if not blender_bin.is_file():
        raise FileNotFoundError(f"未找到本机 Blender 可执行文件: {blender_bin}")
    blend_abs = REPO_ROOT / spec["blend_path"]
    if not blend_abs.is_file():
        raise FileNotFoundError(f"未找到 .blend 文件: {blend_abs}")

    proc = subprocess.run(
        [
            str(blender_bin),
            "--background",
            str(blend_abs),
            "--factory-startup",
            "--python-expr",
            _BLENDER_INTROSPECT_PY,
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Blender 扫描失败 ({spec['id']} rc={proc.returncode}): {proc.stderr.strip() or proc.stdout[-400:]}"
        )

    payload: dict[str, Any] | None = None
    marker = "__BLENDER_SCAN_JSON__"
    for line in proc.stdout.splitlines():
        if marker in line:
            payload = json.loads(line.split(marker, 1)[1])
            break
    if payload is None:
        raise RuntimeError(f"未能从 Blender 输出解析 JSON ({spec['id']}): {proc.stdout[-400:]}")

    size_mb = round(blend_abs.stat().st_size / (1024 * 1024), 3)
    return {
        "id": spec["id"],
        "tour": spec["tour"],
        "tour_cn": spec["tour_cn"],
        "scene_name": spec["scene_name"],
        "blend_path": spec["blend_path"],
        "file_size_mb": size_mb,
        "note": spec["note"],
        **payload,
    }


def rescan_blender_registry(
    out_path: Path = BLENDER_REGISTRY_PATH, blender_bin: Path = BLENDER_BIN
) -> dict[str, Any]:
    """实扫全部 8 个写实主工程 .blend 并落盘到 tools/blender_master_registry.json。"""
    entries = [scan_single_blend(spec, blender_bin=blender_bin) for spec in BLENDER_MASTER_SPECS]
    registry = {
        "schema_version": 1,
        "source_doc": "docs/资产索引.md#3.1",
        "blender_bin": str(blender_bin),
        "scanned_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "count": len(entries),
        "masters": entries,
    }
    out_path.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return registry


def load_blender_registry(registry_path: Path = BLENDER_REGISTRY_PATH) -> dict[str, Any]:
    if not registry_path.is_file():
        raise FileNotFoundError(
            f"缺少 Blender 实扫注册表: {registry_path}（请先运行 python3 -B tools/asset_lookup.py --rescan-blender）"
        )
    return json.loads(registry_path.read_text(encoding="utf-8"))


def lookup_blender(
    tour: str | None = None, master_id: str | None = None
) -> dict[str, Any]:
    reg = load_blender_registry()
    masters = list(reg.get("masters", []))
    if tour:
        t = live_media.resolve_tour(tour)
        masters = [m for m in masters if m.get("tour") == t["id"]]
    if master_id:
        masters = [m for m in masters if m.get("id") == master_id]
    for m in masters:
        m["exists"] = (REPO_ROOT / m["blend_path"]).is_file()
    return {
        "scanned_at": reg.get("scanned_at"),
        "total_registered": reg.get("count"),
        "matched": len(masters),
        "masters": masters,
    }


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="夜鹿素材检索（人物母版半场服装、Blender 写实母版实扫索引、跨场同曲对照表）"
    )
    parser.add_argument(
        "--rescan-blender",
        action="store_true",
        help="只读实扫本机 8 个写实 .blend 底模并刷新 tools/blender_master_registry.json",
    )
    parser.add_argument("--json", action="store_true", help="配合 --rescan-blender 输出 JSON")
    sub = parser.add_subparsers(dest="cmd")

    p_sp = sub.add_parser("sprites", help="查人物母版透明 PNG（内建五场上下半场服装映射防穿错）")
    p_sp.add_argument("--person", required=True, help="人物：suis / n-buna")
    p_sp.add_argument("--tour", default=None, help="场次：2021-zense / 2022-gekkou / 2024-zense / 2024-tsukineko / 2025-tousaku 或中文名")
    p_sp.add_argument("--half", default=None, help="半场：A（上半/主装）/ B（下半/后段）/ all")
    p_sp.add_argument("--style", default=None, help="规格：gen1(一代迷你) / gen2(二代迷你) / closeup(特写) / all")
    p_sp.add_argument("--action", default=None, help="可选动作关键词过滤（如 站立 / 握麦 / 闭眼唱）")
    p_sp.add_argument("--json", action="store_true", help="输出 JSON")

    p_outfits = sub.add_parser("outfits", help="查看五场上下半场服装防错映射总表")
    p_outfits.add_argument("--tour", default=None, help="可选筛选场次")
    p_outfits.add_argument("--json", action="store_true", help="输出 JSON")

    p_bl = sub.add_parser("blender", help="查询 8 个 Blender 写实母版工程集合/机位/分辨率元数据")
    p_bl.add_argument("--tour", default=None, help="按场次筛选（如 2025-tousaku / 盗作2025）")
    p_bl.add_argument("--id", dest="master_id", default=None, help="按工程编号筛选（如 鹿403 / 鹿417-01）")
    p_bl.add_argument("--rescan-blender", action="store_true", help="先重新实扫 8 个 .blend 再输出")
    p_bl.add_argument("--json", action="store_true", help="输出 JSON")

    p_sm = sub.add_parser("song-matrix", help="输出跨场同曲对照表")
    p_sm.add_argument("--min-tours", type=int, default=2, help="最少出现场次数（默认 2）")
    p_sm.add_argument("--json", action="store_true", help="输出 JSON")

    args = parser.parse_args(argv)

    if args.rescan_blender and not args.cmd:
        reg = rescan_blender_registry()
        if args.json:
            _print_json(reg)
        else:
            print(f"[OK] 已实扫 {reg['count']} 个写实 .blend -> {BLENDER_REGISTRY_PATH}")
            for m in reg["masters"]:
                res = m["render_resolution"]
                print(
                    f"  {m['id']:<8} {m['tour_cn']:<6} {m['file_size_mb']:>6.2f}MB "
                    f"{m['engine']:<8} {res['width']}x{res['height']} "
                    f"cols={len(m['collections'])} cams={len(m['cameras'])} "
                    f"meshes={m['mesh_count']} lights={m['lights_count']} mats={m['materials_count']}"
                )
        return 0

    if not args.cmd:
        parser.print_help()
        return 1

    if args.cmd == "sprites":
        res = lookup_sprites(
            person=args.person,
            tour=args.tour,
            half=args.half,
            style=args.style,
            action=args.action,
        )
        if args.json:
            _print_json(res)
            return 0
        ctx = res["outfit_context"]
        if ctx:
            print(
                f"=== {res['query']['person']} | {ctx['tour_cn']} ({ctx['tour']}) "
                f"| half={ctx['half']} | style={res['query']['style']} ==="
            )
            if "outfit" in ctx:
                print(f"映射服装: {ctx['outfit']} — {ctx['detail']}")
            else:
                print(f"映射服装: {', '.join(ctx['outfits'])}")
            print(f"换装提示: {ctx['tour_note']}")
        print(f"命中 {res['count']} 枚：")
        for it in res["items"]:
            mark = "OK" if it["exists"] else "MISS"
            print(f"  [{mark}] {it['outfit']} | {it['type']} | {it['action']:<12} -> {it['path']}")
        return 0 if res["count"] > 0 else 1

    if args.cmd == "outfits":
        if args.tour:
            t = live_media.resolve_tour(args.tour)
            data = {t["id"]: TOUR_OUTFIT_MAP[t["id"]]}
        else:
            data = TOUR_OUTFIT_MAP
        if args.json:
            _print_json(data)
            return 0
        for tid, info in data.items():
            print(f"[{info['tour_cn']} / {tid}] 换装点: {info['switch_time'] or '无'} | {info['note']}")
            for person in ("suis", "n-buna"):
                a = info[person]["A"]["outfit"]
                b = info[person]["B"]["outfit"]
                same = "（全场同套）" if a == b else ""
                print(f"  {person:<7} A={a} | B={b} {same}")
        return 0

    if args.cmd == "blender":
        if args.rescan_blender:
            rescan_blender_registry()
        res = lookup_blender(tour=args.tour, master_id=args.master_id)
        if args.json:
            _print_json(res)
            return 0
        print(
            f"=== Blender 写实母版注册表（实扫时间 {res['scanned_at']}，命中 {res['matched']}/{res['total_registered']}）==="
        )
        for m in res["masters"]:
            rr = m["render_resolution"]
            cam_names = ", ".join(
                f"{c['name']}{'*' if c['is_active'] else ''}({c['lens_mm']}mm)"
                for c in m["cameras"]
            )
            col_names = ", ".join(
                f"{c['name']}({c['objects_total']})" for c in m["collections"]
            )
            print(
                f"\n[{m['id']}] {m['scene_name']} ({m['tour']} | {m['file_size_mb']} MB | "
                f"{m['engine']} {rr['width']}x{rr['height']}@{rr['percentage']}%)"
            )
            print(f"  文件: {m['blend_path']} ({'OK' if m['exists'] else 'MISS'})")
            print(
                f"  统计: objects={m['objects_count']} meshes={m['mesh_count']} "
                f"lights={m['lights_count']} materials={m['materials_count']}"
            )
            print(f"  相机: {cam_names or '(无)'}")
            print(f"  集合: {col_names or '(无)'}")
        return 0 if res["matched"] > 0 else 1

    if args.cmd == "song-matrix":
        rows = live_media.build_song_matrix(min_tours=args.min_tours)
        if args.json:
            _print_json(rows)
            return 0
        print(f"=== 跨场同曲对照表（至少 {args.min_tours} 场，共 {len(rows)} 曲）===")
        for r in rows:
            locs = " | ".join(
                f"{a['tour_cn']} {a['chapter_id']}({a['start']}–{a['end']})"
                for a in r["appearances"]
            )
            print(f"  [{r['tour_count']}场] {r['title']:<18}  {locs}")
        return 0

    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        raise SystemExit(1)
