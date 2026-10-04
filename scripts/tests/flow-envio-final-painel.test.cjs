// Painel da extensão (sidepanel.js) — R1 da revisão Codex de 5b4060c (04/10/2026): a autorização final usa a leitura
// ATUAL dos anexos da caixa (ids, posições e funções), feita depois da espera pela grade; o “vou enviar” leva essa
// leitura ao estúdio; a extensão confere de novo imediatamente antes do Enter. Dependências simuladas; nada fala com o Flow.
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
const A = 'a'.repeat(64);
const B = 'b'.repeat(64);
const tarefa = () => ({ file_prefix: 'B01', text: 'pedido', attempt_id: 't1', expected: {}, references: [
  { index: 0, entity_name: 'Quadro', sha256: A, upload_name: 'a.jpg', slot: null, url: '/r/0',
    known_media: [{ file_id: 'g-0001', title: 'Quadro', origin: 'gerada', preferred: true }], search_terms: [], copy_allowed: false, manual_pick: false },
  { index: 1, entity_name: 'Elenco', sha256: B, upload_name: 'b.jpg', slot: null, url: '/r/1',
    known_media: [], search_terms: [], copy_allowed: false, manual_pick: false }] });
const preparo = { ok: true, texto: {}, attached: [
  { index: 0, sha256: A, name: 'a.jpg', file_id: 'g-0001', metodo: 'reusada', como: 'reusada', posicao: 0, slot: null, titulo: 'Quadro' },
  { index: 1, sha256: B, name: 'b.jpg', file_id: 'up-0002', metodo: 'soltar', como: 'enviada', posicao: 1, slot: null, titulo: 'b.jpg' }] };
const INTACTA = [{ posicao: 0, slot: null, file_id: 'g-0001', carregado: true }, { posicao: 1, slot: null, file_id: 'up-0002', carregado: true }];

function deps(ordem, { checagem, envio } = {}) {
  return {
    registrar: () => {}, situacao: () => {}, mostrarTarefa: () => {}, descreverConf: () => '', sniffMime: () => 'image/png',
    paraDataUrl: async () => 'data:,', lerOuAjustar: async () => ({ ok: true, settings: {} }),
    U: { sha256Hex: async (b) => b.sha }, ESPERA_GRADE_MS: 0, espera: async () => {}, estado: { conectado: true },
    procurarPacote: async () => { ordem.push(['procurar']); },
    chamar: async (url, opts) => {
      if (opts && opts.json) { ordem.push(['midia', opts.json]); return {}; }
      const r = tarefa().references.find((x) => x.url === url);
      return { sha: r.sha256 };
    },
    eventoPacote: async (_t, state, extra) => { ordem.push([state, extra]); return { ok: true }; },
    naAba: async (_a, m) => {
      ordem.push(['aba', m.type, m]);
      if (m.type === 'AL_DIR_PREPARE') return preparo;
      if (m.type === 'AL_DIR_SETTINGS') return { ok: true, settings: {}, cost_credits: 0, agent_on: false };
      if (m.type === 'AL_DIR_STATE') return { ok: true, blocos: ['x'], blocos_em_progresso: 0, anexos: 2, anexos_carregados: true, enviar_disponivel: true };
      if (m.type === 'AL_DIR_CHECK_ATTACHED') return checagem || { ok: true, lidos: INTACTA, divergencias: [] };
      if (m.type === 'AL_DIR_SEND') return envio || { ok: true, aceito: true, como: 'Enter', sinal: 'caixa vazia', ms_ate_aceitar: 10 };
      if (m.type === 'AL_DIR_CLEAR') return { ok: true, limpeza: 'caixa limpa' };
      return { ok: true };
    },
  };
}
const estados = (ordem) => ordem.filter(([k]) => !['aba', 'midia', 'procurar'].includes(k)).map(([k]) => k);
const abas = (ordem) => ordem.filter(([k]) => k === 'aba').map(([, t]) => t);

test('caixa intacta: o “vou enviar” leva a leitura final, e o envio leva os ids aceitos por posição', async () => {
  const ordem = [];
  await load('enviarPacote', deps(ordem))(tarefa(), { aba: 1, projeto: 'f1' });
  assert.deepEqual(estados(ordem), ['checking', 'attaching', 'ready_to_send', 'sending', 'sent']);
  const sending = ordem.find(([k]) => k === 'sending')[1];
  assert.deepEqual(sending.attached, [
    { index: 0, sha256: A, file_id: 'g-0001', position: 0, slot: null },
    { index: 1, sha256: B, file_id: 'up-0002', position: 1, slot: null },
  ]);
  const envio = ordem.find(([k, t]) => k === 'aba' && t === 'AL_DIR_SEND')[2];
  assert.deepEqual(envio.esperados, [
    { index: 0, posicao: 0, slot: null, ids: ['g-0001'] },
    { index: 1, posicao: 1, slot: null, ids: ['up-0002'] },
  ]);
  assert.ok(abas(ordem).indexOf('AL_DIR_CHECK_ATTACHED') < abas(ordem).indexOf('AL_DIR_SEND'));
});

test('mudança durante a espera pela grade: erro antes do envio, sem “vou enviar” nem Enter; mídias registradas', async () => {
  const ordem = [];
  const checagem = { ok: true, lidos: [INTACTA[1], INTACTA[0]], divergencias: ['imagem 1: na posição 1 está outra mídia (up-0002)'] };
  await load('enviarPacote', deps(ordem, { checagem }))(tarefa(), { aba: 1, projeto: 'f1' });
  assert.deepEqual(estados(ordem), ['checking', 'attaching', 'ready_to_send', 'error']);
  assert.match(ordem.find(([k]) => k === 'error')[1].message, /não conferem com o pacote.*Nada foi enviado/);
  assert.ok(!abas(ordem).includes('AL_DIR_SEND'));
  assert.equal(ordem.filter(([k]) => k === 'midia').length, 2); // a retomada não sobe de novo o que já foi registrado
});

test('a extensão recusa antes do Enter: “nada enviado”, caixa limpa, sem procurar resultado', async () => {
  const ordem = [];
  const envio = { ok: false, antes_de_enviar: true, error: 'os anexos da caixa não conferem com o pacote (inversão); nada foi enviado' };
  await load('enviarPacote', deps(ordem, { envio }))(tarefa(), { aba: 1, projeto: 'f1' });
  assert.deepEqual(estados(ordem), ['checking', 'attaching', 'ready_to_send', 'sending', 'not_accepted']);
  assert.match(ordem.find(([k]) => k === 'not_accepted')[1].message, /antes do Enter.*nada foi enviado/);
  assert.ok(abas(ordem).includes('AL_DIR_CLEAR'));
  assert.ok(!ordem.some(([k]) => k === 'procurar'));
});

test('R1-F: anexos mudaram depois do Enter (sem clique): incerto — procura o resultado sem reenviar, sem “nada enviado”', async () => {
  const ordem = [];
  const envio = { ok: true, aceito: false, nao_aceito: false, incerto: true, como: 'Enter',
    motivo: 'depois do Enter sem sinal de aceite, os anexos da caixa mudaram (...); não cliquei em “Iniciar geração”. O Enter já tinha sido tentado: o efeito é incerto' };
  await load('enviarPacote', deps(ordem, { envio }))(tarefa(), { aba: 1, projeto: 'f1' });
  assert.deepEqual(estados(ordem), ['checking', 'attaching', 'ready_to_send', 'sending']);
  assert.ok(!ordem.some(([k]) => k === 'not_accepted' || k === 'sent'));
  assert.ok(!abas(ordem).includes('AL_DIR_CLEAR'));
  assert.ok(ordem.some(([k]) => k === 'procurar'));
});
