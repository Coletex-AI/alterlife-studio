/* Executar na raiz: node extensao/dramatika-tiktok/tests/smoke.cjs
 * F236_PYTHON, F236_BROWSER=edge|chrome, F236_EDGE, F236_CHROME e F236_AGENDA_SRC opcionais.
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
const browserName = process.env.F236_BROWSER || 'edge';
if (!['edge', 'chrome'].includes(browserName)) throw new Error('F236_BROWSER precisa ser edge ou chrome.');
const output = path.join(repo, 'resultados/F2-36/retomada-2', browserName);
const python = process.env.F236_PYTHON || path.join(repo, 'backend/.venv/Scripts/python.exe');
const edge = process.env.F236_EDGE || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const executable = browserName === 'chrome' ? process.env.F236_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe' : edge;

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
  const profile = await mkdtemp(path.join(tmpdir(), `f236-${browserName}-`));
  let context;
  try {
    const info = await Promise.race([ready.promise, delay(30000, undefined, { ref: false }).then(() => { throw new Error(`Servidor não ficou pronto: ${errors}`); })]);
    const origin = `http://127.0.0.1:${info.port}`;
    context = await chromium.launchPersistentContext(profile, { executablePath: executable, headless: true, viewport: { width: 1366, height: 900 },
      acceptDownloads: true, downloadsPath: path.join(profile, 'downloads'),
      ignoreDefaultArgs: ['--disable-extensions'],
      args: [
        ...(browserName === 'chrome' ? ['--enable-unsafe-extension-debugging'] : [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`]),
        '--disable-background-networking', '--no-first-run',
      ],
    });
    let extensionId;
    if (browserName === 'chrome') {
      // Chrome de marca não aceita --load-extension. API CDP oficial, só no perfil temporário do teste.
      const cdp = await context.browser().newBrowserCDPSession();
      ({ id: extensionId } = await cdp.send('Extensions.loadUnpacked', { path: extension }));
      await cdp.detach();
    }
    const blocked = [];
    await context.route('**/*', route => {
      const url = route.request().url();
      if (url.startsWith(origin + '/') || url.startsWith('chrome-extension://') || url.startsWith('blob:') || url.startsWith('data:')) return route.continue();
      blocked.push(url); return route.abort();
    });
    if (!extensionId) {
      const worker = context.serviceWorkers()[0] || await context.waitForEvent('serviceworker');
      extensionId = new URL(worker.url()).hostname;
    }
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
    await panel.setViewportSize({ width: 440, height: 900 });
    assert.equal(await panel.locator('#inspection-guide').isVisible(), true);
    const initialState = await upload.evaluate(() => window.simulated);
    const beforeUpload = await panel.evaluate(id => DTTBridge.page(id, 'inspect'), ids.upload);
    assert.equal(beforeUpload.aiLabelPresent, false); assert.equal(beforeUpload.schedulingPresent, false);
    // Usa o botão real e download real; saveAs é dispensado só no perfil descartável do teste.
    await panel.evaluate(() => {
      window.smokeFilenames = [];
      const realDownload = chrome.downloads.download.bind(chrome.downloads);
      chrome.downloads.download = options => { window.smokeFilenames.push(options.filename); return realDownload({ ...options, saveAs: false }); };
    });
    const firstDownloadEvent = panel.waitForEvent('download');
    await panel.click('#inspect');
    await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Retrato 2 sanitizado baixado'));
    const firstDownload = await firstDownloadEvent;
    assert.equal(await firstDownload.failure(), null);
    assert.deepEqual(await panel.evaluate(() => window.smokeFilenames), ['dramatika-tiktok-inspecao-2.json']);
    assert.deepEqual(JSON.parse(await readFile(await firstDownload.path(), 'utf8')), { ...beforeUpload, number: 2 });
    assert.deepEqual(await upload.evaluate(() => window.simulated), initialState);
    // Pessoa simulada escolhe vídeo; os campos não existiam antes desse upload manual.
    await upload.locator('input[type=file]').setInputFiles({ name: 'episodio-pessoal.mp4', mimeType: 'video/mp4', buffer: Buffer.from('video de inspecao sintetico') });
    await upload.locator('#final').waitFor();
    assert.equal(await upload.locator('#schedule-date').count(), 0);
    assert.equal(await upload.locator('[data-e2e="aigc_container"]').isVisible(), false);
    await upload.click('#expand'); // pessoa simulada abre configurações, extensão não toca em Exibir mais
    await upload.evaluate(() => {
      document.querySelector('[contenteditable]').textContent = 'LEGENDA-PRIVADA';
      document.body.insertAdjacentHTML('beforeend', '<div data-e2e="user-info"><span>Marina Teste</span><span>@marina_teste</span></div><button aria-label="Ajuda pessoa@example.com" data-e2e="item-1234567890123456789">episodio-pessoal.mp4</button>');
    });
    const beforeInspection = await upload.evaluate(() => ({ html: document.body.innerHTML, ...window.simulated }));
    const inspection = await panel.evaluate(id => DTTBridge.page(id, 'inspect'), ids.upload);
    assert.equal(inspection.aiLabelPresent, true); assert.equal(inspection.schedulingPresent, true);
    for (const secret of ['pessoa@example.com', 'LEGENDA-PRIVADA', 'Marina Teste', '@marina_teste', '1234567890123456789', 'episodio-pessoal.mp4']) {
      assert.equal(JSON.stringify(inspection).includes(secret), false);
    }
    assert.equal(inspection.controls.find(c => c.attributes['data-e2e'] === 'edit-cover').attributes['aria-label'], 'Editar capa');
    assert.ok(inspection.sections.some(s => s.text === 'Privacidade'));
    assert.deepEqual(await upload.evaluate(() => ({ html: document.body.innerHTML, ...window.simulated })), beforeInspection);
    const secondDownloadEvent = panel.waitForEvent('download');
    await panel.click('#inspect');
    await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Retrato 3 sanitizado baixado'));
    const secondDownload = await secondDownloadEvent;
    assert.equal(await secondDownload.failure(), null);
    assert.deepEqual(await panel.evaluate(() => window.smokeFilenames), ['dramatika-tiktok-inspecao-2.json', 'dramatika-tiktok-inspecao-3.json']);
    assert.deepEqual(JSON.parse(await readFile(await secondDownload.path(), 'utf8')), { ...inspection, number: 3 });
    // Reabrir painel não reinicia contador e permite outra inspeção da mesma aba/página.
    await panel.reload();
    await panel.locator('#upload-tab option').nth(1).waitFor({ state: 'attached' });
    await panel.selectOption('#upload-tab', String(ids.upload));
    await panel.selectOption('#studio-tab', String(ids.studio));
    await panel.evaluate(() => {
      window.smokeFilenames = [];
      const realDownload = chrome.downloads.download.bind(chrome.downloads);
      chrome.downloads.download = options => { window.smokeFilenames.push(options.filename); return realDownload({ ...options, saveAs: false }); };
    });
    const thirdDownloadEvent = panel.waitForEvent('download');
    await panel.click('#inspect');
    await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Retrato 4 sanitizado baixado'));
    const thirdDownload = await thirdDownloadEvent;
    assert.deepEqual(await panel.evaluate(() => window.smokeFilenames), ['dramatika-tiktok-inspecao-4.json']);
    assert.equal(await thirdDownload.failure(), null);
    assert.deepEqual(JSON.parse(await readFile(await thirdDownload.path(), 'utf8')), { ...inspection, number: 4 });
    await panel.click('#load');
    await panel.locator('#publication option').nth(1).waitFor({ state: 'attached' });
    await panel.selectOption('#publication', info.project_id); await panel.click('#select');
    await panel.waitForFunction(() => !document.getElementById('fill').disabled);
    if (!info.agenda) { await panel.fill('#date', info.date); await panel.fill('#time', '19:00'); }
    else { assert.equal(await panel.locator('#date').inputValue(), info.date); assert.equal(await panel.locator('#date').isDisabled(), true); }
    await panel.selectOption('#upload-mode', 'attach');
    await panel.click('#fill');
    await panel.waitForFunction(() => !document.getElementById('fill').disabled);
    assert.equal(await panel.locator('#confirmation').isHidden(), false, JSON.stringify({
      status: await panel.locator('#status').innerText(),
      editor: await upload.evaluate(() => ({ html: document.getElementById('description').innerHTML, text: document.getElementById('description').innerText, ...window.simulated })),
    }));
    const caption = 'A coroa entregou o disfarce.\n\n#historias #frutas #drama #serie #familia';
    assert.equal(await upload.locator('[contenteditable]').innerText(), caption);
    assert.equal(await upload.evaluate(() => window.simulated.acceptedCaption), caption);
    assert.ok(await upload.evaluate(() => window.simulated.nativeEditorInputs > 0));
    assert.equal(await upload.evaluate(() => window.simulated.suggestionClicks), 0);
    assert.equal(await upload.locator('#ai').isChecked(), true);
    assert.equal(await upload.locator('#schedule').isChecked(), true);
    assert.equal(await upload.locator('#now').isChecked(), false);
    const [year, month, day] = info.date.split('-');
    assert.equal(await upload.locator('#schedule-date').inputValue(), `${day}/${month}/${year}`);
    assert.equal(await upload.locator('#schedule-time').inputValue(), '19:00');
    const file = await upload.evaluate(() => {
      const f = document.querySelector('input[type=file]').files[0]; return { name: f.name, size: f.size, type: f.type };
    });
    assert.equal(file.type, 'video/mp4'); assert.ok(file.size > 0);
    const publication = await studio.evaluate(async id => (await fetch(`/api/projects/${id}/publicacao`)).json(), info.project_id);
    assert.equal(file.name, publication.file.path.split(/[\\/]/).pop());
    assert.equal(await panel.locator('#status').innerText().then(text => text.includes('nome, bytes e SHA-256 conferidos')), true);
    assert.equal(await upload.evaluate(() => window.simulated.publicationClicks), 0);
    assert.equal(await panel.locator('#scheduled').isDisabled(), true);
    // Alteração externa é detectada pela conferência, sem publicação; restaurar manualmente e conferir de novo.
    await upload.locator('#schedule-time').fill('18:59'); await panel.click('#verify');
    await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Conferência falhou: time'));
    assert.equal(await panel.locator('#confirmation').isHidden(), true);
    await upload.locator('#schedule-time').fill('19:00'); await panel.click('#verify');
    await panel.waitForFunction(() => !document.getElementById('confirmation').hidden);
    // Pós-upload real não expôs input: simula seu desaparecimento e troca para EN.
    // Não há byte/hash remoto disponível; conferir manual exige declaração humana e nome/status.
    let manualEvidence = null;
    if (!info.agenda) {
      await upload.evaluate(() => { document.querySelector('input[type=file]').remove(); window.simulatedLanguage('en'); document.getElementById('schedule-date').value = ''; });
      const beforeRefusal = await upload.evaluate(() => ({ html: document.body.innerHTML, ...window.simulated }));
      await panel.click('#fill');
      await panel.waitForFunction(() => document.getElementById('status').textContent.includes('Sem input disponível'));
      assert.deepEqual(await upload.evaluate(() => ({ html: document.body.innerHTML, ...window.simulated })), beforeRefusal);
      await panel.selectOption('#upload-mode', 'manual'); await panel.click('#fill');
      await panel.waitForFunction(() => document.getElementById('status').textContent.includes('confirme nome/tamanho'));
      assert.deepEqual(await upload.evaluate(() => ({ html: document.body.innerHTML, ...window.simulated })), beforeRefusal);
      await panel.check('#manual-file-confirm'); await panel.click('#fill');
      await panel.waitForFunction(() => !document.getElementById('fill').disabled);
      assert.equal(await panel.locator('#confirmation').isHidden(), false, JSON.stringify({
        status: await panel.locator('#status').innerText(),
        editor: await upload.evaluate(() => ({ html: document.getElementById('description').innerHTML, text: document.getElementById('description').innerText, ...window.simulated })),
      }));
      assert.equal(await upload.locator('#schedule-date').inputValue(), `${month}/${day}/${year}`);
      assert.equal(await upload.evaluate(() => window.simulated.acceptedCaption), caption);
      assert.equal(await upload.evaluate(() => window.simulated.suggestionClicks), 0);
      assert.ok((await panel.locator('#status').innerText()).includes('confirmados por você, não pelo site'));
      await panel.click('#verify');
      await panel.waitForFunction(() => !document.getElementById('confirmation').hidden);
      manualEvidence = { language: 'EN', inputAbsent: true, confirmationRequired: true, nameAndUploadedRecognized: true, sizeAndHashRemoteNotClaimed: true };
    }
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
      browserName, beforeUploadFieldsAbsent: true, interfaceTextPreserved: true, numberedDownloads: [2, 3, 4], sequenceSurvivesPanelReload: true,
      agenda: info.agenda, inspectionReadOnly: true, privateValuesOmitted: true, actualDownload: true,
      selectorVersion: inspection.selectorVersion, fieldsVerified: true, file, manualEvidence,
      nativeEditorAcceptedCaption: await upload.evaluate(() => window.simulated.acceptedCaption),
      nativeEditorInputs: await upload.evaluate(() => window.simulated.nativeEditorInputs),
      suggestionClicks: await upload.evaluate(() => window.simulated.suggestionClicks),
      delayedScheduleFields: true, publicationClicksByExtension: 0,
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
