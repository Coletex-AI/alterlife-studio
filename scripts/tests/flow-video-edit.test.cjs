const { test } = require('node:test');
const assert = require('node:assert/strict');
const { surface } = require('./flow-video-surface.cjs');
const TEXT = 'Replace only the dancing man.\n\nLong sleeves; broad shoulders.\n\nKeep everything else the same.';
const packet = () => ({ type: 'AL_VIDEO_PREPARE', text: TEXT, duration_s: 10,
  source: { name: 'source.mp4', sha256: 'source', dataUrl: 'data:video/mp4;base64,AA==' },
  refs: [{ name: 'sheet.png', sha256: 'sheet', dataUrl: 'data:image/png;base64,AA==' }, { name: 'continuity.png', sha256: 'frame', dataUrl: 'data:image/png;base64,AA==' }] });

test('MP4 primeiro, imagens sequenciais e ordenadas, prompt multilinha intacto, Omni 720p 10 s ×1, clique único', async () => {
  const s = surface();
  try {
    const prepared = await s.message(packet());
    assert.equal(prepared.ok, true, prepared.error);
    assert.deepEqual(s.uploads.map(u => [u.name, u.count]), [['source.mp4', 1], ['sheet.png', 1], ['continuity.png', 1]]);
    assert.equal(s.dom.window.document.querySelector('[aria-label="Describe how to edit this video…"]').textContent, TEXT);
    assert.deepEqual(JSON.parse(JSON.stringify(prepared.settings)), { model: 'Omni 1.1 Flash', resolution: '720p', duration_s: 10, count: 1, cost_credits: 20 });
    assert.equal((await s.message({ type: 'AL_VIDEO_SEND', text: TEXT, duration_s: 10, cost_credits: 20, attached: prepared.attached })).ok, true);
    assert.equal(s.generated.length, 1);
    assert.equal(s.generated[0].text, TEXT);
  } finally { s.dom.window.close(); }
});

test('paráfrase no editor impede geração', async () => {
  const s = surface({ mutatePrompt: true });
  try { const answer = await s.message(packet()); assert.equal(answer.ok, false); assert.match(answer.error, /Prompt diferente/); assert.equal(s.generated.length, 0); }
  finally { s.dom.window.close(); }
});

test('troca de anexo depois do preparo impede clique', async () => {
  const s = surface();
  try {
    const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
    s.dom.window.document.querySelector('flow-image-ingredient-chip img').src = 'https://flow-content.google/image/00000000-1111-2222-3333-444444444444';
    const result = await s.message({ type: 'AL_VIDEO_SEND', text: TEXT, duration_s: 10, cost_credits: 20, attached: prepared.attached });
    assert.equal(result.ok, false); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});

test('inspeção da edição, anexos, input vídeo e duração não clica nem muda prompt', async () => {
  const s = surface();
  try {
    const prepared = await s.message(packet()); assert.equal(prepared.ok, true, prepared.error);
    let clicks = 0; s.dom.window.document.addEventListener('click', () => clicks++);
    const before = s.dom.window.document.body.innerHTML;
    const inspected = await s.message({ type: 'AL_INSPECT' });
    assert.equal(inspected.ok, true);
    assert.equal(inspected.relatorio.edicao_de_video.seletores, 'não conferidos');
    assert.equal(inspected.relatorio.edicao_de_video.envio_video.length, 1);
    assert.equal(inspected.relatorio.edicao_de_video.anexos.length, 3);
    assert.equal(clicks, 0); assert.equal(s.dom.window.document.body.innerHTML, before); assert.equal(s.generated.length, 0);
  } finally { s.dom.window.close(); }
});
