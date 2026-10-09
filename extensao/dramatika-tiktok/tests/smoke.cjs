/* Executar na raiz: node extensao/dramatika-tiktok/tests/smoke.cjs
 * F236_PYTHON, F236_EDGE e F236_AGENDA_SRC opcionais. Tudo em perfil/banco temporário.
 */
const { chromium } = require('../../../frontend/node_modules/playwright');
const { spawn } = require('node:child_process');
const { createInterface } = require('node:readline');
const { once } = require('node:events');
const { mkdtemp, rm, mkdir, writeFile, readFile } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { setTimeout: delay } = require('node:timers/promises');
const repo = path.resolve(__dirname, '../../..');
const extension = path.resolve(__dirname, '..');
const output = path.join(repo, 'resultados/F2-36');
const python = process.env.F236_PYTHON || path.join(repo, 'backend/.venv/Scripts/python.exe');
const edge = process.env.F236_EDGE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';

async function run() {
  const args = ['-B', path.join(__dirname, 'smoke_server.py')];
  if (process.env.F236_AGENDA_SRC) args.push('--agenda-src', process.env.F236_AGENDA_SRC);
  const server = spawn(python, args, { cwd: repo, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }, stdio: ['pipe', 'pipe', 'pipe'] });
  let errors = '';
  server.stderr.on('data', chunk => { errors += chunk; });
  const lines = createInterface({ input: server.stdout });
  const ready = Promise.withResolvers();
  lines.once('line', line => { try { ready.resolve(JSON.parse(line)); } catch (e) { ready.reject(e); } });
  server.once('exit', code => { if (code !== 0) ready.reject(new Error(`Servidor encerrou ${code}: ${errors}`)); });
  server.once('error', ready.reject);
  const profile = await mkdtemp(path.join(tmpdir(), 'f236-edge-'));
  let context;
  try {
    const info = await Promise.race([ready.promise, delay(30000, undefined, { ref: false }).then(() => { throw new Error(`Servidor não ficou pronto: ${errors}`); })]);
    const origin = `http://127.0.0.1:${info.port}`;
    context = await chromium.launchPersistentContext(profile, { executablePath: edge, headless: true, viewport: { width: 1366, height: 900 },
      acceptDownloads: true, downloadsPath: path.join(profile, 'downloads'),
      args: [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`, '--disable-background-networking', '--no-first-run'],
    });
    const blocked = [];
    await context.route('**/*', route => {
      const url = route.request().url();
      if (url.startsWith(origin + '/') || url.startsWith('chrome-extension://') || url.startsWith('blob:') || url.startsWith('data:')) return route.continue();
      blocked.push(url); return route.abort();
    });
    const worker = context.serviceWorkers()[0] || await context.waitForEvent('serviceworker');
    const extensionId = new URL(worker.url()).hostname;
    const studio = await context.newPage(); await studio.goto(origin + '/studio-smoke');
    const upload = await context.newPage(); await upload.goto(origin + '/tiktok-simulado.html');
    const panel = await context.newPage(); await panel.goto(`chrome-extension://${extensionId}/sidepanel/panel.html`);
    const failures = [];
    panel.on('pageerror', e => failures.push(e.message));
    await panel.locator('#upload-tab option').nth(1).waitFor({ state: 'attached' });
    const ids = await panel.evaluate(async () => {
      const tabs = await chrome.tabs.query({});
      return { upload: tabs.find(t => t.url?.endsWith('/tiktok-simulado.html')).id,
        studio: tabs.find(t => t.url?.endsWith('/studio-smoke')).id };
    });
    await panel.selectOption('#upload-tab', String(ids.upload));
    await panel.selectOption('#studio-tab', String(ids.studio));
    // Valores privados deliberados; inspeção deve omiti-los e não alterar nenhum controle.
    await upload.evaluate(() => {
      document.querySelector('[contenteditable]').textContent = 'LEGENDA-PRIVADA';
      document.body.insertAdjacentHTML('beforeend', '<label>E-mail pessoal<input type="email" value="pessoa@example.com"></label>');
    });
    const inspection = await panel.evaluate(id => DTTBridge.page(id, 'inspect'), ids.upload);
    assert.equal(inspection.aiLabelPresent, true); assert.equal(inspection.schedulingPresent, true);
    assert.equal(JSON.stringify(inspection).includes('pessoa@example.com'), false);
    assert.equal(JSON.stringify(inspection).includes('LEGENDA-PRIVADA'), false);
    assert.deepEqual(await upload.evaluate(() => window.simulated), { publicationClicks: 0, fieldEvents: 0 });
    // Usa o botão real do painel e a API de downloads da extensão; dispensa diálogo apenas no teste.
    await panel.evaluate(() => {
      const realDownload = chrome.downloads.download.bind(chrome.downloads);
      chrome.downloads.download = options => realDownload({ ...options, saveAs: false });
    });
    const downloadEvent = panel.waitForEvent('download');
    await panel.click('#inspect');
    await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Retrato sanitizado baixado'));
    const downloaded = await downloadEvent;
    assert.equal(await downloaded.failure(), null);
    const downloadedContent = JSON.parse(await readFile(await downloaded.path(), 'utf8'));
    assert.deepEqual(downloadedContent, inspection);
    await panel.click('#load');
    await panel.locator('#publication option').nth(1).waitFor({ state: 'attached' });
    await panel.selectOption('#publication', info.project_id); await panel.click('#select');
    await panel.waitForFunction(() => !document.getElementById('fill').disabled);
    if (!info.agenda) { await panel.fill('#date', info.date); await panel.fill('#time', '19:00'); }
    else { assert.equal(await panel.locator('#date').inputValue(), info.date); assert.equal(await panel.locator('#date').isDisabled(), true); }
    await panel.click('#fill');
    await panel.waitForFunction(() => !document.getElementById('confirmation').hidden);
    assert.equal(await upload.locator('[contenteditable]').textContent(), 'A coroa entregou o disfarce.\n\n#historias #frutas #drama #serie #familia');
    assert.equal(await upload.locator('input[type=checkbox]').isChecked(), true);
    assert.equal(await upload.locator('input[type=radio]').isChecked(), true);
    assert.equal(await upload.locator('input[type=date]').inputValue(), info.date);
    assert.equal(await upload.locator('input[type=time]').inputValue(), '19:00');
    const file = await upload.evaluate(() => {
      const f = document.querySelector('input[type=file]').files[0]; return { name: f.name, size: f.size, type: f.type };
    });
    assert.equal(file.type, 'video/mp4'); assert.ok(file.size > 0);
    assert.equal(await upload.evaluate(() => window.simulated.publicationClicks), 0);
    assert.equal(await panel.locator('#scheduled').isDisabled(), true);
    // Alteração externa é detectada pela conferência, sem publicação; restaurar manualmente e conferir de novo.
    await upload.locator('input[type=time]').fill('18:59'); await panel.click('#verify');
    await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Conferência falhou: time'));
    assert.equal(await panel.locator('#confirmation').isHidden(), true);
    await upload.locator('input[type=time]').fill('19:00'); await panel.click('#verify');
    await panel.waitForFunction(() => !document.getElementById('confirmation').hidden);
    await mkdir(output, { recursive: true });
    const suffix = info.agenda ? 'agenda' : 'sem-agenda';
    await upload.screenshot({ path: path.join(output, `preenchido-${suffix}.png`), fullPage: true });
    await panel.setViewportSize({ width: 440, height: 900 }); // largura de painel desktop, não layout móvel
    assert.equal(await panel.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    await panel.screenshot({ path: path.join(output, `painel-${suffix}.png`), fullPage: true });
    let slot = null;
    if (info.agenda) {
      // Único clique final: ator humano simulado pelo teste, nunca pelo código da extensão.
      await upload.click('#final'); await panel.check('#human-click'); await panel.click('#scheduled');
      await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Vaga marcada agendado pela pessoa'));
      const p = await studio.evaluate(async id => (await fetch(`/api/projects/${id}/publicacao`)).json(), info.project_id);
      assert.equal(p.slot.state, 'agendado'); assert.equal(p.slot.scheduled_by, 'Pessoa smoke'); assert.equal(p.status, 'pronto_para_postar');
      slot = { state: p.slot.state, scheduled_by: p.slot.scheduled_by, publication_status: p.status };
      // Vaga já agendada não pode ser reenviada.
      await panel.click('#load'); await panel.selectOption('#publication', info.project_id); await panel.click('#select');
      await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Vaga já agendada'));
      assert.equal(await panel.locator('#fill').isDisabled(), true);
      // Ficha sem vaga: horário digitado, cria vaga só depois da confirmação explícita da pessoa.
      await panel.selectOption('#publication', info.second_project_id); await panel.click('#select');
      await panel.waitForFunction(() => !document.getElementById('fill').disabled);
      const secondDate = new Date(`${info.date}T12:00:00Z`);
      secondDate.setUTCDate(secondDate.getUTCDate() + 1);
      await panel.fill('#date', secondDate.toISOString().slice(0, 10)); await panel.fill('#time', '20:00'); await panel.click('#fill');
      await panel.waitForFunction(() => !document.getElementById('confirmation').hidden);
      const before = await studio.evaluate(async id => (await fetch(`/api/projects/${id}/publicacao`)).json(), info.second_project_id);
      assert.equal(before.slot, null);
      await panel.click('#not-scheduled');
      const declined = await studio.evaluate(async id => (await fetch(`/api/projects/${id}/publicacao`)).json(), info.second_project_id);
      assert.equal(declined.slot, null);
      await panel.click('#verify'); await panel.waitForFunction(() => !document.getElementById('confirmation').hidden);
      await upload.click('#final'); await panel.check('#human-click'); await panel.click('#scheduled');
      await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Vaga marcada agendado pela pessoa'));
      const second = await studio.evaluate(async id => (await fetch(`/api/projects/${id}/publicacao`)).json(), info.second_project_id);
      assert.equal(second.slot.state, 'agendado'); assert.equal(second.slot.planned_time, '20:00');
    } else {
      await panel.check('#human-click'); assert.equal(await panel.locator('#scheduled').isDisabled(), true);
    }
    assert.deepEqual(failures, []);
    assert.deepEqual(blocked, []);
    const evidence = { browser: await context.browser().version(), extensionLoaded: extensionId, port: info.port,
      agenda: info.agenda, inspectionReadOnly: true, privateValuesOmitted: true, actualDownload: true,
      fieldsVerified: true, file, publicationClicksByExtension: 0,
      humanClicksSimulatedByTest: await upload.evaluate(() => window.simulated.publicationClicks),
      changedTimeRejected: true, slot, pageErrors: failures, blockedNetworkRequests: blocked };
    await writeFile(path.join(output, `smoke-${suffix}.json`), JSON.stringify(evidence, null, 2));
    await writeFile(path.join(output, `inspecao-${suffix}.json`), JSON.stringify(inspection, null, 2));
    console.log(JSON.stringify(evidence, null, 2));
  } finally {
    if (context) await context.close();
    server.stdin.end('stop\n');
    if (server.exitCode === null) await Promise.race([once(server, 'exit'), delay(10000, undefined, { ref: false }).then(() => { server.kill(); })]);
    lines.close();
    await rm(profile, { recursive: true, force: true });
  }
}
run().catch(e => { console.error(e); process.exitCode = 1; });
