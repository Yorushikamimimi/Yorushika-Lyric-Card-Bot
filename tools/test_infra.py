#!/usr/bin/env python3
"""夜鹿素材制作基建（tools/）真实断言测试套件。

零外部依赖（可选使用 Pillow，缺失时自动用 ffmpeg 原始像素流校验非全黑）。
运行方式：python3 -B tools/test_infra.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools import asset_lookup, check_review_card, live_media  # noqa: E402


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )


def _check_image_non_black(path: Path) -> tuple[float, int]:
    """返回图像 (平均亮度 0-255, 最大像素值 0-255)，优先 PIL，无 PIL 时用 ffmpeg raw RGB。"""
    try:
        from PIL import Image, ImageStat  # type: ignore

        with Image.open(path) as im:
            rgb = im.convert("RGB")
            stat = ImageStat.Stat(rgb)
            mean_luma = sum(stat.mean) / 3.0
            max_val = max(hi for _, hi in stat.extrema)
            return mean_luma, int(max_val)
    except ImportError:
        raw = subprocess.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(path),
                "-vf",
                "scale=160:-2",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-",
            ]
        )
        if not raw:
            raise AssertionError(f"无法读取图像像素: {path}")
        mean_luma = sum(raw) / len(raw)
        max_val = max(raw)
        return mean_luma, int(max_val)


class TestLiveMedia(unittest.TestCase):
    def test_five_mkvs_and_lut_sha256(self) -> None:
        tours = live_media.list_tours(check_files=True)
        self.assertEqual(len(tours), 5, "应内置全部 5 场 Live")
        for t in tours:
            mkv = Path(t["mkv_path"])
            self.assertTrue(t["mkv_exists"], f"缺少 MKV 原片: {mkv}")
            self.assertTrue(mkv.is_file(), f"MKV 不是常规文件: {mkv}")
            self.assertGreater(
                t["mkv_size_gb"], 1.0, f"MKV 体积异常偏小: {mkv} ({t['mkv_size_gb']} GB)"
            )

        lut = live_media.verify_lut()
        self.assertTrue(lut["exists"], f"缺少统一 LUT: {lut['path']}")
        self.assertEqual(lut["sha256"], live_media.LUT_SHA256, "LUT SHA-256 失配")
        self.assertTrue(lut["ok"])

        proc = _run_cli("tools/live_media.py", "list-tours", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(len(payload["tours"]), 5)
        self.assertTrue(payload["lut"]["ok"])

    def test_chapters_and_find_song(self) -> None:
        ch_z24 = live_media.get_chapters("2024-zense")
        self.assertGreaterEqual(len(ch_z24), 17)

        for song in ("春泥棒", "雨とカプチーノ"):
            proc = _run_cli("tools/live_media.py", "find-song", song, "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            hits = json.loads(proc.stdout)
            self.assertEqual(len(hits), 4, f"{song} 应在五场中出现 4 场，实际 {len(hits)}")
            for h in hits:
                self.assertTrue(h["start"] and h["end"])

    def test_extract_frame_png_and_jpg_with_cleanup(self) -> None:
        with tempfile.TemporaryDirectory(prefix="yorushika_infra_test_") as tmp:
            tmp_dir = Path(tmp)
            png_out = tmp_dir / "zense24_test.png"
            jpg_out = tmp_dir / "zense24_test.jpg"

            # 抽取《前世2024》Z24-10《花に亡霊》亮场片段（00:43:22.00）
            proc_png = _run_cli(
                "tools/live_media.py",
                "extract",
                "--tour",
                "2024-zense",
                "--time",
                "00:43:22.00",
                "--width",
                "2560",
                "--out",
                str(png_out),
                "--json",
            )
            self.assertEqual(proc_png.returncode, 0, proc_png.stderr)
            res_png = json.loads(proc_png.stdout)
            self.assertTrue(png_out.is_file())
            self.assertEqual(res_png["width"], 2560)
            self.assertGreater(res_png["height"], 1000)
            self.assertEqual(res_png["lut_sha256"], live_media.LUT_SHA256)

            probe_png = live_media.probe_image(png_out)
            self.assertEqual(probe_png["width"], 2560)
            self.assertEqual(probe_png["height"], res_png["height"])
            mean_luma, max_val = _check_image_non_black(png_out)
            self.assertGreater(mean_luma, 5.0, f"抽帧疑似全黑: mean_luma={mean_luma:.2f}")
            self.assertGreater(max_val, 30, f"抽帧最大亮度过低: max_val={max_val}")

            # 同步验证 JPG 输出支持
            proc_jpg = _run_cli(
                "tools/live_media.py",
                "extract",
                "--tour",
                "2024-zense",
                "--time",
                "00:43:22.00",
                "--width",
                "1280",
                "--out",
                str(jpg_out),
                "--json",
            )
            self.assertEqual(proc_jpg.returncode, 0, proc_jpg.stderr)
            probe_jpg = live_media.probe_image(jpg_out)
            self.assertEqual(probe_jpg["width"], 1280)
            self.assertGreater(probe_jpg["height"], 500)
            jpg_luma, jpg_max = _check_image_non_black(jpg_out)
            self.assertGreater(jpg_luma, 5.0)
            self.assertGreater(jpg_max, 30)

        # 验证临时目录已自动清理
        self.assertFalse(tmp_dir.exists(), f"临时目录未自动清理: {tmp_dir}")


class TestAssetLookup(unittest.TestCase):
    def test_sprites_five_tours_both_halves_real_files(self) -> None:
        expected_suis = {
            ("2021-zense", "A"): "前世21-蓝裙",
            ("2021-zense", "B"): "前世21-蓝裙",
            ("2022-gekkou", "A"): "月光22-白裙",
            ("2022-gekkou", "B"): "月光22-白裙",
            ("2024-zense", "A"): "前世24-红裙",
            ("2024-zense", "B"): "前世24-白纱",
            ("2024-tsukineko", "A"): "月猫24-西装",
            ("2024-tsukineko", "B"): "月猫24-衬衫",
            ("2025-tousaku", "A"): "盗作25-黑裙",
            ("2025-tousaku", "B"): "盗作25-羽织",
        }
        for (tour, half), expected_outfit in expected_suis.items():
            res = asset_lookup.lookup_sprites(
                person="suis", tour=tour, half=half, style="gen2"
            )
            self.assertEqual(
                res["outfit_context"]["outfit"],
                expected_outfit,
                f"{tour} half={half} 服装映射错误",
            )
            self.assertEqual(
                res["count"], 10, f"{tour} half={half} gen2 应返回 10 枚"
            )
            for item in res["items"]:
                self.assertTrue(item["exists"], f"素材文件不存在: {item['abs_path']}")
                p = Path(item["abs_path"])
                self.assertGreater(p.stat().st_size, 100)

        # 验证 CLI 与 n-buna
        proc = _run_cli(
            "tools/asset_lookup.py",
            "sprites",
            "--person",
            "n-buna",
            "--tour",
            "2025-tousaku",
            "--half",
            "A",
            "--style",
            "gen2",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        nb = json.loads(proc.stdout)
        self.assertEqual(nb["outfit_context"]["outfit"], "盗作25-戴帽西装")
        self.assertEqual(nb["count"], 10)
        self.assertTrue(all(it["exists"] for it in nb["items"]))

    def test_song_matrix_cross_tour(self) -> None:
        proc = _run_cli(
            "tools/asset_lookup.py", "song-matrix", "--min-tours", "2", "--json"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = json.loads(proc.stdout)
        by_title = {r["title"]: r for r in rows}
        self.assertIn("春泥棒", by_title)
        self.assertIn("雨とカプチーノ", by_title)
        self.assertEqual(by_title["春泥棒"]["tour_count"], 4)
        self.assertEqual(by_title["雨とカプチーノ"]["tour_count"], 4)
        self.assertGreaterEqual(len(rows), 15)

    def test_blender_master_registry_8_of_8(self) -> None:
        reg_path = asset_lookup.BLENDER_REGISTRY_PATH
        self.assertTrue(reg_path.is_file(), f"缺少注册表: {reg_path}")
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        self.assertEqual(reg.get("count"), 8)
        masters = reg.get("masters", [])
        self.assertEqual(len(masters), 8)

        expected_ids = {
            "鹿403",
            "鹿410",
            "鹿411",
            "鹿418",
            "鹿406",
            "鹿417-01",
            "鹿417-02",
            "鹿417-03",
        }
        actual_ids = {m["id"] for m in masters}
        self.assertEqual(actual_ids, expected_ids)

        for m in masters:
            blend_file = REPO_ROOT / m["blend_path"]
            self.assertTrue(blend_file.is_file(), f".blend 文件不存在: {blend_file}")
            self.assertGreater(m["file_size_mb"], 0)
            self.assertTrue(m["engine"], f"{m['id']} engine 为空")
            rr = m["render_resolution"]
            self.assertGreater(rr["width"], 0)
            self.assertGreater(rr["height"], 0)
            self.assertGreater(len(m["collections"]), 0, f"{m['id']} collections 为空")
            self.assertGreater(len(m["cameras"]), 0, f"{m['id']} cameras 为空")
            self.assertGreater(m["mesh_count"], 0, f"{m['id']} mesh_count 为 0")
            self.assertGreater(m["lights_count"], 0, f"{m['id']} lights_count 为 0")
            self.assertGreater(m["materials_count"], 0, f"{m['id']} materials_count 为 0")

        proc = _run_cli("tools/asset_lookup.py", "blender", "--tour", "2025-tousaku", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        d25 = json.loads(proc.stdout)
        self.assertEqual(d25["matched"], 4)


class TestCheckReviewCard(unittest.TestCase):
    def test_lu482_passes(self) -> None:
        proc = _run_cli("tools/check_review_card.py", "鹿482", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["overall"], "PASS")
        self.assertTrue(report["ok"])
        by_name = {c["name"]: c for c in report["checks"]}
        self.assertEqual(by_name["vault_cards"]["status"], "PASS")
        self.assertEqual(by_name["review_json"]["status"], "PASS")
        self.assertEqual(by_name["output_images"]["status"], "PASS")
        self.assertGreaterEqual(by_name["output_images"]["extra"]["count"], 7)

    def test_negative_cases_catch_real_bugs(self) -> None:
        """构造隔离临时夹具，确认校验器对常见挂台坑（缺分隔线、issued 晚于 PNG mtime）确实判 FAIL。"""
        # 1x1 最小有效 PNG
        tiny_png = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
            b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        with tempfile.TemporaryDirectory(prefix="yorushika_check_test_") as tmp:
            root = Path(tmp)
            vault = root / "vault"
            out_root = root / "output"
            card_dir = out_root / "test-batch" / "待验收"
            vault.mkdir(parents=True)
            card_dir.mkdir(parents=True)

            # 1) 缺 --- 分隔线 + issued 晚于 PNG mtime -> 必须 FAIL
            (vault / "鹿999-测试.md").write_text("# 鹿999\n没有分隔线\n", encoding="utf-8")
            (vault / "鹿999-测试.交回.md").write_text("# 鹿999 交回\n没有链接和分隔线\n", encoding="utf-8")
            png_file = card_dir / "鹿999-01.png"
            png_file.write_bytes(tiny_png)
            # 把 PNG mtime 调到 1 小时前，让 issued 明显晚于 PNG mtime
            old_ts = time.time() - 3600
            os.utime(png_file, (old_ts, old_ts))

            review_path = root / "review.json"
            review_path.write_text(
                json.dumps(
                    {
                        "cards": [
                            {
                                "id": "鹿999",
                                "card": "鹿999-测试",
                                "status": "待验收",
                                "issued": "2099-01-01T00:00:00+0800",
                                "dir": "test-batch/待验收",
                                "kind": "image",
                                "prefix": "鹿999-",
                                "title": "测试卡",
                                "note": "测试说明",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            rep = check_review_card.check_card(
                "鹿999", vault_dir=vault, review_json_path=review_path, output_root=out_root
            )
            self.assertEqual(rep["overall"], "FAIL")
            by_name = {c["name"]: c for c in rep["checks"]}
            self.assertEqual(by_name["vault_cards"]["status"], "FAIL")
            self.assertEqual(by_name["review_json"]["status"], "PASS")
            self.assertEqual(by_name["output_images"]["status"], "PASS")
            self.assertEqual(by_name["issued_vs_mtime"]["status"], "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
