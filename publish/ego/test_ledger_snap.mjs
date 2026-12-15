// 跑法：node --test publish/ego/test_ledger_snap.mjs（不碰真台账，用临时文件）
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fillLatest } from "./ledger_snap.mjs";

const HEAD = "date,platform,works,title,url,ai_label,d3_views,d3_likes,d3_saves,d3_comments,d7_views,d7_likes,d7_saves,d7_comments,note,reviewed_by,read_date,views,likes,saves,comments,shares";
const ROWS = [
  "2026-12-13,X,w1,帖A,https://x.com/Yorushikamimi/status/111,是,NA,NA,NA,NA,NA,NA,NA,NA,备注A,Claude,,,,,,",
  "2026-12-13,小红书,w1,帖A,https://www.xiaohongshu.com/explore/abc,是,1,2,3,4,,,,,备注B,Claude,2026-12-13,9,9,9,9,9",
  "2026-12-14,X,w2,帖B,https://x.com/Yorushikamimi/status/222,是,NA,NA,NA,NA,NA,NA,NA,NA,备注C,Claude,,,,,,",
];

test("fillLatest 只改 X 行六列", async () => {
  const f = path.join(await fs.mkdtemp(path.join(os.tmpdir(), "led-")), "ledger.csv");
  await fs.writeFile(f, [HEAD, ...ROWS].join("\n") + "\n");
  const log = await fillLatest(f, [
    { platform: "X", url: "https://x.com/Yorushikamimi/status/111", ledger_title: "帖A", views: 140, likes: 3, saves: 0, comments: 1, shares: 2 },
    { platform: "X", url: "https://x.com/Yorushikamimi/status/999", ledger_title: "", views: 5 }, // 台账没有 → 不写
    { platform: "X", url: "https://x.com/Yorushikamimi/status/222", ledger_title: "帖B", views: undefined, likes: 0, saves: 0, comments: 0, shares: 0 },
  ], "2026-12-14");
  assert.deepEqual(log, ["写了 2 行"]);
  const L = (await fs.readFile(f, "utf8")).split("\n");
  assert.equal(L[1], "2026-12-13,X,w1,帖A,https://x.com/Yorushikamimi/status/111,是,NA,NA,NA,NA,NA,NA,NA,NA,备注A,Claude,2026-12-14,140,3,0,1,2");
  assert.equal(L[2], ROWS[1]); // 小红书行原样
  assert.equal(L[3], "2026-12-14,X,w2,帖B,https://x.com/Yorushikamimi/status/222,是,NA,NA,NA,NA,NA,NA,NA,NA,备注C,Claude,2026-12-14,,0,0,0,0"); // 读不到的浏览留空
  assert.equal(L[4], ""); // 末尾换行保留
});

test("fillLatest 保留 CRLF 行尾", async () => {
  const f = path.join(await fs.mkdtemp(path.join(os.tmpdir(), "led-")), "ledger.csv");
  await fs.writeFile(f, [HEAD, ...ROWS].join("\r\n") + "\r\n");
  await fillLatest(f, [{ platform: "X", url: "https://x.com/Yorushikamimi/status/111", ledger_title: "帖A", views: 7, likes: 1, saves: 0, comments: 1, shares: 0 }], "2026-12-14");
  const L = (await fs.readFile(f, "utf8")).split("\r\n");
  assert.equal(L[1], "2026-12-13,X,w1,帖A,https://x.com/Yorushikamimi/status/111,是,NA,NA,NA,NA,NA,NA,NA,NA,备注A,Claude,2026-12-14,7,1,0,1,0");
  assert.equal(L[2], ROWS[1]);
  assert.equal(L.length, 5);
});

test("fillLatest 也写 Instagram 行（按 /p/ 短码对）", async () => {
  const f = path.join(await fs.mkdtemp(path.join(os.tmpdir(), "led-")), "ledger.csv");
  const ig = "2026-12-09,Instagram,w3,帖C,https://www.instagram.com/yorushikamimimi/p/Dgtu_ZNn712/,是,NA,NA,NA,NA,NA,NA,NA,NA,备注D,Claude,,,,,,";
  const igNA = "2026-11-21,Instagram,w4,帖D,NA,是,NA,NA,NA,NA,NA,NA,NA,NA,备注E,Claude,,,,,,";
  await fs.writeFile(f, [HEAD, ig, igNA, ROWS[1]].join("\n") + "\n");
  const log = await fillLatest(f, [
    { platform: "Instagram", url: "https://www.instagram.com/yorushikamimimi/p/Dgtu_ZNn712/", ledger_title: "帖C", views: "", likes: "0", comments: "0", saves: "0", shares: "0" },
    { platform: "Instagram", url: "https://www.instagram.com/yorushikamimimi/p/Df-M2gcmAbs/", ledger_title: "", likes: "0" },
  ], "2026-12-14");
  assert.deepEqual(log, ["写了 1 行"]);
  const L = (await fs.readFile(f, "utf8")).split("\n");
  assert.equal(L[1], "2026-12-09,Instagram,w3,帖C,https://www.instagram.com/yorushikamimimi/p/Dgtu_ZNn712/,是,NA,NA,NA,NA,NA,NA,NA,NA,备注D,Claude,2026-12-14,,0,0,0,0");
  assert.equal(L[2], igNA); // 链接 NA 的行不动
  assert.equal(L[3], ROWS[1]);
});

test("fillLatest 读空时不覆盖台账已有数字", async () => {
  const f = path.join(await fs.mkdtemp(path.join(os.tmpdir(), "led-")), "ledger.csv");
  const igOld = "2026-12-10,Instagram,w5,帖E,https://www.instagram.com/yorushikamimimi/p/DgwTpsEGDeZ/,是,NA,NA,NA,NA,NA,NA,NA,NA,备注F,反重力,2026-12-14,,0,0,0,0";
  await fs.writeFile(f, [HEAD, igOld].join("\n") + "\n");
  const log = await fillLatest(f, [
    { platform: "Instagram", url: "https://www.instagram.com/yorushikamimimi/p/DgwTpsEGDeZ/", ledger_title: "帖E", views: "", likes: "", comments: "", saves: "", shares: "" },
  ], "2026-12-15");
  assert.deepEqual(log, ["写了 0 行", "跳过 「帖E」：未读到任何数字，保留旧值"]);
  const L = (await fs.readFile(f, "utf8")).split("\n");
  assert.equal(L[1], igOld);
});
