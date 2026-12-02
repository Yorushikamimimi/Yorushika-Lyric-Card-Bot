// 网页代填：新开标签页填好图、标题、正文、话题、AI 声明（和定时），停在发布页截图。绝不点「发布」。
// 跑法：sh publish/ego/run.sh fill_post dy|xhs <成品文件夹（如 …/抖音）> <文案.txt> ["YYYY-MM-DD HH:MM"]
const [plat, folder, captionFile, when] = ARGS;
if (!["dy", "xhs"].includes(plat) || !folder || !captionFile) throw new Error("参数：dy|xhs 成品文件夹 文案.txt [定时]");
const fs = await import("node:fs/promises");
const path = await import("node:path");

// 文案.txt：「标题：」「抖音标题（限 20 字）：」开头两行，空行后是正文，# 开头的一行是话题，「——」以下是给本人的备注不贴
const raw = (await fs.readFile(captionFile, "utf8")).split("——")[0];
const lines = raw.split("\n");
const pick = (re) => (lines.find((l) => re.test(l)) || "").replace(re, "").trim();
const title = (plat === "dy" && pick(/^抖音标题[^：]*：/)) || (plat === "xhs" && pick(/^小红书标题[^：]*：/)) || pick(/^标题：/);
const tagLine = lines.find((l) => /^#\S/.test(l.trim())) || "";
const allTopics = tagLine.trim().split(/\s+/).map((t) => t.replace(/^#/, "")).filter(Boolean);
// 抖音最多 5 个话题（第 6 个起只剩纯文字，12-02 实测）
const topics = plat === "dy" ? allTopics.slice(0, 5) : allTopics;
const droppedTopics = allTopics.slice(topics.length);
const body = lines.filter((l) => !/^(抖音|小红书)?标题/.test(l) && l !== tagLine).join("\n").trim();
if (!title) throw new Error("文案里没找到「标题：」");
if (plat === "dy" && [...title].length > 20) throw new Error(`抖音标题超 20 字：${title}`);
// 小红书标题限 20：全角算 1、半角算 0.5（12-02 实测「23 / 20」）
const xhsLen = [...title].reduce((n, c) => n + (c.charCodeAt(0) < 0x100 ? 0.5 : 1), 0);
if (plat === "xhs" && Math.ceil(xhsLen) > 20) throw new Error(`小红书标题超 20 字（约 ${Math.ceil(xhsLen)}）：${title}，请在文案里加「小红书标题：」行或改短`);
const files = (await fs.readdir(folder)).filter((f) => /\.(png|jpe?g|webp)$/i.test(f)).sort().map((f) => path.join(folder, f));
if (!files.length) throw new Error(`${folder} 里没有图片`);
console.log({ plat, title, topics, files: files.map((f) => path.basename(f)), when: when || "不定时" });

const NAME = "夜鹿-发帖代填";
const entry = (await listTaskSpaces()).find((s) => s.name === NAME);
const task = !entry ? await taskSpace(NAME) : entry.ownership === "user" ? await claimTaskSpace(entry.id)
  : entry.ownership === "agentDelegatedToUser" ? await takeOverTaskSpace(entry.id) : await taskSpace(entry.id);
const page = await task.newPage();
const URL = plat === "dy" ? "https://creator.douyin.com/creator-micro/content/upload?default-tab=3"
  : "https://creator.xiaohongshu.com/publish/publish?source=official&target=image";
await page.goto(URL, { timeout: 45000 });
await page.waitForTimeout(4000);
const pageText = () => page.evaluate(() => document.body.innerText);
if (/扫码登录|立即登录|验证码/.test((await pageText()).slice(0, 3000))) { await task.handOff(); throw new Error("要登录或验证：请本人在 ego「夜鹿-发帖代填」里处理后重跑"); }
// 按文字点元素（用页面内 click，避开真实鼠标让抖音卡死的问题）
const jsClick = (txt, exact = true) => page.evaluate(({ txt, exact }) => {
  const els = [...document.querySelectorAll("body *")].filter((e) => e.offsetParent && (exact ? e.textContent.trim() === txt : e.textContent.includes(txt)));
  const el = els.sort((a, b) => a.textContent.length - b.textContent.length)[0];
  if (el) el.click(); return !!el;
}, { txt, exact });
const warn = [];
if (droppedTopics.length) warn.push(`抖音最多 5 个话题，没加：${droppedTopics.map((t) => "#" + t).join(" ")}`);

// 1. 上传：单个 input[type=file]，一次传完，顺序照文件名
await page.setInputFiles("input[type=file]", files);
await page.waitForTimeout(3000 + files.length * 2500);

// 2. 标题、正文、话题
if (plat === "dy") {
  await page.waitForSelector('input[placeholder="添加作品标题"]', { timeout: 60000 });
  await page.fill('input[placeholder="添加作品标题"]', title);
  await page.click("[contenteditable=true]");
  await page.keyboard.paste(body + "\n");
  for (const t of topics) { await page.keyboard.type("#" + t); await page.waitForTimeout(800); await page.keyboard.press("Space"); await page.waitForTimeout(400); }
} else {
  await page.waitForSelector('input[placeholder="填写标题会有更多赞哦"]', { timeout: 60000 });
  await page.fill('input[placeholder="填写标题会有更多赞哦"]', title);
  await page.click(".tiptap.ProseMirror");
  await page.keyboard.paste(body + "\n");
  for (const t of topics) {
    await page.keyboard.type("#" + t); await page.waitForTimeout(1500);
    const first = await page.evaluate(() => { const el = document.querySelector("[class*=suggest] [class*=item], [class*=topic] li, [class*=mention] li"); return el ? el.textContent.trim() : ""; });
    if (first && !first.replace(/^#/, "").startsWith(t)) warn.push(`话题「${t}」联想第一项是「${first.slice(0, 20)}」，请核`);
    await page.keyboard.press("Enter"); await page.waitForTimeout(500);
  }
}

// 3. AI 声明（12-02 实测：抖音要点弹窗里的 radio 再点确定；小红书下拉框页面内 click 打不开，要按坐标真点）
if (plat === "dy") {
  await page.evaluate(() => document.querySelector("[class^=selectBox-]")?.click());
  await page.waitForTimeout(1500);
  await page.evaluate(() => {
    const leaf = [...document.querySelectorAll("label")].find((l) => l.innerText.trim() === "内容由AI生成");
    leaf?.querySelector("input[type=radio]")?.click();
  });
  await page.waitForTimeout(600);
  await page.evaluate(() => { const b = [...document.querySelectorAll("button")].find((b) => b.innerText.trim() === "确定" && b.getBoundingClientRect().width > 0 && !b.disabled); b?.click(); });
  await page.waitForTimeout(1200);
  const v = await page.evaluate(() => document.querySelector("[class^=selectBox-]")?.innerText.trim());
  if (v !== "内容由AI生成") warn.push(`抖音自主声明没选上（现在是「${v}」），请本人选「内容由AI生成」`);
} else {
  const r = await page.evaluate(() => { const el = document.querySelector(".declaration-control .d-select"); if (!el) return null; el.scrollIntoView({ block: "center" }); return true; });
  await page.waitForTimeout(600);
  const box = r && await page.evaluate(() => { const b = document.querySelector(".declaration-control .d-select").getBoundingClientRect(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; });
  if (box) { await page.mouse.click(box.x, box.y, { label: "打开小红书内容类型声明" }); await page.waitForTimeout(1200); await jsClick("笔记含AI合成内容"); await page.waitForTimeout(800); }
  const v = await page.evaluate(() => document.querySelector(".declaration-control")?.innerText.trim());
  if (v !== "笔记含AI合成内容") warn.push(`小红书 AI 声明没选上（现在是「${v}」），请本人在内容设置里选「笔记含AI合成内容」`);
}
await page.waitForTimeout(800);

// 4. 定时（未实测：控件找不到就留给本人选，不报错）
if (when) {
  if (plat === "xhs") { await jsClick("更多设置", false); await page.waitForTimeout(800); }
  const switched = plat === "dy" ? await jsClick("定时发布") : await page.evaluate(() => {
    const lab = [...document.querySelectorAll("body *")].find((e) => e.offsetParent && e.textContent.trim() === "定时发布");
    const sw = lab && (lab.parentElement.querySelector("[class*=switch], input[type=checkbox]") || lab.closest("div")?.parentElement?.querySelector("[class*=switch]"));
    if (sw) sw.click(); return !!sw;
  });
  await page.waitForTimeout(1000);
  const filled = switched && await page.evaluate((v) => {
    const inp = [...document.querySelectorAll("input")].find((i) => i.offsetParent && /日期|时间/.test(i.placeholder || ""));
    if (!inp) return false;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(inp, v);
    inp.dispatchEvent(new Event("input", { bubbles: true })); inp.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }, when);
  if (filled) { await page.keyboard.press("Enter"); await page.waitForTimeout(800); }
  else warn.push(`定时没填上，请本人在页面选「定时发布」${when}`);
}

if (plat === "dy") warn.push("配乐脚本不选：请本人点「选择音乐」挑 ヨルシカ 曲");
// 核图数、标题、话题
const chk = await page.evaluate((plat) => plat === "dy"
  ? { imgs: +(document.body.innerText.match(/已添加(\d+)张图片/) || [])[1], title: document.querySelector('input[placeholder="添加作品标题"]')?.value, topics: document.querySelector("[contenteditable=true]")?.querySelectorAll("[data-mention]").length }
  : { imgs: +(document.body.innerText.match(/图片编辑\s*(\d+)\/\d+/) || [])[1], title: document.querySelector('input[placeholder="填写标题会有更多赞哦"]')?.value }, plat);
if (chk.imgs !== files.length) warn.push(`图数不对：页面 ${chk.imgs}／文件夹 ${files.length}`);
if (chk.title !== title) warn.push(`标题没填对：页面「${chk.title}」`);
if (plat === "dy" && chk.topics !== topics.length) warn.push(`话题只变蓝 ${chk.topics}／${topics.length} 个，请核`);
console.log({ check: chk });

// 5. 截图，停在发布页，不点发布
const shot = path.join(path.dirname(folder), `代填-${plat}.png`);
await page.screenshot({ path: shot, fullPage: true });
console.log({ screenshot: shot, page: page.label, space: task.spaceId, warn });
console.log("已停在发布页：请本人核对后亲手点「发布」或「定时发布」。");
await task.finish({ keep: [page.label] });
