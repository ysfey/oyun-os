'use strict';
// Saf (Electron'a bağımlı olmayan) doğrulama yardımcıları; test/validate.test.js ile test edilir.

// Servis -> izinli alan adları (oynatıcı sadece bunlara açılır)
const SERVICES = {
  netflix: ['netflix.com'], hbomax: ['hbomax.com', 'max.com'], crunchyroll: ['crunchyroll.com'],
  prime: ['primevideo.com', 'amazon.com'], disney: ['disneyplus.com'], tabii: ['tabii.com'],
  exxen: ['exxen.com'], gain: ['gain.tv'], appletv: ['apple.com'], paramount: ['paramountplus.com'], mubi: ['mubi.com']
};
const hostOk = (service, url) => {
  try {
    const u = new URL(url);
    return u.protocol === 'https:' && (SERVICES[service] || []).some((d) => u.hostname === d || u.hostname.endsWith('.' + d));
  } catch { return false; }
};
const str = (v, max) => (typeof v === 'string' ? v.slice(0, max) : '');
const keyOk = (v) => (typeof v === 'string' && /^[\w-]{0,64}$/.test(v) ? v : '');

const TMDB_PATH = /^\/(watch\/providers\/(movie|tv)|discover\/(movie|tv)|search\/(movie|tv)|(movie|tv)\/\d{1,9})$/;
const TMDB_PARAMS = new Set(['watch_region', 'with_watch_providers', 'with_watch_monetization_types', 'sort_by', 'query', 'append_to_response', 'page']);

const numOrNull = (v) => (v === null || v === '' ? null : (Number.isInteger(Number(v)) && Number(v) >= 0 && Number(v) <= 9999 ? Number(v) : undefined));

module.exports = { SERVICES, hostOk, str, keyOk, TMDB_PATH, TMDB_PARAMS, numOrNull };
