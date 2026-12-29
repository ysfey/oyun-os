'use strict';
// Sadece STREAMHUB_FAKE=1 iken kullanılır (ölçüm/test). Gecikmeli sahte TMDB/OMDb verisi üretir ve istek sayılarını dosyaya yazar.
const fs = require('fs');
const path = require('path');
const LAT = Number(process.env.STREAMHUB_LATENCY || 120);
const counts = { tmdb: 0, detail: 0, omdb: 0 };
const save = (dir) => { try { fs.writeFileSync(path.join(dir, 'fake-stats.json'), JSON.stringify(counts)); } catch {} };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function tmdb(p, params, dir) {
  counts.tmdb++; save(dir); await sleep(LAT);
  if (/^\/watch\/providers\//.test(p)) return { results: [{ provider_id: 8, provider_name: 'Netflix' }, { provider_id: 283, provider_name: 'Crunchyroll' }, { provider_id: 1899, provider_name: 'Max' }] };
  if (p === '/search/multi') { const q = String(params.query || ''); return { results: [{ id: 900 + q.length, media_type: 'tv', name: q, poster_path: '/' + q.replace(/\W/g, '') + '.jpg' }] }; }
  if (/^\/(discover|search)\//.test(p)) {
    const prov = params && params.with_watch_providers ? Number(params.with_watch_providers) : null;
    const ids = Array.from({ length: 20 }, (_, i) => i + 1).filter((id) => prov === null || (prov === 283 ? id % 2 === 1 : id % 2 === 0));
    return { results: ids.map((id) => ({ id, title: 'Film ' + id, name: 'Film ' + id, poster_path: null, overview: 'Özet ' + id, popularity: 100 - id, vote_average: 6.5 })) };
  }
  // X-Ray: sezon listesi, kadro ve kişi
  const se = p.match(/^\/tv\/\d+\/season\/(\d+)$/);
  if (se) return { episodes: [1, 2, 3, 4].map((e) => ({ episode_number: e, name: se[1] === '3' && e === 4 ? 'Bölüm Dört' : `Ad ${se[1]}.${e}` })) };
  const cr = p.match(/^\/(movie|tv)\/\d+(?:\/season\/(\d+)\/episode\/(\d+))?\/credits$/);
  if (cr) {
    let mode = null;
    try { mode = JSON.parse(fs.readFileSync(path.join(dir, 'fake-credits.json'), 'utf8')); } catch {}
    if (mode === 'no key') throw new Error('no key');
    if (mode === 'empty') return { cast: [] };
    const who = (id, name) => ({ id, name, character: 'Rol ' + id, profile_path: null });
    return { cast: [who(1, 'Ana Bir'), who(2, 'Ana İki')], guest_stars: cr[2] ? [who(3, `Konuk S${cr[2]}B${cr[3]}`)] : undefined };
  }
  if (/^\/person\/\d+\/combined_credits$/.test(p)) return { cast: [1, 2].map((id) => ({ id, media_type: 'movie', title: 'Yapım ' + id, release_date: '2020-01-01', vote_count: 9 - id })) };
  const m = p.match(/^\/(movie|tv)\/(\d+)$/);
  if (m) {
    counts.detail++; save(dir);
    const id = Number(m[2]);
    let ep = null;
    try { ep = JSON.parse(fs.readFileSync(path.join(dir, 'fake-ep.json'), 'utf8')); } catch {}
    return { number_of_seasons: 3, last_episode_to_air: ep ? { season_number: ep.season, episode_number: ep.episode, air_date: '2026-12-18' } : null, external_ids: { imdb_id: 'tt' + String(1000000 + id) }, 'watch/providers': { results: { TR: { flatrate: [{ provider_id: id % 2 ? 283 : 8 }] } } } };
  }
  throw new Error('bad path');
}
async function omdb(id, dir) {
  counts.omdb++; save(dir); await sleep(LAT);
  return { imdbRating: '7.' + id.slice(-1), Plot: 'Plot ' + id, Poster: 'N/A' };
}
module.exports = { tmdb, omdb };
