'use strict';
// TV kipinin saf mantığı (LOS'ta gamepad ile kullanım); test/tv.test.js ile test edilir.
const KEYS = { // ad: [key, code, windowsVirtualKeyCode, yazdığı karakter]
  Left: ['ArrowLeft', 'ArrowLeft', 37], Up: ['ArrowUp', 'ArrowUp', 38], Right: ['ArrowRight', 'ArrowRight', 39], Down: ['ArrowDown', 'ArrowDown', 40],
  Space: [' ', 'Space', 32, ' '], Enter: ['Enter', 'Enter', 13, '\r'], Escape: ['Escape', 'Escape', 27], Backspace: ['Backspace', 'Backspace', 8], Full: ['f', 'KeyF', 70, 'f']
};
const num = (v, max) => (Number.isFinite(v) ? Math.max(-max, Math.min(max, v)) : 0);
const zoomFor = (height, base) => Math.max(1, Math.round(height / base * 20) / 20);
const move = (at, dx, dy, w, h) => ({ x: Math.max(0, Math.min(w - 1, at.x + num(dx, 200))), y: Math.max(0, Math.min(h - 1, at.y + num(dy, 200))) });
// Alttaki ipucu çubuğu ya da klavye için ayrılan pay
const inset = (v) => (Number.isFinite(v) ? Math.max(0, Math.min(0.6, v)) : 0);
const text = (v) => (typeof v === 'string' && v.length > 0 && v.length <= 200 && !/[\u0000-\u001f\u007f]/.test(v) ? v : null);
function keyEvents(name) {
  if (typeof name !== 'string' || !Object.hasOwn(KEYS, name)) return [];
  const [key, code, vk, ch] = KEYS[name], base = { key, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk };
  return [{ type: ch ? 'keyDown' : 'rawKeyDown', ...base, ...(ch ? { text: ch } : {}) }, { type: 'keyUp', ...base }];
}
module.exports = { zoomFor, move, inset, text, keyEvents, num };
