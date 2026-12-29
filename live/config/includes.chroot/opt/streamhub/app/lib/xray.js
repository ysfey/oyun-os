'use strict';
// X-Ray panelinin saf (Electron'a bağımlı olmayan) mantığı; test/xray.test.js ile test edilir.
const { str } = require('./validate');

const PANEL = 340; // panel genişliği (renderer/style.css içindeki #xray ile aynı)
const playerWidth = (total, open) => Math.max(0, open ? total - PANEL : total);
const tunefindUrl = (title) => 'https://www.tunefind.com/search?query=' + encodeURIComponent(title);

const okId = (v) => Number.isInteger(v) && v > 0 && v < 1e9;
const image = (p) => (/^\/[\w.-]+\.(jpg|png)$/.test(p || '') ? 'https://image.tmdb.org/t/p/w185' + p : null);
const list = (v) => (Array.isArray(v) ? v : []);

const person = (p) => ({ id: p.id, name: str(p.name, 120), character: str(p.character, 160), photo: image(p.profile_path) });
const people = (v) => list(v).filter((p) => p && okId(p.id) && str(p.name, 1)).slice(0, 40).map(person);
const slimCredits = (raw) => ({ cast: people(raw?.cast), guests: people(raw?.guest_stars) });

// Oyuncunun en çok oy almış 10 yapımı; açık olan yapım listelenmez
function slimPerson(raw, exceptId) {
  const seen = new Set();
  return list(raw?.cast)
    .filter((x) => x && okId(x.id) && x.id !== exceptId && (x.media_type === 'movie' || x.media_type === 'tv') && str(x.title || x.name, 1))
    .sort((a, b) => (b.vote_count || 0) - (a.vote_count || 0))
    .filter((x) => { const k = x.media_type + x.id; if (seen.has(k)) return false; seen.add(k); return true; })
    .slice(0, 10)
    .map((x) => ({ id: x.id, type: x.media_type, title: str(x.title || x.name, 200), year: str(x.release_date || x.first_air_date, 4), poster: image(x.poster_path) }));
}

// Sayfa geçişlerinde anlık yanlış okuma kayda yazılmasın: aynı bölüm art arda iki kez okunmalı
function confirmEpisode(prevKey, now, matches) {
  const key = matches && now.season != null && now.episode != null ? now.season + ':' + now.episode : null;
  return { key, commit: key !== null && key === prevKey };
}

module.exports = { playerWidth, tunefindUrl, slimCredits, slimPerson, confirmEpisode };
