// Flow SIMULADO em JSDOM; sem Chromium/CDP, rede Google ou periféricos do usuário.
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('../../frontend/node_modules/jsdom');
const ROOT = path.resolve(__dirname, '../..');

function surface({ sourceBytes = Buffer.from('video'), referenceBytes = Buffer.from('image'), refuse = false, mutatePrompt = false } = {}) {
  const dom = new JSDOM('<body></body>', { url: 'https://flow.google.com/project/11111111-2222-3333-4444-555555555555', runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  const listeners = [], uploads = [], generated = [];
  let uploadActive = false, current, sequence = 0, sourceId, referenceIds = [];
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
  const chip = (id, type) => {
    const el = w.document.createElement(type === 'video' ? 'flow-video-ingredient-chip' : 'flow-image-ingredient-chip');
    const img = w.document.createElement('img'); img.src = `https://flow-content.google/${type}/${id}`; loaded(img); el.append(img); return el;
  };
  function imageInput(box) {
    const input = w.document.createElement('input'); input.type = 'file'; input.accept = 'image/*'; box.append(input);
    input.addEventListener('change', () => {
      if (uploadActive) throw new Error('Uploads concorrentes!');
      uploadActive = true;
      const file = input.files[0]; uploads.push({ name: file.name, count: input.files.length });
      setTimeout(() => { const id = uuid(); referenceIds.push(id); box.append(chip(id, 'image')); uploadActive = false; }, 5);
    });
  }
  function settings(box) {
    const trigger = w.document.createElement('button'); trigger.setAttribute('aria-label', 'Gatilho de configurações'); box.append(trigger);
    trigger.addEventListener('click', () => {
      if (w.document.querySelector('.cdk-overlay-pane')) return;
      const overlay = w.document.createElement('div'); overlay.className = 'cdk-overlay-pane';
      const menu = w.document.createElement('div'); menu.setAttribute('role', 'dialog');
      for (const group of [['Omni 1.1 Flash', 'Veo 3.1 Lite'], ['720p', '1080p'], [`${current.duration_s} s`, '8 s'], ['×1', '×2']]) {
        const buttons = group.map((text, i) => { const b = w.document.createElement('button'); b.textContent = text; b.setAttribute('aria-selected', i === 1 ? 'true' : 'false'); menu.append(b); return b; });
        buttons.forEach(b => b.addEventListener('click', () => buttons.forEach(other => other.setAttribute('aria-selected', other === b ? 'true' : 'false'))));
      }
      menu.append('20 créditos'); overlay.append(menu); w.document.body.append(overlay);
    });
  }
  w.document.addEventListener('keydown', e => { if (e.key === 'Escape') w.document.querySelector('.cdk-overlay-pane')?.remove(); });
  function editorForSource() {
    const box = w.document.createElement('flow-edit-video-prompt-box');
    box.append(chip(sourceId, 'video'));
    const ed = w.document.createElement('div'); ed.setAttribute('contenteditable', 'true'); ed.setAttribute('aria-label', 'Describe how to edit this video…'); box.append(ed);
    ed.addEventListener('paste', e => { e.preventDefault(); ed.textContent = e.clipboardData.getData('text/plain') + (mutatePrompt ? ' changed' : ''); });
    imageInput(box); settings(box);
    const submit = w.document.createElement('flow-generate-icon-button'); submit.innerHTML = '<button aria-label="Iniciar geração"></button>'; box.append(submit);
    w.document.body.append(box);
  }
  function grade() {
    w.document.body.innerHTML = '<flow-base-prompt-box><flow-rich-text-editor><div contenteditable="true"></div></flow-rich-text-editor></flow-base-prompt-box>';
    const input = w.document.createElement('input'); input.type = 'file'; input.accept = 'video/mp4'; w.document.body.append(input);
    input.addEventListener('change', () => {
      if (uploadActive) throw new Error('Uploads concorrentes!');
      sourceId = uuid(); referenceIds = []; uploads.push({ name: input.files[0].name, count: input.files.length });
      editorForSource();
    });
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
    for (const id of result.ids) { const img = w.document.createElement('img'); img.src = `https://flow-content.google/image/${id}`; img.getBoundingClientRect = () => ({ ...rect(), width: 50 }); loaded(img); step.append(img); }
    const video = w.document.createElement('video'); video.src = result.key; Object.defineProperties(video, { readyState: { value: 2 }, videoWidth: { value: 404 }, videoHeight: { value: 720 } }); w.document.querySelector('flow-editor-page').append(video);
    w.document.querySelector('[aria-label="Baixar mídia"]').addEventListener('click', () => {
      const menu = w.document.createElement('div'); menu.className = 'cdk-overlay-pane'; menu.innerHTML = '<button role="menuitem">720p Tamanho original</button>';
      menu.firstChild.addEventListener('click', () => { api.downloaded = true; }); w.document.body.append(menu);
    });
  }
  w.addEventListener('popstate', grade);
  w.fetch = async url => {
    const mime = String(url).includes('video/mp4') ? 'video/mp4' : 'image/png';
    return { blob: async () => new w.Blob([mime === 'video/mp4' ? sourceBytes : referenceBytes], { type: mime }) };
  };
  w.chrome = { runtime: { id: 'fixture', onMessage: { addListener: fn => listeners.push(fn) }, sendMessage: async m => {
    if (m.type === 'AL_TRUSTED_INPUT') {
      if (m.tipo !== 'clique') throw new Error('Envio deve ser clique único.');
      const text = w.document.querySelector('flow-edit-video-prompt-box [contenteditable]').textContent;
      generated.push({ id: uuid(), key: `https://flow-content.google/video/${uuid()}`, text, ids: [sourceId, ...referenceIds], refused: refuse });
      grade(); return { ok: true };
    }
    return { ok: true };
  } } };
  const api = {
    dom, uploads, generated, downloaded: false,
    message: async m => {
      if (m.type === 'AL_VIDEO_PREPARE') current = m;
      return new Promise(resolve => { let handled = false; for (const fn of listeners) {
        const result = fn(m, { id: 'fixture' }, answer => { handled = true; resolve(answer); });
        if (result === true) { handled = true; break; }
      } if (!handled) resolve({ ok: false, error: 'Mensagem sem handler' }); });
    },
  };
  grade();
  for (const file of ['selectors.js', 'direto.js', 'video-edit.js', 'inspect.js']) w.eval(fs.readFileSync(path.join(ROOT, 'extensao/alterlife-flow', file), 'utf8'));
  return api;
}
module.exports = { surface, ROOT };
