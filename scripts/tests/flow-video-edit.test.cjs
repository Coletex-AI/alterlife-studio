const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { surface, ROOT } = require('./flow-video-surface.cjs');
const TEXT = 'Replace only the dancing man.\n\nMangas longas; silhueta da ficha aprovada.\n\nKeep everything else the same.';
const packet = () => ({ type: 'AL_VIDEO_PREPARE', text: TEXT, duration_s: 10,
  source: { name: 'source.mp4', sha256: 'source', dataUrl: 'data:video/mp4;base64,AA==' },
  refs: [{ name: 'sheet.png', sha256: 'sheet', dataUrl: 'data:image/png;base64,AA==' }, { name: 'continuity.png', sha256: 'frame', dataUrl: 'data:image/png;base64,AA==' }] });
const send = prepared => ({ type: 'AL_VIDEO_SEND', text: TEXT, duration_s: 10, cost_credits: 20, attached: prepared.attached });

test('caixa normal sem input inicial: MP4 primeiro, referências sequenciais, prompt literal e identidade independente da posição', async () => {
  const s = surface();
  try {
    assert.equal(s.dom.window.document.querySelector('input[type=file]'), null);
    const prepared = await s.message(packet());
    assert.equal(prepared.ok, true, prepared.error);
    assert.deepEqual(s.uploads.map(u => [u.name, u.count]), [['source.mp4', 1], ['sheet.png', 1], ['continuity.png', 1]]);
    assert.equal(s.dom.window.document.querySelector('flow-rich-text-editor .ProseMirror').textContent, TEXT);
    assert.deepEqual(JSON.parse(JSON.stringify(prepared.settings)), { model: 'Omni 1.1 Flash', resolution: '720p', duration_s: 10, count: 1, cost_credits: 20 });
    const visual = [...s.dom.window.document.querySelectorAll('flow-ingredient-chip')].map(c => c.firstChild.tagName);
    assert.deepEqual(visual, ['FLOW-IMAGE-INGREDIENT-CHIP', 'FLOW-IMAGE-INGREDIENT-CHIP', 'FLOW-VIDEO-INGREDIENT-CHIP']);
    assert.deepEqual(Array.from(prepared.attached, a => [a.kind, a.position, a.sha256]), [['video', 0, 'source'], ['image', 1, 'sheet'], ['image', 2, 'frame']]);
    assert.equal((await s.message(send(prepared))).ok, true);
    assert.equal(s.generated.length, 1); assert.equal(s.generated[0].text, TEXT);
    const detail = await s.message({ type: 'AL_DIR_DETAILS', key: s.generated[0].key, expected_ref_count: 3 });
    assert.equal(detail.ok, true, detail.error);
    assert.deepEqual(Array.from(detail.history_ref_ids), [prepared.attached[1].file_id, prepared.attached[2].file_id, prepared.attached[0].file_id]);
  } finally { s.dom.window.close(); }
});

test('paráfrase no editor impede geração', async () => {
  const s = surface({ mutatePrompt: true });
  try { assert.equal((await s.message(packet())).ok, false); assert.equal(s.generated.length, 0); }
  finally { s.dom.window.close(); }
});

test('troca de anexo depois do preparo impede clique', async () => {
  const s = surface();
  try {
    const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
    s.dom.window.document.querySelector('flow-image-ingredient-chip img').src = 'https://flow-content.google/image/00000000-1111-2222-3333-444444444444';
    assert.equal((await s.message(send(prepared))).ok, false); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

test('inspeção da caixa normal registra tipos, adicionar mídia e editor sem ler prompt nem alterar DOM', async () => {
  const s = surface();
  try {
    assert.equal((await s.message(packet())).ok, true);
    let clicks = 0; s.dom.window.document.addEventListener('click', () => clicks++);
    const before = s.dom.window.document.body.innerHTML;
    const inspected = await s.message({ type: 'AL_INSPECT' });
    assert.equal(inspected.ok, true);
    const edit = inspected.relatorio.edicao_de_video;
    assert.equal(edit.campos[0].texto_tamanho, TEXT.length);
    assert.equal('texto' in edit.campos[0], false);
    assert.equal(edit.envio_video.length, 0);
    assert.equal(edit.adicionar[0].aria_label, 'Adicionar elementos à caixa de comando');
    assert.deepEqual(Array.from(edit.anexos, a => a.tipo), ['image', 'image', 'video']);
    assert.equal(clicks, 0); assert.equal(s.dom.window.document.body.innerHTML, before); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

for (const type of ['video', 'image']) {
  for (const consent of ['preferred', 'agree']) {
    test(`direitos de ${type}: ${consent === 'preferred' ? 'prefere aceite persistente' : 'usa Concordo quando preferido ausente'}, nunca Cancelar`, async () => {
      const s = surface({ consent, rightsOn: [type] });
      try {
        const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
        assert.deepEqual(s.rightsClicks.map(r => [r.type, r.text]), Array(type === 'image' && consent === 'agree' ? 2 : 1).fill([type,
          consent === 'preferred' ? 'Concordo, não mostrar essa mensagem de novo' : 'Concordo']));
        assert.equal((await s.message(send(prepared))).ok, true); assert.equal(s.generated.length, 1);
      } finally { s.dom.window.close(); }
    });
  }
}

test('créditos mudaram na conferência final: nenhum clique', async () => {
  const s = surface();
  try {
    const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
    s.cost = 25;
    assert.equal((await s.message(send(prepared))).ok, false); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

test('clique sem recibo não permite segunda tentativa mesmo com prompt intacto', async () => {
  const s = surface({ acceptGeneration: false });
  try {
    const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
    assert.equal((await s.message(send(prepared))).uncertain, true);
    assert.equal((await s.message(send(prepared))).ok, false); assert.equal(s.generated.length, 1);
  } finally { s.dom.window.close(); }
});

test('duração indisponível não é substituída por 10 s e não gera; o erro diz o passo', async () => {
  const s = surface();
  try {
    const prepared = await s.message({ ...packet(), duration_s: 9 });
    assert.equal(prepared.ok, false); assert.match(prepared.error, /^Passo 5 de 6 \(ajustar Omni 1\.1 Flash/);
    assert.equal(s.generated.length, 0); assert.equal(s.uploads.length, 3);
  }
  finally { s.dom.window.close(); }
});

test('comando preexistente é preservado, sem subir mídia ou gerar', async () => {
  const s = surface();
  try {
    const ed = s.dom.window.document.querySelector('.ProseMirror'); ed.textContent = 'Comando de Coletex';
    const before = s.dom.window.document.body.innerHTML;
    const prepared = await s.message(packet());
    assert.equal(prepared.ok, false); assert.match(prepared.error, /^Passo 1 de 6 \(conferir a grade vazia\): abra a grade vazia/);
    assert.equal(s.dom.window.document.body.innerHTML, before); assert.equal(s.uploads.length, 0); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

// T44, envio real de 11/10/2026: a subida do vídeo virou a linha “source” girando no seletor; a extensão escolhia a linha
// ainda girando, clicava em “Incluir no comando” desligado e desistia. Aqui a subida do vídeo dura 4 s.
test('subida lenta no seletor: espera a linha terminar e só então inclui; vídeo aparece sem a extensão', async () => {
  const s = surface({ pickerRows: true, uploadMs: { video: 4000, image: 300 } });
  try {
    const prepared = await s.message(packet());
    assert.equal(prepared.ok, true, prepared.error);
    assert.deepEqual(s.uploads.map(u => u.name), ['source.mp4', 'sheet.png', 'continuity.png']);
    assert.deepEqual(Array.from(prepared.attached, a => [a.kind, a.como]), [['video', 'enviada'], ['image', 'enviada'], ['image', 'enviada']]);
    assert.equal((await s.message(send(prepared))).ok, true); assert.equal(s.generated.length, 1);
  } finally { s.dom.window.close(); }
});

test('mídia já no projeto do Flow com o mesmo nome (hash no nome) é reaproveitada, sem nova subida', async () => {
  const named = () => ({ ...packet(), source: { ...packet().source, name: 'source-caa313b6b0cc.mp4' } });
  const s = surface({ pickerRows: true, library: [{ title: 'source-caa313b6b0cc', type: 'video' }, { title: 'source', type: 'video' }] });
  try {
    const prepared = await s.message(named());
    assert.equal(prepared.ok, true, prepared.error);
    assert.deepEqual(s.uploads.map(u => u.name), ['sheet.png', 'continuity.png']);
    assert.deepEqual(Array.from(prepared.attached, a => a.como), ['reaproveitada', 'enviada', 'enviada']);
    assert.ok(s.rowClicks.includes('source-caa313b6b0cc') && !s.rowClicks.includes('source'));
  } finally { s.dom.window.close(); }
});

test('recusa observada pelo painel encerra o trecho como refused, sem novo upload ou clique', async () => {
  const s = surface({ refuse: true });
  try {
    const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
    assert.equal((await s.message(send(prepared))).ok, true);
    const states = [], source = fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
    const deps = { chamar: async (_url, { json }) => { states.push(json.state); return { ok: true }; }, naAba: (_tab, msg) => s.message(msg), situacao: () => {}, registrar: () => {} };
    const start = source.indexOf('  async function executarTroca('), end = source.indexOf('  async function eventoPacote(', start);
    const settle = new Function(...Object.keys(deps), source.slice(start, end) + ';return executarTroca;')(...Object.values(deps));
    const action = { action: 'recover', task: { id: 'test', position: 0, baseline: prepared.baseline, attached: prepared.attached, text: TEXT } };
    await settle(action, { aba: { id: 1 }, projeto: 'test' });
    assert.deepEqual(states, ['refused']); assert.equal(s.generated.length, 1); assert.equal(s.uploads.length, 3);
  } finally { s.dom.window.close(); }
});

test('painel espera a janela de rede para registrar o menu reaberto pela pessoa, sem ação automática no Flow', async () => {
  const { JSDOM } = require('../../frontend/node_modules/jsdom');
  const panel = new JSDOM(fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.html'), 'utf8'));
  const s = surface();
  try {
    let saved;
    const source = fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
    const deps = {
      $: id => panel.window.document.getElementById(id), estado: { token: 'temporary', ocupado: false },
      registrar: () => {}, abaDoFlow: async () => ({ aba: { id: 1 }, projeto: 'test' }),
      trabalhoLocalAtivo: () => false, atualizacao: { recarregando: false }, trabalhoTerminou: () => {},
      naAba: (_tab, msg) => s.message(msg), VERSAO: 'test', navigator: { userAgent: 'simulated' },
      chrome: { runtime: { sendMessage: async () => {
        // A pessoa reabre o gatilho e escolhe o modelo DURANTE os 10 s; a inspeção não faz esses cliques.
        const doc = s.dom.window.document;
        doc.querySelector('[aria-label="Gatilho de configurações"]').click();
        doc.querySelector('.cdk-overlay-pane [aria-haspopup="listbox"]').click();
        [...doc.querySelectorAll('[role="option"]')].find(el => el.textContent === 'Omni 1.1 Flash').click();
        return { ok: true, observadas: [], janela_ms: 10000 };
      } }, tabs: { get: async () => ({ active: false }) } },
      chamar: async (_url, { json }) => { saved = json; return { id: 'temporary', report_file: 'temporary.json' }; },
    };
    const start = source.indexOf('  async function inspecionar('), end = source.indexOf('  function desconectar(', start);
    const inspect = new Function(...Object.keys(deps), source.slice(start, end) + ';return inspecionar;')(...Object.values(deps));
    const clicked = new Promise((resolve, reject) => {
      panel.window.document.getElementById('inspecionar').addEventListener('click', () => inspect().then(resolve, reject), { once: true });
    });
    // Acionar o botão real do painel e esperar o callback, sem navegador ou periféricos.
    panel.window.document.getElementById('inspecionar').click();
    await clicked;
    assert.equal(saved.edicao_de_video.configuracoes.some(c => c.rotulo === 'Omni 1.1 Flash'), true);
    assert.equal(saved.edicao_de_video.controles.some(c => c.rotulo === '10s'), true);
    assert.equal(s.generated.length, 0); assert.equal(s.uploads.length, 0);
    assert.equal(panel.window.document.getElementById('inspecionar').disabled, false);
  } finally { s.dom.window.close(); panel.window.close(); }
});

for (const invalid of ['duplicate', 'foreign']) {
  test(`histórico ${invalid}: não baixa outro vídeo por mera igualdade de quantidade`, async () => {
    const s = surface();
    try {
      const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
      assert.equal((await s.message(send(prepared))).ok, true);
      s.generated[0].ids[1] = invalid === 'duplicate' ? s.generated[0].ids[0] : '00000000-1111-2222-3333-444444444444';
      const source = fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
      const deps = {
        naAba: (_tab, msg) => s.message(msg), situacao: () => {}, registrar: () => {},
        detalhesDoBloco: (_flow, key) => s.message({ type: 'AL_DIR_DETAILS', key, expected_ref_count: 3 }),
        baixarVideoPeloMenu: async () => { throw new Error('Histórico incorreto não pode chegar ao download.'); },
        chamar: async () => { throw new Error('Histórico incorreto não pode ser entregue.'); },
      };
      const start = source.indexOf('  async function executarTroca('), end = source.indexOf('  async function eventoPacote(', start);
      const recover = new Function(...Object.keys(deps), source.slice(start, end) + ';return executarTroca;')(...Object.values(deps));
      await recover({ action: 'recover', task: { id: 'test', position: 0, baseline: prepared.baseline, attached: prepared.attached, text: TEXT } }, { aba: { id: 1 }, projeto: 'test' });
      assert.equal(s.downloaded, false); assert.equal(s.generated.length, 1);
    } finally { s.dom.window.close(); }
  });
}
