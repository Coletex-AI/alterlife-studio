import { chromium } from '@playwright/test';
import assert from 'node:assert/strict';
const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--mute-audio'] });
try {
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
  await page.goto('http://127.0.0.1:8816/#/');
  await page.getByRole('button', { name: 'Conversar com o agente', exact: true }).click();
  const box = await page.getByRole('textbox', { name: 'Mensagem' }).boundingBox();
  const hold = await page.getByRole('button', { name: 'Segurar para falar' }).boundingBox();
  console.log(JSON.stringify({ box, hold }));
  assert.ok(box.y + box.height <= 768);
  assert.ok(hold.y + hold.height <= 768);
  await page.screenshot({ path: '../../../entrega-claude/frentes/codex-omp/resultados/A01/desktop-1366x768.png' });
} finally { await browser.close(); }
