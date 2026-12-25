(() => {
  const $ = id => document.getElementById(id);
  const state = {
    meta: null,
    posts: [],
    candidates: [],
    captureSources: [],
    currentPost: null,
    currentSlideIdx: 0,
    pickedCandidate: null,
    pickedMediaId: "",
    capMediaId: "",
    capTimer: null,
    renderTimer: null,
    renderedUrl: "",
    showingOrig: false,
    inited: false,
  };

  function fmtTime(sec) {
    const s = Math.max(0, Math.floor(sec || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    return h > 0
      ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`
      : `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
  }

  function guessTourId(text) {
    const s = String(text || "");
    if (s.includes("2021")) return "zense2021";
    if (s.includes("2022") || s.includes("月光")) return "gekkou2022";
    if (s.includes("月猫") || s.includes("月と猫")) return "tsukineko2024";
    if (s.includes("2024") && s.includes("前世")) return "zense2024";
    if (s.includes("2025") || s.includes("盗作")) return "tousaku2025";
    return $("diy-tour").value || "tousaku2025";
  }

  function syncTourFields(tourId, keepSong = false) {
    const tour = state.meta?.tours.find(t => t.id === tourId) || state.meta?.tours[0];
    if (!tour) return;
    $("diy-tour").value = tour.id;
    const sp = $("diy-song-preset");
    sp.innerHTML = "";
    for (const s of tour.songs) {
      const o = document.createElement("option");
      o.value = s; o.textContent = s;
      sp.appendChild(o);
    }
    if (!keepSong) $("diy-song").value = tour.songs[0] || "";
    $("diy-costume").value = tour.default_costume;
  }

  function syncTemplateVisibility() {
    const tpl = $("diy-tpl-select").value;
    $("diy-vinyl-wrap").hidden = tpl !== "vinyl";
    $("diy-costume-wrap").hidden = tpl === "vinyl" || tpl === "magazine";
  }

  function currentSlide() {
    if (!state.currentPost) return null;
    return state.currentPost.slides[state.currentSlideIdx] || null;
  }

  function showSlidePreview() {
    const slide = currentSlide();
    const img = $("diy-preview-img");
    const empty = $("diy-empty");
    const cmp = $("diy-compare-btn");
    if (state.renderedUrl && !state.showingOrig) {
      img.src = state.renderedUrl;
      img.hidden = false;
      empty.hidden = true;
      cmp.hidden = !slide;
      cmp.textContent = "看换图前的原图";
      return;
    }
    if (slide) {
      img.src = (state.showingOrig ? slide.orig_url : (slide.replaced_url || slide.orig_url)) + `?t=${Date.now()}`;
      img.hidden = false;
      empty.hidden = true;
      cmp.hidden = !state.renderedUrl;
      cmp.textContent = "回到新换图预览";
    } else {
      img.hidden = true;
      empty.hidden = false;
      cmp.hidden = true;
    }
  }

  function renderSlideStrip() {
    const strip = $("diy-slide-strip");
    strip.innerHTML = "";
    if (!state.currentPost) return;
    state.currentPost.slides.forEach((s, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "diy-slide-item" + (idx === state.currentSlideIdx ? " active" : "") + (s.saved ? " saved" : "");
      const thumb = s.replaced_url || s.orig_url;
      btn.innerHTML = `<img src="${thumb}" alt=""><span>${s.label}</span>${s.saved ? "<i>✓</i>" : ""}`;
      btn.addEventListener("click", () => selectSlide(idx));
      strip.appendChild(btn);
    });
  }

  function selectSlide(idx) {
    if (!state.currentPost || !state.currentPost.slides.length) return;
    state.currentSlideIdx = Math.max(0, Math.min(idx, state.currentPost.slides.length - 1));
    state.renderedUrl = "";
    state.showingOrig = false;
    $("diy-save-btn").disabled = true;
    $("diy-download-link").hidden = true;
    const s = currentSlide();
    if (s) {
      const cleanTitle = s.label.replace(/^鹿\d+-\d+-/, "").replace(/^\d+-/, "");
      $("diy-title").value = cleanTitle;
      $("diy-status").textContent = `当前选中：${s.label}。点左边任意图片即可实时换图预览。`;
    }
    renderSlideStrip();
    showSlidePreview();
  }

  function selectPost(postId) {
    state.currentPost = state.posts.find(p => p.id === postId) || null;
    if (state.currentPost) {
      $("diy-tpl-select").value = state.currentPost.template;
      syncTemplateVisibility();
      selectSlide(0);
    } else {
      $("diy-slide-strip").innerHTML = "";
      state.renderedUrl = "";
      showSlidePreview();
    }
  }

  async function renderPreview(doSave = false) {
    if (!state.pickedCandidate && !state.pickedMediaId) return;
    const slide = currentSlide();
    $("diy-status").textContent = doSave ? "正在保存高清替换图…" : "正在实时合成预览…";
    $("diy-save-btn").disabled = true;
    try {
      const payload = {
        candidate_id: state.pickedMediaId ? "" : (state.pickedCandidate?.id || ""),
        media_id: state.pickedMediaId || "",
        template: $("diy-tpl-select").value,
        tour_id: $("diy-tour").value,
        song: $("diy-song").value,
        title: $("diy-title").value,
        subtitle: "",
        note: $("diy-note").value,
        costume: $("diy-costume").value,
        vinyl_color: $("diy-vinyl-color").value || "ocean",
        focus_x: parseFloat($("diy-fx").value),
        focus_y: parseFloat($("diy-fy").value),
        export: doSave,
        save_post_id: doSave && state.currentPost ? state.currentPost.id : "",
        save_filename: doSave && slide ? slide.filename : "",
      };
      const res = await fetch("/api/diy-render", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "合成失败");
      const data = await res.json();
      state.renderedUrl = `${data.preview}?t=${Date.now()}`;
      state.showingOrig = false;
      showSlidePreview();
      $("diy-save-btn").disabled = false;
      const dl = $("diy-download-link");
      dl.href = data.download;
      dl.download = data.filename || "diy.png";
      dl.hidden = false;
      if (doSave) {
        if (slide) {
          slide.replaced_url = state.renderedUrl;
          slide.saved = true;
          renderSlideStrip();
        }
        $("diy-status").textContent = `已保存替换：${data.saved_path || data.filename}（可点「下一张 →」继续）`;
      } else {
        $("diy-status").textContent = "新图已套上！不满意继续点左边换图，满意点「保存替换这张 ✓」。";
      }
    } catch (err) {
      $("diy-status").textContent = err.message;
      $("diy-save-btn").disabled = false;
    }
  }

  function scheduleRender() {
    if (!state.pickedCandidate && !state.pickedMediaId) return;
    clearTimeout(state.renderTimer);
    state.renderTimer = setTimeout(() => renderPreview(false), 180);
  }

  function renderLibGrid() {
    const grid = $("diy-grid");
    grid.innerHTML = "";
    const srcFilter = $("diy-src-filter").value;
    const favOnly = $("diy-fav-only").checked;
    const list = state.candidates.filter(c => (!srcFilter || c.source_label === srcFilter) && (!favOnly || c.favorite));
    $("diy-lib-count").textContent = `共 ${list.length} 张`;
    for (const c of list.slice(0, 150)) {
      const btn = document.createElement("button");
      btn.type = "button";
      const isAct = !state.pickedMediaId && state.pickedCandidate?.id === c.id;
      btn.className = "diy-thumb" + (isAct ? " active" : "");
      btn.innerHTML = `<img loading="lazy" src="${c.preview}" alt=""><span>${c.favorite ? "★ " : ""}${c.title || c.id}</span><small>${c.source_label || ""}</small>`;
      btn.addEventListener("click", () => {
        state.pickedCandidate = c;
        state.pickedMediaId = "";
        const guessed = guessTourId(`${c.source_label || ""} ${c.title || ""}`);
        if (guessed !== $("diy-tour").value) syncTourFields(guessed);
        renderLibGrid();
        renderPreview(false);
      });
      grid.appendChild(btn);
    }
  }

  async function grabCapFrame() {
    const vid = $("diy-cap-video").value;
    if (!vid) return;
    const ts = parseFloat($("diy-cap-time").value) || 0;
    $("diy-cap-tc").textContent = fmtTime(ts) + " 截取中…";
    try {
      const res = await fetch("/api/diy-grab-frame", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({source_id: vid, timestamp: ts}),
      });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "截帧失败");
      const data = await res.json();
      state.capMediaId = data.media_id;
      const img = $("diy-cap-img");
      img.src = data.preview;
      img.hidden = false;
      $("diy-cap-empty").hidden = true;
      $("diy-cap-apply").disabled = false;
      $("diy-cap-tc").textContent = `${data.timecode}${data.chapter ? " · " + data.chapter : ""}`;
    } catch (err) {
      $("diy-cap-tc").textContent = err.message;
    }
  }

  function scheduleGrab() {
    clearTimeout(state.capTimer);
    state.capTimer = setTimeout(grabCapFrame, 240);
  }

  function syncCapVideo() {
    const src = state.captureSources.find(s => s.id === $("diy-cap-video").value);
    if (!src) return;
    const slider = $("diy-cap-time");
    slider.max = Math.max(10, Math.floor(src.duration || 3600));
    slider.value = Math.min(60, Math.floor((src.duration || 120) * 0.1));
    const ch = $("diy-cap-chapter");
    ch.innerHTML = `<option value="">跳到某首歌（${(src.chapters || []).length} 章）…</option>`;
    for (const c of (src.chapters || [])) {
      const o = document.createElement("option");
      o.value = c.start;
      o.textContent = `${fmtTime(c.start)} ${c.title}`;
      ch.appendChild(o);
    }
    grabCapFrame();
  }

  async function loadCaptureSources() {
    if (state.captureSources.length) return;
    const data = await fetch("/api/capture-sources").then(r => r.json()).catch(() => ({sources: []}));
    state.captureSources = (data.sources || []).filter(s => s.available);
    const sel = $("diy-cap-video");
    sel.innerHTML = "";
    for (const s of state.captureSources) {
      const o = document.createElement("option");
      o.value = s.id; o.textContent = s.label;
      sel.appendChild(o);
    }
    if (state.captureSources.length) syncCapVideo();
  }

  async function initOnce(candidates) {
    state.candidates = Array.isArray(candidates) ? candidates : [];
    if (!state.inited) {
      state.inited = true;
      const [meta, postsData] = await Promise.all([
        fetch("/api/diy-meta").then(r => r.json()),
        fetch("/api/diy-posts").then(r => r.json()).catch(() => ({posts: []})),
      ]);
      state.meta = meta;
      state.posts = postsData.posts || [];

      const tplSel = $("diy-tpl-select");
      tplSel.innerHTML = "";
      for (const t of meta.templates) {
        const o = document.createElement("option");
        o.value = t.id; o.textContent = t.label;
        tplSel.appendChild(o);
      }

      const postSel = $("diy-post-select");
      postSel.innerHTML = "";
      for (const p of state.posts) {
        const o = document.createElement("option");
        o.value = p.id;
        o.textContent = `${p.date.slice(5)} · ${p.title}`;
        postSel.appendChild(o);
      }
      const freeOpt = document.createElement("option");
      freeOpt.value = ""; freeOpt.textContent = "自由创作（不绑定具体帖子）";
      postSel.appendChild(freeOpt);

      const vc = $("diy-vinyl-color");
      vc.innerHTML = "";
      for (const c of meta.vinyl_colors) {
        const o = document.createElement("option");
        o.value = c.id; o.textContent = c.label;
        vc.appendChild(o);
      }

      const tourSel = $("diy-tour");
      tourSel.innerHTML = "";
      for (const t of meta.tours) {
        const o = document.createElement("option");
        o.value = t.id; o.textContent = t.label;
        tourSel.appendChild(o);
      }

      const cosSel = $("diy-costume");
      cosSel.innerHTML = "";
      for (const c of meta.costumes) {
        const o = document.createElement("option");
        o.value = c; o.textContent = c;
        cosSel.appendChild(o);
      }

      syncTourFields(meta.tours[0].id);
      if (state.posts.length) selectPost(state.posts[0].id);
      else syncTemplateVisibility();

      // Source tabs
      $("diy-src-tab-lib").addEventListener("click", () => {
        $("diy-src-tab-lib").classList.add("active");
        $("diy-src-tab-cap").classList.remove("active");
        $("diy-src-lib").hidden = false;
        $("diy-src-cap").hidden = true;
      });
      $("diy-src-tab-cap").addEventListener("click", () => {
        $("diy-src-tab-cap").classList.add("active");
        $("diy-src-tab-lib").classList.remove("active");
        $("diy-src-cap").hidden = false;
        $("diy-src-lib").hidden = true;
        loadCaptureSources();
      });

      // Video capture controls
      $("diy-cap-video").addEventListener("change", syncCapVideo);
      $("diy-cap-chapter").addEventListener("change", e => {
        if (e.target.value !== "") {
          $("diy-cap-time").value = parseFloat(e.target.value) + 3;
          grabCapFrame();
        }
      });
      $("diy-cap-time").addEventListener("input", e => {
        $("diy-cap-tc").textContent = fmtTime(e.target.value);
        scheduleGrab();
      });
      document.querySelectorAll("[data-nudge]").forEach(btn => {
        btn.addEventListener("click", () => {
          const sl = $("diy-cap-time");
          sl.value = Math.max(0, Math.min(parseFloat(sl.max), parseFloat(sl.value) + parseFloat(btn.dataset.nudge)));
          $("diy-cap-tc").textContent = fmtTime(sl.value);
          grabCapFrame();
        });
      });
      $("diy-cap-apply").addEventListener("click", () => {
        if (!state.capMediaId) return;
        state.pickedMediaId = state.capMediaId;
        state.pickedCandidate = null;
        const src = state.captureSources.find(s => s.id === $("diy-cap-video").value);
        if (src) syncTourFields(guessTourId(src.label), false);
        renderLibGrid();
        renderPreview(false);
      });

      // Right pane controls
      postSel.addEventListener("change", e => selectPost(e.target.value));
      tplSel.addEventListener("change", () => { syncTemplateVisibility(); scheduleRender(); });
      tourSel.addEventListener("change", e => { syncTourFields(e.target.value); scheduleRender(); });
      $("diy-song-preset").addEventListener("change", e => { $("diy-song").value = e.target.value; scheduleRender(); });
      ["diy-song", "diy-title", "diy-note", "diy-costume", "diy-vinyl-color"].forEach(id => {
        $(id).addEventListener("input", scheduleRender);
        $(id).addEventListener("change", scheduleRender);
      });
      $("diy-fx").addEventListener("input", e => { $("diy-fx-val").textContent = `${Math.round(e.target.value * 100)}%`; scheduleRender(); });
      $("diy-fy").addEventListener("input", e => { $("diy-fy-val").textContent = `${Math.round(e.target.value * 100)}%`; scheduleRender(); });
      $("diy-compare-btn").addEventListener("click", () => {
        state.showingOrig = !state.showingOrig;
        showSlidePreview();
      });
      $("diy-save-btn").addEventListener("click", () => renderPreview(true));
      $("diy-next-btn").addEventListener("click", () => {
        if (!state.currentPost) return;
        selectSlide((state.currentSlideIdx + 1) % state.currentPost.slides.length);
      });
      $("diy-src-filter").addEventListener("change", renderLibGrid);
      $("diy-fav-only").addEventListener("change", renderLibGrid);
    }

    const srcFilter = $("diy-src-filter");
    const curVal = srcFilter.value;
    const labels = [...new Set(state.candidates.map(c => c.source_label).filter(Boolean))];
    srcFilter.innerHTML = `<option value="">全部巡演 / 来源 (${state.candidates.length})</option>`;
    for (const l of labels) {
      const o = document.createElement("option");
      o.value = l; o.textContent = l;
      srcFilter.appendChild(o);
    }
    srcFilter.value = curVal;
    renderLibGrid();
  }

  window.diyOpen = initOnce;
  window.YorushikaDIY = { init: initOnce };
})();
