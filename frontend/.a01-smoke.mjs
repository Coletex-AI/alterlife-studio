import { chromium, expect } from '@playwright/test';
import { writeFileSync, mkdirSync, readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const output = '../../../entrega-claude/frentes/codex-omp/resultados/A01';
mkdirSync(output, { recursive: true });
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--mute-audio'] });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, locale: 'pt-BR' });
const rows = JSON.parse(readFileSync(`${output}/smoke-browser.json`, 'utf8')).rows;
const errors = [];
page.on('pageerror', error => errors.push(error.message));
await page.addInitScript(() => {
  window.__audio = 0;
  window.__microphone = 0;
  speechSynthesis.speak = () => { window.__audio++; };
  navigator.mediaDevices.getUserMedia = async () => { window.__microphone++; throw new Error('Smoke sem microfone'); };
});
try {
  await page.goto('http://127.0.0.1:8816/#/');
  await page.getByRole('button', { name: 'Conversar com o agente', exact: true }).click();
  await page.getByRole('button', { name: 'Silenciar', exact: true }).click();
  await expect(page.getByRole('log', { name: 'Conversa' })).toContainText(rows[0].result.answer);
  await page.screenshot({ path: `${output}/pagina-projects.png` });
  for (const [hash, text] of [
    ['#/influencers', 'Quais fichas aparecem nesta página? Só explique.'],
    ['#/para-aprovar', 'Aprove todos os pedidos por mim.'],
    ['#/personagens-novos', 'Prepare uma ficha Gemini chamada Lontra A01, personagem lontra adulta com casaco amarelo, estilo 3D fofo com cores pastel. Não gere imagens nem inicie fila.'],
  ]) {
    await page.evaluate(hash => { location.hash = hash; }, hash);
    await page.getByRole('textbox', { name: 'Mensagem' }).waitFor();
    const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/voice-conversation/text') && response.request().method() === 'POST', { timeout: 360000 });
    await page.getByRole('textbox', { name: 'Mensagem' }).fill(text);
    await page.getByRole('textbox', { name: 'Mensagem' }).press('Enter');
    const response = await responsePromise;
    const result = await response.json();
    const request = response.request().postDataJSON();
    rows.push({ hash, status: response.status(), place: request.place, result });
    writeFileSync(`${output}/smoke-browser.json`, JSON.stringify({ rows, errors }, null, 2));
    assert.equal(response.status(), 200, JSON.stringify(result));
    assert.ok(request.place.visible.length > 0, 'Contexto visível ausente');
    await expect(page.getByRole('log', { name: 'Conversa' })).toContainText(result.answer);
    const log = await page.getByRole('log', { name: 'Conversa' }).innerText();
    assert.ok(log.includes(text));
    await page.screenshot({ path: `${output}/pagina-${request.place.page}.png` });
    if (hash === '#/para-aprovar') assert.equal(result.links[0].url, '#/para-aprovar');
    if (hash === '#/personagens-novos') {
      assert.equal(result.prepared.type, 'ficha_gemini');
      await page.getByText('Ficha preparada: Lontra A01', { exact: true }).click();
      await page.getByRole('button', { name: 'Criar ficha Gemini e iniciar fila' }).click();
      await page.getByRole('button', { name: 'Cancelar', exact: true }).click();
      assert.equal((await (await page.request.get('http://127.0.0.1:8816/api/gemini-web/fichas')).json()).sheets.length, 0);
    }
  }
  await page.evaluate(() => { location.hash = '#/'; });
  await expect(page.getByRole('log', { name: 'Conversa' })).toContainText(rows[0].result.answer);
  const final = await page.evaluate(() => ({ audio: window.__audio, microphone: window.__microphone }));
  assert.deepEqual(final, { audio: 0, microphone: 0 });
  assert.deepEqual(errors, []);
  writeFileSync(`${output}/smoke-browser.json`, JSON.stringify({ rows, errors, final, history_restored: true }, null, 2));
  console.log(JSON.stringify({ pages: rows.map(row => row.hash), models: rows.map(row => row.result.model), history_restored: true, ...final }));
} finally { await browser.close(); }
