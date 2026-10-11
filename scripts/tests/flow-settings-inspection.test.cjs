const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('../../frontend/node_modules/jsdom');
const { surface, ROOT } = require('./flow-video-surface.cjs');
const read = s => s.message({ type: 'AL_DIR_SETTINGS', fresh: true, inspect: true });

function populated(s) {
  const doc = s.dom.window.document;
  doc.querySelector('.ProseMirror').textContent = 'Prompt de Coletex, não alterar.';
  const bar = doc.querySelector('flow-ingredient-bar > div');
  bar.innerHTML = '<flow-ingredient-chip><flow-video-ingredient-chip><img src="https://flow-content.google/image/aaaaaaaa-bbbb-cccc-dddd-000000000001"></flow-video-ingredient-chip></flow-ingredient-chip><flow-ingredient-chip><flow-image-ingredient-chip><img src="https://flow-content.google/image/aaaaaaaa-bbbb-cccc-dddd-000000000002"></flow-image-ingredient-chip></flow-ingredient-chip>';
  return doc.querySelector('flow-base-prompt-box').innerHTML;
}

test('leitor fresco abre menu e modelos, registra papéis/estados e estrutura do custo, fecha sem selecionar nem enviar', async () => {
  const s = surface();
  try {
    const before = populated(s);
    const r = await read(s);
    assert.equal(r.ok, true, r.error); assert.equal(r.inspecao.fechado, true);
    assert.equal(r.settings.model, 'Veo 3.1 Lite'); assert.equal(r.settings.duration_s, 8); assert.equal(r.cost_credits, 20);
    assert.equal(s.menuOpens, 1); assert.equal(s.modelOpens, 1);
    const duration = r.inspecao.menu.opcoes.find(o => o.texto === '8s');
    assert.equal(duration.papel, 'radio'); assert.equal(duration.aria_checked, 'true');
    const alternatives = r.inspecao.modelos.opcoes;
    assert.equal(alternatives.find(o => o.texto === 'Omni 1.1 Flash').aria_selected, 'false');
    assert.equal(alternatives.find(o => o.texto === 'Veo 3.1 Lite').aria_selected, 'true');
    const costNode = r.inspecao.menu.custo.find(n => n.filhos.some(f => f.texto === 'A geração vai usar 20 créditos.'));
    assert.ok(costNode); assert.ok(costNode.pai !== null); assert.equal(costNode.filhos[0].tag, 'span');
    assert.equal(s.dom.window.document.querySelector('.cdk-overlay-pane'), null);
    assert.equal(s.dom.window.document.querySelector('flow-base-prompt-box').innerHTML, before);
    assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0); assert.equal(s.uploads.length, 0);
    // Uma segunda inspeção é fresca, mesmo com cache de configuração disponível.
    s.cost = 24; const again = await read(s);
    assert.equal(again.cost_credits, 24); assert.equal(s.menuOpens, 2); assert.equal(s.modelOpens, 2);
  } finally { s.dom.window.close(); }
});

test('sem lista de modelos, registra o menu disponível e fecha sem inventar modelo ou clicar opção', async () => {
  const s = surface({ modelSelector: false });
  try {
    const r = await read(s);
    assert.equal(r.inspecao.modelos, null); assert.equal(r.settings.model, null);
    assert.equal(r.inspecao.fechado, true); assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

test('custo ambíguo preserva diagnóstico dos nós e fecha menu mesmo com falha de leitura', async () => {
  const s = surface(); s.otherCost = 30;
  try {
    const r = await read(s);
    assert.equal(r.ok, false); assert.match(r.error, /créditos ambíguos/);
    assert.equal(r.inspecao.fechado, true);
    const texts = r.inspecao.menu.custo.flatMap(n => n.filhos.map(f => f.texto)).filter(Boolean);
    assert.ok(texts.includes('A geração vai usar 20 créditos.')); assert.ok(texts.includes(' 30 créditos'));
    assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

test('menu que permanece aberto é leitura incompleta, nunca permite opção ou geração', async () => {
  const s = surface({ keepMenus: true });
  try {
    const r = await read(s); assert.equal(r.inspecao.fechado, false);
    assert.equal(r.ok, false); assert.equal(r.inspecao.completa, false);
    assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

test('leitura ativa não aceita direitos de mídia pendentes', async () => {
  const s = surface();
  try {
    const doc = s.dom.window.document;
    const d = doc.createElement('flow-upload-consent-dialog'); d.innerHTML = '<h2>Direitos de uso deste vídeo</h2><button>Concordo</button><button>Concordo, não mostrar essa mensagem de novo</button>';
    let agreed = 0; d.addEventListener('click', () => agreed++); doc.body.append(d);
    const r = await read(s); assert.equal(r.ok, true, r.error); assert.equal(agreed, 0); assert.equal(d.isConnected, true);
    assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

for (const failed of [false, true]) {
  test(`botão real do painel salva ${failed ? 'falha com evidência' : 'menu e conclusão'} no contrato de inspeção existente`, async () => {
    const s = surface(); if (failed) s.otherCost = 30;
    const panel = new JSDOM(fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.html'), 'utf8'));
    try {
      const reports = [], state = { token: 'local', ocupado: false };
      const source = fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
      const deps = { $: id => panel.window.document.getElementById(id), estado: state,
        abaDoFlow: async () => ({ aba: { id: 1, url: s.dom.window.location.href }, projeto: 'test' }),
        naAba: (_tab, msg) => s.message(msg), VERSAO: '1.5.3-alterlife.35', navigator: { userAgent: 'JSDOM' }, registrar: () => {},
        chamar: async (url, { json }) => { assert.equal(url, '/api/ponte/inspecoes'); reports.push(json); return { report_file: 'temporary.json' }; },
      };
      const start = source.indexOf('  async function lerConfiguracoesFlow('), end = source.indexOf('  function desconectar(', start);
      const inspect = new Function(...Object.keys(deps), source.slice(start, end) + ';return lerConfiguracoesFlow;')(...Object.values(deps));
      const done = new Promise((resolve, reject) => panel.window.document.getElementById('ler-configuracoes').addEventListener('click', () => inspect().then(resolve, reject), { once: true }));
      panel.window.document.getElementById('ler-configuracoes').click(); await done;
      assert.equal(reports.length, 1); assert.equal(reports[0].configuracoes_flow.conclusao.ok, !failed);
      assert.equal(reports[0].configuracoes_flow.fechado, true);
      assert.ok(reports[0].configuracoes_flow.menu.opcoes.some(o => o.texto === '10s'));
      assert.equal(state.ocupado, false); assert.equal(panel.window.document.getElementById('ler-configuracoes').disabled, false);
      assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0); assert.equal(s.uploads.length, 0);
    } finally { s.dom.window.close(); panel.window.close(); }
  });
}

test('nome de modelo numa opção não é confundido com o controle de abrir lista', async () => {
  const s = surface();
  try {
    const trigger = s.dom.window.document.querySelector('[aria-label="Gatilho de configurações"]');
    trigger.addEventListener('click', () => {
      const model = s.dom.window.document.querySelector('.cdk-overlay-pane [aria-haspopup]');
      model.removeAttribute('aria-haspopup'); model.setAttribute('role', 'option');
    });
    const r = await read(s);
    assert.equal(r.inspecao.fechado, true); assert.equal(s.modelOpens, 0);
    assert.match(r.inspecao.modelos.erro, /não confirmei/);
    assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});
