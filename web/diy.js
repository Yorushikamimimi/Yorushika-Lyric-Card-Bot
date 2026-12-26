(() => {
  const panel = document.getElementById("diy-panel");
  const $=id=>document.getElementById('diy-'+id)
  const paths={
    moon:'M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z',
    sun:'M7 12a5 5 0 1 1 10 0a5 5 0 1 1-10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
    film:'M3 4h18v16H3zM7 4v16m10 0V4M3 9h4m-4 6h4M17 9h4m-4 6h4',
    image:'M3 4h18v16H3zM3 17l6-6 5 5 3-3 4 4M15 9a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0',
    search:'M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0M15 15l6 6',
    star:'M12 2l3 6.6 7 .9-5 5 1.3 7-6.3-3.4-6.3 3.4 1.3-7-5-5 7-.9Z',
    compare:'M12 2v20M9 5H3v14h6M15 5h6v14h-6',
    sliders:'M3 7h4m5 0h9M3 17h9m5 0h4M7 7a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M12 17a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0',
    left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',x:'M6 6l12 12M6 18L18 6',
    check:'M5 12l5 5L20 7',expand:'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
    save:'M4 3h13l4 4v14H4zM8 3v6h8V3M8 21v-8h9v8',undo:'M9 4L3 10l6 6M4 10h10a7 7 0 0 1 7 7v2'
  }
  const icon=id=>'<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[id]+'"/></svg>'
  panel.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)))

  const pressed = (key, on) => $(key).setAttribute('aria-pressed', String(on));
  const tick = '<i class="tick">' + icon('check') + '</i>';
  const fields = ['template', 'disc', 'x', 'y', 'group', 'song', 'title', 'note', 'suit'];
  const pad = n => String(n).padStart(2, '0');
  const clean = label => label.replace(/^(鹿\d+-)?\d+-/, '');
  const options = (id, rows) => $(id).replaceChildren(...rows.map(([text, value]) => new Option(text, value)));
  let meta, posts = [], candidates = [], sources = [], loading = false;
  let post, index, current, original = false, favorites = false;
  const edits = new Map();

  async function api(path, body) {
    const response = await fetch('/api/' + path, body && {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
    });
    if (!response.ok) {
      const info = await response.json().catch(() => ({}));
      throw new Error(typeof info.detail === 'string' ? info.detail : '请求失败，请重试');
    }
    return response.json();
  }

  function tourFor(label) {
    const id = /2021/.test(label) ? 'zense2021' :
      /2022|月光/.test(label) ? 'gekkou2022' :
      /月猫|月と猫/.test(label) ? 'tsukineko2024' :
      /2024.*前世|前世.*2024/.test(label) ? 'zense2024' :
      /2025|盗作/.test(label) ? 'tousaku2025' : $('group').value;
    return meta.tours.find(t => t.id === id) || meta.tours[0];
  }

  function defaults(edit, source) {
    const tour = tourFor(source?.label || meta.tours[0].label);
    return {
      template: edit.post?.template || meta.templates[0].id, disc: 'ocean', x: 50, y: 50,
      group: tour.id, song: source?.song || '', suit: tour.default_costume,
      title: '', note: ''
    };
  }

  function updateFields() {
    const data = current.form;
    for (const id of fields) $(id).value = data[id];
    const tour = meta.tours.find(t => t.id === data.group);
    options('songs', tour.songs.map(song => [song, song]));
    $('colour').hidden = data.template !== 'vinyl';
    $('suitLabel').hidden = ['vinyl', 'magazine'].includes(data.template);
    for (const id of ['x','y']) $('o' + id).textContent = data[id] + '%';
  }

  function strip() {
    $('strip').hidden = !post;
    $('strip').replaceChildren(...(post?.slides || []).map((slide, i) => {
      const btn = document.createElement('button');
      btn.className = 'slide';
      btn.setAttribute('aria-pressed', String(index === i));
      btn.title = '第 ' + (i+1) + ' 张 · ' + clean(slide.label);
      btn.setAttribute('aria-label', btn.title);
      const img = new Image();
      img.src = slide.replaced_url || slide.orig_url;
      img.alt = '';
      btn.append(img);
      if (slide.saved) btn.insertAdjacentHTML('beforeend', tick);
      btn.onclick = () => select(i);
      return btn;
    }));
    $('strip').children[index]?.scrollIntoView({block:'nearest'});
  }

  function select(i) {
    index = i;
    original = false;
    const slide = post?.slides[i];
    // One independent editing session per slide, plus one for free creation.
    const key = slide || 'free';
    if (!edits.has(key)) {
      const edit = {post, slide, revision:0, source:null};
      edit.form = defaults(edit);
      edits.set(key, edit);
    }
    current = edits.get(key);
    strip();
    updateFields();
    highlight();
    show();
  }

  function show() {
    const {slide, form, dirty, result, busy, saving, error} = current;
    const url = original ? slide.orig_url : result?.url || slide?.replaced_url || slide?.orig_url;
    const img = $('preview');
    $('empty').hidden = !!url;
    $('empty').textContent = '从左侧选一张图';
    img.hidden = !url;
    if (url && img.getAttribute('src') !== url) {
      img.src = url;
      $('art').classList.remove('enter');
      void $('art').offsetWidth;
      $('art').classList.add('enter');
    }
    $('art').disabled = $('full').hidden = !url;
    panel.querySelector('.mat').setAttribute('aria-busy', String(!!(busy || saving)));
    $('compare').disabled = !slide || !(result || slide.saved);
    pressed('compare', original);
    $('compare').innerHTML = icon('compare') + (original ? '回到换图' : '查看原图');
    $('save').disabled = !!(saving || busy || original || error || !dirty || !result);
    $('save').innerHTML = icon('save') + (saving ? '保存中…' : slide ? '保存替换' : '保存副本');
    $('undo').hidden = !dirty;
    $('undo').disabled = !!saving;
    $('settings').inert = !!saving;
    $('download').hidden = !result || original || !!busy || !!error;
    if (result) {
      $('download').href = result.download;
      $('download').download = result.filename;
    }
    const label = slide ? clean(slide.label) : '自由创作';
    $('name').textContent = original || !result ? label : form.title || form.song || label;
    $('count').textContent = post ? pad(index + 1) + ' / ' + pad(post.slides.length) : '';
    $('prev').hidden = $('next').hidden = !post || post.slides.length < 2;
    $('status').classList.toggle('error', !!error);
    $('status').title = $('status').textContent = error || (saving ? '正在保存高清图…' :
      busy ? '正在合成预览…' : original ? '正在查看原图' :
      dirty && result ? (form.song.trim() ? '换图预览 · 未保存' : '曲名未识别，可在微调里填写') :
      result || slide?.saved ? (slide ? '已保存替换图 · 原图保留' : '已保存副本') : '选左侧素材，预览换图效果');
    $('retry').hidden = !error;
  }

  // Ignore superseded renders even when a slow request finishes after a newer one.
  function schedule(delay = 180) {
    const edit = current;
    original = false;
    edit.dirty = true;
    edit.error = '';
    clearTimeout(edit.timer);
    edit.revision++;
    edit.busy = !!edit.source;
    if (edit.source) edit.timer = setTimeout(() => render(edit, false), delay);
    show();
  }

  async function render(edit, save) {
    const {source, form, revision, slide} = edit;
    if (!source || edit.saving) return;
    edit.saving = save;
    if (edit === current) show();
    try {
      const data = await api('diy-render', {
        candidate_id: source.id || '', media_id: source.media || '',
        // Prevent the renderer from substituting the first song of an unknown chapter.
        template: form.template, tour_id: form.group, song: form.song.trim() || 'ヨルシカ', title: form.title,
        note: form.note, costume: form.suit, vinyl_color: form.disc,
        focus_x: form.x / 100, focus_y: form.y / 100, export: save,
        save_post_id: save && slide ? edit.post.id : '', save_filename: save && slide ? slide.filename : ''
      });
      if (revision !== edit.revision) return;
      const url = data.preview + '?v=' + Date.now();
      const image = new Image();
      image.src = url;
      await image.decode();
      if (revision !== edit.revision) return;
      edit.result = {...data, url, download: data.download + '&v=' + Date.now()};
      if (save) {
        edit.dirty = false;
        edit.saved = {form: {...form}, source, result:edit.result};
        if (slide) {
          slide.replaced_url = url;
          slide.saved = true;
          if (edit.post === post) strip();
        }
      }
    } catch (e) {
      if (revision === edit.revision) edit.error = e.message || '图片读取失败';
    } finally {
      if (revision === edit.revision) {
        edit.busy = edit.saving = false;
        if (edit === current) show();
      }
    }
  }

  function choose(source) {
    if (!current || current.saving) return;
    current.source = source;
    const tour = tourFor(source.label);
    if (current.form.group !== tour.id) current.form.suit = tour.default_costume;
    current.form.group = tour.id;
    current.form.song = source.song || '';
    updateFields();
    highlight();
    schedule(0);
  }

  function highlight() {
    for (const btn of $('grid').querySelectorAll('.pick')) {
      const selected = btn.dataset.id === current?.source?.id;
      btn.setAttribute('aria-pressed', String(selected));
      btn.querySelector('.tick')?.remove();
      if (selected) btn.firstChild.insertAdjacentHTML('beforeend', tick);
    }
  }

  function grid() {
    const q = $('search').value.trim().toLowerCase();
    const label = $('tour').value;
    const list = candidates.filter(c => (!label || label === c.source_label) &&
      (!favorites || c.favorite) && [c.title,c.chapter,c.name].join(' ').toLowerCase().includes(q));
    $('grid').replaceChildren();
    if (!list.length) {
      $('grid').innerHTML = '<div class="blank">没有匹配的素材<button class="outline">清除筛选</button></div>';
      $('grid').querySelector('button').onclick = () => {
        $('search').value = $('tour').value = '';
        favorites = false;
        pressed('favs', false);
        grid();
      };
      return;
    }
    // Keep the grid stable during selection and load larger libraries in batches.
    let shown = 0;
    function more() {
      const chunk = list.slice(shown, shown + 100);
      for (const c of chunk) {
        const btn = document.createElement('button');
        btn.className = 'pick';
        btn.dataset.id = c.id;
        const title = displayTitle(c) || c.chapter || c.id;
        btn.title = title + ' · ' + c.source_label;
        btn.innerHTML = '<span class="photo"><img loading="lazy" alt=""><i class="tc"></i></span><span class="info"><b></b><small></small></span>';
        btn.querySelector('img').src = c.preview;
        btn.querySelector('.tc').textContent = shortTime(c).replace(/^00:(?=\d\d:)/,'');
        btn.querySelector('b').textContent = title;
        btn.querySelector('small').textContent = c.source_label;
        if (c.favorite) btn.firstChild.insertAdjacentHTML('beforeend','<i class="star">' + icon('star') + '</i>');
        btn.onclick = () => choose({id:c.id, label:c.source_label, song:c.chapter || title});
        $('grid').append(btn);
      }
      shown += chunk.length;
      if (shown < list.length) {
        const btn = document.createElement('button');
        btn.className = 'outline more';
        btn.textContent = '加载更多 · ' + shown + ' / ' + list.length;
        btn.onclick = () => {btn.remove(); more();};
        $('grid').append(btn);
      }
      highlight();
    }
    more();
  }

  let capture, grabTimer, grabRevision = 0, loadingSources = false;
  function grab(delay = 0) {
    const source = sources.find(s => s.id === $('show').value);
    if (!source) return;
    clearTimeout(grabTimer);
    const revision = ++grabRevision;
    const timestamp = +$('scrub').value;
    capture = null;
    $('apply').disabled = true;
    $('tc').textContent = new Date(timestamp * 1000).toISOString().slice(11,19) + ' · 截取中…';
    const chapter = source.chapters?.find(c => timestamp >= c.start && timestamp < c.end);
    $('chapter').value = chapter?.start ?? '';
    panel.querySelectorAll('[data-nudge]').forEach(btn => {
      btn.disabled = +btn.dataset.nudge < 0 ? timestamp <= 0 : timestamp >= +$('scrub').max;
    });
    grabTimer = setTimeout(async () => {
      try {
        const data = await api('diy-grab-frame', {source_id:source.id, timestamp});
        if (revision !== grabRevision) return;
        const img = new Image();
        img.src = data.preview;
        await img.decode();
        if (revision !== grabRevision) return;
        $('frame').src = data.preview;
        $('frame').hidden = false;
        $('cap-empty').hidden = true;
        capture = {media:data.media_id, label:source.label, song:data.chapter};
        $('tc').textContent = [data.timecode, data.chapter].filter(Boolean).join(' · ');
        $('apply').disabled = false;
      } catch (e) {
        if (revision === grabRevision) $('tc').textContent = e.message;
      }
    }, delay);
  }

  function selectVideo() {
    const source = sources.find(s => s.id === $('show').value);
    if (!source) return;
    const chapters = source.chapters || [];
    options('chapter', [['跳到曲目',''], ...chapters.map(c => [c.title,c.start])]);
    $('chapter').disabled = !chapters.length;
    $('scrub').max = Math.max(0, source.duration - .1);
    $('scrub').value = Math.min(60, source.duration * .1);
    $('frame').hidden = true;
    $('cap-empty').hidden = false;
    $('cap-empty').textContent = '正在截帧…';
    grab();
  }

  async function toggleCapture(cap) {
    $('library').hidden = cap;
    $('capture').hidden = !cap;
    pressed('lib', !cap);
    pressed('live', cap);
    if (!cap || sources.length || loadingSources) return;
    loadingSources = true;
    $('cap-empty').textContent = '正在读取视频…';
    try {
      const data = await api('capture-sources');
      sources = data.sources.filter(s => s.available);
      options('show', sources.map(s => [s.label, s.id]));
      if (sources.length) selectVideo();
      else $('cap-empty').textContent = '暂无可用视频';
    } catch (e) {
      $('cap-empty').textContent = '视频未载入，点 Live 截帧重试';
    } finally {
      loadingSources = false;
    }
  }

  function tune(on) {
    $('settings').hidden = !on;
    panel.querySelector('.desk').classList.toggle('edit', on);
    $('tune').setAttribute('aria-expanded', String(on));
    if (!on) $('tune').focus();
  }

  function tab(copy) {
    $('formats').hidden = copy;
    $('content').hidden = !copy;
    pressed('layout', !copy);
    pressed('copy', copy);
  }

  $('dark').onclick = () => {
    const night = document.body.classList.toggle('diy-night');
    $('dark').innerHTML = icon(night ? 'sun' : 'moon');
    pressed('dark', night);
  };
  $('lib').onclick = () => toggleCapture(false);
  $('live').onclick = () => toggleCapture(true);
  $('show').onchange = selectVideo;
  $('chapter').onchange = () => {
    if (!$('chapter').value) return;
    const chapter = sources.find(s => s.id === $('show').value).chapters[$('chapter').selectedIndex - 1];
    $('scrub').value = Math.min(chapter.start + 3, chapter.end - .1);
    grab();
  };
  $('scrub').oninput = () => grab(220);
  panel.querySelectorAll('[data-nudge]').forEach(btn => btn.onclick = () => {
    $('scrub').value = +$('scrub').value + Number(btn.dataset.nudge);
    grab();
  });
  $('apply').onclick = () => { if (capture) choose(capture); };
  $('tour').onchange = $('search').oninput = grid;
  $('favs').onclick = () => {favorites = !favorites; pressed('favs', favorites); grid();};
  $('post').onchange = () => {post = posts.find(p => p.id === $('post').value); select(0);};
  for (const [id, step] of [['prev',-1],['next',1]]) {
    $(id).onclick = () => {if (post) select((index + step + post.slides.length) % post.slides.length);};
  }
  $('tune').onclick = () => tune($('settings').hidden);
  $('done').onclick = $('close').onclick = () => tune(false);
  $('layout').onclick = () => tab(false);
  $('copy').onclick = () => tab(true);
  for (const id of fields) $(id).oninput = () => {
    const form = current.form;
    form[id] = $(id).value;
    if (id === 'group') {
      form.suit = meta.tours.find(t => t.id === form.group).default_costume;
      form.song = '';
    }
    if (['group','template'].includes(id)) updateFields();
    if (['x','y'].includes(id)) $('o' + id).textContent = form[id] + '%';
    schedule();
  };
  $('reset').onclick = () => {
    current.form = defaults(current, current.source);
    updateFields();
    schedule();
  };
  $('undo').onclick = () => {
    clearTimeout(current.timer);
    current.revision++;
    const saved = current.saved;
    current.form = saved ? {...saved.form} : defaults(current);
    current.source = saved?.source;
    current.result = saved?.result;
    current.dirty = current.busy = original = false;
    current.error = '';
    updateFields();
    highlight();
    show();
  };
  $('compare').onclick = () => {original = !original; show();};
  $('save').onclick = () => render(current, true);
  $('retry').onclick = () => current ? schedule(0) : init(candidates);
  $('art').onclick = $('full').onclick = () => {
    if ($('preview').hidden) return;
    $('zoom').src = $('preview').src;
    $('viewer').showModal();
  };
  $('viewer').onclick = () => $('viewer').close();
  document.addEventListener('keydown', e => {
    if (panel.hidden || $('viewer').open || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'Escape' && !$('settings').hidden) tune(false);
    if (!$('settings').hidden || !post || e.target.matches('input,select,textarea')) return;
    if (e.key === 'ArrowLeft') $('prev').click();
    if (e.key === 'ArrowRight') $('next').click();
  });

  async function init(data) {
    candidates = data || [];
    if (loading) return;
    if (!meta) {
      loading = true;
      $('retry').hidden = true;
      $('lib').disabled = $('live').disabled = true;
      $('grid').inert = true;
      try {
        const [config, collection] = await Promise.all([api('diy-meta'), api('diy-posts')]);
        posts = collection.posts.filter(p => p.slides.length);
        options('template', config.templates.map(t => [t.name || t.label || t.id, t.id]));
        options('post', [...posts.map(p => [p.date.slice(5) + ' · ' + p.title,p.id]), ['自由创作','']]);
        options('group', config.tours.map(t => [t.label,t.id]));
        options('disc', config.vinyl_colors.map(c => [c.label,c.id]));
        options('suit', config.costumes.map(c => [c,c]));
        meta = config;
        post = posts[0];
        select(0);
        $('post').disabled = $('tune').disabled = $('lib').disabled = $('live').disabled = false;
        $('grid').inert = false;
      } catch (e) {
        meta = null;
        $('empty').textContent = '模板载入失败';
        $('status').textContent = e.message;
        $('retry').hidden = false;
        return;
      } finally {
        loading = false;
      }
    }
    const previous = $('tour').value;
    const labels = [...new Set(candidates.map(c => c.source_label).filter(Boolean))];
    options('tour', [['全部巡演',''], ...labels.map(label => [label,label])]);
    if (labels.includes(previous)) $('tour').value = previous;
    grid();
  }
  window.diyOpen = init;
  window.YorushikaDIY = {init};
})();
