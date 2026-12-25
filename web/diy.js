(() => {
  const $ = id => document.getElementById(id);
  const diy = {
    meta: null,
    candidates: [],
    selected: null,
    template: "vinyl",
    timer: null,
    inited: false,
  };

  function guessTourId(cand) {
    const s = `${cand?.source_label || ""} ${cand?.title || ""}`;
    if (s.includes("2021")) return "zense2021";
    if (s.includes("2022") || s.includes("月光")) return "gekkou2022";
    if (s.includes("月猫") || s.includes("月と猫")) return "tsukineko2024";
    if (s.includes("2024") && s.includes("前世")) return "zense2024";
    if (s.includes("2025") || s.includes("盗作")) return "tousaku2025";
    return $("diy-tour").value || "tousaku2025";
  }

  function syncTourFields(tourId) {
    const tour = diy.meta?.tours.find(t => t.id === tourId) || diy.meta?.tours[0];
    if (!tour) return;
    $("diy-tour").value = tour.id;
    const sp = $("diy-song-preset");
    sp.innerHTML = "";
    for (const s of tour.songs) {
      const o = document.createElement("option");
      o.value = s; o.textContent = s;
      sp.appendChild(o);
    }
    $("diy-song").value = tour.songs[0] || "";
    $("diy-costume").value = tour.default_costume;
  }

  function syncTemplateVisibility() {
    $("diy-vinyl-wrap").hidden = diy.template !== "vinyl";
    $("diy-costume-wrap").hidden = diy.template === "vinyl" || diy.template === "magazine";
  }

  async function renderPreview(doExport = false) {
    if (!diy.selected) return;
    $("diy-status").textContent = doExport ? "正在导出高清 PNG…" : "正在实时合成预览…";
    $("diy-export-btn").disabled = true;
    try {
      const res = await fetch("/api/diy-render", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          candidate_id: diy.selected.id,
          template: diy.template,
          tour_id: $("diy-tour").value,
          song: $("diy-song").value,
          title: $("diy-title").value,
          subtitle: "",
          note: $("diy-note").value,
          costume: $("diy-costume").value,
          vinyl_color: $("diy-vinyl-color").value || "ocean",
          focus_x: parseFloat($("diy-fx").value),
          focus_y: parseFloat($("diy-fy").value),
          export: doExport,
        }),
      });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "合成失败");
      const data = await res.json();
      const img = $("diy-preview-img");
      img.src = `${data.preview}?t=${Date.now()}`;
      img.hidden = false;
      $("diy-empty").hidden = true;
      $("diy-export-btn").disabled = false;
      if (doExport) {
        const a = $("diy-download-link");
        a.href = data.download;
        a.download = data.filename || "diy.png";
        a.hidden = false;
        a.click();
        $("diy-status").textContent = `已导出并开始下载：${data.filename}`;
      } else {
        $("diy-status").textContent = "预览已更新，满意可直接点导出高清 PNG。";
      }
    } catch (err) {
      $("diy-status").textContent = err.message;
      $("diy-export-btn").disabled = false;
    }
  }

  function scheduleRender() {
    clearTimeout(diy.timer);
    diy.timer = setTimeout(() => renderPreview(false), 180);
  }

  function renderGrid() {
    const grid = $("diy-grid");
    grid.innerHTML = "";
    const srcFilter = $("diy-src-filter").value;
    const favOnly = $("diy-fav-only").checked;
    const list = diy.candidates.filter(c => (!srcFilter || c.source_label === srcFilter) && (!favOnly || c.favorite)).slice(0, 120);
    for (const c of list) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "candidate-card" + (diy.selected?.id === c.id ? " active" : "");
      btn.innerHTML = `<img loading="lazy" src="${c.preview}" alt=""><span><b>${c.title || c.id}</b><small>${c.source_label || ""}</small></span>`;
      btn.addEventListener("click", () => {
        diy.selected = c;
        $("diy-source-label").textContent = `${c.source_label || ""} · ${c.title || c.id}`;
        const guessed = guessTourId(c);
        if (guessed !== $("diy-tour").value) syncTourFields(guessed);
        renderGrid();
        renderPreview(false);
      });
      grid.appendChild(btn);
    }
  }

  async function initOnce(candidates) {
    diy.candidates = Array.isArray(candidates) ? candidates : [];
    if (!diy.inited) {
      diy.inited = true;
      diy.meta = await fetch("/api/diy-meta").then(r => r.json());
      const chips = $("diy-tpl-chips");
      for (const tpl of diy.meta.templates) {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = tpl.name;
        b.title = tpl.desc;
        b.className = tpl.id === diy.template ? "active" : "";
        b.addEventListener("click", () => {
          diy.template = tpl.id;
          for (const el of chips.children) el.classList.toggle("active", el === b);
          syncTemplateVisibility();
          scheduleRender();
        });
        chips.appendChild(b);
      }
      for (const vc of diy.meta.vinyl_colors) {
        const o = document.createElement("option");
        o.value = vc.id; o.textContent = vc.label;
        $("diy-vinyl-color").appendChild(o);
      }
      $("diy-vinyl-color").value = "ocean";
      for (const t of diy.meta.tours) {
        const o = document.createElement("option");
        o.value = t.id; o.textContent = t.label;
        $("diy-tour").appendChild(o);
      }
      for (const cs of diy.meta.costumes) {
        const o = document.createElement("option");
        o.value = cs; o.textContent = cs;
        $("diy-costume").appendChild(o);
      }
      syncTourFields(diy.meta.tours[diy.meta.tours.length - 1].id);
      syncTemplateVisibility();

      $("diy-tour").addEventListener("change", () => { syncTourFields($("diy-tour").value); scheduleRender(); });
      $("diy-song-preset").addEventListener("change", () => { $("diy-song").value = $("diy-song-preset").value; scheduleRender(); });
      for (const id of ["diy-song", "diy-title", "diy-note", "diy-costume", "diy-vinyl-color"]) {
        $(id).addEventListener("input", scheduleRender);
        $(id).addEventListener("change", scheduleRender);
      }
      $("diy-fx").addEventListener("input", () => { $("diy-fx-val").textContent = `${Math.round($("diy-fx").value * 100)}%`; scheduleRender(); });
      $("diy-fy").addEventListener("input", () => { $("diy-fy-val").textContent = `${Math.round($("diy-fy").value * 100)}%`; scheduleRender(); });
      $("diy-rerender").addEventListener("click", () => renderPreview(false));
      $("diy-export-btn").addEventListener("click", () => renderPreview(true));
      $("diy-src-filter").addEventListener("change", renderGrid);
      $("diy-fav-only").addEventListener("change", renderGrid);
    }
    const sources = [...new Set(diy.candidates.map(c => c.source_label).filter(Boolean))];
    const sf = $("diy-src-filter");
    const prev = sf.value;
    sf.innerHTML = `<option value="">全部来源 (${diy.candidates.length})</option>`;
    for (const s of sources) {
      const o = document.createElement("option");
      o.value = s; o.textContent = s;
      sf.appendChild(o);
    }
    sf.value = prev;
    if (!diy.selected && diy.candidates.length) {
      diy.selected = diy.candidates.find(c => c.favorite) || diy.candidates[0];
      $("diy-source-label").textContent = `${diy.selected.source_label || ""} · ${diy.selected.title || diy.selected.id}`;
      syncTourFields(guessTourId(diy.selected));
      renderPreview(false);
    }
    renderGrid();
  }

  window.diyOpen = initOnce;
})();
