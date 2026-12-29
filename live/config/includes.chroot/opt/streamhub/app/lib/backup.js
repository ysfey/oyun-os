'use strict';
// Yedek dosyası: sadece izleme kayıtları, notlar ve abonelik/bölge seçimi.
// API anahtarları, çerezler ve oturum verisi ASLA yazılmaz. İçe aktarırken her alan yeniden doğrulanır.
const { SERVICES, hostOk, str, numOrNull } = require('./validate');

const STATUSES = new Set(['watching', 'planned', 'watched']);
const MAX_ITEMS = 5000;
const MAX_BYTES = 5 * 1024 * 1024;
const int = (v, lo, hi) => (Number.isInteger(v) && v >= lo && v <= hi ? v : null);

function cleanEntry(e) {
  if (!e || typeof e !== 'object' || !(e.service in SERVICES) || !hostOk(e.service, e.url)) return null;
  const title = str(e.title, 200).trim();
  if (!title) return null;
  const o = {
    title, service: e.service, url: e.url,
    poster: /^https:\/\//.test(e.poster || '') ? str(e.poster, 500) : null,
    t: int(e.t, 0, 1e6) ?? 0, d: int(e.d, 0, 1e6) ?? 0,
    updated: int(e.updated, 0, 4e12) ?? Date.now(),
    status: STATUSES.has(e.status) ? e.status : 'watching'
  };
  for (const k of ['season', 'episode']) { const v = numOrNull(e[k]); if (v !== undefined && e[k] !== undefined) o[k] = v; }
  if (typeof e.note === 'string' && e.note) o.note = str(e.note, 500);
  if (int(e.tmdbId, 1, 1e9 - 1) && (e.mediaType === 'tv' || e.mediaType === 'movie')) { o.tmdbId = e.tmdbId; o.mediaType = e.mediaType; }
  if (e.watch && int(e.watch.id, 1, 1e9 - 1)) {
    o.watch = { id: e.watch.id, name: str(e.watch.name, 200), seen: int(e.watch.seen, 0, 1e9) };
  }
  return { id: e.service + ':' + title, entry: o };
}

function makeBackup(prog, cfg) {
  const items = {};
  for (const e of Object.values(prog)) { const c = cleanEntry(e); if (c) items[c.id] = c.entry; }
  return { app: 'streamhub', version: 1, exportedAt: new Date().toISOString(), progress: items,
    settings: { subs: Array.isArray(cfg.subs) ? cfg.subs.filter((s) => s in SERVICES) : [], region: /^[A-Z]{2}$/.test(cfg.region) ? cfg.region : 'TR' } };
}

// Dosya metnini doğrular; temiz { progress, settings } döner, geçersizse hata fırlatır.
function parseBackup(text) {
  if (typeof text !== 'string' || text.length > MAX_BYTES) throw new Error('too large');
  let j;
  try { j = JSON.parse(text); } catch { throw new Error('not json'); }
  if (!j || j.app !== 'streamhub' || j.version !== 1 || !j.progress || typeof j.progress !== 'object') throw new Error('not a backup');
  const raw = Object.values(j.progress);
  if (raw.length > MAX_ITEMS) throw new Error('too many items');
  const progress = {};
  let skipped = 0;
  for (const e of raw) { const c = cleanEntry(e); if (c) progress[c.id] = c.entry; else skipped++; }
  const s = j.settings || {};
  const settings = { subs: Array.isArray(s.subs) ? s.subs.filter((x) => typeof x === 'string' && x in SERVICES) : [], region: /^[A-Z]{2}$/.test(s.region) ? s.region : null };
  return { progress, settings, skipped };
}

// Aynı kayıt varsa daha yeni `updated` olan kazanır. Dönen: { added, updated }
function mergeInto(prog, incoming) {
  let added = 0, updated = 0;
  for (const [id, e] of Object.entries(incoming)) {
    const cur = prog[id];
    if (!cur) { prog[id] = e; added++; }
    else if (e.updated > (cur.updated || 0)) { prog[id] = { ...cur, ...e }; updated++; }
  }
  return { added, updated };
}

module.exports = { makeBackup, parseBackup, mergeInto, MAX_BYTES };
