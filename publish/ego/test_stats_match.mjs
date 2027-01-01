import test from "node:test";
import assert from "node:assert/strict";
import { douyinRows, matchTitles, validStats, xArticles, scanXTimeline } from "./stats_match.mjs";

const card = (day, caption, stats = "") => ({ caption, body: `2026年12月${day}日 15:48\n${stats}` });
const row = (date, title) => ({ platform: "抖音", date, title });

test("抖音每卡独立取数，不继承上一帖标题或下一帖指标", () => {
  const rows = douyinRows([card(19, "ヨルシカ 表情包。内容"), card(18, "五场夜鹿巡演，你去过哪一站？。正文", "播放\n497"),
    card(17, "假装自己抢到了 suis 的第一排 ヨルシカ（夜鹿）五场 Live。", "播放\n229\n点赞\n11"), card(16, "")]);
  const ledger = ["ヨルシカ 表情包", "五场夜鹿巡演，你去过哪一站？", "假装自己抢到了 suis 的第一排"].map((t,i) => row("2026-12-"+(19-i), t));
  matchTitles(rows, ledger);
  assert.deepEqual(rows.map(o=>o.ledger_title), [...ledger.map(l=>l.title), undefined]);
  assert.equal(rows[1].views, "497");
  assert.equal(rows[1].likes, undefined);
  assert.equal(rows[3].title, "");
});

test("同日唯一仍拒绝串题，重复、歧义也不配", () => {
  const date = "2026-12-18";
  for (const [titles, ledger] of [[["表情包"],["巡演"]], [["A B C"],["A","A B"]], [["A","A"],["A"]]]) {
    const rows = titles.map(t => row(date,t));
    matchTitles(rows,ledger.map(t => row(date,t)));
    assert.ok(rows.every(r=>!r.ledger_title));
  }
});

test("历史标题例外限定在 11-18", () => {
  const rows = ["2026-11-18","2026-11-19"].map(d=>row(d,"ヨルシカ「前世」2024"));
  matchTitles(rows, rows.map(r=>row(r.date,r.title+"（1）")));
  assert.deepEqual(rows.map(r=>r.ledger_title),[rows[0].title+"（1）",undefined]);
});

test("IG 浏览空值允许，其他缺数或无效读数拦截", () => {
  const ig = {platform:"Instagram", views:"", likes:0, comments:0, shares:0, saves:"1,012"};
  assert.ok(validStats([ig]));
  assert.ok(!validStats([{...ig,platform:"X"}]));
  assert.ok(!validStats([{...ig,shares:NaN}]));
});

test("X 主页前四屏与回复页重叠，继续滚到缺少的正帖并按 ID 去重", async () => {
  const seen = new Map();
  const scan = async pages => {
    let index = 0;
    await scanXTimeline({ seen, grab: () => pages[index].map(id => ({ id })),
      advance: () => index++, isComplete: () => seen.size === 6 });
  };
  await scan([["a","b","c","d","reply"], [], [], []]);
  await scan([["a"], ["a","b"], ["c"], ["d"], ["d","missing"]]);
  assert.deepEqual([...seen.keys()], ["a","b","c","d","reply","missing"]);
});

test("X 连续三次未见新 ID 就停止，保留缺口供总数核对", async () => {
  const seen = new Map();
  let advances = 0;
  await scanXTimeline({ seen, grab: () => [{id:"a"}], advance: () => advances++, isComplete: () => false });
  assert.equal(advances, 3);
  assert.equal(seen.size, 1);
});

test("X 同屏两版结构、正帖和回复、缺字段", t => {
  const counts = {favorite_count:2, bookmark_count:0, reply_count:1, retweet_count:2, quote_count:1};
  const store = {tweet:{rest_id:"2",counts:{__ref:"counts"},legacy:{__ref:"legacy"},views:{__ref:"views"}},
    counts, legacy:{conversation_id_str:"1"},views:{count:"33"}};
  const environment = {getStore:()=>({getSource:()=>({get:id=>store[id]})})};
  const article = (tweet, env) => ({innerText:"", __reactFiberTest:{memoizedProps:{tweet,environment:env}}});
  const direct = article({...counts,id_str:"1",conversation_id_str:"1",views:{count:"10"}});
  let articles = [direct];
  globalThis.document = {querySelectorAll:()=>articles};
  t.after(()=>{delete globalThis.document});
  assert.equal(xArticles()[0].id,"1");
  articles = [direct,article({__id:"tweet"},environment),article({})];
  assert.deepEqual(xArticles().map(r=>[r.id,!!r.reply,r.views,r.shares]),[["1",false,"10",3],["2",true,"33",3]]);
});
