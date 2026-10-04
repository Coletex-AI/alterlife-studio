// R1-G (revisão Codex de 2954e8c, 04/10/2026): a incerteza depois do Enter sobrevive à PROCURA REAL e à retomada.
// Usa as funções reais: enviarPacote e procurarPacote (sidepanel.js) e intacto + divergenciasDosAnexos (direto.js). Só o
// navegador e o servidor são simulados; nada fala com o Flow. A caixa simulada mantém texto, quantidade e grade, e
// muda só ids, ordem ou funções dos anexos — o caso em que contar anexos levava a “não aceito / nada enviado”.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const EXT = path.resolve(__dirname, '../../extensao/alterlife-flow');
const painel = fs.readFileSync(path.join(EXT, 'sidepanel/sidepanel.js'), 'utf8');
const direto = fs.readFileSync(path.join(EXT, 'direto.js'), 'utf8');

function fromPanel(name, deps) {
  const start = painel.indexOf(`  async function ${name}(`);
  const end = painel.indexOf('\n  /**', start);
  assert.ok(start >= 0 && end > start, name);
  return new Function(...Object.keys(deps), painel.slice(start, end) + `;return ${name};`)(...Object.values(deps));
}
function fromDireto(name, deps) {
  const start = direto.indexOf(`  function ${name}(`);
  const fim = /\r?\n {2}\}\r?\n/g; // o fim da função (LF ou CRLF, conforme a cópia de trabalho)
  fim.lastIndex = start;
  const m = fim.exec(direto);
  assert.ok(start >= 0 && m, name);
  const end = m.index + m[0].length;
  return new Function(...Object.keys(deps), direto.slice(start, end) + `;return ${name};`)(...Object.values(deps));
}
const divergenciasDosAnexos = fromDireto('divergenciasDosAnexos', {});

const A = 'a'.repeat(64);
const B = 'b'.repeat(64);
const ref = (index, sha, ids, slot = null) => ({ index, entity_name: `Imagem ${index + 1}`, sha256: sha, upload_name: `${index}.jpg`,
  slot, url: `/r/${index}`, known_media: ids.map((file_id, n) => ({ file_id, title: 't', origin: 'gerada', preferred: n === 0 })),
  search_terms: [], copy_allowed: false, manual_pick: false }); // prettier-ignore
const tarefaDe = (refs, extra = {}) => ({ file_prefix: 'B01', text: 'pedido', attempt_id: 't1', expected: { count: 1 }, media: 'image',
  flow_project: 'f1', references: refs, accepted: false, ...extra }); // prettier-ignore
const lido = (posicao, file_id, slot = null) => ({ posicao, slot, file_id, carregado: true });

/** A caixa simulada: o texto do pedido e os anexos `lidos` (ids/posições/funções); grade sem blocos novos. */
function mundo(ordem, lidos, { envio } = {}) {
  const caixa = {};
  const intacto = fromDireto('intacto', {
    caixa: () => caixa, editor: () => ({ textContent: 'pedido' }), norm: (s) => s, textOf: (e) => e.textContent,
    anexos: () => lidos, lerAnexos: () => lidos, divergenciasDosAnexos,
    resultados: () => ({ novos: [], em_progresso: 0, falha: null }),
  });
  const deps = {
    registrar: () => {}, situacao: () => {}, mostrarTarefa: () => {}, descreverConf: () => '', sniffMime: () => 'image/png',
    paraDataUrl: async () => 'data:,', lerOuAjustar: async () => ({ ok: true, settings: {} }),
    U: { sha256Hex: async (b) => b.sha }, ESPERA_GRADE_MS: 0, espera: async () => {}, estado: { conectado: true },
    ESPERA_VIDEO_MS: 0, ESPERA_PACOTE_MS: 0, MAX_FALHAS_LEITURA: 3, MAX_VOLTAS_GRADE: 3, PROCURA_MS: 0,
    batimento: async () => {}, detalhesDoBloco: async () => ({ ok: false }), baixarPacote: async () => {},
    relatar: async (_t, corpo) => { ordem.push(['relatar', corpo]); return { decision: 'uncertain', message: 'Nenhum bloco novo.' }; },
    chamar: async (url, opts) => {
      if (opts && opts.json) { ordem.push(['midia', opts.json]); return {}; }
      return { sha: url.endsWith('/0') ? A : B };
    },
    eventoPacote: async (_t, state, extra) => { ordem.push([state, extra]); return { ok: true }; },
    naAba: async (_a, m) => {
      ordem.push(['aba', m.type, m]);
      switch (m.type) {
        case 'AL_DIR_PREPARE': return { ok: true, texto: {}, attached: [
          { index: 0, sha256: A, name: '0.jpg', file_id: 'id-0001', metodo: 'reusada', como: 'reusada', posicao: 0, slot: lidos[0]?.slot ?? null, titulo: 't' },
          { index: 1, sha256: B, name: '1.jpg', file_id: 'id-0002', metodo: 'reusada', como: 'reusada', posicao: 1, slot: lidos[1]?.slot ?? null, titulo: 't' }] };
        case 'AL_DIR_SETTINGS': return { ok: true, settings: {}, cost_credits: 0, agent_on: false };
        case 'AL_DIR_STATE': return { ok: true, blocos: ['x'], blocos_em_progresso: 0, anexos: 2, anexos_carregados: true, enviar_disponivel: true };
        case 'AL_DIR_CHECK_ATTACHED': return { ok: true, lidos: [lido(0, 'id-0001', lidos[0]?.slot ?? null), lido(1, 'id-0002', lidos[1]?.slot ?? null)], divergencias: [] };
        case 'AL_DIR_SEND': return envio;
        case 'AL_DIR_UNSENT': return intacto(m); // a checagem REAL, com os anexos da caixa simulada
        case 'AL_DIR_RESULTS': return { ok: true, grade_visivel: true, novos: [], carregados: [], em_progresso: 0 };
        default: return { ok: true };
      }
    },
  };
  deps.procurarPacote = fromPanel('procurarPacote', deps); // a procura de verdade, sem substituto
  return deps;
}
const estados = (ordem) => ordem.filter(([k]) => !['aba', 'midia', 'relatar'].includes(k)).map(([k]) => k);
const abas = (ordem) => ordem.filter(([k]) => k === 'aba').map(([, t]) => t);
const ENVIO_INCERTO = { ok: true, aceito: false, nao_aceito: false, incerto: true, como: 'Enter',
  motivo: 'depois do Enter sem sinal de aceite, os anexos da caixa mudaram; não cliquei. O Enter já tinha sido tentado: o efeito é incerto' };

const CASOS = [
  ['imagem trocada', [lido(0, 'outra-9999'), lido(1, 'id-0002')], [ref(0, A, ['id-0001']), ref(1, B, ['id-0002'])]],
  ['ordem invertida', [lido(0, 'id-0002'), lido(1, 'id-0001')], [ref(0, A, ['id-0001']), ref(1, B, ['id-0002'])]],
  ['Início/Fim trocados', [lido(0, 'id-0001', 'fim'), lido(1, 'id-0002', 'inicio')], [ref(0, A, ['id-0001'], 'inicio'), ref(1, B, ['id-0002'], 'fim')]],
];

for (const [nome, lidos, refs] of CASOS) {
  test(`${nome} depois do Enter: o envio incerto passa pela PROCURA REAL sem virar “nada enviado”`, async () => {
    const ordem = [];
    const deps = mundo(ordem, lidos, { envio: ENVIO_INCERTO });
    await fromPanel('enviarPacote', deps)(tarefaDe(refs), { aba: 1, projeto: 'f1' });
    assert.deepEqual(estados(ordem), ['checking', 'attaching', 'ready_to_send', 'sending', 'enter_uncertain']);
    assert.equal(abas(ordem).filter((t) => t === 'AL_DIR_SEND').length, 1); // nenhum envio a mais
    assert.ok(!abas(ordem).includes('AL_DIR_CLEAR'));
    assert.ok(!abas(ordem).includes('AL_DIR_UNSENT')); // não conclui nada pela caixa
    assert.ok(abas(ordem).includes('AL_DIR_RESULTS')); // procura o resultado
    assert.ok(ordem.some(([k, c]) => k === 'relatar' && c.final)); // sem resultado: o estúdio decide “incerto”
  });

  test(`${nome}, retomada SEM a marca do Enter: a checagem real compara ids/posições/funções e não declara “nada enviado”`, async () => {
    const ordem = [];
    const deps = mundo(ordem, lidos);
    await deps.procurarPacote(tarefaDe(refs, { baseline: ['x'] }), { aba: 1, projeto: 'f1' });
    const unsent = ordem.find(([k, t]) => k === 'aba' && t === 'AL_DIR_UNSENT');
    assert.ok(unsent, 'a checagem de não enviado foi feita');
    assert.ok(Array.isArray(unsent[2].esperados) && unsent[2].esperados.length === 2);
    assert.ok(!ordem.some(([k]) => k === 'not_accepted'));
    assert.ok(abas(ordem).includes('AL_DIR_RESULTS'));
  });
}

test('retomada COM a marca do estúdio (Enter incerto): procura sem checar a caixa, sem “não aceito”', async () => {
  const ordem = [];
  const deps = mundo(ordem, [lido(0, 'id-0001'), lido(1, 'id-0002')]); // até com a caixa “intacta”
  await deps.procurarPacote(tarefaDe([ref(0, A, ['id-0001']), ref(1, B, ['id-0002'])], { baseline: ['x'], uncertain_after_enter: true }),
    { aba: 1, projeto: 'f1' }); // prettier-ignore
  assert.ok(!abas(ordem).includes('AL_DIR_UNSENT'));
  assert.ok(!ordem.some(([k]) => k === 'not_accepted'));
  assert.ok(abas(ordem).includes('AL_DIR_RESULTS'));
});

test('controle: caixa intacta (mesmos ids, posições e funções) e grade igual, sem a marca: “não aceito” como antes', async () => {
  const ordem = [];
  const deps = mundo(ordem, [lido(0, 'id-0001'), lido(1, 'id-0002')]);
  await deps.procurarPacote(tarefaDe([ref(0, A, ['id-0001']), ref(1, B, ['id-0002'])], { baseline: ['x'] }), { aba: 1, projeto: 'f1' });
  assert.deepEqual(estados(ordem), ['not_accepted']);
  assert.ok(!abas(ordem).includes('AL_DIR_RESULTS'));
});

test('controle: aceite registrado procura o resultado sem checar a caixa', async () => {
  const ordem = [];
  const deps = mundo(ordem, [lido(0, 'outra-9999'), lido(1, 'id-0002')]);
  await deps.procurarPacote(tarefaDe([ref(0, A, ['id-0001']), ref(1, B, ['id-0002'])], { baseline: ['x'], accepted: true }), { aba: 1, projeto: 'f1' });
  assert.ok(!abas(ordem).includes('AL_DIR_UNSENT'));
  assert.ok(!ordem.some(([k]) => k === 'not_accepted'));
  assert.ok(abas(ordem).includes('AL_DIR_RESULTS'));
});

test('a checagem real sem a conferência dos anexos não conclui “intacto” (não basta a quantidade)', () => {
  const intacto = fromDireto('intacto', {
    caixa: () => ({}), editor: () => ({ textContent: 'pedido' }), norm: (s) => s, textOf: (e) => e.textContent,
    anexos: () => [lido(0, 'id-0001')], lerAnexos: () => [lido(0, 'id-0001')], divergenciasDosAnexos,
    resultados: () => ({ novos: [], em_progresso: 0, falha: null }),
  });
  assert.equal(intacto({ text: 'pedido', refs: 1, baseline: ['x'] }).intacto, false);
  assert.equal(intacto({ text: 'pedido', refs: 1, baseline: ['x'], esperados: [{ index: 0, posicao: 0, slot: null, ids: ['id-0001'] }] }).intacto, true);
});
