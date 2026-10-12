// Painel inteiro em JSDOM, seguindo flow-video-surface.cjs. Só Chrome/HTTP são simulados; nenhum Flow real.
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('../../frontend/node_modules/jsdom');
const dir = path.resolve(__dirname, '../../extensao/alterlife-flow/sidepanel');
const flush = async () => { for (let i = 0; i < 12; i++) await new Promise(setImmediate); };

async function panel({ version = '1.5.3.35', disk = version, active = false, saved,
  operation, listen = false } = {}) {
  const storage = saved || { token: 'fixture-token', estudio: 'http://127.0.0.1:18742', escuta: listen };
  const dom = new JSDOM(fs.readFileSync(path.join(dir, 'sidepanel.html'), 'utf8'), {
    url: 'http://127.0.0.1:18742/panel', runScripts: 'outside-only',
  });
  const w = dom.window, timers = new Map(), reloads = [], requests = [];
  let sequence = 0;
  const remote = { version: disk, fila_ativa: active };
  w.setTimeout = (fn, ms) => { timers.set(++sequence, { fn, ms }); return sequence; };
  w.clearTimeout = id => timers.delete(id);
  w.chrome = {
    storage: { local: {
      get: async keys => Object.fromEntries(keys.filter(k => k in storage).map(k => [k, structuredClone(storage[k])])),
      set: async values => Object.assign(storage, structuredClone(values)),
      remove: async keys => { for (const k of keys) delete storage[k]; },
    } },
    runtime: {
      id: 'a'.repeat(32), getManifest: () => ({ version }),
      reload: () => reloads.push(structuredClone(storage.atualizacaoExtensao)),
      sendMessage: async msg => operation ? operation(msg) : { ok: true, observadas: [] },
    },
    tabs: {
      query: async () => [{ id: 1, url: 'https://flow.google.com/project/11111111-2222-3333-4444-555555555555' }],
      get: async () => ({ active: false }),
      sendMessage: async (_id, msg) => operation ? operation(msg) : { ok: true, relatorio: {}, inspecao: { fechado: true } },
    },
  };
  w.fetch = async (url, opts) => {
    const route = new URL(url).pathname;
    requests.push({ route, ...opts });
    const body = route.endsWith('/versao') ? { ...remote } : route.endsWith('/proxima')
      ? { action: 'wait', task: null } : { report_file: 'fixture.json' };
    return { status: route.endsWith('/batimento') ? 204 : 200, ok: true,
      headers: { get: () => 'application/json' }, json: async () => body };
  };
  w.eval(fs.readFileSync(path.join(dir, 'util.js'), 'utf8'));
  w.eval(fs.readFileSync(path.join(dir, 'gemini.js'), 'utf8'));
  w.eval(fs.readFileSync(path.join(dir, 'sidepanel.js'), 'utf8'));
  await flush();
  return {
    dom, storage, remote, reloads, requests,
    message: () => w.document.getElementById('atualizacao-situacao').textContent,
    click: async id => { w.document.getElementById(id).click(); await flush(); },
    tick: async ms => {
      const entry = [...timers].find(([, t]) => t.ms === ms);
      if (!entry) throw new Error(`Sem timer de ${ms} ms`);
      timers.delete(entry[0]); entry[1].fn(); await flush();
    },
    close: () => dom.window.close(),
  };
}
module.exports = { panel, flush };
