// X-Ray paneli: oynayan bölüm, Tunefind bağlantısı ve kadro. Veri main'den gelir, metinler yalnızca textContent ile yazılır.
(() => {
  const panel = $('#xray'), box = $('#xCast');
  let now = null, castKey = null, req = 0;

  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  const note = (text) => box.replaceChildren(el('p', 'hint', text));
  const photo = (url) => {
    if (!url || !/^https:\/\/image\.tmdb\.org\//.test(url)) return el('span', 'ph');
    const im = el('img', 'ph'); im.loading = 'lazy'; im.alt = ''; im.src = url; return im;
  };
  const row = (tag, url, title, sub) => {
    const r = el(tag, 'xp'), t = el('span', 'xt');
    t.append(el('b', '', title), el('small', '', sub)); r.append(photo(url), t); return r;
  };

  async function showCast() {
    const my = ++req, n = now;
    if (!n?.tmdbId) { note(cfg.hasKey ? 'Kadro bulunamadı' : 'Kadro için TMDB anahtarı gerekli'); return; }
    if (!box.children.length) note('Kadro yükleniyor…');
    let r;
    try { r = await window.api.xrayCast(n.type, n.tmdbId, n.season, n.episode); }
    catch (e) { if (my === req) { castKey = null; note(/no key/.test(e.message) ? 'Kadro için TMDB anahtarı gerekli' : 'Kadro yüklenemedi'); } return; }
    if (my !== req) return; // bu arada bölüm değişti
    const out = [];
    for (const [title, people] of [['Oyuncular', r.cast], ['Konuk oyuncular', r.guests]]) {
      if (!people.length) continue;
      out.push(el('h3', '', title), ...people.map((p) => { const b = row('button', p.photo, p.name, p.character); b.onclick = () => showPerson(p); return b; }));
    }
    if (out.length) { box.replaceChildren(...out); box.scrollTop = 0; } else note('Kadro bulunamadı');
  }

  async function showPerson(p) {
    const my = ++req;
    let list = null;
    try { list = await window.api.xrayPerson(p.id, now?.tmdbId || 0); } catch {}
    if (my !== req) return;
    const back = el('button', '', 'Kadroya dön'); back.id = 'xBack'; back.onclick = showCast;
    const rows = (list || []).map((x) => row('div', x.poster, x.title, [x.type === 'tv' ? 'Dizi' : 'Film', x.year].filter(Boolean).join(', ')));
    box.replaceChildren(back, el('h3', '', p.name), ...(rows.length ? rows : [el('p', 'hint', list ? 'Başka yapım bulunamadı' : 'Yapımlar yüklenemedi')]));
    box.scrollTop = 0; back.focus();
  }

  async function sync() {
    if (panel.hidden) return;
    const n = await window.api.xrayNow();
    if (panel.hidden) return;
    now = n;
    $('#xTitle').textContent = n?.title || '';
    const tv = !!n && n.type !== 'movie';
    $('#xEp').hidden = !tv;
    if (!tv) $('#xForm').hidden = true;
    $('#xEp').textContent = n?.season != null && n.episode != null ? `S${n.season}B${n.episode}` : 'Bölüm seç';
    const k = JSON.stringify([n?.type, n?.tmdbId, n?.season, n?.episode]);
    if (k !== castKey) { castKey = k; showCast(); }
  }

  window.toggleXray = async (force) => {
    const open = typeof force === 'boolean' ? force : panel.hidden;
    const ok = await window.api.xrayOpen(open);
    panel.hidden = !ok; $('#pxray').setAttribute('aria-pressed', String(ok));
    if (ok) await sync(); else { req++; castKey = null; now = null; $('#xForm').hidden = true; box.replaceChildren(); }
  };

  $('#pxray').onclick = () => window.toggleXray();
  $('#xTune').onclick = () => window.api.xrayTunefind();
  $('#xEp').onclick = () => {
    const f = $('#xForm'); f.hidden = !f.hidden;
    if (!f.hidden) { $('#xS').value = now?.season ?? ''; $('#xB').value = now?.episode ?? ''; $('#xS').focus(); }
  };
  $('#xForm').onsubmit = async (e) => {
    e.preventDefault();
    if (await window.api.xraySet(Number($('#xS').value), Number($('#xB').value))) { $('#xForm').hidden = true; sync(); }
  };
  window.api.onEvent('xray', sync);
  window.api.onEvent('xray-toggle', () => { if (document.body.classList.contains('player')) window.toggleXray(); });
})();
