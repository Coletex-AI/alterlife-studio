const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('../../frontend/node_modules/jsdom');
const { surface, ROOT } = require('./flow-video-surface.cjs');
const text = 'Replace only the dancing person.\n\nMangas e silhueta da ficha, sem paráfrase.\n\nKeep everything else the same.';
const packet = duration => ({ type: 'AL_VIDEO_PREPARE', text, duration_s: duration,
  source: { name: 'source.mp4', sha256: 'source', dataUrl: 'data:video/mp4;base64,AA==' },
  refs: [{ name: 'sheet.png', sha256: 'sheet', dataUrl: 'data:image/png;base64,AA==' }] });
const read = s => s.message({ type: 'AL_DIR_SETTINGS', fresh: true, inspect: true });

for (const toggleState of ['checked', 'class', 'pressed']) {
  test(`Omni completo antes do clique: menu sem duração, toggle ${toggleState}, texto exato e custo 20`, async () => {
    const s = surface({ realMenu: true, toggleState });
    try {
      const result = await s.message(packet(10)); assert.equal(result.ok, true, result.error);
      assert.deepEqual(JSON.parse(JSON.stringify(result.settings)), { model: 'Omni 1.1 Flash', resolution: '720p', duration_s: 10, count: 1, cost_credits: 20 });
      const doc = s.dom.window.document;
      assert.equal(doc.querySelector('.ProseMirror').textContent, text);
      assert.equal(doc.querySelector('[aria-label="Iniciar geração"]').disabled, false);
      assert.equal(doc.querySelector('.cdk-overlay-pane'), null);
      assert.deepEqual([...doc.querySelectorAll('flow-ingredient-chip')].map(c => c.firstChild.tagName), ['FLOW-VIDEO-INGREDIENT-CHIP', 'FLOW-IMAGE-INGREDIENT-CHIP']);
      assert.deepEqual(Array.from(result.attached, a => [a.kind, a.position, a.sha256]), [['video', 0, 'source'], ['image', 1, 'sheet']]);
      assert.deepEqual(s.uploads.map(u => [u.name, u.count]), [['source.mp4', 1], ['sheet.png', 1]]);
      assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
      const diagnostic = await read(s);
      const family = diagnostic.inspecao.menu.opcoes.find(o => o.aria_label === 'Selecionar família de modelos');
      assert.equal(family.texto, 'Omni 1.1 Flash'); assert.match(family.texto_interno, /Omni 1\.1 Flash/);
      const resolution = diagnostic.inspecao.menu.opcoes.find(o => o.papel === 'radio' && o.texto === '720p');
      assert.equal(resolution.selecionado, true); assert.equal(resolution.aria_checked, toggleState === 'checked' ? 'true' : null);
      if (toggleState === 'class') assert.match(resolution.classes_toggle, /mat-button-toggle-checked/);
      if (toggleState === 'pressed') assert.equal(resolution.aria_pressed, 'true');
      assert.equal(diagnostic.inspecao.menu.opcoes.some(o => /^\d+s$/.test(o.texto)), false);
      assert.deepEqual(Array.from(diagnostic.inspecao.modelos.opcoes, o => [o.texto, o.papel, o.selecionado]),
        [['Omni 1.1 Flash', 'menuitem', true], ['Veo 3.1 - Lite', 'menuitem', false],
          ['Veo 3.1 - Fast', 'menuitem', false], ['Veo 3.1 - Quality', 'menuitem', false]]);
      assert.equal(diagnostic.inspecao.completa, true); assert.equal(s.generated.length, 0);
    } finally { s.dom.window.close(); }
  });
}

for (const duration of [3, 2.5]) {
  test(`fonte ${duration}s é conferida no gatilho sem procurar opção de duração`, async () => {
    const s = surface({ realMenu: true, sourceDuration: duration });
    try {
      const result = await s.message(packet(duration)); assert.equal(result.ok, true, result.error);
      assert.equal(result.settings.duration_s, duration); assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
      const diagnostic = await read(s); assert.equal(diagnostic.settings.duration_s, duration);
    } finally { s.dom.window.close(); }
  });
}

test('fonte com duração diferente bloqueia antes de ajustar modelo/resolução/quantidade', async () => {
  const s = surface({ realMenu: true, sourceDuration: 8, initialSettings: { model: 'Veo 3.1 Lite', resolution: '360p', count: 4 } });
  try {
    const result = await s.message(packet(10)); assert.equal(result.ok, false);
    assert.match(result.error, /duração.*gatilho.*difere/i);
    assert.equal(s.menuOpens, 0); assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
    assert.equal(s.dom.window.document.querySelector('.ProseMirror').textContent, '');
  } finally { s.dom.window.close(); }
});

test('modelo/custo lidos frescos da família e do nó real, sem usar o gatilho nem escolher alternativa', async () => {
  const s = surface({ realMenu: true });
  try {
    const first = await read(s); assert.equal(first.settings.model, 'Omni 1.1 Flash'); assert.equal(first.cost_credits, 20);
    const trigger = s.dom.window.document.querySelector('[aria-label="Gatilho de configurações"]');
    trigger.addEventListener('click', () => {
      const family = s.dom.window.document.querySelector('[aria-label="Selecionar família de modelos"] span');
      if (family) family.textContent = 'Veo 3.1 Lite';
    });
    s.cost = 28;
    const next = await read(s); assert.equal(next.settings.model, 'Veo 3.1 Lite'); assert.equal(next.cost_credits, 28);
    assert.equal(next.inspecao.menu.custo.some(n => n.tag === 'a' && n.filhos.some(f => f.texto === '28 créditos')), true);
    assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

test('ajuste de Omni/720p/x1 reutiliza os toggles reais sem tentar ajustar duração', async () => {
  const s = surface({ realMenu: true, initialSettings: { model: 'Veo 3.1 Lite', resolution: '360p', count: 4 } });
  try {
    const result = await s.message(packet(10)); assert.equal(result.ok, true, result.error);
    assert.deepEqual(s.optionClicks, ['Omni 1.1 Flash', '720p', 'x1']);
    assert.equal(result.settings.duration_s, 10); assert.equal(s.generated.length, 0);
    assert.equal(s.dom.window.document.querySelector('.cdk-overlay-pane'), null);
  } finally { s.dom.window.close(); }
});

for (const closeVia of ['trigger', 'backdrop']) {
  test(`Escape sem efeito: fecha por ${closeVia}, confere ambos os menus e só então declara completa`, async () => {
    const s = surface({ realMenu: true, keepMenus: true, closeFallback: true, closeVia });
    try {
      const result = await read(s); assert.equal(result.ok, true, result.error);
      assert.equal(result.inspecao.fechado, true); assert.equal(result.inspecao.completa, true);
      assert.equal(s.dom.window.document.querySelector('.cdk-overlay-pane'), null);
      assert.equal(closeVia === 'trigger' ? s.triggerCloses : s.backdropCloses, 1);
      assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
    } finally { s.dom.window.close(); }
  });
}

test('painel não marca completa se Escape e gatilho não fecharem os menus', async () => {
  const s = surface({ realMenu: true, keepMenus: true });
  const panel = new JSDOM(fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.html'), 'utf8'));
  try {
    let report;
    const source = fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
    const deps = { $: id => panel.window.document.getElementById(id), estado: { token: 'local', ocupado: false },
      abaDoFlow: async () => ({ aba: { id: 1, url: s.dom.window.location.href }, projeto: 'temporary' }), naAba: (_tab, m) => s.message(m),
      VERSAO: '.35', navigator: { userAgent: 'JSDOM' }, registrar: () => {},
      trabalhoLocalAtivo: () => false, atualizacao: { recarregando: false }, trabalhoTerminou: () => {},
      chamar: async (_url, { json }) => { report = json; return { report_file: 'temporary.json' }; } };
    const start = source.indexOf('  async function lerConfiguracoesFlow('), end = source.indexOf('  function desconectar(', start);
    const inspect = new Function(...Object.keys(deps), source.slice(start, end) + ';return lerConfiguracoesFlow;')(...Object.values(deps));
    await inspect();
    assert.equal(report.configuracoes_flow.fechado, false); assert.equal(report.configuracoes_flow.completa, false);
    assert.equal(report.configuracoes_flow.conclusao.ok, false);
    assert.match(panel.window.document.getElementById('inspecao-situacao').textContent, /Leitura incompleta/);
    assert.equal(s.optionClicks.length, 0); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); panel.window.close(); }
});
