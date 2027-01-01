// 只取同一张作品卡内的标题、发布时间和数字。结构变化时留缺口，让总数/匹配检查拦截。
export function douyinRows(cards) {
  const keys = { 播放: "views", 点赞: "likes", 评论: "comments", 分享: "shares", 收藏: "saves" };
  const rows = [];
  for (const { caption, body } of cards) {
    const lines = body.split("\n").map(s => s.trim());
    const i = lines.findIndex(s => /^\d{4}年\d+月\d+日 \d+:\d+$/.test(s));
    if (i < 0) continue;
    const [y, m, d, time] = lines[i].split(/[年月]|日 /);
    const row = { platform: "抖音", date: [y, m.padStart(2, "0"), d.padStart(2, "0")].join("-"),
      time, title: caption.split("。")[0].trim() };
    for (let j = i + 1; j < lines.length - 1; j++) {
      const key = keys[lines[j]];
      if (key && !(key in row)) row[key] = lines[j + 1];
    }
    rows.push(row);
  }
  return rows;
}

export function matchTitles(out, led) {
  const candidates = out.map(o => {
    const day = led.filter(l => l.platform === o.platform && l.date === o.date && l.title);
    const exact = day.filter(l => l.title === o.title);
    if (exact.length || o.platform !== "抖音") return exact;
    // 有些作品的标题和正文只隔一个空格。唯一已核实的旧编号差异限定到具体日期和作品。
    return day.filter(l => o.title.startsWith(l.title + " ") ||
      (o.date === "2026-11-18" && o.title === "ヨルシカ「前世」2024" && l.title === o.title + "（1）"));
  });
  candidates.forEach((ls, i) => {
    if (ls.length !== 1 || candidates.some((other, j) => i !== j && other.includes(ls[0]))) return;
    ls[0].used = true;
    out[i].ledger_title = ls[0].title;
  });
}

// 两个列表按帖子 ID 合并，滚动进度单独计。主页前几屏往往全在回复页出现过。
export async function scanXTimeline({ seen, grab, advance, isComplete }) {
  const localIds = new Set();
  for (let page = 0, still = 0; page < 40; page++) {
    if (page > 0) await advance();
    const before = localIds.size;
    for (const r of await grab()) {
      localIds.add(r.id);
      seen.set(r.id, r);
    }
    still = localIds.size === before ? still + 1 : 0;
    if (isComplete() || still >= 3) break;
  }
}

export function validStats(rows) {
  return rows.every(r => ["views", "likes", "saves", "comments", "shares"].every(k =>
    (k === "views" && r.platform === "Instagram" && r[k] === "") ||
    /^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(String(r[k]))));
}

// 12-17 X 网页改版（Relay）：tweet 属性只剩片段引用，数改从页面自带的 Relay 数据仓按记录号读：
// Tweet.counts（reply/retweet/favorite/quote/bookmark_count）、Tweet.views.count、legacy.created_at_ms、
// legacy.conversation_id_str（≠ 自身 rest_id 即自回复）、core→user_results→result→core.screen_name；正文首行取页面文字。
export function xArticles() {
  const arts = [...document.querySelectorAll("article")];
  const fk = (a) => Object.keys(a).find((k) => k.startsWith("__reactFiber"));
  let env;
  for (const a of arts) {
    for (let f = a[fk(a)], d = 0; f && d < 400 && !env; f = f.return, d++) {
      const mp = f.memoizedProps;
      if (mp && mp.value && mp.value.environment && mp.value.environment.getStore) env = mp.value.environment;
      else if (mp && mp.environment && mp.environment.getStore) env = mp.environment;
    }
    if (env) break;
  }
  const src = env?.getStore().getSource();
  const ref = (o, key) => o && o[key] && o[key].__ref ? src.get(o[key].__ref) : null;
  return arts.map((a) => {
    let tw;
    for (let f = a[fk(a)], d = 0; f && d < 60 && !tw; f = f.return, d++) {
      const t = f.memoizedProps?.tweet;
      if (t?.id_str || (t?.__id && src?.get(t.__id)?.rest_id)) tw = t;
    }
    if (!tw) return null;
    // X 同时存在直出 tweet 和 Relay 引用两版，按每条帖子实际字段识别。
    const direct = !!tw.id_str;
    const rec = direct ? tw : src.get(tw.__id);
    const id = direct ? tw.id_str : rec.rest_id;
    const leg = direct ? tw : ref(rec, "legacy") || {};
    const c = direct ? tw : ref(rec, "counts") || {};
    const v = direct ? tw.views || {} : ref(rec, "views") || {};
    const ucore = direct ? (tw.user?.legacy || tw.user || {}) :
      ref(ref(ref(ref(rec, "core"), "user_results"), "result"), "core") || {};
    const lines = a.innerText.split("\n").map((s) => s.trim()).filter(Boolean);
    const hi = lines.findIndex((s) => s.startsWith("@"));
    const n = (x) => (x === undefined || x === null ? undefined : +x);
    return { id, reply: leg.in_reply_to_status_id_str || (leg.conversation_id_str !== id && leg.conversation_id_str),
      created: direct ? tw.created_at : n(leg.created_at_ms), user: ucore.screen_name || tw.user?.screen_name || "",
      text: tw.full_text?.split("\n")[0] || (hi >= 0 ? lines[hi + 2] || "" : ""),
      views: v.count, likes: n(c.favorite_count), saves: n(c.bookmark_count), comments: n(c.reply_count),
      shares: n(c.retweet_count) + n(c.quote_count) };
  }).filter(Boolean);
}
