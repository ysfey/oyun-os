const electron = require('electron');
const { dialog, Notification, clipboard, app, BrowserWindow, WebContentsView, ipcMain, shell, safeStorage, desktopCapturer, session } = electron;
// castlabs (Widevine'li) Electron'da `components` vardır; standart Electron'da undefined
const { components } = electron;
const path = require('path');
const fs = require('fs');

const { pathToFileURL } = require('url');
const RENDERER_URL = pathToFileURL(path.join(__dirname, 'renderer')).href;


// Sadece kendi renderer dosyamızdan gelen IPC çağrıları kabul edilir
const handle = (ch, fn) => ipcMain.handle(ch, async (e, ...a) => {
  if (!e.senderFrame || !e.senderFrame.url.startsWith(RENDERER_URL)) { log('WARN', 'untrusted sender on ' + ch); throw new Error('untrusted sender'); }
  try { return await fn(e, ...a); } catch (err) { log('ERROR', ch + ': ' + (err && err.message)); throw err; }
});

// Hata günlüğü: userData\streamhub.log (512 KB aşınca .old'a döner). Anahtarlar maskelenir.
function log(level, msg) {
  try {
    const f = path.join(app.getPath('userData'), 'streamhub.log');
    try { if (fs.statSync(f).size > 512 * 1024) fs.renameSync(f, f + '.old'); } catch {}
    const clean = String(msg).replace(/(api_?key=)[^&\s"']+/gi, '$1***').slice(0, 2000);
    fs.appendFileSync(f, `${new Date().toISOString()} ${level} ${clean}\n`);
  } catch {}
}
process.on('uncaughtException', (e) => log('ERROR', 'uncaught ' + (e && e.stack || e)));
process.on('unhandledRejection', (e) => log('ERROR', 'unhandled ' + (e && e.stack || e)));

const { performance } = require('perf_hooks');
const PERF = process.env.STREAMHUB_PERF === '1', FAKE = process.env.STREAMHUB_FAKE === '1';
const fake = FAKE ? require('./lib/fake') : null;
const marks = { start: Math.round(performance.timeOrigin) };
const mark = (n) => {
  marks[n] = Math.round(performance.timeOrigin + performance.now());
  if (PERF) try { fs.writeFileSync(path.join(app.getPath('userData'), 'perf.json'), JSON.stringify(marks)); } catch {}
};
const backup = require('./lib/backup');
const seriesLib = require('./lib/series');
const pageReader = require('./lib/page-reader');
const searchOpen = require('./lib/search-open');
const xray = require('./lib/xray');
const tv = require('./lib/tv');
const { runCommand } = require('./lib/command');
const { execFile } = require('child_process');
const { SERVICES, hostOk, str, keyOk, TMDB_PATH, TMDB_PARAMS, numOrNull } = require('./lib/validate');

// TV kipi (--tv): LOS'ta tam ekran ve gamepad ile kullanılır; Windows sürümü değişmez
const TV = process.argv.includes('--tv');
if (TV) app.commandLine.appendSwitch('disk-cache-size', String(256 * 1024 * 1024));

const BAR = 52; // renderer'daki oynatıcı çubuğunun yüksekliği
const cfgPath = () => path.join(app.getPath('userData'), 'config.json');
const progPath = () => path.join(app.getPath('userData'), 'progress.json');

const enc = (v) => v && safeStorage.isEncryptionAvailable() ? safeStorage.encryptString(v).toString('base64') : '';
const dec = (v) => v && safeStorage.isEncryptionAvailable() ? safeStorage.decryptString(Buffer.from(v, 'base64')) : '';

function loadCfg() {
  try {
    const r = JSON.parse(fs.readFileSync(cfgPath(), 'utf8'));
    return { key: dec(r.key), omdb: dec(r.omdb), subs: r.subs || [], region: r.region || 'TR', autoSync: r.autoSync === true };
  } catch { return { key: '', omdb: '', subs: [], region: 'TR', autoSync: false }; }
}
function saveCfg(c) {
  fs.writeFileSync(cfgPath(), JSON.stringify({ key: enc(c.key), omdb: enc(c.omdb), subs: c.subs, region: c.region, autoSync: c.autoSync === true }));
}

let prog = {};
try { prog = JSON.parse(fs.readFileSync(progPath(), 'utf8')); } catch {}
let saveTimer;
const saveProg = () => { clearTimeout(saveTimer); saveTimer = setTimeout(() => fs.writeFile(progPath(), JSON.stringify(prog), () => {}), 300); };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let win, view, cur, poll;
let tvInset = 0, cursor, at = { x: 0, y: 0 }, cursorTimer; // TV kipi: alttaki pay ve çizilen fare imleci
let xOpen = false; // X-Ray paneli açık mı (video panel kadar daralır)
let compReady = Promise.resolve(); // Widevine bileşeni hazır olunca çözülür (sadece oynatmadan önce gerekir)
const layout = () => {
  if (!view || !win) return;
  const [w, h] = win.getContentSize();
  if (TV) {
    const side = xOpen ? Math.round((w - xray.playerWidth(w, true)) * win.webContents.getZoomFactor()) : 0;
    view.setBounds({ x: 0, y: 0, width: w - side, height: Math.round(h * (1 - tvInset)) });
    return;
  }
  const top = win.isFullScreen() ? 0 : BAR; // tam ekranda çubuk gizlenir
  view.setBounds({ x: 0, y: top, width: xray.playerWidth(w, xOpen), height: h - top });
};

// Sayfadaki asıl video öğesinin süresi/konumu (reklam ve fragmanları >60 sn eşiği eler)
const READ_JS = `(() => { const v = [...document.querySelectorAll('video')].find(x => x.duration > 0); return v ? { t: v.currentTime, d: v.duration } : null; })()`;

async function tick() {
  if (!view || !cur) return;
  const wc = view.webContents;
  let v = null;
  try { v = await wc.executeJavaScript(READ_JS); } catch {}
  let url = wc.getURL();
  if (FAKE) try { const f = JSON.parse(fs.readFileSync(path.join(app.getPath('userData'), 'fake-now.json'), 'utf8')); if (f.v) ({ v, url } = f); } catch {}
  if (v && v.d > 60 && (/\/(watch|video|izle|player)\b/i.test(url) || v.d > 900)) {
    const now = { url, t: Math.floor(v.t), d: Math.floor(v.d), updated: Date.now(), status: 'watching' };
    const o = xs.other; // sitede başka yapıma geçildiyse ilerleme onun kaydına yazılır
    const id = o ? o.id : cur.id;
    // Adres değişti: hangi yapım olduğu okunana kadar kaydın önceki hali saklanır (bkz. readXray)
    if (!xs.unsure && prog[id]?.url !== url) xs.unsure = { id, base: prog[id] ? { ...prog[id] } : null };
    if (o) prog[o.id] = { poster: null, ...(prog[o.id] || {}), title: o.title, service: cur.service, ...o.extra, ...now };
    else prog[cur.id] = { ...(prog[cur.id] || {}), title: cur.title, service: cur.service, poster: cur.poster, ...now };
    saveProg();
  }
  return v;
}

async function closeView() {
  if (!view) return;
  await tick();
  clearInterval(poll); poll = null;
  if (cursor) { clearTimeout(cursorTimer); win.contentView.removeChildView(cursor); cursor.webContents.close(); cursor = null; }
  tvInset = 0;
  win.contentView.removeChildView(view);
  view.webContents.close();
  view = null; cur = null; xOpen = false; resetXray();
}

handle('cfg:load', () => {
  const c = loadCfg();
  return { hasKey: FAKE || !!c.key, hasOmdb: FAKE || !!c.omdb, subs: c.subs, region: c.region, autoSync: c.autoSync };
});
handle('cfg:save', async (_e, c) => {
  // Biçimi bozuk anahtar sessizce yok sayılmaz: kullanıcıya hata döner
  if ((c?.key && !keyOk(c.key)) || (c?.omdb && !keyOk(c.omdb))) return { ok: false, reason: 'format' };
  const old = loadCfg();
  const pick = (val, clear, prev) => (clear ? '' : keyOk(val) || prev);
  saveCfg({
    key: pick(c?.key, c?.clearKey, old.key), omdb: pick(c?.omdb, c?.clearOmdb, old.omdb),
    subs: Array.isArray(c?.subs) ? c.subs.filter((x) => x in SERVICES) : [],
    region: /^[A-Z]{2}$/.test(c?.region) ? c.region : 'TR',
    autoSync: typeof c?.autoSync === 'boolean' ? c.autoSync : old.autoSync
  });
  const res = { ok: true };
  if (c?.key && !FAKE) { // yeni TMDB anahtarı hemen sınanır
    try { await tmdbFetch('/configuration', {}); res.keyTest = 'ok'; }
    catch (err) { res.keyTest = /401|403/.test(String(err.message)) ? 'rejected' : 'network'; }
  }
  if (c?.key && !loadCfg().key) res.keyTest = 'notsaved'; // şifreleme kullanılamıyorsa kayıt boş kalır
  return res;
});

// TMDB / OMDb istekleri main sürecinde yapılır: anahtarlar renderer'a hiç inmez
// ---- önbellek (bellek + disk): TMDB/OMDb yanıtları; arayüz tekrar tekrar ağa gitmez ----
const TTL = { get: 6 * 3600e3, detail: 24 * 3600e3, omdb: 7 * 24 * 3600e3 };
const cache = new Map();
let cacheTimer;
const cachePath = () => path.join(app.getPath('userData'), 'cache.json');
function loadCache() {
  try {
    const o = JSON.parse(fs.readFileSync(cachePath(), 'utf8')), now = Date.now();
    for (const [k, e] of Object.entries(o)) if (e && now - e.t < TTL.omdb) cache.set(k, e);
  } catch {}
}
const cget = (k, ttl) => { const e = cache.get(k); return e && Date.now() - e.t < ttl ? e.v : undefined; };
function cset(k, v) {
  cache.set(k, { t: Date.now(), v });
  if (cache.size > 1500) for (const key of [...cache.keys()].slice(0, 300)) cache.delete(key);
  clearTimeout(cacheTimer);
  cacheTimer = setTimeout(() => fs.writeFile(cachePath(), JSON.stringify(Object.fromEntries(cache)), () => {}), 2000);
}

// TMDB / OMDb istekleri main sürecinde yapılır: anahtarlar renderer'a hiç inmez
async function tmdbFetch(p, params) {
  const key = loadCfg().key;
  if (!key) throw new Error('no key');
  const u = new URL('https://api.themoviedb.org/3' + p);
  for (const [k, v] of Object.entries(params || {})) {
    if (!TMDB_PARAMS.has(k) || (typeof v !== 'string' && typeof v !== 'number')) continue;
    if (k === 'page' && !/^[1-5]$/.test(String(v))) continue; // sayfa: sadece 1-5
    u.searchParams.set(k, String(v).slice(0, 200));
  }
  u.searchParams.set('language', 'tr-TR');
  u.searchParams.set('api_key', key);
  const r = await fetch(u, { signal: AbortSignal.timeout(15000) });
  if (!r.ok) throw new Error('TMDB ' + r.status);
  return r.json();
}
const tmdbAny = (p, params = {}) => (FAKE ? fake.tmdb(p, params, app.getPath('userData')) : tmdbFetch(p, params));
handle('tmdb:get', async (_e, p, params = {}) => {
  if (typeof p !== 'string' || !TMDB_PATH.test(p)) throw new Error('bad path');
  const ck = 'g:' + p + JSON.stringify(Object.entries(params || {}).filter(([k]) => TMDB_PARAMS.has(k)).sort());
  const hit = cget(ck, TTL.get); if (hit) return hit;
  const j = FAKE ? await fake.tmdb(p, params, app.getPath('userData')) : await tmdbFetch(p, params);
  cset(ck, j); return j;
});
// Ayrıntı: sadece arayüzün ihtiyacı olan küçük alanlar döner (imdb kimliği + bölgedeki abonelik platformları)
handle('tmdb:detail', async (_e, type, id, region) => {
  if ((type !== 'movie' && type !== 'tv') || !Number.isInteger(id) || id < 1 || id > 999999999 || !/^[A-Z]{2}$/.test(region)) throw new Error('bad args');
  const ck = `d:${type}:${id}:${region}`;
  const hit = cget(ck, TTL.detail); if (hit) return hit;
  const p = `/${type}/${id}`;
  const raw = FAKE ? await fake.tmdb(p, {}, app.getPath('userData')) : await tmdbFetch(p, { append_to_response: 'external_ids,watch/providers' });
  const out = {
    imdbId: /^tt\d{1,10}$/.test(raw.external_ids?.imdb_id || '') ? raw.external_ids.imdb_id : null,
    flatrate: (raw['watch/providers']?.results?.[region]?.flatrate || []).map((x) => x.provider_id).filter(Number.isInteger)
  };
  cset(ck, out); return out;
});
handle('omdb:get', async (_e, imdbId) => {
  if (typeof imdbId !== 'string' || !/^tt\d{1,10}$/.test(imdbId)) return null;
  const ck = 'o:' + imdbId;
  const hit = cget(ck, TTL.omdb); if (hit) return hit;
  let j;
  if (FAKE) j = await fake.omdb(imdbId, app.getPath('userData'));
  else {
    const key = loadCfg().omdb;
    if (!key) return null;
    const u = new URL('https://www.omdbapi.com/');
    u.searchParams.set('apikey', key); u.searchParams.set('i', imdbId); u.searchParams.set('plot', 'short');
    const r = await fetch(u, { signal: AbortSignal.timeout(15000) });
    if (!r.ok) return null;
    j = await r.json();
    if (j.Response !== 'True') return null;
  }
  // sadece arayüzün kullandığı alanlar döner (poster TMDB'den alınır)
  const out = { imdbRating: str(j.imdbRating, 10), Plot: str(j.Plot, 1000) };
  cset(ck, out); return out;
});

// Yapımın diğer dillerdeki adları; TMDB'ye ulaşılamazsa yalnızca tıklanan ad
async function namesOf(title, info) {
  try {
    const i = info || await lookupTitle(title);
    if (!i) return searchOpen.titleNames(null, title);
    const ck = `n:${i.type}:${i.id}`;
    let n = cget(ck, TTL.detail);
    if (n === undefined) { n = searchOpen.titleNames(await tmdbAny(`/${i.type}/${i.id}`, { append_to_response: 'translations,alternative_titles' }), ''); cset(ck, n); }
    return searchOpen.withTitle(n, title);
  } catch { return searchOpen.titleNames(null, title); }
}
// Arama sayfası açıldıysa doğru yapımın sayfasına geçer (orada "İzle" düğmesi var); bulunamazsa sonuçlar ekranda kalır
async function openExact(wc, o, info, names) {
  const page = {
    gone: () => wc.isDestroyed(), url: () => wc.getURL(), load: (u) => { wc.loadURL(u).catch(() => {}); },
    find: (names) => wc.executeJavaScript(`(${pageReader.findExact})(${JSON.stringify(names)},${JSON.stringify(info ? info.type : null)})`)
  };
  const searchUrl = (q) => { const u = new URL(o.url); u.search = '?q=' + encodeURIComponent(q); return u.href; };
  const r = await searchOpen.openBySearch(page, { names, searchUrl, ok: (u) => hostOk(o.service, u), wait: () => sleep(500) });
  if (r === false && !wc.isDestroyed()) flashUi(`"${o.title}" bulunamadı — arama sonuçları açık`);
}
let openNo = 0; // hazırlık sürerken kapatılan ya da yenisi istenen açılış yarıda bırakılır
handle('player:open', async (_e, o) => {
  const no = ++openNo;
  if (!o || !(o.service in SERVICES) || !hostOk(o.service, o.url)) throw new Error('invalid player request');
  const o0 = o;
  o = { service: o.service, url: o.url, title: str(o.title, 200), t: Number(o.t) > 0 ? Number(o.t) : 0,
        poster: /^https:\/\//.test(o.poster || '') ? str(o.poster, 500) : null };
  if (o0.copy === true && o.title) clipboard.writeText(o.title);
  await Promise.race([compReady, sleep(15000)]); // Widevine hazır değilse en fazla 15 sn bekle
  if (view) await closeView();
  const id = o.service + ':' + o.title;
  const given = Number.isInteger(o0.tmdbId) && o0.tmdbId > 0 && ['movie', 'tv'].includes(o0.mediaType) ? { id: o0.tmdbId, type: o0.mediaType } : null;
  const saved = prog[id]?.tmdbId && ['movie', 'tv'].includes(prog[id].mediaType) ? { id: prog[id].tmdbId, type: prog[id].mediaType } : null;
  // Ekranda Türkçe ad görünür, sitede özgün adla aranır
  let url = o.url, names = null;
  if (searchOpen.swapQuery(o.service, url, o.title, o.title)) {
    names = await Promise.race([namesOf(o.title, given || saved), sleep(5000)]) || searchOpen.titleNames(null, o.title);
    url = searchOpen.swapQuery(o.service, url, o.title, names.search[0]) || url;
  }
  if (no !== openNo) return;
  resetXray();
  cur = { id, title: o.title, service: o.service, poster: o.poster };
  if (prog[id]?.newEp) { delete prog[id].newEp; saveProg(); }
  if (!prog[id]) { prog[id] = { title: o.title, service: o.service, poster: o.poster, url: o.url, t: 0, d: 0, updated: Date.now() }; saveProg(); }
  view = new WebContentsView({ webPreferences: { partition: 'persist:streaming', sandbox: true, contextIsolation: true, nodeIntegration: false } });
  win.contentView.addChildView(view);
  layout();
  const wc = view.webContents;
  wc.on('before-input-event', onKey);
  if (TV) tvPlayer(wc);
  const httpsOnly = (e, u) => { if (!/^https:\/\//.test(u)) e.preventDefault(); };
  wc.on('will-navigate', httpsOnly); wc.on('will-redirect', httpsOnly);
  wc.setWindowOpenHandler(({ url }) => { if (/^https:\/\//.test(url)) wc.loadURL(url); return { action: 'deny' }; });
  const resumeT = o.t > 0 ? Math.floor(o.t) : 0;
  if (resumeT && o.service === 'netflix' && /\/watch\//.test(url)) url += (url.includes('?') ? '&' : '?') + 't=' + resumeT;
  if (resumeT && o.service !== 'netflix') {
    // video hazır olunca bir kez konuma atla (en çok ~25 sn dener)
    wc.once('did-finish-load', () => wc.executeJavaScript(`(() => { let n = 0; const i = setInterval(() => {
      const v = [...document.querySelectorAll('video')].find(x => x.duration > 60);
      if (v) { v.currentTime = ${resumeT}; clearInterval(i); } else if (++n > 50) clearInterval(i); }, 500); })()`).catch(() => {}));
  }
  if (names && ['hbomax', 'crunchyroll'].includes(o.service)) openExact(wc, o, given || saved, names).catch((e) => log('WARN', 'arama: ' + (e && e.message)));
  wc.loadURL(FAKE ? 'about:blank' : url);
  poll = setInterval(() => tick().then(readXray).catch((e) => log('WARN', 'xray: ' + (e && e.message))), FAKE ? 300 : 5000);
});
// ---- TV kipi ----
// Fare ve tuşlar CDP ile gönderilir: sendInputEvent başka kökenli çerçevelere (giriş kutuları) ulaşmaz.
const cdp = (method, params) => view.webContents.debugger.sendCommand(method, params);
const CURSOR = 'data:text/html,' + encodeURIComponent('<style>html,body{margin:0;overflow:hidden;background:transparent}</style><svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" viewBox="0 0 24 24"><path d="M2 1v18l5-4 3 7 3-1-3-7h7z" fill="white" stroke="black" stroke-width="1.5"/></svg>');
function tvPlayer(wc) {
  const zoom = () => { if (!wc.isDestroyed()) wc.setZoomFactor(tv.zoomFor(win.getContentSize()[1], 860)); };
  wc.on('did-navigate', zoom); wc.on('did-finish-load', zoom);
  wc.debugger.attach('1.3');
  const [w, h] = win.getContentSize();
  at = { x: Math.round(w / 2), y: Math.round(h / 2) };
  cursor = new WebContentsView({ webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false } });
  cursor.setBackgroundColor('#00000000');
  cursor.webContents.loadURL(CURSOR);
  win.contentView.addChildView(cursor);
  showCursor();
  wc.focus();
}
function showCursor() {
  const size = Math.round(win.getContentSize()[1] / 28);
  cursor.setBounds({ x: Math.round(at.x), y: Math.round(at.y), width: size, height: size });
  cursor.setVisible(true);
  clearTimeout(cursorTimer);
  cursorTimer = setTimeout(() => cursor?.setVisible(false), 3000);
}
const mouse = (type, extra) => cdp('Input.dispatchMouseEvent', { type, x: Math.round(at.x), y: Math.round(at.y), ...extra });
handle('tv:input', async (_e, o) => {
  if (!TV || !o || typeof o !== 'object') return null;
  if (o.quit === true) { // ilerleme kaydı kapanmadan yazılır
    await closeView(); clearTimeout(saveTimer);
    fs.writeFileSync(progPath(), JSON.stringify(prog));
    app.quit(); return true;
  }
  if (!view) return null;
  const wc = view.webContents, b = view.getBounds();
  if ('inset' in o) { tvInset = tv.inset(o.inset); layout(); }
  if (o.focus === true) wc.focus();
  if (o.back === true) { const can = wc.navigationHistory.canGoBack(); if (can) wc.navigationHistory.goBack(); return can; }
  if (Array.isArray(o.move)) { at = tv.move(at, o.move[0], o.move[1], b.width, b.height); showCursor(); await mouse('mouseMoved'); }
  if ('scroll' in o) await mouse('mouseWheel', { deltaX: 0, deltaY: tv.num(o.scroll, 400) });
  if (o.click === true) {
    at = tv.move(at, 0, 0, b.width, b.height); showCursor(); wc.focus();
    await mouse('mouseMoved');
    for (const type of ['mousePressed', 'mouseReleased']) await mouse(type, { button: 'left', buttons: type === 'mousePressed' ? 1 : 0, clickCount: 1 });
  }
  const text = tv.text(o.text);
  if (text) { wc.focus(); await cdp('Input.insertText', { text }); }
  for (const ev of tv.keyEvents(o.key)) await cdp('Input.dispatchKeyEvent', ev);
  return true;
});
handle('player:close', () => { openNo++; return closeView(); });
handle('player:external', () => { const u = view?.webContents.getURL(); if (u && /^https:\/\//.test(u)) shell.openExternal(u); });

// Ekran görüntüsü: oynatıcı görünümünü Resimler\StreamHub altına PNG olarak kaydeder
async function takeShot() {
  if (!view) return null;
  const img = await view.webContents.capturePage();
  const dir = path.join(app.getPath('pictures'), 'StreamHub');
  fs.mkdirSync(dir, { recursive: true });
  const base = (cur?.title || 'shot').replace(/[^\p{L}\p{N}\- ]+/gu, '').trim();
  const file = path.join(dir, `${base} ${new Date().toISOString().replace(/[:.]/g, '-')}.png`);
  fs.writeFileSync(file, img.toPNG());
  return file;
}
handle('player:shot', () => takeShot());

// Picture-in-Picture: sayfadaki asıl videoyu yüzen küçük pencereye alır / geri döndürür
const PIP_JS = `(async () => {
  const v = [...document.querySelectorAll('video')].find((x) => x.duration > 0);
  if (!v) return 'no-video';
  try {
    if (document.pictureInPictureElement) { await document.exitPictureInPicture(); return 'off'; }
    v.disablePictureInPicture = false;
    await v.requestPictureInPicture();
    return 'on';
  } catch { return 'error'; }
})()`;
async function togglePip() {
  if (!view) return 'no-video';
  try { return await view.webContents.executeJavaScript(PIP_JS, true); } catch { return 'error'; }
}
handle('player:pip', () => togglePip());

// Klavye kısayolları (pencere odaktayken; oynatıcı görünümü odaktaysa da çalışır)
const flashUi = (msg) => { if (win && !win.isDestroyed()) win.webContents.send('flash', msg); };
function onKey(e, input) {
  if (input.type !== 'keyDown' || input.isAutoRepeat) return;
  if (input.key === 'F7') {
    e.preventDefault();
    win.webContents.send('xray-toggle');
  } else if (input.key === 'F10') {
    e.preventDefault();
    takeShot().then((f) => flashUi(f ? 'Kaydedildi: ' + f : 'Önce bir içerik aç')).catch(() => flashUi('Ekran görüntüsü alınamadı'));
  } else if (input.key === 'F9') {
    e.preventDefault();
    // kullanıcı jesti ile tıklanır (getDisplayMedia bunu ister)
    win.webContents.executeJavaScript(`document.body.classList.contains('player') && document.querySelector('#prec').click()`, true).catch(() => {});
  } else if (input.key === 'F8') {
    e.preventDefault();
    togglePip().then((r) => { if (r === 'no-video') flashUi('Video bulunamadı — önce oynat'); else if (r === 'error') flashUi('PiP açılamadı'); });
  }
}

// Ekran kaydı: uygulama penceresi + sistem sesi (Windows loopback). Dosya Videolar\StreamHub altına yazılır.
handle('rec:save', (_e, buf) => {
  if (!(buf instanceof Uint8Array) || buf.length > 4e9) throw new Error('invalid data');
  const dir = path.join(app.getPath('videos'), 'StreamHub');
  fs.mkdirSync(dir, { recursive: true });
  const base = (cur?.title || 'kayit').replace(/[^\p{L}\p{N}\- ]+/gu, '').trim();
  const file = path.join(dir, `${base} ${new Date().toISOString().replace(/[:.]/g, '-')}.webm`);
  fs.writeFileSync(file, Buffer.from(buf));
  return file;
});

// ---- Faz 4: siteden "son izlenenler" (salt-okunur) ----
// Giriş yapılmış oturumda (persist:streaming) gizli pencerede sayfa açılır, sadece başlık + bağlantı okunur.
// Çerez, şifre, form verisi okunmaz. Okuyucu kodu bizim; sayfa içine sadece bu fonksiyon enjekte edilir.
const SITE = {
  netflix:     { url: 'https://www.netflix.com/viewingactivity', link: '^(https://www\\.netflix\\.com)?/title/\\d+', beforeColon: true },
  crunchyroll: { url: 'https://www.crunchyroll.com/history', link: '/(watch|series)/' },
  hbomax:      { url: 'https://www.hbomax.com/', link: '/(video|show|movie|series|episode)', rail: true },
  prime:       { url: 'https://www.primevideo.com/', link: '/detail/', rail: true },
  disney:      { url: 'https://www.disneyplus.com/', link: '/(play|video|browse/entity)', rail: true },
  tabii:       { url: 'https://www.tabii.com/tr', link: '/(izle|watch|dizi|film|detay)', rail: true },
  exxen:       { url: 'https://www.exxen.com/tr', link: '/(izle|watch|dizi|film)', rail: true },
  gain:        { url: 'https://www.gain.tv/', link: '/(izle|watch|dizi|film)', rail: true },
  appletv:     { url: 'https://tv.apple.com/', link: '/(show|movie|episode)/', rail: true },
  paramount:   { url: 'https://www.paramountplus.com/', link: '/(video|shows|movies)/', rail: true },
  mubi:        { url: 'https://mubi.com/en/', link: '/films/', rail: true }
};

// TMDB'de başlığı bul: dizinin kendi kapağı + kimlik (yeni bölüm takibi için). Anahtar yoksa null.
async function lookupTitle(name, preferTv) {
  const ck = 'm:' + (preferTv ? 'tv:' : '') + seriesLib.fold(name);
  const hit = cget(ck, TTL.detail); if (hit !== undefined) return hit;
  let out = null;
  try {
    const ud = app.getPath('userData');
    const j = FAKE ? await fake.tmdb('/search/multi', { query: name }, ud) : await tmdbFetch('/search/multi', { query: name });
    const fq = seriesLib.fold(name);
    const ok = (j.results || []).filter((x) => (x.media_type === 'tv' || x.media_type === 'movie') && Number.isInteger(x.id));
    const same = (x) => [x.name, x.title, x.original_name, x.original_title].some((n) => seriesLib.fold(n) === fq);
    const r = (preferTv ? ok.find((x) => x.media_type === 'tv' && same(x)) : null) || ok.find(same);
    if (r) out = { id: r.id, type: r.media_type, poster: /^\/[\w.-]+\.(jpg|png)$/.test(r.poster_path || '') ? 'https://image.tmdb.org/t/p/w342' + r.poster_path : null };
  } catch { return null; } // anahtar yok / ağ hatası: önbelleğe yazma
  cset(ck, out); return out;
}
// Bir sezonun [bölüm no, bölüm adı] listesi (önbellekli); alınamazsa null
async function episodeList(tvId, season) {
  const ck = `s:${tvId}:${season}`;
  let list = cget(ck, TTL.detail);
  if (!list) {
    try { const j = await tmdbAny(`/tv/${tvId}/season/${season}`); list = (j.episodes || []).map((e) => [e.episode_number, str(e.name, 200)]); cset(ck, list); } catch { return null; }
  }
  return list;
}
// Sezon bölüm listesinden, bölüm adına göre bölüm numarasını bul (Netflix sadece bölüm adını verir)
async function episodeNumber(tvId, season, epTitle) {
  if (FAKE || !epTitle || !Number.isInteger(season)) return null;
  const list = await episodeList(tvId, season);
  if (!list) return null;
  const f = seriesLib.fold(epTitle), m = list.find(([, n]) => seriesLib.fold(n) === f);
  return m ? m[0] : null;
}
async function ingestSeries(service, groups) {
  const now = Date.now(), keep = new Set();
  for (let i = 0; i < groups.length; i += 4) {
    await Promise.all(groups.slice(i, i + 4).map(async (g, j) => {
      const idx = i + j, id = service + ':' + g.series;
      keep.add(id);
      const info = await lookupTitle(g.series, g.season != null);
      let ep = g.episode;
      if (ep == null && info?.type === 'tv') ep = await episodeNumber(info.id, g.season, g.epTitle);
      const e = prog[id] || (prog[id] = { title: g.series, service, poster: null, url: g.url, t: 0, d: 0, source: 'site' });
      e.updated = now - idx * 1000;
      if (hostOk(service, g.url)) e.url = g.url;                      // son izlenen bölümün bağlantısı
      if (g.season != null) e.season = g.season;
      if (ep != null) e.episode = ep;
      if (info?.poster) e.poster = info.poster;                      // dizinin kendi kapağı
      if (info && !e.tmdbId) { e.tmdbId = info.id; e.mediaType = info.type; }
    }));
  }
  // Eski sürümün bölüm bölüm eklediği, dokunulmamış site kayıtlarını temizle
  for (const [id, e] of Object.entries(prog)) {
    if (e.service === service && e.source === 'site' && !keep.has(id) && !e.status && !e.note && e.season == null && !e.t) delete prog[id];
  }
  if (groups.length) saveProg();
}

let syncing = 0;
handle('site:recent', async (_e, service) => {
  if (typeof service !== 'string' || !(service in SITE)) throw new Error('invalid service');
  if (syncing >= 2) throw new Error('busy');
  syncing++;
  const c = SITE[service];
  const w = new BrowserWindow({ show: false, webPreferences: { partition: 'persist:streaming', sandbox: true,
    contextIsolation: true, nodeIntegration: false, backgroundThrottling: false } });
  try {
    const wc = w.webContents;
    wc.setAudioMuted(true);
    wc.setWindowOpenHandler(() => ({ action: 'deny' }));
    const httpsOnly = (ev, u) => { if (!/^https:\/\//.test(u)) ev.preventDefault(); };
    wc.on('will-navigate', httpsOnly); wc.on('will-redirect', httpsOnly);
    const fakeFile = FAKE ? path.join(app.getPath('userData'), 'fake-site.json') : null;
    const useFake = !!fakeFile && fs.existsSync(fakeFile);
    if (!useFake) wc.loadURL(c.url).catch(() => {});
    const js = `(${pageReader.toString()})(${JSON.stringify({ link: c.link, rail: !!c.rail, beforeColon: !!c.beforeColon })})`;
    let res = { items: [], loggedOut: false };
    if (useFake) res = JSON.parse(fs.readFileSync(fakeFile, 'utf8'));
    for (let i = 0; i < 40 && !useFake; i++) {
      await sleep(500);
      try { res = await wc.executeJavaScript(js); } catch { continue; }
      if (res && res.items && res.items.length) break;
    }
    // sayfadan gelen veri güvenilmezdir: doğrula ve kırp
    const raw = (Array.isArray(res?.items) ? res.items : [])
      .map((x) => ({ lines: (Array.isArray(x?.lines) ? x.lines : []).slice(0, 8).map((l) => str(l, 200)), url: str(x?.url, 600) }))
      .filter((x) => x.lines.length && hostOk(service, x.url));
    // Bölüm bölüm değil: her diziden tek kayıt (en son izlenen bölüm)
    const groups = seriesLib.groupLatest(raw).slice(0, 30);
    await ingestSeries(service, groups);
    return { status: groups.length ? 'ok' : (res?.loggedOut ? 'login' : 'none'), found: groups.length };
  } finally {
    syncing--;
    if (!w.isDestroyed()) w.destroy();
  }
});

// ---- Faz 5: durum (devam/izleyeceğim/izledim) ve sezon-bölüm ----
const STATUSES = new Set(['watching', 'planned', 'watched']);
handle('progress:set', (_e, id, patch) => {
  if (typeof id !== 'string' || !prog[id] || !patch || typeof patch !== 'object') return false;
  const e = prog[id];
  if (STATUSES.has(patch.status) && patch.status !== (e.status || 'watching')) { e.status = patch.status; e.updated = Date.now(); }
  for (const k of ['season', 'episode']) {
    if (k in patch) { const v = numOrNull(patch[k]); if (v !== undefined) e[k] = v; }
  }
  if ('note' in patch) e.note = str(patch.note, 500);
  if (patch.dismissNew === true) delete e.newEp;
  saveProg();
  return true;
});
handle('progress:add', (_e, o) => {
  if (!o || !(o.service in SERVICES) || !hostOk(o.service, o.url)) throw new Error('invalid item');
  const title = str(o.title, 200).trim();
  if (!title) throw new Error('invalid item');
  const id = o.service + ':' + title;
  if (!prog[id]) {
    prog[id] = { title, service: o.service, poster: /^https:\/\//.test(o.poster || '') ? str(o.poster, 500) : null,
      url: o.url, t: 0, d: 0, updated: Date.now(), status: STATUSES.has(o.status) ? o.status : 'planned' };
    saveProg();
  }
  // TMDB kimliği (yeni bölüm takibi için); yalnızca geçerli tam sayı ve tür kabul edilir
  if (Number.isInteger(o.tmdbId) && o.tmdbId > 0 && o.tmdbId < 1e9 && (o.mediaType === 'tv' || o.mediaType === 'movie') && !prog[id].tmdbId) {
    prog[id].tmdbId = o.tmdbId; prog[id].mediaType = o.mediaType; saveProg();
  }
  return id;
});

// ---- X-Ray: oynayan bölüm, Tunefind bağlantısı, kadro ----
// Oynatıcının ekrana yazdığı yapım/bölüm satırlarını okur (salt-okunur). Seçiciler tahmindir; doğrulananlar PLATFORMS.md'de.
const NOW_JS = `(() => {
  const m = navigator.mediaSession && navigator.mediaSession.metadata, out = [];
  if (m) out.push(m.title, m.artist, m.album);
  const sel = '[data-uia="video-title"],.atvwebplayersdk-title-text,.atvwebplayersdk-subtitle-text,.show-title-link,.erc-current-media-info h1,[data-testid="player-ux-asset-title"],[data-testid="player-ux-season-episode"],.title-field,.subtitle-field';
  for (const e of document.querySelectorAll(sel)) out.push(...(e.innerText || '').split('\\n'));
  return { lines: out.filter((x) => typeof x === 'string' && x.trim()).slice(0, 8), page: document.title };
})()`;
// { key: son okunan bölüm, raw: son satırlar, page: sayfadan bilinen, manual: elle seçilen,
//   other: sayfada oynayan başka yapımın kaydı, unsure: adres değişince saklanan kayıt { id, base } }
let xs = {};
function resetXray() { xs = {}; }

// Sezon yazmıyorsa: bölüm adı tek bir sezonda geçiyorsa o sezon. Emin olunamazsa null.
async function findEpisode(tvId, names, episode) {
  if (!names.length) return null;
  const ck = 'n:' + tvId;
  let count = cget(ck, TTL.detail);
  if (count === undefined) {
    try { count = Math.min(30, Number((await tmdbAny(`/tv/${tvId}`)).number_of_seasons) || 0); cset(ck, count); } catch { return null; }
  }
  const want = new Set(names.map(seriesLib.fold).filter(Boolean)), hits = [];
  for (let s = 1; s <= count; s++) {
    for (const [no, name] of (await episodeList(tvId, s)) || []) {
      if (want.has(seriesLib.fold(name)) && (episode == null || no === episode)) hits.push({ season: s, episode: no });
    }
  }
  return hits.length === 1 ? hits[0] : null;
}

async function readXray(v) {
  const mine = cur, st = xs;
  if (!view || !mine) return;
  let got;
  if (FAKE) { try { got = JSON.parse(fs.readFileSync(path.join(app.getPath('userData'), 'fake-now.json'), 'utf8')); } catch { return; } }
  else {
    if (!v || !(v.d > 60)) return; // video yokken sayfadaki başlık oynayan yapım değildir
    try { got = await view.webContents.executeJavaScript(NOW_JS); } catch { return; }
  }
  // sayfadan gelen veri güvenilmezdir: doğrula ve kırp
  let lines = (Array.isArray(got?.lines) ? got.lines : []).slice(0, 8).map((l) => str(l, 200));
  const weak = !lines.length; // elde yalnızca sekme başlığı var
  if (weak) lines = str(got?.page, 300).replace(/^(watch|izle)\s+/i, '').split(/\s+[|–—-]\s+/).slice(0, 8);
  const now = seriesLib.nowFrom(lines, mine.title);
  if (!now) return; // denetimler gizliyken yazı kaybolur: son bilgi korunur
  const raw = JSON.stringify(lines);
  if (raw !== st.raw) {
    const rec = prog[mine.id] || {};
    const info = now.matches && rec.tmdbId ? { id: rec.tmdbId, type: rec.mediaType } : await lookupTitle(now.title, now.season != null || now.episode != null);
    // Ad farklı ama yapım aynı olabilir (Türkçe / özgün ad): TMDB kimliği karşılaştırılır
    const own = now.matches || !info ? null : rec.tmdbId ? { id: rec.tmdbId, type: rec.mediaType } : await lookupTitle(mine.title);
    const matches = now.matches || (!!own && info.id === own.id && info.type === own.type);
    if (!matches && now.episode == null && (weak || !info)) return; // yapım adı olduğu belli değil
    let { season, episode } = now;
    if (info?.type === 'movie') season = episode = null;
    else if (info && (season == null || episode == null)) {
      if (season == null) { const f = await findEpisode(info.id, now.names, episode); if (f) ({ season, episode } = f); }
      else for (const nm of now.names) { episode = await episodeNumber(info.id, season, nm); if (episode != null) break; }
    }
    if (cur !== mine || xs !== st) return; // bu arada oynatıcı kapandı veya değişti
    // Bölüm çözülemediyse (ör. ağ hatası) sonraki turda yeniden denenir; TMDB listeleri önbellekten gelir
    st.raw = info && (info.type === 'movie' || (season != null && episode != null)) ? raw : null;
    const before = JSON.stringify(st.page);
    const pageKey = JSON.stringify([now.title, season, episode]);
    if (st.manual && st.manual.pageKey !== pageKey) st.manual = null;
    st.page = { title: now.title, type: info?.type || null, tmdbId: info?.id || null, season, episode, matches, pageKey };
    if (JSON.stringify(st.page) !== before) win.webContents.send('xray');
  }
  const p = st.page, c = xray.confirmEpisode(st.key, p, p.matches);
  st.key = c.key;
  const e = prog[mine.id];
  // Oynayan yapım belli oldu: bu arada yanlış kayda yazıldıysa o kaydı eski haline döndür
  const owner = p.matches ? mine.id : mine.service + ':' + p.title;
  if (st.unsure) {
    const { id, base } = st.unsure;
    st.unsure = null;
    if (id !== owner && prog[id]) {
      if (!base) delete prog[id];
      else for (const k of ['url', 't', 'd', 'updated', 'status']) { if (base[k] === undefined) delete prog[id][k]; else prog[id][k] = base[k]; }
      saveProg();
    }
  }
  if (p.matches) st.other = null;
  else if (!st.other || st.other.pageKey !== p.pageKey) {
    const extra = {};
    if (p.tmdbId) { extra.tmdbId = p.tmdbId; extra.mediaType = p.type; }
    if (p.season != null && p.episode != null) { extra.season = p.season; extra.episode = p.episode; }
    st.other = { id: owner, title: p.title, pageKey: p.pageKey, extra };
  }
  if (c.commit && !st.manual && e && (e.season !== p.season || e.episode !== p.episode)) { e.season = p.season; e.episode = p.episode; saveProg(); }
}

async function xrayNow() {
  const mine = cur, st = xs;
  if (!mine) return null;
  const rec = prog[mine.id] || {}, p = st.page;
  let out;
  if (p && (!p.matches || p.season != null || p.episode != null)) out = { title: p.title, type: p.type, tmdbId: p.tmdbId, season: p.season, episode: p.episode, source: 'page', matches: p.matches };
  else out = { title: mine.title, type: rec.mediaType || p?.type || null, tmdbId: rec.tmdbId || p?.tmdbId || null, season: rec.season ?? null, episode: rec.episode ?? null, source: 'record', matches: true };
  if (!out.tmdbId) {
    const info = await lookupTitle(out.title, out.season != null);
    if (info) { out.tmdbId = info.id; out.type = info.type; }
  }
  if (out.type === 'movie') out.season = out.episode = null;
  else if (st.manual) { out.season = st.manual.season; out.episode = st.manual.episode; out.source = 'manual'; }
  return cur === mine ? out : null;
}
handle('xray:now', () => xrayNow());
handle('xray:set', async (_e, season, episode) => {
  const ok = (n) => Number.isInteger(n) && n >= 1 && n <= 9999;
  if (!ok(season) || !ok(episode)) return false;
  const mine = cur, st = xs, now = await xrayNow();
  if (!now || now.type === 'movie' || cur !== mine) return false;
  st.manual = { season, episode, pageKey: st.page?.pageKey };
  const e = prog[mine.id];
  if (now.matches && e) { e.season = season; e.episode = episode; saveProg(); }
  return true;
});
handle('xray:open', (_e, open) => { xOpen = open === true && !!view; layout(); return xOpen; });
handle('xray:tunefind', async () => {
  const now = await xrayNow();
  if (!now) return false;
  const url = xray.tunefindUrl(now.title); // adres burada kurulur, arayüz adres gönderemez
  if (FAKE) fs.writeFileSync(path.join(app.getPath('userData'), 'fake-opened.txt'), url);
  else await shell.openExternal(url);
  return true;
});
const tmdbId = (n) => Number.isInteger(n) && n > 0 && n < 1e9;
handle('xray:cast', async (_e, type, id, season, episode) => {
  if ((type !== 'movie' && type !== 'tv') || !tmdbId(id)) throw new Error('bad args');
  const ep = type === 'tv' && Number.isInteger(season) && Number.isInteger(episode) && season >= 0 && episode >= 0;
  const base = `/${type}/${id}`, one = ep ? `${base}/season/${season}/episode/${episode}/credits` : `${base}/credits`;
  const hit = cget('x:' + one, TTL.detail); if (hit) return hit;
  let raw;
  try { raw = await tmdbAny(one); }
  catch (err) { if (!ep || !/TMDB 404/.test(err.message)) throw err; raw = await tmdbAny(`${base}/credits`); } // bölüm TMDB'de yok: dizinin kadrosu
  const out = xray.slimCredits(raw);
  cset('x:' + one, out); return out;
});
handle('xray:person', async (_e, id, exceptId) => {
  if (!tmdbId(id)) throw new Error('bad args');
  const ck = `p:${id}:${tmdbId(exceptId) ? exceptId : 0}`;
  const hit = cget(ck, TTL.detail); if (hit) return hit;
  const out = xray.slimPerson(await tmdbAny(`/person/${id}/combined_credits`), exceptId);
  cset(ck, out); return out;
});

// ---- Claude komutu (yazılı/sesli) ----
let asking = false;
handle('cmd:run', async (_e, text) => {
  if (asking || typeof text !== 'string' || !text.trim()) return { ok: false, reply: 'Önceki komut sürüyor' };
  asking = true;
  try { return { ok: true, ...await runCommand(prog, text.trim(), app.getPath('userData')) }; }
  catch (e) { log('ERROR', 'cmd: ' + e.message); return { ok: false, reply: e.code === 'ENOENT' ? 'Claude Code kurulu değil' : 'Komut anlaşılamadı' }; }
  finally { asking = false; }
});
// Windows sesle yazma (Win+H): odaktaki kutuya yazar, ek model/indirme gerekmez
handle('cmd:dictate', () => {
  if (process.platform !== 'win32') return false;
  const ps = 'Add-Type -Name K -Namespace W -MemberDefinition \'[DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, int e);\'; ' +
    '[W.K]::keybd_event(0x5B,0,0,0); [W.K]::keybd_event(0x48,0,0,0); [W.K]::keybd_event(0x48,0,2,0); [W.K]::keybd_event(0x5B,0,2,0)';
  execFile('powershell', ['-NoProfile', '-EncodedCommand', Buffer.from(ps, 'utf16le').toString('base64')], { windowsHide: true }, (e) => { if (e) log('ERROR', 'dictate: ' + e.message); });
  return true;
});

// ---- Faz 8: yeni bölüm uyarısı ----
// Takip edilen dizilerin TMDB'deki son yayınlanan bölümü saklanan değerden büyükse bildirim gösterilir.
function notify(title, body) {
  if (FAKE) { try { fs.appendFileSync(path.join(app.getPath('userData'), 'fake-notified.txt'), title + ' | ' + body + '\n'); } catch {} return; }
  if (!Notification.isSupported()) return;
  const n = new Notification({ title, body });
  n.on('click', () => { if (win && !win.isDestroyed()) { win.show(); win.focus(); } });
  n.show();
}
const epKey = (e) => e.season_number * 10000 + e.episode_number;
async function fetchTv(tvId) {
  return FAKE ? fake.tmdb(`/tv/${tvId}`, {}, app.getPath('userData')) : tmdbFetch(`/tv/${tvId}`, {});
}
let watchBusy = false;
async function checkWatches() {
  if (watchBusy) return { checked: 0, found: 0 };
  watchBusy = true;
  let checked = 0, found = 0;
  try {
    for (const e of Object.values(prog)) {
      if (!e.watch?.id || (e.status || 'watching') === 'watched') continue;
      let j;
      try { j = await fetchTv(e.watch.id); } catch { continue; }
      checked++;
      const last = j.last_episode_to_air;
      if (!last || !Number.isInteger(last.season_number) || !Number.isInteger(last.episode_number)) continue;
      const key = epKey(last);
      if (e.watch.seen == null) { e.watch.seen = key; continue; } // ilk kontrol: sadece başlangıç değeri
      if (key > e.watch.seen) {
        e.watch.seen = key; found++;
        e.newEp = { season: last.season_number, episode: last.episode_number, date: str(last.air_date, 10) };
        notify('Yeni bölüm: ' + e.title, `S${last.season_number} B${last.episode_number}${e.newEp.date ? ' · ' + e.newEp.date : ''}`);
      }
    }
    if (checked) saveProg();
  } finally { watchBusy = false; }
  return { checked, found };
}
handle('watch:check', () => checkWatches());
handle('watch:set', async (_e, id, on) => {
  const e = typeof id === 'string' ? prog[id] : null;
  if (!e) return { ok: false, reason: 'missing' };
  if (on !== true) { delete e.watch; delete e.newEp; saveProg(); return { ok: true }; }
  if (e.mediaType === 'movie') return { ok: false, reason: 'movie' };
  let tvId = e.mediaType === 'tv' ? e.tmdbId : null, name = e.title;
  try {
    if (!tvId) { // katalogdan eklenmemiş kayıt: başlıkla ara, ilk sonucu al
      const r = FAKE ? await fake.tmdb('/search/tv', { query: e.title }, app.getPath('userData')) : await tmdbFetch('/search/tv', { query: e.title });
      const first = r.results && r.results[0];
      if (!first || !Number.isInteger(first.id)) return { ok: false, reason: 'not-found' };
      tvId = first.id; name = str(first.name || first.title, 200);
    }
    const j = await fetchTv(tvId);
    const last = j.last_episode_to_air;
    e.watch = { id: tvId, name, seen: last && Number.isInteger(last.season_number) && Number.isInteger(last.episode_number) ? epKey(last) : null };
    saveProg();
    return { ok: true, name };
  } catch (err) { return { ok: false, reason: String(err.message) === 'no key' ? 'no-key' : 'error' }; }
});

// ---- Faz 9: dışa aktarma / yedek ----
// Test kancası: sadece sahte modda, dosya yolu ortam değişkeninden gelir (diyalog açılmaz).
const bfile = (mode) => {
  if (FAKE && process.env.STREAMHUB_BACKUP_FILE) return process.env.STREAMHUB_BACKUP_FILE;
  const opts = { title: 'StreamHub yedeği', filters: [{ name: 'StreamHub yedeği', extensions: ['json'] }] };
  if (mode === 'save') {
    const r = dialog.showSaveDialogSync(win, { ...opts, defaultPath: path.join(app.getPath('documents'), 'streamhub-yedek-' + new Date().toISOString().slice(0, 10) + '.json') });
    return r || null;
  }
  const r = dialog.showOpenDialogSync(win, { ...opts, properties: ['openFile'] });
  return r && r[0] || null;
};
handle('backup:export', () => {
  const f = bfile('save');
  if (!f) return { ok: false, reason: 'cancel' };
  const b = backup.makeBackup(prog, loadCfg());
  fs.writeFileSync(f, JSON.stringify(b, null, 2), 'utf8');
  return { ok: true, count: Object.keys(b.progress).length };
});
handle('backup:import', () => {
  const f = bfile('open');
  if (!f) return { ok: false, reason: 'cancel' };
  if (fs.statSync(f).size > backup.MAX_BYTES) return { ok: false, reason: 'invalid' };
  let r;
  try { r = backup.parseBackup(fs.readFileSync(f, 'utf8')); } catch (err) { log('WARN', 'backup import: ' + err.message); return { ok: false, reason: 'invalid' }; }
  const m = backup.mergeInto(prog, r.progress);
  saveProg();
  const c = loadCfg();
  if (r.settings.subs.length || r.settings.region) {
    saveCfg({ ...c, subs: [...new Set([...(c.subs || []), ...r.settings.subs])], region: r.settings.region || c.region });
  }
  return { ok: true, added: m.added, updated: m.updated, skipped: r.skipped };
});

handle('progress:all', () => prog);
handle('progress:note', (_e, id, note) => { if (typeof id === 'string' && prog[id]) { prog[id].note = str(note, 500); saveProg(); } });
handle('progress:del', (_e, id) => { if (typeof id === 'string') { delete prog[id]; saveProg(); } });

app.setAppUserModelId('local.streamhub');
app.whenReady().then(async () => {
  mark('ready');
  // LOS'ta anahtarlık hizmeti yok; olmadan TMDB anahtarı hiç kaydedilemezdi
  if (TV && process.platform === 'linux') safeStorage.setUsePlainTextEncryption(true);
  win = new BrowserWindow({
    width: 1280, height: 820, backgroundColor: '#f9faf5', icon: path.join(__dirname, 'renderer', 'icon.ico'), show: false, fullscreen: TV,
    webPreferences: { backgroundThrottling: !TV, preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: true, nodeIntegration: false }
  });
  win.setMenuBarVisibility(false);
  win.webContents.on('before-input-event', onKey);
  // Ana pencere hiçbir yere gitmez, yeni pencere açamaz
  win.webContents.on('will-navigate', (e) => e.preventDefault());
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  // Yayın sitelerinin oturumu: sadece DRM (EME) ve tam ekran izinli; kamera, mikrofon, konum, bildirim reddedilir
  const ALLOWED = new Set(['fullscreen', 'mediaKeySystem', 'clipboard-sanitized-write']);
  const ps = session.fromPartition('persist:streaming');
  ps.setPermissionRequestHandler((_wc, perm, cb) => cb(ALLOWED.has(perm)));
  ps.setPermissionCheckHandler((_wc, perm) => ALLOWED.has(perm));
  session.defaultSession.setDisplayMediaRequestHandler(async (_req, cb) => {
    const srcs = await desktopCapturer.getSources({ types: ['window'] });
    const mine = srcs.find((x) => x.id === win.getMediaSourceId());
    mine ? cb({ video: mine, audio: 'loopback' }) : cb({});
  }, { useSystemPicker: false });
  win.once('ready-to-show', () => { win.show(); mark('shown'); });
  win.on('resize', layout);
  // Hem sitenin tam ekran düğmesi hem F11 pencereyi tam ekran yapar
  for (const [ev, on] of [['enter-full-screen', '1'], ['leave-full-screen', '']]) win.on(ev, () => { layout(); win.webContents.send('fullscreen', on); });
  if (TV) {
    const fit = () => win.webContents.setZoomFactor(tv.zoomFor(win.getContentSize()[1], 720));
    win.webContents.on('did-finish-load', fit); win.on('resize', fit);
    win.on('leave-full-screen', () => win.setFullScreen(true)); // site tam ekrandan çıkınca pencere küçülmesin
  }
  win.loadFile('renderer/index.html', TV ? { query: { tv: '1' } } : undefined);
  loadCache();
  setTimeout(() => checkWatches().catch(() => {}), 15000);
  setInterval(() => checkWatches().catch(() => {}), 6 * 3600e3);
  // Linux'ta Widevine ilk indiğinde uygulama yeniden başlamadan çalışmaz (castLabs). 75: LOS'taki oyun-izle yeniden açar.
  const cdm = path.join(app.getPath('userData'), 'WidevineCdm');
  const fresh = TV && process.platform === 'linux' && !(fs.existsSync(cdm) && fs.readdirSync(cdm).some((n) => /^\d/.test(n)));
  if (components) compReady = components.whenReady().then(() => { mark('comps'); if (fresh) app.exit(75); }).catch((e) => log('ERROR', 'widevine: ' + (e && e.message)));
  else mark('comps');
});
app.on('web-contents-created', (_e, c) => c.on('will-attach-webview', (ev) => ev.preventDefault()));
app.on('window-all-closed', () => app.quit());
