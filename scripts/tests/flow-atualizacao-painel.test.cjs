const { test } = require('node:test');
const assert = require('node:assert/strict');
const { panel, flush } = require('./flow-atualizacao-surface.cjs');

test('versão igual ou anterior: não recarrega; a consulta periódica percebe atualização numérica', async t => {
  const p = await panel({ version: '1.5.3.9', disk: '1.5.3.9' }); t.after(p.close);
  assert.deepEqual(p.reloads, []);
  p.remote.version = '1.5.3.8'; await p.tick(180000);
  assert.deepEqual(p.reloads, []);
  p.remote.version = '1.5.3.10'; await p.tick(180000);
  assert.equal(p.reloads[0].alvo, '1.5.3.10');
});

test('versão nova com fila ativa entre itens: espera até o Estúdio liberar', async t => {
  const p = await panel({ disk: '1.5.3.36', active: true }); t.after(p.close);
  assert.deepEqual(p.reloads, []);
  assert.equal(p.message(), 'Nova versão 1.5.3.36 pronta; recarrega ao terminar');
  await p.tick(3000); assert.deepEqual(p.reloads, []);
  p.remote.fila_ativa = false; await p.tick(3000);
  assert.equal(p.reloads.length, 1);
});

test('versão nova livre: aviso gravado antes do reload; sucesso exibido uma vez', async t => {
  const p = await panel({ disk: '1.5.3.36' }); t.after(p.close);
  assert.deepEqual(p.reloads, [{ de: '1.5.3.35', alvo: '1.5.3.36', estado: 'tentada' }]);
  const updated = await panel({ version: '1.5.3.36', saved: p.storage }); t.after(updated.close);
  assert.equal(updated.message(), 'Atualizada para 1.5.3.36');
  assert.equal(updated.storage.atualizacaoExtensao, undefined);
  const reopened = await panel({ version: '1.5.3.36', saved: p.storage }); t.after(reopened.close);
  assert.equal(reopened.message(), '');
  assert.deepEqual(updated.reloads, []);
});

test('reload não mudou a versão: bloqueio persistente impede laço, inclusive após reabrir', async t => {
  const p = await panel({ disk: '1.5.3.36' }); t.after(p.close);
  const failed = await panel({ disk: '1.5.3.36', saved: p.storage }); t.after(failed.close);
  assert.match(failed.message(), /continua em 1\.5\.3\.35.*automática parada/);
  await failed.tick(180000);
  assert.deepEqual(failed.reloads, []);
  const reopened = await panel({ disk: '1.5.3.37', saved: p.storage }); t.after(reopened.close);
  assert.match(reopened.message(), /automática parada/);
  assert.deepEqual(reopened.reloads, []);
});

for (const [button, type] of [['inspecionar', 'AL_INSPECT_NETWORK'], ['ler-configuracoes', 'AL_DIR_SETTINGS']]) {
  test(`${button}: atualização e botão manual não interrompem operação; recarrega ao terminar`, async t => {
    let finish;
    const gate = new Promise(resolve => { finish = resolve; });
    const p = await panel({ operation: async msg => {
      if (msg.type === type) await gate;
      return { ok: true, observadas: [], relatorio: {}, inspecao: { fechado: true } };
    } }); t.after(p.close);
    await p.click(button);
    p.remote.version = '1.5.3.36'; await p.tick(180000);
    await p.click('recarregar-extensao');
    assert.deepEqual(p.reloads, []);
    assert.equal(p.message(), 'Nova versão 1.5.3.36 pronta; recarrega ao terminar');
    finish(); await flush();
    assert.equal(p.reloads.length, 1);
  });
}

test('botão manual: mesma versão e fila ativa também esperam a liberação', async t => {
  const p = await panel({ active: true }); t.after(p.close);
  await p.click('recarregar-extensao');
  assert.deepEqual(p.reloads, []);
  assert.match(p.message(), /solicitado; recarrega ao terminar/);
  p.remote.fila_ativa = false; await p.tick(3000);
  assert.equal(p.reloads.length, 1);
});
