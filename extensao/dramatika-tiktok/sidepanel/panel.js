(() => {
  const B = globalThis.DTTBridge;
  const $ = id => document.getElementById(id);
  const state = { queue: [], agenda: false, publication: null, prepared: null, verified: null };
  const apiPath = p => `/api/projects/${encodeURIComponent(p)}/publicacao`;
  const tab = id => { const n = Number($(id).value); if (!n) throw new Error('Escolha uma aba.'); return n; };
  const studio = request => B.studio(tab('studio-tab'), request);
  function clearVerification() {
    state.verified = null;
    $('confirmation').hidden = true;
    $('human-click').checked = false;
    $('scheduled').disabled = true;
    $('verify').disabled = !state.prepared;
  }
  function clearSelection() {
    state.publication = state.prepared = null;
    $('fill').disabled = true;
    $('preview').textContent = '';
    clearVerification();
  }
  async function refresh() {
    clearSelection();
    for (const id of ['upload-tab', 'studio-tab']) $(id).replaceChildren(new Option('Escolha…', ''));
    for (const t of await chrome.tabs.query({})) {
      if (B.upload(t.url)) $('upload-tab').add(new Option(`Envio · aba ${t.id}`, t.id));
      else if (B.local(t.url)) $('studio-tab').add(new Option(`${new URL(t.url).origin} · aba ${t.id}`, t.id));
    }
  }
  async function load() {
    clearSelection();
    state.queue = (await studio({ path: '/api/publicacao' })).series.flatMap(s => s.episodes);
    try { await studio({ path: '/api/publicacao/agenda' }); state.agenda = true; }
    catch (e) { if (e.status !== 404) throw e; state.agenda = false; }
    $('agenda-info').textContent = state.agenda ? 'Agenda disponível. Vagas planejadas usam data/hora da agenda.' :
      'Agenda ainda não instalada. Digite data/hora; não há vaga para marcar agendada neste backend.';
    $('publication').replaceChildren(new Option('Escolha…', ''));
    for (const p of state.queue) $('publication').add(new Option(
      `${p.draft.series} · ep. ${p.draft.episode} · ${p.status}${p.slot ? ` · ${p.slot.state} ${p.slot.planned_date} ${p.slot.planned_time}` : ''}`, p.project_id));
  }
  async function select() {
    clearSelection();
    const id = $('publication').value;
    if (!id) throw new Error('Escolha uma ficha/vaga.');
    const p = await studio({ path: apiPath(id) });
    if (p.status !== 'pronto_para_postar' || !p.file?.available || !p.file.sha256) throw new Error('Ficha sem arquivo pronto/conferido. Revise no Estúdio.');
    if (p.slot?.state === 'agendado') throw new Error('Vaga já agendada. Não anexar de novo.');
    let caption = p.draft.caption, tags = p.draft.tags;
    if (state.agenda && p.slot?.state === 'planejado') {
      const fill = await studio({ path: `${apiPath(id)}/vaga/tiktok-studio` });
      if (fill.slot_revision !== p.slot.revision || fill.file.sha256 !== p.file.sha256) throw new Error('Ficha/vaga mudou. Releia.');
      caption = fill.caption; tags = fill.tags;
      $('date').value = p.slot.planned_date; $('time').value = p.slot.planned_time;
      $('date').disabled = $('time').disabled = true;
    } else {
      $('date').disabled = $('time').disabled = false;
      $('date').value = ''; $('time').value = p.draft.suggested_time;
    }
    state.publication = p;
    state.prepared = { project_id: id, revision: p.revision, status: p.status, file: p.file, caption, tags };
    $('preview').textContent = `${caption}\n\n${tags.join(' ')}\n\nArquivo: ${p.file.path}\nSHA-256: ${p.file.sha256}`;
    $('fill').disabled = false;
  }
  async function unchanged() {
    const p = await studio({ path: apiPath(state.prepared.project_id) });
    if (p.revision !== state.prepared.revision || p.status !== 'pronto_para_postar' ||
        p.file?.sha256 !== state.prepared.file.sha256 || !p.file?.available ||
        (p.slot?.revision || 0) !== (state.publication.slot?.revision || 0)) {
      clearVerification(); throw new Error('Ficha/vaga mudou. Escolha de novo antes de prosseguir.');
    }
    return p;
  }
  async function prepare() {
    clearVerification();
    if (!state.prepared) throw new Error('Escolha a ficha.');
    await unchanged();
    const data = { ...state.prepared, date: $('date').value, time: $('time').value,
      uploadMode: $('upload-mode').value, manualFileConfirmed: $('manual-file-confirm').checked };
    if (!data.date || !data.time) throw new Error('Informe data/hora em Brasília.');
    const file = await studio({ path: `${apiPath(data.project_id)}/arquivo?expected_revision=${data.revision}`, binary: true });
    const result = await B.page(tab('upload-tab'), 'fill', data, file);
    state.prepared = { ...state.prepared, fileMeta: result.expectedFile };
    state.verified = { data, studioTab: tab('studio-tab'), uploadTab: tab('upload-tab') };
    $('verify').disabled = false;
    $('confirmation').hidden = false;
    $('status').textContent = `${result.expectedFile.name} · ${result.expectedFile.size} bytes. ${result.message}${result.finalEnabled ? '' : ' Botão ainda indisponível: aguarde o processamento e confira novamente.'}${state.agenda ? '' : ' Sem agenda instalada: registre o agendamento no Estúdio após a integração.'}`;
  }
  async function verify() {
    clearVerification();
    if (!state.prepared) throw new Error('Escolha e preencha primeiro.');
    await unchanged();
    const data = { ...state.prepared, date: $('date').value, time: $('time').value,
      uploadMode: $('upload-mode').value, manualFileConfirmed: $('manual-file-confirm').checked };
    const result = await B.page(tab('upload-tab'), 'verify', data);
    state.verified = { data, studioTab: tab('studio-tab'), uploadTab: tab('upload-tab') };
    $('confirmation').hidden = false;
    $('status').textContent = result.message;
  }
  async function scheduled() {
    if (!state.agenda || !state.verified || !$('human-click').checked) throw new Error('Confirmação humana e agenda são obrigatórias.');
    await unchanged();
    const v = state.verified;
    if (!v || v.studioTab !== tab('studio-tab') || v.uploadTab !== tab('upload-tab') ||
        v.data.date !== $('date').value || v.data.time !== $('time').value) throw new Error('Seleção mudou; confira novamente.');
    const path = `${apiPath(v.data.project_id)}/vaga`;
    let slot = state.publication.slot;
    if (!slot || slot.state === 'cancelado') slot = await studio({ path, method: 'PUT', body: {
      expected_revision: slot?.revision || 0, planned_date: v.data.date, planned_time: v.data.time,
    } });
    await studio({ path: `${path}/agendado`, method: 'POST', body: { expected_revision: slot.revision } });
    clearSelection();
    $('status').textContent = 'Vaga marcada agendado pela pessoa no Estúdio. Não marcada postado; nada enviado pela extensão.';
  }
  let busy = false;
  function action(id, fn) {
    $(id).addEventListener('click', async () => {
      if (busy) return;
      busy = true;
      const controls = [...document.querySelectorAll('button, input, select')];
      const disabled = controls.map(el => el.disabled);
      controls.forEach(el => { el.disabled = true; });
      try { await fn(); }
      catch (e) { $('status').textContent = e.message; }
      finally {
        controls.forEach((el, i) => { el.disabled = disabled[i]; });
        const planned = state.publication?.slot?.state === 'planejado';
        $('date').disabled = $('time').disabled = planned;
        $('scheduled').disabled = !state.agenda || !state.verified || !$('human-click').checked;
        $('fill').disabled = !state.prepared; $('verify').disabled = !state.prepared;
        busy = false;
      }
    });
  }
  action('refresh', refresh); action('load', load); action('select', select);
  action('inspect', async () => {
    const report = await B.page(tab('upload-tab'), 'inspect');
    const saved = await chrome.storage.local.get('inspectionSequence');
    // A inspeção real 1 já foi entregue; contador persiste só o número, nunca o retrato.
    const number = Math.max(1, Number.isSafeInteger(saved.inspectionSequence) ? saved.inspectionSequence : 1) + 1;
    await chrome.storage.local.set({ inspectionSequence: number });
    await B.download({ ...report, number }, `dramatika-tiktok-inspecao-${number}.json`);
    $('status').textContent = `Retrato ${number} sanitizado baixado. Envie o JSON ao Claude; nenhum campo alterado. Abra Exibir mais para IA e escolha o radio Programar para expor data/hora antes de repetir; não clique em Publicar/Programar-confirmar.`;
  });
  action('fill', prepare); action('verify', verify); action('scheduled', scheduled);
  action('not-scheduled', () => { clearVerification(); $('status').textContent = 'Não registrado. Nenhuma vaga marcada agendada.'; });
  for (const id of ['upload-tab', 'studio-tab', 'publication']) $(id).addEventListener('change', clearSelection);
  for (const id of ['date', 'time']) $(id).addEventListener('input', clearVerification);
  for (const id of ['upload-mode', 'manual-file-confirm']) $(id).addEventListener('change', clearVerification);
  $('human-click').addEventListener('change', () => { $('scheduled').disabled = !state.agenda || !state.verified || !$('human-click').checked; });
  refresh().catch(e => { $('status').textContent = e.message; });
})();
