// 读数据：只读抖音、小红书后台、X 主页和 Instagram 成效分析页，按帖输出 日期｜标题｜数字。不点任何按钮。X、IG 行最新累计由本脚本直接写台账。
// 跑法：sh publish/ego/run.sh read_stats [输出.csv]（ARGS[0] 可省，省了只打印）
const SPACE = "夜鹿-四平台后台数据（常驻）";
const entry = (await listTaskSpaces()).find((s) => s.name === SPACE);
if (!entry) throw new Error(`没找到 Space「${SPACE}」，请本人在 ego 里建好并登录四个后台`);
const task = entry.ownership === "user" ? await claimTaskSpace(entry.id)
  : entry.ownership === "agentDelegatedToUser" ? await takeOverTaskSpace(entry.id)
  : await useTaskSpace(entry.id);
for (const t of await task.tabs()) if (!t.label) await task.adopt(t.page);
const tabs = await task.tabs();
const keep = tabs.map((t) => t.label);
const find = (host) => { const t = tabs.find((x) => x.url.includes(host)); if (!t) throw new Error(`Space 里没有 ${host} 标签页`); return task.page(t.label); };
const text = (p) => p.evaluate(() => document.body.innerText);
const needLogin = (t) => /扫码登录|登录后|立即登录|验证码/.test(t.slice(0, 3000));
const out = [];
const { douyinRows, matchTitles, validStats, xArticles, scanXTimeline } = await import(`${HERE}/stats_match.mjs`);
let complete = true;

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
  const cards = await p.evaluate(() => [...document.querySelectorAll('[class*="creator-work-card__body-"]')].map(el => ({
    caption: el.querySelector('[class*="creator-work-card__title-"]')?.innerText || "", body: el.innerText
  })));
  out.push(...douyinRows(cards));
  const n = out.length;
  complete &&= total > 0 && n === total;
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
  complete &&= total > 0 && n === total;
  console.log(`小红书：读到 ${n} 篇，后台显示 ${total} 篇 ${n === total ? "✓" : "✗ 条数对不上"}`);
}

// X：主页时间线（12-14 加）。免费号没有单帖后台，数取自主页每条帖子页面数据里的 tweet 对象（只读）：
// views＝浏览、likes＝favorite_count、saves＝bookmark_count、comments＝reply_count（含自己那条曲目回复）、
// shares＝retweet_count＋quote_count（X 界面「转发」数）。自回复（in_reply_to 有值）只计数不入表。
// 「后台显示」是主页头的「N posts」，含自回复；读到的正帖＋自回复应等于它。
{
  const t0 = tabs.find((x) => x.url.includes("x.com"));
  if (!t0) throw new Error("Space 里没有 x.com 标签页");
  const p = task.page(t0.label);
  await p.goto("https://x.com/Yorushikamimi/with_replies", { timeout: 45000 }); // 「帖子」页会把部分自回复折叠掉，「回复」页才全
  await p.waitForFunction(() => (document.querySelector("article") && /[\d,]+ posts/i.test(document.body.innerText))
    || /Sign in|Log in|登录/.test(document.body.innerText.slice(0, 1500)), undefined, { timeout: 30000 })
    .catch(err => console.log("X 首屏等待异常", err.message));
  const head = await text(p);
  if (/Sign in|Log in|登录/.test(head.slice(0, 1500)) && !/Edit profile|编辑个人资料/.test(head)) { await task.handOff(); throw new Error("X 要重新登录：请本人在 Space 里登录后再跑"); }
  const total = +((head.match(/([\d,]+) posts/i) || [])[1] || "").replace(/,/g, "");
  const seen = new Map();
  const grab = () => p.evaluate(xArticles);
  const mineCount = () => [...seen.values()].filter(r => !r.user || r.user === "Yorushikamimi").length;
  const advance = async () => {
    const previous = await p.evaluate(() => [...document.querySelectorAll("article time")].map(t => t.dateTime).join());
    await p.mouse.move(700, 500); await p.mouse.wheel(0, 1500, { label: "下滚读取夜鹿帖子" });
    await p.waitForFunction(last => [...document.querySelectorAll("article time")].map(t => t.dateTime).join() !== last,
      previous, { timeout: 3500 }).catch(err => console.log("X 列表未更新", err.message));
  };
  const scrollScan = () => scanXTimeline({ seen, grab, advance, isComplete: () => total > 0 && mineCount() >= total });
  await scrollScan();
  // 12-26 修：无自回复的新主帖可能不在 /with_replies 页显示，总数未齐时再扫一遍主页 /Yorushikamimi 补抓。
  await p.goto("https://x.com/Yorushikamimi", { timeout: 45000 }); // 放回主页（未齐时顺便补扫）
  if (!total || mineCount() < total) {
    await p.waitForFunction(() => document.querySelector("article"), undefined, { timeout: 20000 }).catch(() => {});
    await scrollScan();
  }
  if (!seen.size) console.log("X 无可解析记录，当前 article 数", await p.evaluate(() => document.querySelectorAll("article").length));
  const mine = [...seen.values()].filter((r) => !r.user || r.user === "Yorushikamimi");
  const posts = mine.filter((r) => !r.reply), replies = mine.length - posts.length;
  for (const r of posts) {
    const ms = typeof r.created === "number" ? r.created : Date.parse(r.created || "");
    const d = Number.isFinite(ms) ? new Date(ms + 8 * 3600e3).toISOString() : ""; // 北京时间；读不到日期留空，下面按链接从台账补
    out.push({ platform: "X", date: d.slice(0, 10), time: d.slice(11, 16), title: r.text.trim(), url: `https://x.com/Yorushikamimi/status/${r.id}`, views: r.views ?? "", likes: r.likes, saves: r.saves, comments: r.comments, shares: r.shares });
  }
  complete &&= total > 0 && posts.length + replies === total;
  console.log(`X：读到 ${posts.length} 篇（另自回复 ${replies} 条），后台显示 ${total} 篇 ${posts.length + replies === total ? "✓" : "✗ 条数对不上"}`);
}

// Instagram（12-14 本人允许看「查看成效分析」后加）：那个按钮其实是跳到 /insights/media/<编号>/ 的只读页，
// 脚本直接打开这个地址（编号由帖子短码换算），不点按钮。个人账号，免费；页面给获赞、评论、收藏、分享，
// 浏览量显示「--」（12-14 七帖都是），按规则读不到就留空。「后台显示」是主页头「N帖子」。
{
  const t0 = tabs.find((x) => x.url.includes("instagram.com"));
  if (!t0) throw new Error("Space 里没有 instagram.com 标签页");
  const p = task.page(t0.label);
  await p.goto("https://www.instagram.com/yorushikamimimi/", { timeout: 45000 });
  await p.waitForTimeout(5000);
  let t = await text(p);
  if (!/编辑主页|Edit profile/.test(t)) { await task.handOff(); throw new Error("Instagram 要重新登录：请本人在 Space 里登录后再跑"); }
  const total = +((t.match(/([\d,]+)\s*帖子/) || t.match(/([\d,]+)\s*posts/i) || [])[1] || "").replace(/,/g, "");
  const codes = new Set();
  for (let i = 0, still = 0; i < 20 && still < 3; i++) {
    const b = codes.size;
    for (const h of await p.evaluate(() => [...document.querySelectorAll('a[href*="/p/"],a[href*="/reel/"]')].map((a) => a.getAttribute("href")))) { const m = h.match(/\/(?:p|reel)\/([\w-]+)/); if (m) codes.add(m[1]); }
    still = codes.size === b ? still + 1 : 0;
    if (codes.size >= total) break;
    await p.mouse.move(700, 500); await p.mouse.wheel(0, 2500); await p.waitForTimeout(1500);
  }
  const A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
  const mediaId = (sc) => { let n = 0n; for (const c of sc.slice(0, 11)) n = n * 64n + BigInt(A.indexOf(c)); return n.toString(); };
  const num = (s, re) => { const v = (s.match(re) || [])[1]; return v === undefined || v === "--" ? "" : v.replace(/,/g, ""); };
  let n = 0;
  for (const sc of codes) {
    let r;
    for (let tries = 0; tries < 3; tries++) {
      if (tries) await p.waitForTimeout(2000);
      await p.goto(`https://www.instagram.com/insights/media/${mediaId(sc)}/`, { timeout: 45000 });
      await p.waitForFunction(() => /获赞数\n[\d,]+/.test(document.body.innerText), undefined, { timeout: 20000 }).catch(() => {});
      const s = await text(p);
      r = { platform: "Instagram", date: "", time: "", title: "", url: `https://www.instagram.com/yorushikamimimi/p/${sc}/`,
        views: num(s, /浏览量\n浏览量\n(\S+)/), likes: num(s, /获赞数\n(\S+)/), comments: num(s, /评论数\n(\S+)/), saves: num(s, /收藏次数\n(\S+)/), shares: num(s, /分享次数\n(\S+)/) };
      if (r.likes !== "") break;
    }
    if (r.likes === "") console.log(`  Instagram ${sc}：成效分析页重试后仍没读到数`); else n++;
    out.push(r);
  }
  await p.goto("https://www.instagram.com/yorushikamimimi/", { timeout: 45000 }); // 放回主页
  complete &&= total > 0 && n === total && codes.size === total;
  console.log(`Instagram：读到 ${n} 篇，后台显示 ${total} 篇 ${n === total && codes.size === total ? "✓" : "✗ 条数对不上"}`);
}

await task.finish({ keep });

// 对台账：标题不符时禁止只凭日期配对。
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
  matchTitles(out, led);
  for (const plat of ["抖音", "小红书"]) {
    const os = out.filter((o) => o.platform === plat), ok = os.filter((o) => o.ledger_title).length;
    const miss = led.filter((x) => x.platform === plat && !x.used).map((x) => `${x.date} ${x.title}`);
    complete &&= ok === os.length && !miss.length;
    console.log(`${plat}：台账对上 ${ok}/${os.length} 篇 ${ok === os.length && !miss.length ? "✓" : "✗"}${miss.length ? "；台账里没读到：" + miss.join("、") : ""}`);
    for (const o of os.filter(o => !o.ledger_title)) console.log(`  未匹配：${plat} ${o.date}「${o.title}」`);
  }
  // X、Instagram 按链接里的帖子编号对台账（X 的 status 编号、IG 的 /p/ 短码）；对不上的两边都列出来，不硬配
  const pk = (u) => (String(u).match(/status\/(\d+)|\/(?:p|reel)\/([\w-]+)/) || []).slice(1).find(Boolean);
  for (const plat of ["X", "Instagram"]) {
    const ledP = rows.filter((r) => r[ix("platform")] === plat).map((r) => ({ date: r[ix("date")], title: r[ix("title")].trim(), id: pk(r[ix("url")]), used: false }));
    const os = out.filter((o) => o.platform === plat);
    for (const o of os) { const l = ledP.find((x) => !x.used && x.id && x.id === pk(o.url)); if (l) { l.used = true; o.ledger_title = l.title; if (!o.date) o.date = l.date; else if (l.date !== o.date) o.date_note = `台账日期 ${l.date}`; } }
    const ok = os.filter((o) => o.ledger_title).length, miss = ledP.filter((x) => !x.used);
    complete &&= ok === os.length && !miss.length;
    console.log(`${plat}：台账对上 ${ok}/${os.length} 篇 ${ok === os.length && !miss.length ? "✓" : "✗"}${miss.length ? "；台账里没读到：" + miss.map((x) => `${x.date} ${x.title}`).join("、") : ""}`);
    for (const o of os.filter((o) => !o.ledger_title)) console.log(`  后台有、台账没有：${o.date || "日期未知"} ${o.url}「${o.title}」`);
    for (const o of os.filter((o) => o.date_note)) console.log(`  日期不一致（按链接已对上）：${o.date} ${o.ledger_title}（${o.date_note}）`);
  }
}
if (!complete || !validStats(out)) {
  const invalid = out.filter(r => !validStats([r])).map(r => [r.platform, r.date, r.title].join(" "));
  throw new Error("✗ 四平台总数、配对或指标不完整，未写台账及输出 CSV。" + invalid.join("、"));
}
// X、IG 最新累计：read_stats 自己写台账 X／Instagram 行的 views/likes/saves/comments/shares/read_date（定时任务只写抖音、小红书），见 ledger_snap.mjs
{
  const { fillLatest } = await import(`${HERE}/ledger_snap.mjs`);
  const d = new Date(), today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const log = await fillLatest(`${HERE}/../ledger.csv`, out.filter((o) => ["X", "Instagram"].includes(o.platform)), today);
  console.log(`X／IG 最新累计：${log.join("；")}`);
}
// 三天／七天快照：满 3 天、满 7 天（各宽限 2 天）那次读数写进台账 d3_*／d7_*，已有值不覆盖，见 ledger_snap.mjs
{
  const { fillSnapshots } = await import(`${HERE}/ledger_snap.mjs`);
  const d = new Date(), today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const log = await fillSnapshots(`${HERE}/../ledger.csv`, out, today);
  console.log(log.length ? `快照：\n  ${log.join("\n  ")}` : "快照：今天没有满 3／7 天要写的帖");
}
const cols = ["platform", "date", "time", "title", "ledger_title", "url", "views", "likes", "saves", "comments", "shares"];
const csv = [cols.join(","), ...out.map((r) => cols.map((c) => `"${String(r[c] ?? "").replace(/"/g, '""')}"`).join(","))].join("\n") + "\n";
if (ARGS[0]) { const fs = await import("node:fs/promises"); await fs.writeFile(ARGS[0], csv); console.log(`已写 ${ARGS[0]}`); }
console.log(csv);
