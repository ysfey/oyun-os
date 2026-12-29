'use strict';
// Sesli/yazılı komut: Claude CLI listeyi ve komutu alır, JSON eylem listesi döner.
// Claude'a araç verilmez; dönen her eylem burada doğrulanır, uygulamayı renderer yapar.
const { spawn } = require('child_process');
const { SERVICES, str, numOrNull } = require('./validate');

const STATUSES = new Set(['watching', 'planned', 'watched']);

const listItems = (prog) => Object.entries(prog)
  .sort((a, b) => (b[1].updated || 0) - (a[1].updated || 0)).slice(0, 100)
  .map(([id, p], i) => ({ n: i + 1, id, title: p.title, service: p.service, status: p.status || 'watching', season: p.season ?? null, episode: p.episode ?? null }));

const SYSTEM = `StreamHub izleme listesi asistanısın. Girdi: liste (JSON) ve kullanıcının Türkçe komutu (sesle yazılmış olabilir, başlıklar yanlış duyulmuş olabilir).
Sadece JSON yaz, başka metin yok: {"reply":"kısa Türkçe cevap","actions":[...]}
Eylemler:
{"type":"set","n":1,"status":"watching|planned|watched","season":1,"episode":2,"note":"..."}  (yalnızca değişen alanlar)
{"type":"add","service":"${Object.keys(SERVICES).join('|')}","title":"...","status":"watching|planned|watched"}
{"type":"play","n":1}
{"type":"delete","n":1}
n listedeki numaradır. Emin değilsen actions boş kalsın ve reply ile sor.`;

function parseReply(text, items) {
  const a = text.indexOf('{'), b = text.lastIndexOf('}');
  if (a < 0 || b < a) throw new Error('no json');
  const j = JSON.parse(text.slice(a, b + 1));
  const actions = [];
  for (const x of Array.isArray(j.actions) ? j.actions.slice(0, 20) : []) {
    if (!x) continue;
    if (x.type === 'add') {
      const title = str(x.title, 200).trim();
      if (title && Object.hasOwn(SERVICES, x.service)) actions.push({ type: 'add', service: x.service, title, status: STATUSES.has(x.status) ? x.status : 'planned' });
      continue;
    }
    const it = items.find((i) => i.n === x.n);
    if (!it) continue;
    if (x.type === 'play' || x.type === 'delete') actions.push({ type: x.type, id: it.id, title: it.title });
    if (x.type !== 'set') continue;
    const patch = {};
    for (const k of ['season', 'episode']) if (k in x) { const v = numOrNull(x[k]); if (v !== undefined) patch[k] = v; }
    if (STATUSES.has(x.status)) patch.status = x.status;
    if (typeof x.note === 'string') patch.note = str(x.note, 500);
    if (Object.keys(patch).length) actions.push({ type: 'set', id: it.id, title: it.title, patch });
  }
  return { reply: str(j.reply, 500), actions };
}

function askClaude(prompt, cwd) {
  return new Promise((resolve, reject) => {
    // ayarlar/eklentiler/MCP yüklenmez, araç yok: yalnızca metin cevabı
    const p = spawn('claude', ['-p', '--model', 'haiku', '--tools', '', '--setting-sources', '', '--strict-mcp-config', '--no-session-persistence', '--system-prompt', SYSTEM],
      { cwd, windowsHide: true, timeout: 60000 });
    let out = '', err = '';
    p.stdout.setEncoding('utf8').on('data', (d) => { out += d; });
    p.stderr.setEncoding('utf8').on('data', (d) => { err += d; });
    p.on('error', reject);
    p.on('close', (code) => (code === 0 ? resolve(out) : reject(new Error('claude ' + code + ': ' + (err || out).slice(0, 300)))));
    p.stdin.end(prompt);
  });
}

async function runCommand(prog, text, cwd) {
  const items = listItems(prog);
  const rows = items.map(({ id, ...r }) => r);
  return parseReply(await askClaude(`LİSTE:\n${JSON.stringify(rows)}\n\nKOMUT: ${str(text, 500)}`, cwd), items);
}

module.exports = { listItems, parseReply, runCommand };
