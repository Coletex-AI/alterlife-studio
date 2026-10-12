// Flow SIMULADO em JSDOM; recortes JSON reais, sem Chromium/CDP, Google ou periféricos.
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('../../frontend/node_modules/jsdom');
const fragments = require('./flow-video-inspection-fragments.json');
const ROOT = path.resolve(__dirname, '../..');
const worker = fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow/background/service-worker.js'), 'utf8');
const captureSource = worker.slice(worker.indexOf('function armarCapturaDeArquivo('), worker.indexOf('function lerEstadoDoEditor('));

const realSettings = fs.readFileSync(path.join(__dirname, 'flow-settings-real-fragment.html'), 'utf8');
function surface({ sourceBytes = Buffer.from('video'), referenceBytes = Buffer.from('image'), refuse = false,
  mutatePrompt = false, consent = 'preferred', rightsOn = ['video', 'image'], acceptGeneration = true,
  durations = [3, 8, 10], modelSelector = true, keepMenus = false, realMenu = false, videoThumbNaoCarrega = false, innerTextNewline = false, videoSrcAtraso = 0, videoComoVideo = false,
  sourceDuration = 10, initialSettings = {}, toggleState = 'checked', closeFallback = false, closeVia = 'trigger',
  // T44: como o Flow real (prints de 11/10/2026): a subida vira uma linha do seletor, girando, com “Incluir no
  // comando” desligado até terminar; o vídeo aparece sem a extensão. `library`: mídias já no projeto do Flow.
  pickerRows = false, uploadMs = { video: 5, image: 5 }, library = [] } = {}) {
  const dom = new JSDOM('<body></body>', { url: 'https://flow.google.com/project/11111111-2222-3333-4444-555555555555', runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const listeners = [], uploads = [], generated = [], rightsClicks = [], optionClicks = [];
  let uploadActive = false, sequence = 0, sourceId, referenceIds = [], consentDismissed = false;
  // Menu/lista reconstruídos dos recortes públicos das inspeções; eventos e menu legado são simulados.
  const config = { model: realMenu ? 'Omni 1.1 Flash' : 'Veo 3.1 Lite',
    resolution: realMenu ? '720p' : '1080p', duration: realMenu ? sourceDuration : 8, count: realMenu ? 1 : 2, ...initialSettings };
  const uuid = () => `aaaaaaaa-bbbb-cccc-dddd-${String(++sequence).padStart(12, '0')}`;
  const rect = () => ({ x: 0, y: 0, left: 0, top: 0, width: 100, height: 50, right: 100, bottom: 50 });
  w.HTMLElement.prototype.getBoundingClientRect = rect;
  w.Element.prototype.scrollIntoView = () => {};
  w.performance.getEntriesByType = () => [];
  class Transfer {
    constructor() { this.files = []; this.data = {}; this.items = { add: file => this.files.push(file) }; }
    setData(type, value) { this.data[type] = value; }
    getData(type) { return this.data[type] || ''; }
  }
  w.DataTransfer = Transfer;
  class TransferEvent extends w.Event {
    constructor(type, opts) { super(type, opts); this.clipboardData = opts.clipboardData; this.dataTransfer = opts.dataTransfer; }
  }
  w.ClipboardEvent = w.DragEvent = TransferEvent;
  Object.defineProperty(w.HTMLInputElement.prototype, 'files', { configurable: true, get() { return this._files || []; }, set(value) { this._files = value; } });
  const loaded = img => { Object.defineProperties(img, { complete: { value: true }, naturalWidth: { value: 720 }, naturalHeight: { value: 1280 } }); };
  function element(record) {
    const el = w.document.createElement(record.tag);
    for (const key of ['aria_label', 'aria_pressed', 'aria_haspopup', 'aria_expanded', 'role', 'type', 'id']) {
      if (record[key] !== undefined) el.setAttribute(key.replaceAll('_', '-'), record[key]);
    }
    if (record.classes) el.className = record.classes;
    if (record.disabled) el.disabled = true;
    if (record.rotulo && !record.aria_label) el.textContent = record.rotulo;
    if (record.icone) { const icon = w.document.createElement('mat-icon'); icon.textContent = record.icone; el.append(icon); }
    return el;
  }
  const button = label => element(fragments.botoes.find(b => b.aria_label === label || b.rotulo === label));
  function chip(id, type) {
    const record = fragments.anexos.find(a => a.tag === `flow-${type}-ingredient-chip`);
    const wrapper = w.document.createElement('flow-ingredient-chip');
    const el = element(record), control = w.document.createElement('button');
    control.className = 'chip-container'; control.setAttribute('aria-label', 'Elemento');
    // T50: no Flow real (22:14) o chip de vídeo traz só <video src=".../video/<id>">, sem <img>.
    const img = w.document.createElement(videoComoVideo && type === 'video' ? 'video' : record.midias[0].tag);
    // T48: no Flow real o id do vídeo pode chegar ao chip depois que ele aparece.
    const src = record.midias[0].src.replace(/[^/]+$/, id);
    if (videoSrcAtraso && type === 'video') setTimeout(() => { img.src = src; }, videoSrcAtraso); else img.src = src;
    img.alt = type === 'video' ? 'Imagem do elemento de vídeo' : 'Imagem do elemento';
    // T45: no Flow real o chip de vídeo traz a <img> com o id, mas a miniatura não carrega (naturalWidth 0).
    if (!(videoThumbNaoCarrega && type === 'video')) loaded(img);
    control.append(img);
    if (realMenu && type === 'video') {
      const icon = w.document.createElement('mat-icon'); icon.textContent = 'videocam'; control.append(icon);
    }
    el.append(control); wrapper.append(el); return wrapper;
  }
  function rights(type, finish) {
    if (!consent || consentDismissed || !rightsOn.includes(type)) return finish();
    const region = element(fragments.consentimento.regiao);
    const dialog = w.document.createElement('flow-upload-consent-dialog');
    const title = w.document.createElement(fragments.consentimento.titulo.tag);
    title.textContent = fragments.consentimento.titulo.texto;
    const actions = w.document.createElement('mat-dialog-actions'), group = w.document.createElement('div');
    dialog.append(title, actions); region.append(dialog);
    for (const record of fragments.consentimento.botoes) {
      if (consent === 'agree' && record.rotulo.includes('não mostrar')) continue;
      const b = element(record); b.textContent = record.rotulo;
      (record.rotulo === 'Cancelar' ? actions : group).append(b);
      b.addEventListener('click', () => {
        rightsClicks.push({ type, text: record.rotulo });
        region.remove();
        if (record.rotulo === 'Cancelar') { uploadActive = false; return; }
        if (record.rotulo.includes('não mostrar')) consentDismissed = true;
        finish();
      });
    }
    actions.append(group); w.document.body.append(region);
  }
  const media = library.map(m => ({ ...m, id: uuid(), ready: true }));
  function attach(id, type) {
    if (type === 'video') { sourceId = id; config.duration = api.sourceDuration; api.refreshSettings(); }
    else referenceIds.push(id);
    const bar = w.document.querySelector('flow-ingredient-bar > div');
    // Primeiras inspeções agrupavam imagens antes; a quarta mostra vídeo primeiro. Exercitar ambos.
    bar.insertBefore(chip(id, type), !realMenu && type === 'image' ? bar.querySelector('flow-video-ingredient-chip')?.parentElement || null : null);
  }
  function rows(pane) {
    const list = pane.querySelector('.rows'), term = pane.querySelector('input').value.toLowerCase();
    list.replaceChildren();
    for (const m of media.filter(x => x.title.toLowerCase().includes(term))) {
      const row = w.document.createElement('button'); row.setAttribute('role', 'option');
      const img = w.document.createElement('img');
      // Linha girando: <img> sem miniatura (complete=true, naturalWidth=0) e o círculo de progresso.
      if (m.ready) { img.src = `https://flow-content.google/${m.type}/${m.id}`; loaded(img); }
      else { const spin = w.document.createElement('mat-progress-spinner'); spin.setAttribute('role', 'progressbar'); row.append(spin); }
      row.append(img, `${m.title} ${m.type === 'video' ? 'Vídeo' : 'Imagem'}`);
      row.addEventListener('click', () => {
        api.rowClicks.push(m.title);
        pane.querySelector('flow-add-menu-detail-pane')?.remove();
        const detail = w.document.createElement('flow-add-menu-detail-pane'), include = w.document.createElement('button');
        include.textContent = 'Incluir no comando'; include.disabled = !m.ready;
        include.addEventListener('click', () => { if (!include.disabled) attach(m.id, m.type); });
        m.refresh = () => { include.disabled = !m.ready; };
        detail.append(include); pane.append(detail);
      });
      list.append(row);
    }
  }
  function picker() {
    if (w.document.querySelector('flow-add-menu-popover-content')) return;
    const pane = w.document.createElement('flow-add-menu-popover-content');
    pane.innerHTML = '<input aria-label="Pesquisar recursos"><button>Enviar mídia</button><div class="rows"></div>';
    pane.querySelector('input').addEventListener('input', () => rows(pane));
    if (pickerRows) rows(pane);
    pane.querySelector('button').addEventListener('click', () => {
      const input = w.document.createElement('input'); input.type = 'file'; input.accept = 'image/*,video/mp4';
      input.addEventListener('change', () => {
        if (uploadActive) throw new Error('Uploads concorrentes!');
        uploadActive = true;
        const file = input.files[0], type = file.type === 'video/mp4' ? 'video' : 'image';
        uploads.push({ name: file.name, count: input.files.length, type });
        rights(type, () => {
          if (!pickerRows) {
            setTimeout(() => { attach(uuid(), type); uploadActive = false; input.remove(); }, 5);
            return;
          }
          const m = { title: type === 'video' ? file.name.replace(/\.mp4$/, '') : file.name, type, id: uuid(), ready: false };
          media.unshift(m);
          const open = w.document.querySelector('flow-add-menu-popover-content');
          if (open) rows(open);
          setTimeout(() => {
            m.ready = true; uploadActive = false; input.remove(); m.refresh?.();
            const now = w.document.querySelector('flow-add-menu-popover-content');
            if (now) { const detail = now.querySelector('flow-add-menu-detail-pane'); rows(now); if (detail) now.append(detail); }
          }, uploadMs[type]);
        });
      });
      input.click(); // A implementação REAL da captura intercepta o input criado só agora; nenhuma janela nativa.
    });
    w.document.body.append(pane);
  }
  const label = el => { const copy = el.cloneNode(true); copy.querySelectorAll('mat-icon').forEach(i => i.remove()); return copy.textContent.trim(); };
  function realMenuContent(overlay, summary) {
    const template = w.document.createElement('template'); template.innerHTML = realSettings;
    const content = template.content.querySelector('#cdk-overlay-1');
    overlay.id = content.id; overlay.append(...content.childNodes);
    const menu = overlay.querySelector('flow-prompt-box-settings');
    menu.querySelector('.duration-info').textContent = `Duração com base no elemento · ${config.duration}s`;
    const values = ['Vídeo', 'Elementos', '9:16', config.resolution, `x${config.count}`];
    [...menu.querySelectorAll('mat-button-toggle-group')].forEach((group, index) => {
      const buttons = [...group.querySelectorAll('button')];
      buttons.forEach(b => b.parentElement.setAttribute('role', 'presentation'));
      const mark = selected => buttons.forEach(b => {
        b.parentElement.classList.toggle('mat-button-toggle-checked', toggleState === 'class' && b === selected);
        if (toggleState === 'pressed') b.setAttribute('aria-pressed', b === selected ? 'true' : 'false');
        if (toggleState === 'checked') b.setAttribute('aria-checked', b === selected ? 'true' : 'false');
        else b.removeAttribute('aria-checked');
      });
      mark(buttons.find(b => label(b) === values[index]));
      buttons.forEach(b => b.addEventListener('click', () => {
        optionClicks.push(label(b)); mark(b);
        if (index === 3) config.resolution = label(b);
        if (index === 4) config.count = Number(label(b).slice(1));
        summary();
      }));
    });
    const family = menu.querySelector('[aria-label="Selecionar família de modelos"]');
    family.querySelector('span').textContent = config.model;
    if (!modelSelector) family.remove();
    family.addEventListener('click', () => {
      api.modelOpens++;
      // Papéis e nomes conferidos na leitura .35; classe selected representa a marca observada, sem HTML bruto.
      const list = w.document.createElement('div'); list.className = 'cdk-overlay-pane';
      list.innerHTML = '<div role="menu"></div>';
      for (const name of ['Omni 1.1 Flash', 'Veo 3.1 - Lite', 'Veo 3.1 - Fast', 'Veo 3.1 - Quality']) {
        const b = w.document.createElement('button'); b.setAttribute('role', 'menuitem'); b.textContent = name;
        b.classList.toggle('selected', name.replace(' - ', ' ') === config.model);
        b.addEventListener('click', () => { optionClicks.push(name); config.model = name.replace(' - ', ' '); family.querySelector('span').textContent = name; list.remove(); });
        list.firstChild.append(b);
      }
      w.document.body.append(list);
    });
    menu.querySelector('a.credit-cost-link').textContent = `${api.cost} créditos`;
    if (api.otherCost) menu.querySelector('flow-credit-cost-label > span').append(` ${api.otherCost} créditos`);
  }
  function settings(trigger) {
    const summary = () => { trigger.textContent = `Vídeo · ${config.resolution} · ${config.duration}s · crop_9_16 · x${config.count}`; };
    api.refreshSettings = summary;
    summary();
    trigger.addEventListener('click', () => {
      api.menuOpens++;
      if (w.document.querySelector('.cdk-overlay-pane')) {
        if (closeFallback && closeVia === 'trigger') {
          api.triggerCloses++;
          w.document.querySelectorAll('.cdk-overlay-pane, .cdk-overlay-backdrop').forEach(el => el.remove());
        }
        return;
      }
      const overlay = w.document.createElement('div'); overlay.className = 'cdk-overlay-pane';
      if (realMenu) {
        realMenuContent(overlay, summary);
        if (closeFallback && closeVia === 'backdrop') {
          const backdrop = w.document.createElement('div'); backdrop.className = 'cdk-overlay-backdrop';
          backdrop.addEventListener('click', () => { api.backdropCloses++; w.document.querySelectorAll('.cdk-overlay-pane, .cdk-overlay-backdrop').forEach(el => el.remove()); });
          w.document.body.append(backdrop);
        }
        w.document.body.append(overlay); return;
      }
      const menu = w.document.createElement('div'); menu.setAttribute('role', 'dialog');
      const group = (labels, selected, changed = () => {}) => {
        const buttons = labels.map(text => { const b = w.document.createElement('button'); b.setAttribute('role', 'radio'); b.textContent = text; b.setAttribute('aria-checked', text === selected ? 'true' : 'false'); menu.append(b); return b; });
        buttons.forEach(b => b.addEventListener('click', () => { optionClicks.push(b.textContent); buttons.forEach(other => other.setAttribute('aria-checked', other === b ? 'true' : 'false')); changed(b.textContent); summary(); }));
      };
      group(['Imagem', 'Vídeo'], 'Vídeo'); group(['Frames', 'Elementos'], 'Elementos'); group(['16:9', '9:16'], '9:16');
      const model = w.document.createElement('button'); model.setAttribute('aria-haspopup', 'listbox'); model.textContent = config.model; if (modelSelector) menu.append(model);
      model.addEventListener('click', () => {
        api.modelOpens++;
        const list = w.document.createElement('div'); list.className = 'cdk-overlay-pane';
        for (const name of ['Omni 1.1 Flash', 'Veo 3.1 Lite']) {
          const option = w.document.createElement('button'); option.setAttribute('role', 'option'); option.setAttribute('aria-selected', name === config.model ? 'true' : 'false'); option.textContent = name;
          option.addEventListener('click', () => { optionClicks.push(name); config.model = name; model.textContent = name; list.remove(); }); list.append(option);
        }
        w.document.body.append(list);
      });
      group(['720p', '1080p'], config.resolution, text => { config.resolution = text; });
      group(durations.map(n => `${n}s`), `${config.duration}s`, text => { config.duration = parseInt(text); });
      group(['x1', 'x2'], `x${config.count}`, text => { config.count = parseInt(text.slice(1)); });
      const quote = w.document.createElement('div'); quote.className = 'cost'; quote.innerHTML = '<span>x2</span>';
      quote.append(`A geração vai usar ${api.cost} créditos.`);
      if (api.otherCost) quote.append(` ${api.otherCost} créditos`);
      menu.append(quote); overlay.append(menu); w.document.body.append(overlay);
    });
  }
  w.document.addEventListener('keydown', e => { if (e.key === 'Escape') {
    api.escapes++;
    if (!keepMenus) w.document.querySelectorAll('.cdk-overlay-pane, flow-add-menu-popover-content').forEach(el => el.remove());
  } });
  function grade() {
    sourceId = undefined; referenceIds = [];
    w.document.body.innerHTML = '<flow-base-prompt-box><div><div><flow-ingredient-bar><div></div></flow-ingredient-bar></div><flow-rich-text-editor><div></div></flow-rich-text-editor><div><flow-add-menu><div></div></flow-add-menu><flow-agent-mode-toggle-chip></flow-agent-mode-toggle-chip><div><flow-generate-icon-button></flow-generate-icon-button></div></div></div></flow-base-prompt-box>';
    const box = w.document.querySelector('flow-base-prompt-box'), ed = element(fragments.campo);
    ed.setAttribute('contenteditable', 'true'); ed.innerHTML = '<p data-placeholder="O que você quer criar?"><br></p>';
    box.querySelector('flow-rich-text-editor > div').append(ed);
    // T46: como o Edge real, o innerText do editor (vazio ou com texto) termina com uma quebra de linha.
    if (innerTextNewline) Object.defineProperty(ed, 'innerText', { configurable: true, get: () => ed.textContent + '\n' });
    box.querySelector('flow-agent-mode-toggle-chip').append(button('Agente'));
    const add = button('Adicionar elementos à caixa de comando'); box.querySelector('flow-add-menu > div').append(add); add.addEventListener('click', picker);
    const trigger = button('Gatilho de configurações'); box.querySelector('flow-generate-icon-button').before(trigger); settings(trigger);
    const submit = button('Iniciar geração'); box.querySelector('flow-generate-icon-button').append(submit);
    ed.addEventListener('paste', e => { e.preventDefault(); ed.textContent = e.clipboardData.getData('text/plain') + (mutatePrompt ? ' changed' : ''); submit.disabled = false; submit.classList.remove('mat-mdc-button-disabled'); });
    for (const result of generated) {
      const tile = w.document.createElement('flow-video-tile');
      if (result.refused) { tile.textContent = 'Recusado por política'; w.document.body.append(tile); continue; }
      const img = w.document.createElement('img'); img.src = result.key; loaded(img); tile.append(img);
      img.addEventListener('click', () => detail(result)); w.document.body.append(tile);
    }
  }
  function detail(result) {
    w.history.pushState({}, '', `/project/11111111-2222-3333-4444-555555555555/edit/${result.id}`);
    w.document.body.innerHTML = '<flow-editor-page><flow-scene-builder></flow-scene-builder><flow-editor-header><button aria-label="Baixar mídia">Baixar mídia</button></flow-editor-header><flow-editor-history-panel><flow-editor-history-step-video><flow-expandable-prompt></flow-expandable-prompt></flow-editor-history-step-video></flow-editor-history-panel></flow-editor-page>';
    const step = w.document.querySelector('flow-editor-history-step-video');
    step.querySelector('flow-expandable-prompt').textContent = result.text;
    const thumb = w.document.createElement('img'); thumb.alt = 'Miniatura do vídeo'; thumb.src = result.key; loaded(thumb); step.append(thumb);
    for (const id of result.ids) { const c = chip(id, id === result.sourceId ? 'video' : 'image'); c.querySelector('img').getBoundingClientRect = () => ({ ...rect(), width: 50 }); step.append(c); }
    const video = w.document.createElement('video'); video.src = result.key; Object.defineProperties(video, { readyState: { value: 2 }, videoWidth: { value: 404 }, videoHeight: { value: 720 } }); w.document.querySelector('flow-editor-page').append(video);
    w.document.querySelector('[aria-label="Baixar mídia"]').addEventListener('click', () => {
      const menu = w.document.createElement('div'); menu.className = 'cdk-overlay-pane'; menu.innerHTML = '<button role="menuitem">720p Tamanho original</button>';
      menu.firstChild.addEventListener('click', () => { api.downloaded = true; }); w.document.body.append(menu);
    });
  }
  w.addEventListener('popstate', grade);
  w.fetch = async url => {
    if (!String(url).startsWith('data:')) throw new Error('A superfície não permite rede.');
    const mime = String(url).includes('video/mp4') ? 'video/mp4' : 'image/png';
    return { blob: async () => new w.Blob([mime === 'video/mp4' ? sourceBytes : referenceBytes], { type: mime }) };
  };
  w.eval(captureSource);
  w.chrome = { runtime: { id: 'fixture', onMessage: { addListener: fn => listeners.push(fn) }, sendMessage: async m => {
    if (m.type === 'AL_ARM_FILE_CAPTURE') return w.armarCapturaDeArquivo(m.ms);
    if (m.type === 'AL_DISARM_FILE_CAPTURE') { w.__alterlifeCaptura?.desarmar(); return { ok: true }; }
    if (m.type === 'AL_TRUSTED_INPUT') {
      if (m.tipo !== 'clique') throw new Error('Envio deve ser clique único.');
      const text = w.document.querySelector('flow-rich-text-editor [contenteditable]').textContent;
      generated.push({ id: uuid(), key: `https://flow-content.google/video/${uuid()}`, text, sourceId, ids: [...referenceIds, sourceId], refused: refuse });
      if (acceptGeneration) grade();
      return { ok: acceptGeneration };
    }
    return { ok: true };
  } } };
  const api = {
    dom, uploads, generated, rightsClicks, optionClicks, sourceDuration, triggerCloses: 0, backdropCloses: 0,
    menuOpens: 0, modelOpens: 0, escapes: 0, downloaded: false, cost: 20, rowClicks: [],
    message: async m => new Promise(resolve => { let handled = false; for (const fn of listeners) {
      const result = fn(m, { id: 'fixture' }, answer => { handled = true; resolve(answer); });
      if (result === true) { handled = true; break; }
    } if (!handled) resolve({ ok: false, error: 'Mensagem sem handler' }); }),
  };
  grade();
  for (const file of ['selectors.js', 'direto.js', 'video-edit.js', 'inspect.js']) w.eval(fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow', file), 'utf8'));
  return api;
}
module.exports = { surface, ROOT };
