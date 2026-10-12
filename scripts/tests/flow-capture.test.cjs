const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const swPath = path.resolve(__dirname, '../../extensao/alterlife-flow/background/service-worker.js');
const source = fs.readFileSync(swPath, 'utf8');
function fixture() {
  const event = () => { const callbacks = new Set(); return { addListener: fn => callbacks.add(fn), removeListener: fn => callbacks.delete(fn), emit: (...args) => { for (const fn of callbacks) fn(...args); } }; };
  const tabs = new Map([[1, { id: 1, windowId: 10, active: true, url: 'https://flow.google.com/project/test' }], [2, { id: 2, windowId: 20, active: true, url: 'https://example.invalid/private' }]]);
  const grants = new Set();
  let onCapture = () => {};
  const chrome = {
    runtime: { id: 'fixture', onInstalled: event(), onStartup: event(), onMessage: event() },
    action: { onClicked: event() },
    sidePanel: { setPanelBehavior: async () => {}, open: async () => {} },
    tabs: { onActivated: event(), onUpdated: event(), get: async id => ({ ...tabs.get(id) }), captureVisibleTab: async windowId => {
      const active = [...tabs.values()].find(t => t.windowId === windowId && t.active);
      if (!grants.has(active?.id)) throw new Error('activeTab permission is required');
      onCapture(); return `data:image/png;base64,tab-${active.id}`;
    } },
  };
  // O service worker carrega sidepanel/util.js por importScripts, como no navegador.
  const context = vm.createContext({ chrome, console, setTimeout, clearTimeout });
  context.self = context;
  context.importScripts = (...files) => files.forEach(f => vm.runInContext(fs.readFileSync(path.resolve(path.dirname(swPath), f), 'utf8'), context));
  vm.runInContext(source, context);
  return { tabs, chrome,
    gesture: id => { grants.add(id); chrome.action.onClicked.emit(tabs.get(id)); },
    duringCapture: fn => { onCapture = fn; },
    capture: (tabId = 1, windowId = 10) => new Promise(resolve => chrome.runtime.onMessage.emit({ type: 'AL_CAPTURE_TAB', tabId, windowId }, { id: 'fixture' }, resolve)),
  };
}
test('captura exige activeTab concedido pelo gesto no ícone da própria aba Flow', async () => {
  const f = fixture();
  assert.equal((await f.capture()).ok, false);
  f.gesture(2); assert.equal((await f.capture()).ok, false);
  f.gesture(1); const result = await f.capture();
  assert.equal(result.ok, true); assert.equal(result.dataUrl, 'data:image/png;base64,tab-1');
});
test('aba não Flow e janela que não é a solicitada nunca entregam PNG', async () => {
  const f = fixture(); f.gesture(1); f.gesture(2);
  const privateResult = await f.capture(2, 20), otherWindow = await f.capture(1, 20);
  assert.equal(privateResult.ok, false); assert.equal(privateResult.dataUrl, undefined);
  assert.equal(otherWindow.ok, false); assert.equal(otherWindow.dataUrl, undefined);
});
test('troca de aba e volta durante captureVisibleTab descarta imagem, mesmo com a aba ativa no fim', async () => {
  const f = fixture(); f.gesture(1);
  f.duringCapture(() => { f.chrome.tabs.onActivated.emit({ tabId: 3, windowId: 10 }); f.chrome.tabs.onActivated.emit({ tabId: 1, windowId: 10 }); });
  const result = await f.capture(); assert.equal(result.ok, false); assert.equal(result.dataUrl, undefined);
});
test('navegação durante a captura não vincula imagem ao relatório de outro documento', async () => {
  const f = fixture(); f.gesture(1);
  f.duringCapture(() => { f.tabs.get(1).url = 'https://flow.google.com/project/other'; f.chrome.tabs.onUpdated.emit(1, { status: 'loading' }); });
  const result = await f.capture(); assert.equal(result.ok, false); assert.equal(result.dataUrl, undefined);
});
