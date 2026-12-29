const { contextBridge, ipcRenderer } = require('electron');
const call = (c) => (...a) => ipcRenderer.invoke(c, ...a);
contextBridge.exposeInMainWorld('api', {
  load: call('cfg:load'), save: call('cfg:save'),
  tv: call('tv:input'),
  playerOpen: call('player:open'), playerClose: call('player:close'), playerExternal: call('player:external'), playerShot: call('player:shot'), recSave: call('rec:save'), tmdb: call('tmdb:get'), tmdbDetail: call('tmdb:detail'), watchSet: call('watch:set'), watchCheck: call('watch:check'), siteRecent: call('site:recent'), setProg: call('progress:set'), playerPip: call('player:pip'),
  onEvent: (ch, cb) => { if (ch === 'flash' || ch === 'xray' || ch === 'xray-toggle' || ch === 'fullscreen') ipcRenderer.on(ch, (_e, m) => cb(String(m))); },
  progressAdd: call('progress:add'), command: call('cmd:run'), dictate: call('cmd:dictate'), backupExport: call('backup:export'), backupImport: call('backup:import'), omdb: call('omdb:get'),
  xrayNow: call('xray:now'), xraySet: call('xray:set'), xrayOpen: call('xray:open'), xrayTunefind: call('xray:tunefind'), xrayCast: call('xray:cast'), xrayPerson: call('xray:person'),
  progress: call('progress:all'), setNote: call('progress:note'), delProgress: call('progress:del')
});
