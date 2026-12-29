'use strict';
// Siteden okunan satırlardan "dizi adı + sezon + bölüm" çıkarır ve her diziyi tek kayda indirir.
// Saf fonksiyonlar (Electron'a bağımlı değil); test/series.test.js ile test edilir.

// Ekran okuyucu etiketleri ad dışında şeyler taşır: görünmez yön işaretleri, "Ad. 1/20. Yeni" sıra bilgisi, "Play of Ad"
const MARKS = /[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g;
const clean = (s) => String(s == null ? '' : s).replace(MARKS, '').replace(/\bS(\d{1,3})\s?B(\d{1,4})(?!\d)/g, 'S$1E$2').replace(/\s+/g, ' ').trim()
  .replace(/\. \d{1,3}\/\d{1,3}(?:\. .*)?$/, '').replace(/^(?:play|watch|resume) of (?=\S)/i, '');
// ı/i ayrımı kaldırılır: "FIRE FORCE" Türkçe küçültmede "fıre force" olur ve "Fire Force" ile eşleşmezdi
const fold = (s) => clean(s).toLocaleLowerCase('tr').replace(/ı/g, 'i').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9ığüşöç ]/g, ' ').replace(/\s+/g, ' ').trim();

const SEASON = /(?:\bS(?:ezon|eason)?|Sezon|Season)\s*\.?\s*(\d{1,3})(?!\d)/i;
const EPISODE = /(?:(?:\b|(?<=\bS\d{1,3}))E(?:p(?:isode)?)?|Bölüm|Böl|Bolum|Episode)\s*\.?\s*(\d{1,4})(?!\d)/i;
// Türkçe sıra: sayı önce gelir ("2. Sezon 3. Bölüm")
const SEASON_TR = /(\d{1,3})\s*\.\s*Sezon/i;
const EPISODE_TR = /(\d{1,4})\s*\.\s*B[öo]l[üu]m/i;
const LIMITED = /limited series|mini ?series|sınırlı dizi|collection/i;
const NOISE = /^(\d+\s*(min|dk|m)\b|\d+%|resume|devam|watch|izle|play|oynat|new|yeni)/i;
const stripMarks = (s) => clean(s.replace(new RegExp(SEASON_TR.source, 'ig'), ' ').replace(new RegExp(EPISODE_TR.source, 'ig'), ' ').replace(new RegExp(SEASON.source, 'ig'), ' ').replace(new RegExp(EPISODE.source, 'ig'), ' ').replace(/^[\s:.\-–—,"“”]+|[\s:.\-–—,"“”]+$/g, ''));
const unquote = (s) => clean(s).replace(/^["“”'‘’]+|["“”'‘’]+$/g, '');
const num = (m) => (m ? Number(m[1]) : null);
const seasonOf = (s) => num(s.match(SEASON_TR) || s.match(SEASON));
// "Sezon 2. Bölüm 3" yazımında 2 bölüm sanılmasın: önce sezon işareti çıkarılır
const episodeOf = (s) => { const t = s.replace(SEASON_TR.test(s) ? SEASON_TR : SEASON, ' '); return num(t.match(EPISODE_TR) || t.match(EPISODE)); };
const marked = (s) => SEASON_TR.test(s) || EPISODE_TR.test(s) || SEASON.test(s) || EPISODE.test(s);

// HBO kart etiketi: "Dizi. 1. Sezon, 4. Bölüm: Ad İzle. 1/5. 6 dakika kaldı" veya "Film İzle. 3/5. ...". Değilse null.
function parseTile(label) {
  const m = String(label == null ? '' : label).replace(MARKS, '').match(/^(.+?)\s+(?:İzle|Watch)\. \d{1,3}\/\d{1,3}(?:\.|$)/);
  if (!m) return null;
  const ep = m[1].match(/^(.+?)\. (\d{1,3}\. Sezon|Season \d{1,3})(.*)$/i);
  if (!ep) return { series: clean(m[1]), season: null, episode: null, epTitle: null };
  return { series: clean(ep[1]), season: seasonOf(ep[2]), episode: episodeOf(ep[3]), epTitle: clean(ep[3].split(': ').slice(1).join(': ')) || null };
}

// lines: bir kaydın metin satırları (Netflix: tek satır "Dizi: Sezon 2: "Bölüm adı"")
function parseEntry(lines) {
  const tile = parseTile(Array.isArray(lines) ? lines[0] : lines);
  if (tile) return tile;
  const ls = (Array.isArray(lines) ? lines : [lines]).map(clean).filter(Boolean);
  if (!ls.length) return null;
  if (ls.length === 1 && ls[0].includes(':')) {
    const segs = ls[0].split(':').map(clean).filter(Boolean);
    const rest = segs.slice(1);
    const seasonSeg = rest.find((x) => SEASON.test(x));
    const limited = rest.some((x) => LIMITED.test(x));
    if (seasonSeg || limited) {
      const tail = rest.filter((x) => x !== seasonSeg && !LIMITED.test(x));
      const epSeg = tail.map(unquote).filter(Boolean).pop() || '';
      return { series: segs[0], season: seasonSeg ? num(seasonSeg.match(SEASON)) : 1,
        episode: num(rest.join(' ').match(EPISODE)), epTitle: epSeg || null };
    }
    return { series: ls[0], season: null, episode: null, epTitle: null }; // "Film: Alt başlık" gibi: bütün ad korunur
  }
  const all = ls.join(' | ');
  const season = seasonOf(all), episode = episodeOf(all);
  const plain = ls.find((x) => !marked(x) && !NOISE.test(x));
  let series = plain || stripMarks(ls[0]);
  if (!plain && ls.length === 1) series = stripMarks(ls[0]);
  if (!series) return null;
  const epLine = ls.find(marked);
  return { series: clean(series), season, episode, epTitle: epLine ? (stripMarks(epLine) || null) : null };
}

// items: [{ lines, url }] en yeniden eskiye. Her dizi için ilk (en yeni) kayıt kalır.
function groupLatest(items) {
  const seen = new Map(), out = [];
  for (const it of items) {
    const p = parseEntry(it.lines || it.title);
    if (!p || !p.series || p.series.length > 150) continue;
    const k = fold(p.series);
    if (!k || seen.has(k)) continue;
    seen.set(k, true); out.push({ ...p, url: it.url });
  }
  return out;
}

// Oynatıcıdaki satırlar -> { title, season, episode, names, matches }. names: bölüm adı olabilecek satırlar.
// Açılan kaydın adı satırlarda geçiyorsa yapım odur (satır sırası platforma göre değişir).
function nowFrom(lines, recordTitle) {
  const ls = lines.map(clean).filter(Boolean);
  const own = ls.find((x) => fold(x) === fold(recordTitle));
  const title = own || ls.find((x) => !marked(x) && !NOISE.test(x));
  if (!title) return null;
  const rest = ls.filter((x) => x !== title), all = rest.join(' | ');
  const names = [...new Set(rest.map((x) => unquote(marked(x) ? stripMarks(x) : x)).filter(Boolean))];
  return { title, season: seasonOf(all), episode: episodeOf(all), names, matches: !!own };
}

module.exports = { parseEntry, groupLatest, fold, nowFrom };
