// F2-09 (incidente da refação da C10, 06/10/2026): o mesmo bloco da grade aparece como /video/<id> na linha de base
// e /image/<id> depois (o pôster do vídeo). A comparação por texto do endereço tomava o bloco ANTIGO por novo.
// Usa as funções reais de direto.js (`resultados`, `detalhes`, `baixarVideo`); só a grade e o navegador são simulados.
// Nada fala com o Flow.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const EXT = path.resolve(__dirname, '../../extensao/alterlife-flow');
const direto = fs.readFileSync(path.join(EXT, 'direto.js'), 'utf8');

function fromDireto(name, deps, async = false) {
  const start = direto.indexOf(`  ${async ? 'async ' : ''}function ${name}(`);
  if (start < 0) return null;
  const fim = /\r?\n {2}\}\r?\n/g; // o fim da função (LF ou CRLF, conforme a cópia de trabalho)
  fim.lastIndex = start;
  const m = fim.exec(direto);
  assert.ok(m, name);
  return new Function(...Object.keys(deps), direto.slice(start, m.index + m[0].length) + `;return ${name};`)(...Object.values(deps));
}

const ID = '2cf56236-c1a1-447f-a5ad-44e180bbe2b2'; // o id do incidente (o mesmo recurso)
const NOVO = '00000000-1111-2222-3333-444444444444';
const OUTRO = '9f8e7d6c-5b4a-4321-8765-0fedcba98765';
const CDN = 'https://flow-content.google';
const S = { tile: 'flow-tile', videoTile: 'flow-video-tile', editorPage: 'x', historyPanel: 'y', failure: /falhou/i };
// Sem a função de identidade (a base), a comparação é a do texto do endereço.
const identidadeDaMidia = fromDireto('identidadeDaMidia', {}) || ((k) => k);

function grade(tiles) {
  const bloco = ({ key, falha = null, progresso = false, video = true }) => ({
    key, carregado: !progresso, progresso, falha, motivo: '',
    el: { matches: (sel) => (video ? sel === S.videoTile : sel === S.tile), querySelector: () => ({}) },
  });
  return tiles.map(bloco);
}
const resultadosCom = (tiles) => fromDireto('resultados', {
  blocos: () => grade(tiles), FALHAS_ANTES: 'falhas-antes:', document: { querySelectorAll: () => [] },
  location: { pathname: '/project/p' }, S, norm: (x) => x, textOf: (x) => x, tituloDoBloco: () => 'C10', identidadeDaMidia,
});
const novos = (tiles, baseline, media = 'video') => resultadosCom(tiles)({ baseline, media }).novos.map((n) => n.key);

test('alias antigo: base /video/<id> e grade /image/<id> é o mesmo bloco (não é novo)', () => {
  assert.deepEqual(novos([{ key: `${CDN}/image/${ID}` }], [`${CDN}/video/${ID}`, 'falhas-antes:0']), []);
});

test('alias antigo no sentido inverso: base /image/<id> e grade /video/<id>', () => {
  assert.deepEqual(novos([{ key: `${CDN}/video/${ID}` }], [`${CDN}/image/${ID}`]), []);
});

test('linha de base legada (lista de endereços gravada antes da correção) e id em maiúsculas', () => {
  const legada = JSON.parse(JSON.stringify([`${CDN}/video/${ID.toUpperCase()}`, `${CDN}/image/${OUTRO}`, 'falhas-antes:2']));
  assert.deepEqual(novos([{ key: `${CDN}/image/${ID}` }, { key: `${CDN}/video/${OUTRO}` }], legada), []);
});

test('controle: id novo é novo, e o endereço real (/image/) é o que volta para abrir e baixar', () => {
  assert.deepEqual(novos([{ key: `${CDN}/image/${NOVO}` }, { key: `${CDN}/video/${ID}` }], [`${CDN}/video/${ID}`]),
    [`${CDN}/image/${NOVO}`]);
});

test('não junta hosts diferentes, ids truncados nem chaves não reconhecidas', () => {
  const base = [`${CDN}/video/${ID}`, 'https://flow.google.com/asb/abc123'];
  assert.deepEqual(novos([{ key: `https://outro.example/image/${ID}` }], base), [`https://outro.example/image/${ID}`]);
  assert.deepEqual(novos([{ key: `${CDN}/image/${ID.slice(0, 8)}` }], base), [`${CDN}/image/${ID.slice(0, 8)}`]);
  assert.deepEqual(novos([{ key: 'https://flow.google.com/asb/abc123' }], base, 'image'), []);
  assert.deepEqual(novos([{ key: 'https://flow.google.com/asb/abc124' }], base, 'image'), ['https://flow.google.com/asb/abc124']);
});

test('várias opções distintas continuam distintas; o mesmo recurso duas vezes conta uma', () => {
  const tiles = [{ key: `${CDN}/image/${NOVO}` }, { key: `${CDN}/image/${OUTRO}` }, { key: `${CDN}/video/${NOVO}` }];
  assert.deepEqual(novos(tiles, []), [`${CDN}/image/${NOVO}`, `${CDN}/image/${OUTRO}`]);
});

test('falha e progresso continuam como antes; bloco em progresso com id da base não é novo', () => {
  const r = resultadosCom([{ key: `${CDN}/image/${ID}`, progresso: true }, { key: 'sem-imagem:1', falha: 'Falhou' }])(
    { baseline: [`${CDN}/video/${ID}`, 'falhas-antes:0'], media: 'video' });
  assert.equal(r.em_progresso, 0);
  assert.equal(r.falha, 'Falhou');
  assert.deepEqual(r.novos, []);
});

test('abrir o bloco no editor acha pelo mesmo recurso mesmo se o endereço do bloco mudou de /video/ para /image/', async () => {
  const cliques = [];
  const tiles = grade([{ key: `${CDN}/image/${NOVO}` }]);
  const deps = {
    blocos: () => tiles, clicar: (el, motivo) => cliques.push(motivo), esperar: async () => true,
    location: { pathname: '/edit/abc' }, S, lerEditor: async () => ({ ok: true }), identidadeDaMidia,
  };
  await fromDireto('detalhes', deps, true)({ key: `${CDN}/video/${NOVO}` }).catch(() => {});
  assert.match(cliques[0] || '', /abrir a mídia no editor/);
  cliques.length = 0;
  const baixar = fromDireto('baixarVideo', { ...deps, location: { pathname: '/project/p' }, document: { querySelector: () => ({}) },
    habilitado: () => true, fecharMenu: () => {}, visivel: () => true, textoSemIcone: () => '720p Tamanho original' }, true);
  await baixar({ key: `${CDN}/video/${NOVO}` }).catch(() => {}); // o menu é simulado; importa o primeiro clique
  assert.match(cliques[0] || '', /abrir o vídeo no editor para baixar/);
  await assert.rejects(fromDireto('detalhes', deps, true)({ key: `${CDN}/video/${OUTRO}` }), /não está mais na grade/);
});
