// TV kipi: katalogda yönlerle gezme, sitede çubukla fare, ekran klavyesi. Yalnızca --tv ile açılınca çalışır.
(() => {
  if (!new URLSearchParams(location.search).has('tv')) return;
  const body = document.body;
  body.classList.add('tv');
  const mk = (cls, text) => { const e = document.createElement('div'); e.className = cls; if (text) e.textContent = text; return e; };
  const send = (o) => window.api.tv(o).catch(() => null);

  // --- alt ipucu çubuğu
  const HOME = 'A: Seç     B: Geri     Y: Ara     Start: Ayarlar     Select + Start basılı: LOS’a dön';
  const SITE = 'Sol çubuk: fare     A: Tıkla     Sağ çubuk: kaydır     Y: Klavye     X: Oynat / durdur     B: Geri     Select: X-Ray     Start: Kataloğa dön';
  const bar = mk('tvbar', HOME); body.append(bar);
  let barTimer;
  const inPlayer = () => body.classList.contains('player');
  const setInset = () => send({ inset: kb ? 0.46 : bar.hidden ? 0 : 0.06 });
  function hint(text, ms) {
    clearTimeout(barTimer); bar.textContent = text; bar.hidden = false;
    if (inPlayer()) setInset();
    barTimer = setTimeout(() => { bar.textContent = HOME; if (inPlayer()) { bar.hidden = true; setInset(); } }, ms);
  }
  window.tvHint = hint;

  // --- odak
  const BOX = '.card,.cc', ITEMS = 'button,input,select,.chip,.newep,' + BOX;
  let cur = null, last = null, inside = null; // last: seçili öğenin yeri; null ise baştan seçilir
  const scope = () => ($('#dlg').open ? $('#dlg') : inPlayer() ? $('#xray') : body);
  function items() {
    if (inside && !inside.isConnected) inside = null;
    return [...(inside || scope()).querySelectorAll(ITEMS)].filter((e) => {
      if (e.disabled || !e.getClientRects().length) return false;
      const box = e.closest(BOX);
      return inside ? e !== inside : !box || box === e;
    });
  }
  const rect = (e) => e.getBoundingClientRect();
  function mark(e) {
    if (cur && cur !== e) cur.classList.remove('tvfocus');
    cur = e; if (!e) return;
    e.classList.add('tvfocus');
    if (e.tabIndex < 0) e.tabIndex = 0;
    e.focus({ preventScroll: true });
    if (e.closest('header')) scrollTo(0, 0); else e.scrollIntoView({ block: 'center', inline: 'center' });
    last = rect(e);
  }
  function ensure() { // liste yeniden çizilince odak kaybolmasın
    const all = items();
    if (cur && all.includes(cur)) return all;
    // Baştan: açık pencerenin ilk kutusu, yoksa "Devam et"teki ilk yapım, o da yoksa üyelikler
    const first = scope() === body && (all.find((e) => e.matches('.cc')) || all.find((e) => e.closest('#subs')));
    mark(last ? all[Nav.nearest(last, all.map(rect))] : first || all[0] || null); return all;
  }
  function restart() { inside = null; last = null; mark(null); ensure(); }
  function go(dir) {
    const all = ensure(); if (!cur) return;
    const i = Nav.pick(rect(cur), all.map(rect), dir);
    if (i >= 0) mark(all[i]);
  }
  function ok() {
    ensure(); const e = cur; if (!e) return;
    if (e.matches(BOX)) {
      const first = e.querySelector('.go') || e.querySelector('button');
      if (first) { inside = e; mark(first); } else hint('Bu yapım üyeliklerinde yok', 3000);
    } else if (e.matches('select')) {
      e.selectedIndex = (e.selectedIndex + 1) % e.options.length; e.dispatchEvent(new Event('change', { bubbles: true }));
    } else if (e.matches('input:not([type=checkbox])')) openKb(e);
    else e.click();
  }
  let leaving = 0;
  function back() {
    if (inside) { const box = inside; inside = null; mark(box); return; }
    if ($('#dlg').open) { $('#dlg').close(); restart(); return; }
    if ($('#q').value) { $('#q').value = ''; $('#q').dispatchEvent(new Event('input')); return; }
    if (scrollY > 100) { scrollTo(0, 0); restart(); return; }
    if (Date.now() < leaving) send({ quit: true });
    else { leaving = Date.now() + 3000; hint('LOS’a dönmek için bir daha B’ye bas', 3000); }
  }

  // --- ekran klavyesi. Yazılanlar saklanmaz, günlüğe yazılmaz.
  const PAGES = {
    abc: ['1234567890', 'qwertyuıop', 'ğüasdfghjk', 'lşizxcvbnm', 'öç@.-_,?!/'],
    ABC: ['1234567890', 'QWERTYUIOP', 'ĞÜASDFGHJK', 'LŞİZXCVBNM', 'ÖÇ@.-_,?!/'],
    '#+=': ['1234567890', '!"#$%&\'()*', '+,-./:;<=>', '?@[\\]^_`{|', '}~€£§°´¨«»']
  };
  let kb = null; // { el: kendi kutumuz ya da null (site), page, r, c }
  const kbBox = mk('tvkb'); kbBox.hidden = true; body.append(kbBox);
  const commands = () => ['Büyük', 'Simge', 'Boşluk', 'Sil', ...(kb.el ? [] : ['Adı yaz']), kb.el ? 'Tamam' : 'Gönder'];
  function drawKb() {
    const rows = [...PAGES[kb.page].map((r) => [...r]), commands()];
    const show = kb.el ? (kb.el.type === 'password' ? '•'.repeat(kb.el.value.length) : kb.el.value) || kb.el.placeholder || '' : 'Önce sitedeki kutuya tıkla. Yazdıkların oraya gider.';
    kbBox.replaceChildren(mk('tvkbtext', show), ...rows.map((row, r) => {
      const line = mk('tvkbrow'); line.append(...row.map((k, c) => mk('tvkey' + (r === kb.r && c === kb.c ? ' on' : ''), k))); return line;
    }), mk('tvkbhelp', 'A: Yaz     X: Sil     Y: Büyük harf     Start: ' + (kb.el ? 'Tamam' : 'Gönder') + '     B: Kapat'));
  }
  function openKb(el) {
    kb = { el, page: 'abc', r: 1, c: 0 };
    ($('#dlg').open ? $('#dlg') : body).append(kbBox); // açık pencere en üst katmandadır, klavye onun içinde görünür
    kbBox.hidden = false; drawKb();
    if (!el) setInset();
  }
  function closeKb() {
    const el = kb?.el; kb = null; kbBox.hidden = true; kbBox.replaceChildren();
    if (el) el.dispatchEvent(new Event('change', { bubbles: true })); else setInset();
  }
  function put(ch) {
    const el = kb.el;
    if (!el) { send({ text: ch }); return; }
    if (el.type === 'number' && !/^\d$/.test(ch)) return;
    if (el.maxLength > 0 && el.value.length >= el.maxLength) return;
    el.value += ch; el.dispatchEvent(new Event('input', { bubbles: true }));
  }
  function erase() {
    if (!kb.el) { send({ key: 'Backspace' }); return; }
    kb.el.value = kb.el.value.slice(0, -1); kb.el.dispatchEvent(new Event('input', { bubbles: true }));
  }
  function done() { if (!kb.el) send({ key: 'Enter' }); closeKb(); }
  const upper = () => { kb.page = kb.page === 'ABC' ? 'abc' : 'ABC'; };
  function kbAction(a) {
    const width = (r) => (r === 5 ? commands().length : 10);
    if (a === 'up' || a === 'down') {
      const was = width(kb.r); kb.r = (kb.r + (a === 'down' ? 1 : 5)) % 6; kb.c = Math.min(width(kb.r) - 1, Math.floor(kb.c * width(kb.r) / was));
    } else if (a === 'left' || a === 'right') kb.c = (kb.c + (a === 'right' ? 1 : -1) + width(kb.r)) % width(kb.r);
    else if (a === 'x') erase();
    else if (a === 'y') upper();
    else if (a === 'b') return closeKb();
    else if (a === 'start') return done();
    else if (a === 'a') {
      if (kb.r < 5) put([...PAGES[kb.page][kb.r]][kb.c]);
      else {
        const c = commands()[kb.c];
        if (c === 'Büyük') upper(); else if (c === 'Simge') kb.page = kb.page === '#+=' ? 'abc' : '#+=';
        else if (c === 'Boşluk') put(' '); else if (c === 'Sil') erase();
        else if (c === 'Adı yaz') { const t = $('#ptitle').dataset.t || ''; put(t.slice(0, t.lastIndexOf(' · '))); }
        else return done();
      }
    }
    if (kb) drawKb();
  }

  // --- düğmeler
  const xrayOpen = () => !$('#xray').hidden;
  async function siteAction(a) {
    if (a === 'start') { clearTimeout(barTimer); await $('#pback').onclick(); await renderCont(); bar.textContent = HOME; bar.hidden = false; restart(); return; }
    if (a === 'select') { await window.toggleXray(); if (xrayOpen()) restart(); else send({ focus: true }); return; }
    if (xrayOpen() && ['up', 'down', 'left', 'right'].includes(a)) return go(a);
    if (xrayOpen() && a === 'a') return ok();
    if (xrayOpen() && a === 'b') { await window.toggleXray(false); send({ focus: true }); return; }
    if (a === 'a') send({ click: true });
    else if (a === 'b') { if (await send({ back: true }) === false) hint('Kataloğa dönmek için Start’a bas', 4000); }
    else if (a === 'x') send({ key: 'Space' });
    else if (a === 'y') openKb(null);
    else if (a === 'lb') send({ key: 'Escape' });
    else if (a === 'rb') send({ key: 'Full' });
    else send({ key: { up: 'Up', down: 'Down', left: 'Left', right: 'Right' }[a] });
  }
  function act(a) {
    if (kb) return kbAction(a);
    if (inPlayer()) return siteAction(a);
    if (a === 'a') ok(); else if (a === 'b') back();
    else if (a === 'y') { if (!$('#dlg').open) { inside = null; mark($('#q')); openKb($('#q')); } }
    else if (a === 'start') { if (!$('#dlg').open) { $('#cog').click(); restart(); } }
    else if (['up', 'down', 'left', 'right'].includes(a)) go(a);
  }
  window.tvAct = act; // klavye ve testler aynı yoldan geçer

  const NAMES = ['a', 'b', 'x', 'y', 'lb', 'rb', , , 'select', 'start', , , 'up', 'down', 'left', 'right'];
  let prev = null, combo = 0, used = false, dir = null, next = 0, wasPlayer = false, at = performance.now();
  function poll() {
    const now = performance.now(), dt = Math.min(50, now - at) / 1000; at = now;
    if (inPlayer() !== wasPlayer) { wasPlayer = inPlayer(); if (wasPlayer) { inside = null; hint(SITE, 9000); } }
    const pads = [...navigator.getGamepads()].filter(Boolean);
    const down = new Set(); let lx = 0, ly = 0, ry = 0, slow = false;
    for (const p of pads) {
      NAMES.forEach((n, i) => { if (n && p.buttons[i]?.pressed) down.add(n); });
      if (p.buttons[7]?.value > 0.3) slow = true;
      const big = (a, b) => (Math.abs(b || 0) > Math.abs(a) ? b : a);
      lx = big(lx, p.axes[0]); ly = big(ly, p.axes[1]); ry = big(ry, p.axes[3]);
    }
    const mouse = inPlayer() && !kb;
    if (!mouse) { // çubuk da yön tuşu gibi çalışır
      if (Math.abs(lx) > 0.6 && Math.abs(lx) >= Math.abs(ly)) down.add(lx > 0 ? 'right' : 'left');
      else if (Math.abs(ly) > 0.6) down.add(ly > 0 ? 'down' : 'up');
    }
    if (!prev) { if (pads.length) prev = down; return; } // LOS menüsünden basılı kalan tuş sayılmaz
    // Select + Start: 1 saniye basılı tutulunca LOS'a döner. Tek başına basılanlar bırakınca işler.
    if (down.has('select') && down.has('start')) { used = true; combo = combo || now; if (now - combo > 1000) { combo = Infinity; send({ quit: true }); } }
    else if (combo !== Infinity) combo = 0;
    for (const n of ['select', 'start']) if (prev.has(n) && !down.has(n) && !used) act(n);
    if (!down.has('select') && !down.has('start')) used = false;
    for (const n of down) if (!prev.has(n) && n !== 'select' && n !== 'start') { act(n); if (['up', 'down', 'left', 'right'].includes(n)) { dir = n; next = now + 450; } }
    if (dir && !down.has(dir)) dir = null;
    if (dir && now > next) { next = now + 110; act(dir); }
    prev = down;
    if (mouse) {
      const f = Nav.stick, speed = innerHeight * devicePixelRatio * 1.4 * (slow ? 1 / 3 : 1) * dt;
      if (f(lx) || f(ly)) send({ move: [f(lx) * speed, f(ly) * speed] });
      if (f(ry)) send({ scroll: f(ry) * speed });
    }
  }
  setInterval(poll, 16);
  addEventListener('keydown', (e) => { // klavye takılıysa katalog onunla da gezilir
    const a = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', Enter: 'a', Escape: 'b' }[e.key];
    if (!a || inPlayer() || !e.isTrusted) return;
    e.preventDefault(); e.stopPropagation(); act(a);
  }, true);
  const redrawn = new MutationObserver(() => { if (!kb && !inPlayer()) ensure(); });
  for (const id of ['#cont', '#subs', '#rows', '#grid']) redrawn.observe($(id), { childList: true });
  setTimeout(ensure, 300);
})();
