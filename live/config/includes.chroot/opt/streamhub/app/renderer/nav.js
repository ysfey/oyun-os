'use strict';
// Gamepad ile gezinme: verilen yöndeki en yakın kutunun sırası (saf mantık; test/nav.test.js)
const Nav = (() => {
  const gap = (a1, a2, b1, b2) => Math.max(0, b1 - a2, a1 - b2); // iki aralık arasındaki boşluk
  const SLACK = 6;
  function pick(from, list, dir) {
    let best = -1, score = Infinity;
    list.forEach((r, i) => {
      const side = dir === 'left' || dir === 'right';
      const main = { left: from.left - r.right, right: r.left - from.right, up: from.top - r.bottom, down: r.top - from.bottom }[dir];
      if (main < -SLACK) return;
      const cross = side ? gap(from.top, from.bottom, r.top, r.bottom) : gap(from.left, from.right, r.left, r.right);
      if (side && cross > 0) return; // yana basınca başka satıra atlanmaz
      const off = side ? Math.abs(r.top - from.top) : Math.abs(r.left - from.left);
      const s = Math.max(0, main) * 3 + cross + off * 0.1;
      if (s < score) { score = s; best = i; }
    });
    return best;
  }
  // Odaktaki öğe ekrandan silinince yerine en yakındaki gelir
  function nearest(from, list) {
    let best = -1, score = Infinity;
    list.forEach((r, i) => { const s = Math.hypot(r.left - from.left, r.top - from.top); if (s < score) { score = s; best = i; } });
    return best;
  }
  // Çubuk: ölü bölge %15, karesel hız
  const stick = (v) => { const a = Math.abs(v); return a < 0.15 ? 0 : Math.sign(v) * ((Math.min(1, a) - 0.15) / 0.85) ** 2; };
  return { pick, nearest, stick };
})();
if (typeof module !== 'undefined') module.exports = Nav;
