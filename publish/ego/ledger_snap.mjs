// 三天／七天快照：read_stats 读完后调用。帖子发布满 3 天（第 3–5 天）、满 7 天（第 7–9 天）的那次读数，
// 写进台账对应 d3_*／d7_* 四列（浏览、点赞、收藏、评论），备注末尾记一句来源。已有值不覆盖；只管小红书、抖音，X、IG 照旧 NA。
// 文件末尾另有 fillLatest：X、Instagram 行最新累计（12-14 加）。
// out 每项要有 platform、date、ledger_title、views、likes、saves、comments；today 是本地日期 YYYY-MM-DD。
// 台账字段里没有逗号和引号（11-29 起一直如此），按行按逗号拆，只改动到的那几行，其余原样写回。
import fs from "node:fs/promises";

const SNAPS = [[3, "d3"], [7, "d7"]];
const SLACK = 2; // 晚了最多 2 天还算（定时漏跑一两天时补上）
const VALS = ["views", "likes", "saves", "comments"];

export async function fillSnapshots(ledgerPath, out, today) {
  const raw = await fs.readFile(ledgerPath, "utf8");
  const lines = raw.split("\n");
  const head = lines[0].split(",");
  const ix = (k) => { const i = head.indexOf(k); if (i < 0) throw new Error(`台账缺列 ${k}`); return i; };
  const log = [];
  let changed = false;
  for (const o of out) {
    if (!o.ledger_title || !["抖音", "小红书"].includes(o.platform)) continue;
    const li = lines.findIndex((l, i) => { if (!i) return false; const f = l.split(","); return f[ix("platform")] === o.platform && f[ix("date")] === o.date && f[ix("title")].trim() === o.ledger_title; });
    if (li < 0) continue;
    const f = lines[li].split(",");
    if (f.length !== head.length) { log.push(`✗ 跳过 ${o.date} ${o.platform}「${o.ledger_title}」：列数 ${f.length}≠${head.length}`); continue; }
    const days = Math.round((Date.parse(today) - Date.parse(o.date)) / 864e5);
    for (const [n, pre] of SNAPS) {
      if (days < n || days > n + SLACK) continue;
      const cols = VALS.map((v) => ix(`${pre}_${v}`));
      if (cols.some((c) => f[c] !== "")) continue; // 已有值不覆盖
      if (VALS.some((v) => o[v] === undefined || o[v] === "")) { log.push(`✗ ${o.date} ${o.platform}「${o.ledger_title}」第${days}天读数不全，${n}天快照留空`); continue; }
      cols.forEach((c, k) => { f[c] = String(o[VALS[k]]).replace(/,/g, ""); });
      const note = `${n}天数据按 ${today.slice(5)} 读数自动填（第${days}天）`;
      f[ix("note")] = f[ix("note")] ? `${f[ix("note")]}；${note}` : note;
      log.push(`${o.date} ${o.platform}「${o.ledger_title}」写入 ${pre}：${VALS.map((v) => o[v]).join("/")}（第${days}天）`);
      changed = true;
    }
    lines[li] = f.join(",");
  }
  if (changed) await fs.writeFile(ledgerPath, lines.join("\n"));
  return log;
}

// X、Instagram 最新累计（12-14 加）：out 每项要有 platform、url（X 含 status/编号，IG 含 /p/短码）、ledger_title、views、likes、saves、comments、shares。
// 按链接里的帖子编号对台账同平台行，覆盖 views/likes/saves/comments/shares 五列并把 read_date 填 today；读不到的数留空，不填 0。
// 只动 X／IG 行这六列，其余列（含 d3/d7、备注）原样写回。
export async function fillLatest(ledgerPath, out, today) {
  const raw = await fs.readFile(ledgerPath, "utf8");
  const lines = raw.split("\n");
  const head = lines[0].replace(/\r$/, "").split(","); // 台账是 CRLF 行尾，末列 shares 带 \r，拆前去掉、写回补上
  const ix = (k) => { const i = head.indexOf(k); if (i < 0) throw new Error(`台账缺列 ${k}`); return i; };
  const sid = (u) => (String(u).match(/status\/(\d+)|\/(?:p|reel)\/([\w-]+)/) || []).slice(1).find(Boolean);
  const COLS = ["views", "likes", "saves", "comments", "shares"];
  let n = 0; const log = [];
  for (const o of out) {
    if (!["X", "Instagram"].includes(o.platform) || !o.ledger_title || !sid(o.url)) continue;
    if (COLS.every((c) => o[c] === undefined || o[c] === null || String(o[c]).trim() === "")) {
      log.push(`跳过 ${o.date || ""}「${o.ledger_title}」：未读到任何数字，保留旧值`);
      continue;
    }
    const li = lines.findIndex((l, i) => { if (!i) return false; const f = l.split(","); return f[ix("platform")] === o.platform && sid(f[ix("url")]) === sid(o.url); });
    if (li < 0) continue;
    const cr = lines[li].endsWith("\r") ? "\r" : "";
    const f = lines[li].replace(/\r$/, "").split(",");
    if (f.length !== head.length) { log.push(`✗ 跳过 ${o.date}「${o.ledger_title}」：列数 ${f.length}≠${head.length}`); continue; }
    for (const c of COLS) f[ix(c)] = o[c] === undefined || o[c] === null ? "" : String(o[c]).replace(/,/g, "");
    f[ix("read_date")] = today;
    lines[li] = f.join(",") + cr; n++;
  }
  if (n) await fs.writeFile(ledgerPath, lines.join("\n"));
  return [`写了 ${n} 行`, ...log];
}
