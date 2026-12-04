// 读数据：只读抖音、小红书后台，按帖输出 日期｜标题｜数字。不点任何按钮。
// 跑法：sh publish/ego/run.sh read_stats [输出.csv]（ARGS[0] 可省，省了只打印）
const SPACE = "夜鹿-四平台后台数据（常驻）";
const entry = (await listTaskSpaces()).find((s) => s.name === SPACE);
if (!entry) throw new Error(`没找到 Space「${SPACE}」，请本人在 ego 里建好并登录四个后台`);
const task = entry.ownership === "user" ? await claimTaskSpace(entry.id)
  : entry.ownership === "agentDelegatedToUser" ? await takeOverTaskSpace(entry.id)
  : await taskSpace(entry.id);
for (const t of await task.tabs()) if (!t.label) await task.adopt(t.page);
const tabs = await task.tabs();
const keep = tabs.map((t) => t.label);
const find = (host) => { const t = tabs.find((x) => x.url.includes(host)); if (!t) throw new Error(`Space 里没有 ${host} 标签页`); return task.page(t.label); };
const text = (p) => p.evaluate(() => document.body.innerText);
const needLogin = (t) => /扫码登录|登录后|立即登录|验证码/.test(t.slice(0, 3000));
const out = [];

// 抖音：作品管理
{
  const p = find("creator.douyin.com");
  await p.goto("https://creator.douyin.com/creator-micro/content/manage", { timeout: 45000 });
  await p.waitForTimeout(4000);
  let t = await text(p);
  if (needLogin(t)) { await task.handOff(); throw new Error("抖音要重新登录：请本人在 Space 里扫码后再跑"); }
  for (let i = 0; i < 25 && !t.includes("没有更多作品"); i++) {
    await p.mouse.move(700, 500); await p.mouse.wheel(0, 1500); await p.waitForTimeout(900); t = await text(p);
  }
  const total = +(t.match(/作品 \((\d+)\)/) || [])[1];
  const L = t.split("\n"); let title = "";
  const KEYS = { 播放: "views", 点赞: "likes", 评论: "comments", 分享: "shares", 收藏: "saves" };
  for (let i = 0; i < L.length; i++) {
    if (L[i].startsWith("ヨルシカ")) title = L[i].split("。")[0].trim();
    const m = L[i].match(/^(\d{4})年(\d+)月(\d+)日 (\d+:\d+)$/);
    if (!m) continue;
    const r = { platform: "抖音", date: `${m[1]}-${m[2].padStart(2, "0")}-${m[3].padStart(2, "0")}`, time: m[4], title };
    for (let j = i + 1; j < i + 22 && j < L.length - 1; j++) if (KEYS[L[j]] && !(KEYS[L[j]] in r)) r[KEYS[L[j]]] = L[j + 1];
    out.push(r);
  }
  const n = out.length;
  console.log(`抖音：读到 ${n} 篇，后台显示 ${total} 篇 ${n === total ? "✓" : "✗ 条数对不上"}`);
}

// 小红书：笔记管理（卡片五个数顺序：浏览、评论、点赞、收藏、分享）
{
  const p = find("creator.xiaohongshu.com");
  await p.goto("https://creator.xiaohongshu.com/new/note-manager", { timeout: 45000 });
  await p.waitForTimeout(5000);
  let t = await text(p);
  if (needLogin(t)) { await task.handOff(); throw new Error("小红书要重新登录：请本人在 Space 里扫码后再跑"); }
  const total = +(t.match(/全部 (\d+)/) || [])[1];
  const count = (s) => (s.match(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/gm) || []).length;
  for (let i = 0; i < 20 && count(t) < total; i++) {
    await p.evaluate(() => { for (const el of document.querySelectorAll("*")) if (el.scrollHeight > el.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(el).overflowY)) el.scrollTop = el.scrollHeight; window.scrollTo(0, document.body.scrollHeight); });
    await p.waitForTimeout(1500); t = await text(p);
  }
  const L = t.split("\n"); let n = 0;
  for (let i = 1; i < L.length; i++) {
    const m = L[i].match(/^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})$/);
    if (!m) continue;
    const [views, comments, likes, saves, shares] = L.slice(i + 1, i + 6);
    out.push({ platform: "小红书", date: m[1], time: m[2], title: L[i - 1].trim(), views, likes, saves, comments, shares }); n++;
  }
  console.log(`小红书：读到 ${n} 篇，后台显示 ${total} 篇 ${n === total ? "✓" : "✗ 条数对不上"}`);
}

await task.finish({ keep });

// 对台账：先按 平台＋日期＋标题 精确对；没对上的，同平台同日只剩一条台账行和一条后台帖时直接配对
// （后台标题会和台账不同，如抖音 11-18 13:33 那帖后台没有「（1）」；台账备注里的时间不准，不拿来对）
{
  const fs = await import("node:fs/promises");
  const parse = (s) => { const rows = []; let r = [], f = "", q = false;
    for (let i = 0; i < s.length; i++) { const c = s[i];
      if (q) { if (c === '"' && s[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
      else if (c === '"') q = true; else if (c === ",") { r.push(f); f = ""; } else if (c === "\n") { r.push(f); rows.push(r); r = []; f = ""; } else if (c !== "\r") f += c; }
    if (f || r.length) { r.push(f); rows.push(r); } return rows; };
  const [head, ...rows] = parse(await fs.readFile(`${HERE}/../ledger.csv`, "utf8"));
  const ix = (k) => head.indexOf(k);
  const led = rows.filter((r) => ["抖音", "小红书"].includes(r[ix("platform")])).map((r) => ({ platform: r[ix("platform")], date: r[ix("date")], title: r[ix("title")].trim(), used: false }));
  for (const o of out) { const l = led.find((x) => !x.used && x.platform === o.platform && x.date === o.date && x.title === o.title); if (l) { l.used = true; o.ledger_title = l.title; } }
  for (const o of out.filter((o) => !o.ledger_title)) {
    const ls = led.filter((x) => !x.used && x.platform === o.platform && x.date === o.date);
    const os = out.filter((y) => !y.ledger_title && y.platform === o.platform && y.date === o.date);
    if (ls.length === 1 && os.length === 1) { ls[0].used = true; o.ledger_title = ls[0].title; o.match = "按日期"; }
  }
  for (const plat of ["抖音", "小红书"]) {
    const os = out.filter((o) => o.platform === plat), ok = os.filter((o) => o.ledger_title).length;
    const miss = led.filter((x) => x.platform === plat && !x.used).map((x) => `${x.date} ${x.title}`);
    console.log(`${plat}：台账对上 ${ok}/${os.length} 篇 ${ok === os.length && !miss.length ? "✓" : "✗"}${miss.length ? "；台账里没读到：" + miss.join("、") : ""}`);
    for (const o of os.filter((o) => o.match)) console.log(`  按日期配对：后台「${o.title}」→ 台账「${o.ledger_title}」`);
  }
}
// 三天／七天快照：满 3 天、满 7 天（各宽限 2 天）那次读数写进台账 d3_*／d7_*，已有值不覆盖，见 ledger_snap.mjs
{
  const { fillSnapshots } = await import(`${HERE}/ledger_snap.mjs`);
  const d = new Date(), today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const log = await fillSnapshots(`${HERE}/../ledger.csv`, out, today);
  console.log(log.length ? `快照：\n  ${log.join("\n  ")}` : "快照：今天没有满 3／7 天要写的帖");
}
const cols = ["platform", "date", "time", "title", "ledger_title", "views", "likes", "saves", "comments", "shares"];
const csv = [cols.join(","), ...out.map((r) => cols.map((c) => `"${String(r[c] ?? "").replace(/"/g, '""')}"`).join(","))].join("\n") + "\n";
if (ARGS[0]) { const fs = await import("node:fs/promises"); await fs.writeFile(ARGS[0], csv); console.log(`已写 ${ARGS[0]}`); }
console.log(csv);
