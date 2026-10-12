// Smoke HTTP + painel/content scripts reais em JSDOM. Flow falso, nenhum navegador iniciado.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const { surface, ROOT } = require('./flow-video-surface.cjs');
const config = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const source = fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
function load(name, endName, deps) {
  const start = source.indexOf(`  async function ${name}(`);
  const end = source.indexOf(`  async function ${endName}(`, start);
  assert.ok(start >= 0 && end > start);
  return new Function(...Object.keys(deps), source.slice(start, end) + `;return ${name};`)(...Object.values(deps));
}
(async () => {
  const s = surface({ refuse: !!config.refuse });
  let current;
  const messages = [];
  const chamar = async (url, { json } = {}) => {
    const r = await fetch(config.url + url, { method: 'POST', headers: { ...config.headers, ...(json ? { 'content-type': 'application/json' } : {}) }, body: json ? JSON.stringify(json) : undefined });
    if (!r.ok) throw new Error(`${url}: ${r.status} ${await r.text()}`);
    return r.headers.get('content-type')?.includes('application/json') ? r.json() : r.arrayBuffer();
  };
  const naAba = async (_tab, message) => { messages.push(message.type); return s.message(message); };
  const listeners = new Set();
  const chrome = { runtime: {
    id: 'fixture',
    onMessage: { addListener: fn => listeners.add(fn), removeListener: fn => listeners.delete(fn) },
    sendMessage: async m => m.type === 'AL_DOWNLOAD_WAIT' ? { ok: s.downloaded, arquivo: config.downloads[current.position] } : { ok: true },
  } };
  const surfaceSend = s.dom.window.chrome.runtime.sendMessage;
  s.dom.window.chrome.runtime.sendMessage = async m => {
    for (const listener of listeners) listener(m, { id: chrome.runtime.id });
    return surfaceSend(m);
  };
  const detalhesDoBloco = load('detalhesDoBloco', 'relatar', { naAba });
  const baixarVideoPeloMenu = load('baixarVideoPeloMenu', 'baixarPacote', { chrome, naAba });
  const executarTroca = load('executarTroca', 'eventoPacote', {
    chamar, naAba, detalhesDoBloco, baixarVideoPeloMenu, chrome, RECUSAS_RESULTADO: new Map(),
    situacao: () => {}, registrar: message => console.log(message),
    U: { sha256Hex: async bytes => crypto.createHash('sha256').update(Buffer.from(bytes)).digest('hex') },
    paraDataUrl: async (bytes, mime) => `data:${mime};base64,${Buffer.from(bytes).toString('base64')}`,
  });
  try {
    for (let round = 0; round < 30; round++) {
      const action = await chamar('/api/ponte/trocas/proxima', { json: {} });
      if (action.task) {
        current = action.task;
        // A duração indicada pelo Flow é a do MP4-fonte do trecho, não uma opção ajustável.
        s.sourceDuration = current.duration_s;
        await executarTroca(action, { aba: { id: 1 }, projeto: '11111111-2222-3333-4444-555555555555' });
      }
      const r = await fetch(config.url + `/api/influencer-swaps/${config.request_id}`);
      const request = await r.json();
      if (request.state === 'ready' || request.state === 'failed') {
        assert.equal(request.state, config.refuse ? 'failed' : 'ready', JSON.stringify(request));
        assert.equal(request.review, 'candidate');
        assert.equal(s.generated.length, config.refuse ? 1 : config.downloads.length);
        if (config.refuse) assert.equal(request.segments[0].state, 'refused');
        else {
          // T60: as emendas são as que o orçamento mostrou (config.seams_us), não um corte fixo em 10 s.
          assert.deepEqual(request.seams_us, config.seams_us);
          assert.ok(request.segments[1].continuity.time_us >= config.seams_us[0] - 2_000_000);
          assert.deepEqual(request.segments[1].seam.time_us, config.seams_us[0]);
          assert.ok(messages.includes('AL_DIR_DOWNLOAD_VIDEO'));
        }
        const report = { request, generated: s.generated.map(g => ({ text: g.text, ids: g.ids, refused: g.refused })), uploads: s.uploads, messages, browser: 'none; JSDOM simulated Flow' };
        fs.writeFileSync(config.report, JSON.stringify(report, null, 2));
        console.log(JSON.stringify({ state: request.state, review: request.review, segments: request.segments.length, seams_us: request.seams_us, single_clicks: s.generated.length }));
        return;
      }
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    throw new Error('Smoke não chegou ao resultado.');
  } finally { s.dom.window.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
