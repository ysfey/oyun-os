'use strict';
// Yayın sitesinin sayfasında çalışır (metne çevrilip enjekte edilir): dışarıdan hiçbir şeye başvuramaz.
// Giriş yapılmış sayfadan yalnızca başlık + bağlantı okur. Test: test/site-reader.js
function pageReader(c) {
  const out = [], seen = new Set();
  const re = new RegExp(c.link);
  const loggedOut = /login|signin|sign-in|giris|oturum/i.test(location.pathname);
  let scope = document;
  if (c.rail) {
    const rx = /continue watching|keep watching|devam et|izlemeye devam/i;
    const head = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading],[aria-label]')]
      .find((el) => rx.test((el.getAttribute('aria-label') || el.textContent || '').trim().slice(0, 60)));
    if (!head) return { items: [], loggedOut };
    head.scrollIntoView({ block: 'center' }); // bazı siteler (HBO) rafı ancak ekrana gelince doldurur
    const hasLink = (el) => [...el.querySelectorAll('a[href]')].some((a) => re.test(a.getAttribute('href')));
    // Başka rafın başlığını içeren kutu artık bu raf değildir (kart içindeki başlıklar sayılmaz)
    const foreign = (el) => [...el.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]')]
      .some((h) => h !== head && !head.contains(h) && !h.closest('a,li,article') && (h.textContent || '').trim());
    let box = head;
    for (let i = 0; i < 7 && box && !hasLink(box); i++) box = box.parentElement;
    if (!box || foreign(box)) return { items: [], loggedOut }; // raf henüz boş: çağıran yeniden dener
    scope = box;
  }
  // Her bağlantı için metin satırları döner; dizi adı / sezon / bölüm ayrıştırması ana süreçte yapılır
  const linesOf = (el) => (el.innerText || '').split('\n').map((x) => x.trim()).filter((x) => x && x.length < 200).slice(0, 6);
  for (const a of scope.querySelectorAll('a[href]')) {
    if (!re.test(a.getAttribute('href')) || seen.has(a.href)) continue;
    seen.add(a.href);
    let lines = linesOf(a);
    const lab = (a.getAttribute('aria-label') || a.getAttribute('title') || a.querySelector('img')?.alt || '').trim();
    if (lab) lines.unshift(lab.slice(0, 200)); // HBO etiketi ayrıntılarla uzar, ad baştadır
    if (c.beforeColon) lines = lines.slice(0, 1);          // Netflix: tek satır "Dizi: Sezon: Bölüm"
    else if (lines.length < 2) { const box = a.closest('li,article,[class*=card],[class*=item]'); if (box && box !== a) lines = lines.concat(linesOf(box)); }
    lines = [...new Set(lines)].slice(0, 8);
    if (!lines.length) continue;
    out.push({ lines, url: a.href });
    if (out.length >= 60) break;
  }
  return { items: out, loggedOut };
}

// Arama sayfasında adı verilen adlardan biriyle aynı olan ilk yapım: { href, links }; href yoksa null.
// type: 'movie' | 'tv' | null (fark etmez). links: sayfadaki yapım bağlantısı sayısı (0: henüz dolmadı).
// Crunchyroll filmleri de /series/ altında tutar: orada tür ayrımı yapılmaz.
// HBO etiketi: "The Pitt. Satır 1/16, Sütun 1/4. Sınıf: 18+"
function findExact(names, type) {
  // Büyük/küçük harf, şapka, tire ve noktalama farkı sayılmaz
  const norm = (s) => (s || '').replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, '').toLocaleLowerCase('tr').normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const nameOf = (a) => {
    const label = (a.getAttribute('aria-label') || '').replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, '');
    const m = label.match(/^(.*?)\. [^.]*\d+\/\d+/);
    return norm(m ? m[1] : label || a.textContent);
  };
  const links = [...document.querySelectorAll('a[href*="/show/"],a[href*="/mini-series/"],a[href*="/movie/"],a[href*="/series/"]')];
  const pool = links.filter((a) => !type || a.href.includes('/series/') || a.href.includes('/movie/') === (type === 'movie'));
  for (const n of names) {
    const want = norm(n), hit = want && pool.find((a) => nameOf(a) === want);
    if (hit) return { href: hit.href, links: links.length };
  }
  return { href: null, links: links.length };
}

module.exports = pageReader;
module.exports.findExact = findExact;
