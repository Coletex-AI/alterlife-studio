// Painel da extensão (sidepanel.js), reuso das mídias do Flow (04/10/2026): leva ao modo direto as mídias conhecidas,
// registra cada anexo no estúdio (também os anteriores a uma falha) antes do ready_to_send, avisa “não localizada” sem
// enviar e manda o título do bloco nos resultados. Funções do painel isoladas, com dependências simuladas.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.resolve(__dirname, '../../extensao/alterlife-flow/sidepanel/sidepanel.js'), 'utf8');
function load(name, deps) {
  const start = source.indexOf(`  async function ${name}(`);
  const end = source.indexOf('\n  /**', start);
  assert.ok(start >= 0 && end > start);
  return new Function(...Object.keys(deps), source.slice(start, end) + `;return ${name};`)(...Object.values(deps));
}
const SHA = 'a'.repeat(64);
const tarefa = () => ({ file_prefix: 'B01', text: 'pedido', attempt_id: 't1', expected: {}, references: [
  { index: 0, entity_name: 'Quadro', sha256: SHA, upload_name: 'x.jpg', slot: null, url: '/r/0',
    known_media: [{ file_id: 'g-0001', title: 'Figure', origin: 'gerada', preferred: true }], search_terms: ['Hooded'],
    copy_allowed: false, manual_pick: false }] });
function deps(preparo, ordem) {
  return {
    registrar: () => {}, situacao: () => {}, mostrarTarefa: () => {}, descreverConf: () => '', sniffMime: () => 'image/png',
    paraDataUrl: async () => 'data:,', lerOuAjustar: async () => ({ ok: true, settings: {} }),
    U: { sha256Hex: async () => SHA },
    chamar: async (url, opts) => { if (opts && opts.json) ordem.push(['midia', opts.json]); return new Uint8Array([1]); },
    eventoPacote: async (_t, state, extra) => { ordem.push([state, extra]); return { ok: state !== 'ready_to_send' }; },
    naAba: async (_a, m) => {
      if (m.type === 'AL_DIR_PREPARE') { ordem.push(['prepare', m.refs]); return preparo; }
      return { ok: true };
    },
  };
}

test('leva ao modo direto as mídias conhecidas, os termos, a cópia e a escolha manual', async () => {
  const ordem = [];
  await load('enviarPacote', deps({ ok: false, error: 'x', attached: [] }, ordem))(tarefa(), { aba: 1 });
  const refs = ordem.find(([k]) => k === 'prepare')[1];
  assert.deepEqual(refs[0].known_media, [{ file_id: 'g-0001', title: 'Figure', origin: 'gerada', preferred: true }]);
  assert.deepEqual(refs[0].search_terms, ['Hooded']);
  assert.equal(refs[0].copy_allowed, false);
  assert.equal(refs[0].manual_pick, false);
});

test('não localizada: registra o que já entrou, avisa o estúdio e não envia', async () => {
  const ordem = [];
  const preparo = { ok: false, error: 'não localizei', attached: [
    { index: 1, sha256: SHA, name: 'y.jpg', file_id: 'up-0002', metodo: 'soltar', como: 'enviada', posicao: 0, slot: null, titulo: 'y.jpg' }],
    nao_localizada: { index: 0, reason: 'limite', terms: ['Figure'], candidates: [] } };
  await load('enviarPacote', deps(preparo, ordem))(tarefa(), { aba: 1 });
  const estados = ordem.filter(([k]) => k !== 'prepare' && k !== 'midia').map(([k]) => k);
  assert.deepEqual(estados, ['checking', 'attaching', 'not_located']);
  assert.deepEqual(ordem.find(([k]) => k === 'midia')[1], { index: 1, sha256: SHA, file_id: 'up-0002', title: 'y.jpg', how: 'enviada' });
  assert.equal(ordem.find(([k]) => k === 'not_located')[1].not_located.reason, 'limite');
  assert.ok(!estados.includes('ready_to_send') && !estados.includes('sending'));
});

test('anexos confirmados: cada um é registrado antes do ready_to_send, com posição e função', async () => {
  const ordem = [];
  const preparo = { ok: true, texto: {}, attached: [
    { index: 0, sha256: SHA, name: 'x.jpg', file_id: 'g-0001', metodo: 'reusada', como: 'reusada', posicao: 0, slot: null, titulo: 'Figure' }] };
  await load('enviarPacote', deps(preparo, ordem))(tarefa(), { aba: 1 });
  const i = ordem.findIndex(([k]) => k === 'midia');
  const j = ordem.findIndex(([k]) => k === 'ready_to_send');
  assert.ok(i >= 0 && j > i);
  assert.deepEqual(ordem[i][1], { index: 0, sha256: SHA, file_id: 'g-0001', title: 'Figure', how: 'reusada' });
  assert.deepEqual(ordem[j][1].attached[0], { index: 0, sha256: SHA, name: 'x.jpg', file_id: 'g-0001', metodo: 'reusada', como: 'reusada', position: 0, slot: null });
});

test('estúdio recusa o registro de um anexo: erro antes do envio (nada é enviado)', async () => {
  const ordem = [];
  const preparo = { ok: true, texto: {}, attached: [
    { index: 0, sha256: SHA, name: 'x.jpg', file_id: 'estranho1', metodo: 'reusada', como: 'reusada', posicao: 0, slot: null, titulo: null }] };
  const d = deps(preparo, ordem);
  d.chamar = async (_url, opts) => { if (opts && opts.json) throw new Error('flow_media_unknown_id'); return new Uint8Array([1]); };
  await load('enviarPacote', d)(tarefa(), { aba: 1 });
  const estados = ordem.filter(([k]) => k !== 'prepare').map(([k]) => k);
  assert.deepEqual(estados, ['checking', 'attaching', 'error']);
});
