const $ = (s) => document.querySelector(s);
// names: TMDB sağlayıcı adının normalize hali (küçük harf, harf/rakam dışı atılır)
// home: true -> arama adresi doğrulanamadı; siteyi ana sayfadan açar ve başlığı panoya kopyalar
const PROVIDERS = {
  netflix:    { label: 'Netflix',     names: ['netflix'],                         url: (t) => 'https://www.netflix.com/search?q=' + encodeURIComponent(t) },
  hbomax:     { label: 'HBO Max',     names: ['hbomax', 'max'],                   url: (t) => 'https://www.hbomax.com/search/result?q=' + encodeURIComponent(t) },
  crunchyroll:{ label: 'Crunchyroll', names: ['crunchyroll'],                     url: (t) => 'https://www.crunchyroll.com/search?q=' + encodeURIComponent(t) },
  prime:      { label: 'Prime Video', names: ['amazonprimevideo', 'primevideo', 'amazonvideo'], url: (t) => 'https://www.primevideo.com/search/?phrase=' + encodeURIComponent(t) },
  disney:     { label: 'Disney+',     names: ['disneyplus', 'disney'],            home: true, url: () => 'https://www.disneyplus.com/' },
  tabii:      { label: 'tabii',       names: ['tabii'],                           url: (t) => 'https://www.tabii.com/tr/search?q=' + encodeURIComponent(t) },
  exxen:      { label: 'Exxen',       names: ['exxen'],                           url: (t) => 'https://www.exxen.com/tr/arama?q=' + encodeURIComponent(t) },
  gain:       { label: 'Gain',        names: ['gain'],                            home: true, url: () => 'https://www.gain.tv/' },
  appletv:    { label: 'Apple TV+',   names: ['appletv', 'appletvplus'],          url: (t) => 'https://tv.apple.com/search?term=' + encodeURIComponent(t) },
  paramount:  { label: 'Paramount+',  names: ['paramountplus'],                   home: true, url: () => 'https://www.paramountplus.com/' },
  mubi:       { label: 'MUBI',        names: ['mubi'],                            url: (t) => 'https://mubi.com/en/search/films?query=' + encodeURIComponent(t) }
};
const norm = (n) => String(n).toLowerCase().replace(/[^a-z0-9]/g, '');
const DEMO = [
  { title: 'Breaking Bad', subs: ['netflix'] }, { title: 'Attack on Titan', subs: ['crunchyroll', 'netflix'] },
  { title: 'The Last of Us', subs: ['hbomax'] }, { title: 'Chernobyl', subs: ['hbomax'] },
  { title: 'Jujutsu Kaisen', subs: ['crunchyroll'] }, { title: 'Stranger Things', subs: ['netflix'] }
];
let cfg, provIds = {}, provBy = {}, timer, seq = 0;

const tmdb = (path, params = {}) => window.api.tmdb(path, params); // önbellek main'de
async function imdbInfo(id) {
  if (!cfg.hasOmdb || !id) return null;
  try { return await window.api.omdb(id); } catch { return null; }
}
// En fazla n işi aynı anda çalıştırır
function pool(n) {
  let active = 0; const q = [];
  const next = () => { while (active < n && q.length) { const { fn, res } = q.shift(); active++; fn().then(res, res).finally(() => { active--; next(); }); } };
  return (fn) => new Promise((res) => { q.push({ fn, res }); next(); });
}
const lane = pool(10);
async function loadProviders(type) {
  const ids = {};
  const j = await tmdb(`/watch/providers/${type}`, { watch_region: cfg.region });
  for (const p of j.results) for (const [k, v] of Object.entries(PROVIDERS)) if (v.names.includes(norm(p.provider_name))) ids[k] = p.provider_id;
  provBy[type] = ids; provIds = ids;
  return ids;
}
// Arama: film + dizi, 2 sayfa; tam eşleşme ve başlangıç eşleşmesi öne, sonra popülerlik
const fold = (s) => String(s || '').toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9ığüşöç ]/g, ' ').replace(/\s+/g, ' ').trim();
async function searchAll(q) {
  const jobs = [];
  for (const type of ['movie', 'tv']) for (const page of [1, 2]) jobs.push(tmdb(`/search/${type}`, { query: q, page }).then((j) => (j.results || []).map((it) => ({ it, type })), () => []));
  const flat = (await Promise.all(jobs)).flat(), seen = new Set(), fq = fold(q);
  const score = ({ it }) => { const n = fold(it.title || it.name), o = fold(it.original_title || it.original_name);
    return (n === fq || o === fq ? 3 : n.startsWith(fq) || o.startsWith(fq) ? 2 : n.includes(fq) || o.includes(fq) ? 1 : 0); };
  return flat.filter((x) => { const k = x.type + x.it.id; if (seen.has(k)) return false; seen.add(k); return true; })
    .map((x) => ({ ...x, s: score(x) })).sort((a, b) => b.s - a.s || (b.it.popularity || 0) - (a.it.popularity || 0)).slice(0, 40);
}

// --- oynatıcı (uygulama içi)
async function play(service, title, poster, url, t, meta) {
  document.body.classList.add('player');
  $('#ptitle').dataset.t = $('#ptitle').textContent = title + ' · ' + PROVIDERS[service].label;
  const P = PROVIDERS[service], copy = !url && !!P.home;
  await window.api.playerOpen({ service, title, poster, url: url || P.url(title), t, copy, tmdbId: meta?.id, mediaType: meta?.type });
  if (copy) flash(window.tvHint ? 'Arama kutusuna tıkla, Y ile klavyeyi aç, “Adı yaz”ı seç' : 'Başlık panoya kopyalandı — sitede arama kutusuna yapıştır');
}
$('#pback').onclick = async () => {
  if (rec) rec.mr.stop(); await window.toggleXray(false); await window.api.playerClose(); document.body.classList.remove('player'); renderCont(); };
const flash = (msg) => { if (window.tvHint) { window.tvHint(msg, 5000); return; } const el = $('#ptitle'); el.textContent = msg; setTimeout(() => { el.textContent = el.dataset.t; }, 5000); };
$('#pshot').onclick = async () => {
  const f = await window.api.playerShot();
  flash(f ? 'Kaydedildi: ' + f : 'Ekran görüntüsü alınamadı');
};

// Ekran + ses kaydı (getDisplayMedia -> MediaRecorder -> .webm)
let rec = null;
$('#prec').onclick = async () => {
  const btn = $('#prec');
  if (rec) { rec.mr.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 30 }, audio: true });
    const chunks = [], t0 = Date.now();
    const mr = new MediaRecorder(stream, { mimeType: 'video/webm;codecs=vp9,opus' });
    const tick = setInterval(() => { btn.textContent = 'Durdur ' + fmt((Date.now() - t0) / 1000); }, 500);
    mr.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
    mr.onstop = async () => {
      clearInterval(tick); stream.getTracks().forEach((t) => t.stop());
      btn.textContent = 'Kayda başla'; rec = null;
      const f = await window.api.recSave(new Uint8Array(await new Blob(chunks, { type: 'video/webm' }).arrayBuffer()));
      flash('Kayıt kaydedildi: ' + f);
    };
    mr.start(1000); rec = { mr };
  } catch (e) { flash('Kayıt başlatılamadı: ' + e.message); }
};
$('#ppip').onclick = async () => {
  const r = await window.api.playerPip();
  if (r === 'no-video') flash('Video bulunamadı — önce oynat'); else if (r === 'error') flash('PiP açılamadı');
};
window.api.onEvent('flash', (m) => flash(m));
window.api.onEvent('fullscreen', (m) => document.body.classList.toggle('full', m === '1'));
$('#pext').onclick = () => window.api.playerExternal();

const fmt = (s) => { s = Math.floor(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s % 60).padStart(2, '0'); };

let contTab = 'watching';
const stOf = (p) => p.status || 'watching';
async function renderCont() {
  const all = Object.entries(await window.api.progress());
  const box = $('#cont'), prev = $('#syncst')?.textContent || '';
  box.innerHTML = '';
  const cnt = { watching: 0, planned: 0, watched: 0 };
  all.forEach(([, p]) => cnt[stOf(p)]++);
  const head = document.createElement('div'); head.className = 'ch';
  head.innerHTML = '<div id="tabs"></div><button id="sync" title="Giriş yaptığın sitelerden son izlenenleri okur">Siteden çek</button><button id="wcheck" title="Takip ettiğin dizilerde yeni bölüm var mı bak">Yeni bölüm kontrolü</button><span id="syncst"></span>';
  box.append(head);
  for (const [k, label] of [['watching', 'Devam et'], ['planned', 'İzleyeceğim'], ['watched', 'İzledim']]) {
    const c = document.createElement('span'); c.className = 'chip' + (contTab === k ? ' on' : '');
    c.textContent = `${label} (${cnt[k]})`; c.onclick = () => { contTab = k; renderCont(); };
    head.querySelector('#tabs').append(c);
  }
  $('#syncst').textContent = prev; $('#sync').onclick = syncSites;
  $('#wcheck').onclick = async () => {
    $('#wcheck').disabled = true; $('#syncst').textContent = 'Kontrol ediliyor…';
    const r = await window.api.watchCheck().catch(() => null);
    await renderCont();
    $('#syncst').textContent = r ? (r.checked ? `${r.checked} dizi kontrol edildi, ${r.found} yeni bölüm` : 'Takip edilen dizi yok') : 'Kontrol başarısız (TMDB anahtarı?)';
  };
  const list = all.filter(([, p]) => stOf(p) === contTab).sort((a, b) => b[1].updated - a[1].updated).slice(0, 30);
  if (!list.length) return;
  const row = document.createElement('div'); row.className = 'row'; box.append(row);
  const mk = (txt, cls, fn) => { const b = document.createElement('button'); b.textContent = txt; if (cls) b.className = cls; b.onclick = fn; return b; };
  for (const [id, p] of list) {
    const set = async (patch) => { await window.api.setProg(id, patch); renderCont(); };
    const c = document.createElement('div'); c.className = 'cc'; c.tabIndex = 0;
    const pct = p.d ? Math.min(100, p.t / p.d * 100) : 0;
    c.innerHTML = `<div class="pw"><div class="bar"><i style="width:${pct}%"></i></div><div class="ov"></div></div><div class="n"></div><div class="m"></div>`;
    const pw = c.querySelector('.pw'), ov = c.querySelector('.ov');
    pw.prepend(posterEl(p.poster, p.title));
    c.querySelector('.n').textContent = p.title;
    const lab = PROVIDERS[p.service]?.label || p.service;
    c.querySelector('.m').textContent = lab + (contTab === 'watched' ? ' · izledin' : p.t ? ` · kaldığın yer ${fmt(p.t)} / ${fmt(p.d)}` : contTab === 'planned' ? ' · listende' : ' · henüz izlenmedi');
    if (p.newEp) {
      const nb = document.createElement('div'); nb.className = 'newep';
      nb.textContent = `Yeni bölüm: S${p.newEp.season} B${p.newEp.episode}${p.newEp.date ? ' (' + p.newEp.date + ')' : ''}`;
      nb.title = 'Gizlemek için tıkla'; nb.onclick = () => set({ dismissNew: true }); pw.append(nb);
    }
    if (contTab === 'watching') {
      const ep = document.createElement('div'); ep.className = 'ep';
      const num = (ph, key) => { const i = document.createElement('input'); i.type = 'number'; i.min = 0; i.max = 9999; i.placeholder = ph; i.value = p[key] ?? '';
        i.onchange = () => window.api.setProg(id, { [key]: i.value === '' ? null : Number(i.value) }); return i; };
      ep.append('Sezon ', num('-', 'season'), ' Bölüm ', num('-', 'episode'), mk('+1', '', () => set({ episode: (p.episode || 0) + 1 })));
      ov.append(ep);
    }
    if (contTab !== 'watched') {
      const note = document.createElement('input'); note.placeholder = 'Not'; note.value = p.note || '';
      note.onchange = () => window.api.setProg(id, { note: note.value }); ov.append(note);
    }
    const a = document.createElement('div'); a.className = 'a';
    if (contTab !== 'watched' && p.mediaType !== 'movie') {
      const MSG = { 'no-key': 'Takip için TMDB anahtarı gerekli', 'not-found': "Dizi TMDB'de bulunamadı", movie: 'Filmler takip edilmez', error: 'Takip kurulamadı' };
      const bell = mk(p.watch ? 'Takipte' : 'Takip et', p.watch ? 'on' : '', async () => {
        bell.disabled = true;
        const r = await window.api.watchSet(id, !p.watch);
        $('#syncst').textContent = r.ok ? (r.name && !p.watch ? 'Takipte: ' + r.name : '') : (MSG[r.reason] || 'Takip kurulamadı');
        renderCont();
      });
      bell.title = p.watch ? 'Takipte: ' + (p.watch.name || '') + ' — kapatmak için tıkla' : 'Yeni bölüm çıkınca bildirim al';
      a.append(bell);
    }
    if (contTab === 'watching') a.append(mk('▶ Devam', 'go', () => play(p.service, p.title, p.poster, p.url, p.t)));
    if (contTab === 'planned') a.append(mk('▶ Başla', 'go', () => play(p.service, p.title, p.poster)));
    if (contTab === 'watched') a.append(mk('↺ Tekrar', '', () => set({ status: 'watching' })));
    else a.append(mk('✓ İzledim', '', () => set({ status: 'watched' })));
    a.append(mk('✕', '', async () => { await window.api.delProgress(id); renderCont(); }));
    ov.append(a); row.append(c);
  }
}

// ---- Claude komutu ----
async function applyAction(a) {
  if (a.type === 'set') return window.api.setProg(a.id, a.patch);
  if (a.type === 'delete') return confirm(`"${a.title}" listeden silinsin mi?`) && (await window.api.delProgress(a.id), true);
  if (a.type === 'add') {
    const id = await window.api.progressAdd({ service: a.service, title: a.title, url: PROVIDERS[a.service].url(a.title), status: a.status });
    return window.api.setProg(id, { status: a.status });
  }
  const p = (await window.api.progress())[a.id];
  if (p) await play(p.service, p.title, p.poster, p.url, p.t);
}
let dictating = false, quiet;
async function sendCommand() {
  clearTimeout(quiet); dictating = false;
  const inp = $('#cmdIn'), out = $('#cmdOut'), text = inp.value.trim();
  if (!text) return;
  inp.value = ''; out.textContent = 'Claude düşünüyor…';
  try {
    const r = await window.api.command(text);
    if (r.ok) for (const a of r.actions) await applyAction(a);
    out.textContent = r.reply;
  } catch { out.textContent = 'Komut uygulanamadı'; }
  renderCont();
}
$('#cmdGo').onclick = sendCommand;
$('#cmdIn').onkeydown = (e) => { if (e.key === 'Enter') sendCommand(); };
// sesle yazarken 2,5 sn sessizlik olunca kendiliğinden gönderilir
$('#cmdIn').oninput = () => { clearTimeout(quiet); if (dictating) quiet = setTimeout(sendCommand, 2500); };
$('#mic').onclick = async () => { dictating = true; $('#cmdIn').focus(); await window.api.dictate(); };

async function syncSites() {
  const btn = $('#sync'), res = [];
  btn.disabled = true;
  const one = pool(2);
  await Promise.all(cfg.subs.map((k) => one(async () => {
    $('#syncst').textContent = PROVIDERS[k].label + ' okunuyor…';
    try {
      const r = await window.api.siteRecent(k);
      res.push(PROVIDERS[k].label + ': ' + (r.status === 'ok' ? r.found + ' bulundu' : r.status === 'login' ? 'giriş gerekli' : 'bulunamadı'));
    } catch { res.push(PROVIDERS[k].label + ': hata'); }
  })));
  await renderCont();
  $('#syncst').textContent = res.length ? res.join(' · ') : 'Önce üstten üyeliklerini seç.';
}

// --- katalog
function renderChips() {
  $('#subs').innerHTML = '';
  for (const [k, v] of Object.entries(PROVIDERS)) {
    const c = document.createElement('span');
    c.className = 'chip' + (cfg.subs.includes(k) ? ' on' : '');
    c.textContent = v.label;
    c.onclick = () => { cfg.subs = cfg.subs.includes(k) ? cfg.subs.filter((x) => x !== k) : [...cfg.subs, k]; window.api.save({ subs: cfg.subs, region: cfg.region }); renderChips(); refresh(); };
    $('#subs').append(c);
  }
}

function posterEl(url, title) {
  if (url && /^https:\/\/image\.tmdb\.org\//.test(url)) { const im = document.createElement('img'); im.loading = 'lazy'; im.decoding = 'async'; im.alt = ''; im.src = url; return im; }
  const ph = document.createElement('div'); ph.className = 'ph'; ph.textContent = (title || '?').trim().slice(0, 1).toUpperCase(); return ph;
}
function makeCard(title, poster) {
  // Netflix düzeni: kapak + altında ad; üstüne gelince puan, özet ve düğmeler kapağın üstünde belirir
  const d = document.createElement('div'); d.className = 'card'; d.tabIndex = 0;
  const pw = document.createElement('div'); pw.className = 'pw';
  pw.append(posterEl(poster, title));
  const ov = document.createElement('div'); ov.className = 'ov';
  const b = document.createElement('div'); b.className = 'btns';
  ov.append(b); pw.append(ov);
  const t = document.createElement('div'); t.className = 't'; t.textContent = title; t.title = title;
  d.append(pw, t); d.btns = b; d.title_ = title;
  d.setRating = (v, src) => {
    let r = ov.querySelector('.r');
    if (!r) { r = document.createElement('div'); r.className = 'r'; ov.insertBefore(r, ov.querySelector('.o') || b); }
    r.textContent = `★ ${v} ${src}`;
  };
  d.setPlot = (txt) => {
    let o = ov.querySelector('.o');
    if (!o) { o = document.createElement('div'); o.className = 'o'; ov.insertBefore(o, b); }
    o.textContent = txt;
  };
  return d;
}
function fillCard(d, { subs, plot, rating }) {
  if (!performance.getEntriesByName('cat-first').length) performance.mark('cat-first');
  if (rating) d.setRating(rating, 'TMDB');
  if (plot) d.setPlot(plot);
  if (d.filled) return; d.filled = true;
  const posterOf = () => d.querySelector('img')?.src || null;
  for (const k of subs) {
    const btn = document.createElement('button'); btn.textContent = '▶ ' + PROVIDERS[k].label;
    btn.onclick = () => play(k, d.title_, posterOf(), undefined, undefined, d.meta);
    d.btns.append(btn);
  }
  if (subs.length) {
    const add = document.createElement('button'); add.textContent = '+ Listem'; add.className = 'add';
    add.onclick = async () => {
      const k = subs[0];
      try { await window.api.progressAdd({ service: k, title: d.title_, poster: posterOf(), url: PROVIDERS[k].url(d.title_), status: 'planned', tmdbId: d.meta?.id, mediaType: d.meta?.type }); add.textContent = '✓ Eklendi'; add.disabled = true; renderCont(); }
      catch { add.textContent = 'Hata'; }
    };
    d.btns.append(add);
  }
}

// Gözat: seçili her platform için ayrı keşif isteği -> hangi platformda olduğu ayrıntı çağrısı olmadan bilinir
async function browse(type) {
  const subs = cfg.subs.filter((s) => provIds[s]);
  const lists = await Promise.all(subs.map((s) => tmdb(`/discover/${type}`, { with_watch_providers: provIds[s], watch_region: cfg.region, with_watch_monetization_types: 'flatrate', sort_by: 'popularity.desc' })));
  const map = new Map();
  lists.forEach((l, i) => l.results.forEach((it) => { const e = map.get(it.id) || { it, subs: [] }; e.subs.push(subs[i]); map.set(it.id, e); }));
  const merged = [...map.values()].sort((a, b) => (b.it.popularity || 0) - (a.it.popularity || 0)).slice(0, 30);
  const rows = subs.map((s, i) => ({ label: PROVIDERS[s].label + "'te popüler", items: lists[i].results.slice(0, 20).map((it) => map.get(it.id)) }));
  return { merged, rows };
}

const setMode = (m) => {
  $('#rows').hidden = m !== 'rows'; $('#grid').hidden = m !== 'grid';
  if (m !== 'rows') { $('#hero').hidden = true; document.body.classList.remove('hero-on'); }
};
function mkCard(x, type) {
  x.title = x.it.title || x.it.name;
  const c = makeCard(x.title, x.it.poster_path ? 'https://image.tmdb.org/t/p/w342' + x.it.poster_path : null);
  c.meta = { id: x.it.id, type };
  if (x.subs) fillCard(c, { subs: x.subs, plot: x.it.overview, rating: x.it.vote_average ? x.it.vote_average.toFixed(1) : null });
  return c;
}
// Netflix tarzı yatay sıra: başlık + oklarla kayan kapak şeridi
function makeRow(label, cards) {
  const sec = document.createElement('section'); sec.className = 'rowsec';
  const h = document.createElement('h2'); h.className = 'rt'; h.textContent = label;
  const wrap = document.createElement('div'); wrap.className = 'rowwrap';
  const strip = document.createElement('div'); strip.className = 'strip'; strip.append(...cards);
  const arrow = (cls, txt, dir) => { const b = document.createElement('button'); b.className = 'arr ' + cls; b.textContent = txt; b.setAttribute('aria-label', dir < 0 ? 'Geri' : 'İleri'); b.onclick = () => strip.scrollBy({ left: dir * strip.clientWidth * 0.85, behavior: 'smooth' }); return b; };
  wrap.append(arrow('l', '‹', -1), strip, arrow('r', '›', 1));
  sec.append(h, wrap); return sec;
}
// Üstteki büyük afiş: en popüler içerik, arka plan resmi + özet + oynat düğmeleri
function renderHero(x, type) {
  const hero = $('#hero'), bd = x?.it?.backdrop_path;
  if (!x || !/^\/[\w.-]+\.(jpg|png)$/.test(bd || '')) { hero.hidden = true; document.body.classList.remove('hero-on'); return; }
  const img = document.createElement('img'); img.className = 'hbg'; img.alt = ''; img.src = 'https://image.tmdb.org/t/p/w1280' + bd;
  const box = document.createElement('div'); box.className = 'hc';
  const h = document.createElement('h2'); h.className = 'ht'; h.textContent = x.it.title || x.it.name;
  const meta = document.createElement('div'); meta.className = 'hm';
  meta.textContent = [x.it.vote_average ? `★ ${x.it.vote_average.toFixed(1)}` : '', (x.subs || []).map((k) => PROVIDERS[k].label).join(' · ')].filter(Boolean).join('   ');
  const d = document.createElement('p'); d.className = 'hd'; d.textContent = x.it.overview || '';
  const card = mkCard(x, type);   // düğmeleri (oynat, listeme ekle) kart mantığından alınır
  box.append(h, meta, d, card.btns);
  hero.replaceChildren(img, box); hero.hidden = false; document.body.classList.add('hero-on');
}

async function refresh() {
  for (const n of ['cat-start', 'cat-cards', 'cat-first', 'cat-done']) performance.clearMarks(n);
  performance.mark('cat-start');
  const my = ++seq, grid = $('#grid'); $('#banner').textContent = '';
  const qq = $('#q').value.trim();
  if (!cfg.subs.length && !qq) { setMode('grid'); grid.replaceChildren(); $('#banner').textContent = 'Üstten üyeliklerini seç.'; return; }
  if (!cfg.hasKey) {
    setMode('grid');
    $('#banner').textContent = 'Demo veri — gerçek katalog için ⚙ ile TMDB anahtarı gir.';
    const frag = document.createDocumentFragment();
    for (const d of DEMO.filter((x) => x.subs.some((s) => cfg.subs.includes(s)) && (!qq || fold(x.title).includes(fold(qq))))) {
      const c = makeCard(d.title, null); fillCard(c, { subs: d.subs.filter((s) => cfg.subs.includes(s)) }); frag.append(c);
    }
    grid.replaceChildren(frag);
    return;
  }
  try {
    const type = $('#type').value, q = $('#q').value.trim();
    if (q) $('#banner').textContent = 'Aranıyor…';
    await Promise.all(q ? [loadProviders('movie'), loadProviders('tv')] : [loadProviders(type)]); if (my !== seq) return;
    if (!q) {
      const ids = cfg.subs.map((s) => provIds[s]).filter(Boolean);
      const missing = cfg.subs.filter((x) => !provIds[x]).map((x) => PROVIDERS[x].label);
      if (!ids.length) { setMode('grid'); grid.replaceChildren(); $('#banner').textContent = `Bu bölgede (${cfg.region}) seçili platform bulunamadı.`; return; }
      if (missing.length) $('#banner').textContent = `TMDB'de ${cfg.region} bölgesinde bulunamayan: ${missing.join(', ')}`;
      // ---- Gözat: afiş + yatay sıralar
      const { merged, rows } = await browse(type); if (my !== seq) return;
      const mcards = merged.map((x) => (x.card = mkCard(x, type)));
      const secs = [makeRow('Senin için popüler', mcards)];
      if (rows.length > 1) for (const r of rows) secs.push(makeRow(r.label, r.items.map((x) => mkCard(x, type))));
      $('#rows').replaceChildren(...secs);
      setMode('rows');
      renderHero(merged.find((x) => x.it.backdrop_path), type);
      performance.mark('cat-cards');
      if (cfg.hasOmdb) await Promise.all(merged.map((x) => lane(async () => {   // IMDb puanı: sadece OMDb anahtarı varsa
        if (my !== seq) return;
        let d = null; try { d = await window.api.tmdbDetail(type, x.it.id, cfg.region); } catch {}
        const im = await imdbInfo(d?.imdbId); if (my !== seq) return;
        if (im?.imdbRating && im.imdbRating !== 'N/A') x.card.setRating(im.imdbRating, 'IMDb');
      })));
      performance.mark('cat-done');
      return;
    }
    // ---- Arama: film + dizi, ızgara
    const items = (await searchAll(q)).map((x) => ({ it: x.it, type: x.type, subs: null }));
    if (my !== seq) return;
    $('#banner').textContent = items.length ? 'Gri kartlar seçili üyeliklerinde yok.' : `"${q}" için sonuç yok.`;
    const frag = document.createDocumentFragment();
    for (const x of items) { x.card = mkCard(x, x.type); frag.append(x.card); }
    setMode('grid'); grid.replaceChildren(frag);
    performance.mark('cat-cards');
    // Arka planda (en fazla 10 eşzamanlı): platform uygunluğu, ardından IMDb puanı
    await Promise.all(items.map((x) => lane(async () => {
      if (my !== seq) return;
      let d = null;
      try { d = await window.api.tmdbDetail(x.type, x.it.id, cfg.region); } catch {}
      if (my !== seq) return;
      const fl = d?.flatrate || [], pv = provBy[x.type] || {};
      x.subs = cfg.subs.filter((s) => fl.includes(pv[s]));
      if (!x.subs.length) {
        x.card.classList.add('off');
        if (x.it.vote_average) x.card.setRating(x.it.vote_average.toFixed(1), 'TMDB');
        if (x.it.overview) x.card.setPlot(x.it.overview);
        return;
      }
      fillCard(x.card, { subs: x.subs, plot: x.it.overview, rating: x.it.vote_average ? x.it.vote_average.toFixed(1) : null });
      const im = await imdbInfo(d?.imdbId); if (my !== seq) return;
      if (im?.imdbRating && im.imdbRating !== 'N/A') x.card.setRating(im.imdbRating, 'IMDb');
      if (!x.it.overview && im?.Plot && im.Plot !== 'N/A') x.card.setPlot(im.Plot);
    })));
    performance.mark('cat-done');
  } catch (e) { $('#banner').textContent = 'Hata: ' + e.message; }
}

(async () => {
  cfg = await window.api.load();
  addEventListener('scroll', () => document.querySelector('header').classList.toggle('solid', scrollY > 30), { passive: true });
  renderChips(); renderCont(); refresh();
  performance.mark('app-ready');
  if (cfg.autoSync && cfg.subs.length) syncSites();
  $('#type').onchange = refresh;
  $('#q').oninput = () => { clearTimeout(timer); timer = setTimeout(refresh, 350); };
  $('#q').onkeydown = (e) => { if (e.key === 'Enter') { clearTimeout(timer); refresh(); } };
  $('#cog').onclick = () => {
    $('#key').value = ''; $('#omdb').value = ''; $('#clearKeys').checked = false;
    $('#key').placeholder = cfg.hasKey ? 'kayıtlı — değiştirmek için yaz' : 'boşsa demo veri';
    $('#omdb').placeholder = cfg.hasOmdb ? 'kayıtlı — değiştirmek için yaz' : 'omdbapi.com/apikey.aspx';
    $('#autoSync').checked = !!cfg.autoSync; $('#region').value = cfg.region; $('#dlg').showModal();
  };
  const bk = (m) => { $('#bkMsg').textContent = m; };
  $('#bkExport').onclick = async () => {
    try { const r = await window.api.backupExport(); bk(r.ok ? `Yedeklendi: ${r.count} kayıt.` : 'İptal edildi.'); } catch { bk('Yedek alınamadı.'); }
  };
  $('#bkImport').onclick = async () => {
    try {
      const r = await window.api.backupImport();
      if (!r.ok) { bk(r.reason === 'cancel' ? 'İptal edildi.' : 'Geçersiz yedek dosyası.'); return; }
      bk(`Yüklendi: ${r.added} yeni, ${r.updated} güncellendi${r.skipped ? `, ${r.skipped} geçersiz atlandı` : ''}.`);
      cfg = { ...(await window.api.load()) };
      renderCont(); refresh();
    } catch { bk('Yükleme başarısız.'); }
  };
  $('#saveBtn').onclick = async (e) => {
    e.preventDefault();
    const clear = $('#clearKeys').checked, key = $('#key').value.trim(), omdb = $('#omdb').value.trim(), km = $('#keyMsg');
    cfg.region = ($('#region').value || 'TR').toUpperCase();
    const r = await window.api.save({ key, omdb, clearKey: clear, clearOmdb: clear, subs: cfg.subs, region: cfg.region, autoSync: $('#autoSync').checked });
    if (!r.ok) { km.style.color = '#f5a623'; km.textContent = 'Anahtar biçimi yanlış. TMDB "API Key (v3)" 32 karakterdir: sadece harf ve rakam. Uzun "Read Access Token" değil.'; return; }
    const MSG = { rejected: 'TMDB anahtarı reddetti (geçersiz). Doğru kopyaladığını kontrol et.', network: 'Anahtar kaydedildi ama TMDB\'ye ulaşılamadı (internet?).', notsaved: 'Anahtar kaydedilemedi (şifreleme kullanılamıyor).' };
    if (MSG[r.keyTest]) { km.style.color = '#f5a623'; km.textContent = MSG[r.keyTest]; }
    else { km.textContent = ''; $('#dlg').close(); }
    cfg = { ...(await window.api.load()) };
    refresh();
  };
})();
