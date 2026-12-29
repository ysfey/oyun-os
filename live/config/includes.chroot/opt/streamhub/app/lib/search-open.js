'use strict';
// Arama sayfasından doğru yapımın sayfasına geçiş (Electron'a bağımlı değil; test/search-open.test.js)
const { str } = require('./validate');

const arr = (v) => (Array.isArray(v) ? v : []);
const uniq = (l) => [...new Set(l.map((x) => str(x, 200).trim()).filter(Boolean))];

const isLatin = (s) => /\p{Script=Latin}/u.test(str(s, 200));
// Arama sırası: özgün / İngilizce ad, tıklanan (Türkçe) ad, en son Latin olmayan özgün ad
function withTitle({ search, match }, title) {
  const s = uniq([...search.filter(isLatin), title, ...search.filter((x) => !isLatin(x))]).slice(0, 5);
  return { search: s, match: uniq([...s, ...match]).slice(0, 30) };
}

// Adresteki arama sözcüğü. Türkçe kataloglu siteler (tabii, Exxen) burada yok: orada Türkçe ad aranır
const QUERY = { netflix: 'q', hbomax: 'q', crunchyroll: 'q', prime: 'phrase', appletv: 'term', mubi: 'query' };
// Adres "title" için kurulmuş bir aramaysa aynı aramayı "name" ile döndürür; değilse null
function swapQuery(service, url, title, name) {
  const key = QUERY[service];
  let u; try { u = new URL(url); } catch { return null; }
  if (!key || !/\/search(\/|$)/.test(u.pathname) || u.searchParams.get(key) !== title) return null;
  u.search = `?${key}=${encodeURIComponent(name)}`;
  return u.href;
}

// TMDB kaydından adlar. search: sırayla aranacaklar, match: sonuçta kabul edilen adlar.
// Site yapımı başka dildeki adıyla tutabilir: "Dune: Çöl Gezegeni – Bölüm İki" HBO'da "Dune: Part Two"
function titleNames(raw, title) {
  const en = arr(raw?.translations?.translations).filter((x) => x?.iso_639_1 === 'en').map((x) => x.data?.title || x.data?.name);
  const orig = raw?.original_title || raw?.original_name;
  const base = withTitle({ search: uniq(isLatin(orig) ? [orig, ...en] : [...en, orig]).slice(0, 4), match: [] }, title);
  const alt = arr(raw?.alternative_titles?.titles || raw?.alternative_titles?.results).filter((x) => ['US', 'GB', 'TR'].includes(x?.iso_3166_1)).map((x) => x.title);
  return { search: base.search, match: uniq([...base.match, ...alt]).slice(0, 30) };
}

// Adları sırayla arar, eşleşen yapımı açar. true: açıldı, false: bulunamadı, null: kullanıcı başka sayfaya geçti
async function openBySearch(page, { names, searchUrl, ok, wait }) {
  const { search, match } = await names;
  const tried = new Set();
  for (const [i, q] of search.entries()) {
    if (i) { if (page.gone()) return null; page.load(searchUrl(q)); }
    let still = 0;
    // En çok 10 sn; sayfa dolduktan sonra 3 sn içinde eşleşme çıkmazsa sıradaki ada geçilir
    for (let n = 0; n < 20 && still < 6; n++) {
      await wait();
      if (page.gone()) return null;
      const at = page.url();
      if (!at) continue; // sayfa henüz açılmadı
      let u; try { u = new URL(at); } catch { return null; }
      const cur = u.searchParams.get('q');
      if (!/\/search(\/|$)/.test(u.pathname) || (cur !== q && !tried.has(cur))) return null;
      if (cur !== q) continue; // önceki arama hâlâ ekranda
      let r = null;
      try { r = await page.find(match); } catch {}
      if (page.gone() || page.url() !== at) continue;
      if (r?.href && ok(r.href)) { page.load(r.href); return true; }
      if (r?.links) still++;
    }
    tried.add(q);
  }
  return false;
}

module.exports = { titleNames, withTitle, swapQuery, openBySearch };
