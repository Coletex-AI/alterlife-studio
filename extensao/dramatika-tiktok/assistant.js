(() => {
  const S = globalThis.DTTSelectors;
  const visible = (el) => !el.closest('[hidden], [inert], [aria-hidden="true"]') &&
    getComputedStyle(el).display !== 'none' && getComputedStyle(el).visibility !== 'hidden';
  function label(el) {
    const aria = el.getAttribute('aria-label');
    if (aria) return aria.trim();
    const ids = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    if (ids.length) return ids.map(id => document.getElementById(id)?.textContent || '').join(' ').trim();
    if (el.labels?.length) return [...el.labels].map(l => l.textContent).join(' ').trim();
    if (el.matches('button, [role="button"], [role="radio"], [role="switch"], [role="checkbox"]')) {
      return (el.textContent || '').trim();
    }
    return '';
  }
  const kinds = (text) => Object.entries(S.labels).filter(([, re]) => re.test(text)).map(([key]) => key);
  function path(el) {
    const parts = [];
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const siblings = node.parentElement ? [...node.parentElement.children].filter(n => n.tagName === node.tagName) : [node];
      parts.unshift(`${node.localName}:nth-of-type(${siblings.indexOf(node) + 1})`);
    }
    return parts.join(' > ');
  }
  function inspect() {
    // Allowlist de rótulos fixos: nunca serializar valores, HTML, IDs, classes, URL, título, imagens ou texto livre.
    const controls = [...document.querySelectorAll(S.inspection)].map(el => {
      const recognized = kinds(label(el));
      const role = el.getAttribute('role');
      const type = el.getAttribute('type');
      return {
        path: path(el), tag: el.localName,
        role: ['button', 'textbox', 'combobox', 'switch', 'checkbox', 'radio'].includes(role) ? role : null,
        type: ['file', 'text', 'date', 'time', 'checkbox', 'radio', 'submit', 'button', 'password', 'email', 'number'].includes(type) ? type : null,
        labels: recognized.length ? recognized : ['redacted'],
        visible: visible(el), disabled: !!el.disabled, required: !!el.required,
      };
    });
    const labels = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const parent = node.parentElement;
      if (!parent || parent.closest('script, style, textarea, [contenteditable], [role="textbox"]')) continue;
      const recognized = kinds(node.textContent.trim());
      if (recognized.length) labels.push({ path: path(parent), labels: recognized, visible: visible(parent) });
    }
    return { schema: 'dramatika.tiktok.inspection/1', selectorVersion: S.version,
      verifiedReal: S.verifiedReal, controls, labels,
      aiLabelPresent: [...controls, ...labels].some(c => c.labels.includes('ai')),
      schedulingPresent: [...controls, ...labels].some(c => c.labels.includes('schedule')) || controls.some(c => c.type === 'date' || c.type === 'time'),
      limits: 'Rótulos desconhecidos omitidos por privacidade; sem screenshot, iframe fechado ou shadow DOM fechado.' };
  }
  function find(key) {
    const candidates = [...document.querySelectorAll(S.fields[key])].filter(visible)
      .filter(el => key === 'upload' || S.labels[key].test(label(el)));
    if (candidates.length !== 1) throw new Error(`Campo ${key}: ${candidates.length} candidatos; inspecione a página. Nada será publicado.`);
    const el = candidates[0];
    if (el.disabled || el.readOnly || el.getAttribute('aria-disabled') === 'true') throw new Error(`Campo ${key} indisponível.`);
    return el;
  }
  function finalButton() {
    const candidates = [...document.querySelectorAll(S.fields.final)].filter(visible)
      .filter(el => !['radio', 'switch', 'checkbox'].includes(el.getAttribute('role')))
      .filter(el => S.labels.schedule.test(label(el)) || S.labels.publish.test(label(el)));
    if (candidates.length !== 1) throw new Error('Botão final ausente ou ambíguo. Confira manualmente; nada será publicado.');
    return candidates[0];
  }
  function input(el, value) {
    if (el.isContentEditable || el.getAttribute('contenteditable') === 'true') el.textContent = value;
    else {
      const prototype = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(prototype, 'value').set.call(el, value);
    }
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function checked(el) { return el.matches('input') ? el.checked : el.getAttribute('aria-checked') === 'true'; }
  function enable(el, key) {
    if (checked(el)) return;
    if (el.matches('input[type="checkbox"], input[type="radio"]')) {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'checked').set.call(el, true);
      el.dispatchEvent(new Event('input', { bubbles: true }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
    } else {
      // Único clique permitido: switch IA ou radio de modo. Nunca ação final, submit ou ancestral submit.
      const role = el.getAttribute('role');
      const ancestorButton = el.closest('button');
      if (!((key === 'ai' && ['switch', 'checkbox'].includes(role)) || (key === 'schedule' && role === 'radio')) ||
          !S.labels[key].test(label(el)) || ancestorButton?.type === 'submit' || el.closest('input[type="submit"]')) {
        throw new Error('Controle inseguro; ajuste os seletores após inspeção.');
      }
      el.click();
    }
  }
  function validate(data) {
    if (!data?.file?.available || !data.file.sha256 || !data.file.path?.toLowerCase().endsWith('.mp4')) {
      throw new Error('Ficha sem MP4 disponível/conferido. Marque pronto no Estúdio.');
    }
    if (data.status !== 'pronto_para_postar') throw new Error('Só ficha pronta pode ser preenchida.');
    if (!data.caption?.trim() || !Array.isArray(data.tags) || data.tags.length !== 5) throw new Error('Legenda/tags incompletas.');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(data.date) || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(data.time)) {
      throw new Error('Informe data e hora (Brasília).');
    }
    return `${data.caption}\n\n${data.tags.join(' ')}`;
  }
  async function digest(file) {
    return [...new Uint8Array(await crypto.subtle.digest('SHA-256', await file.arrayBuffer()))]
      .map(b => b.toString(16).padStart(2, '0')).join('');
  }
  async function verify(data) {
    const description = validate(data);
    const uploaded = find('upload').files;
    const content = find('caption');
    const caption = content.getAttribute('contenteditable') === 'true' ? content.textContent : content.value;
    const checks = {
      file: uploaded.length === 1 && await digest(uploaded[0]) === data.file.sha256,
      caption: caption === description,
      ai: checked(find('ai')), schedule: checked(find('schedule')),
      date: find('date').value === data.date, time: find('time').value === data.time,
    };
    if (!Object.values(checks).every(Boolean)) throw new Error(`Conferência falhou: ${Object.keys(checks).filter(k => !checks[k]).join(', ')}. Não clique no botão final.`);
    const button = finalButton();
    button.style.outline = '4px solid #d48200';
    button.style.outlineOffset = '4px';
    return { checks, finalEnabled: !button.disabled && button.getAttribute('aria-disabled') !== 'true',
      message: 'Confira e clique em Postar ou Agendar. A extensão não clica neste botão.', selectorVersion: S.version };
  }
  async function fill(data, base64) {
    const description = validate(data); // antes de qualquer mutação ou clique
    if (typeof base64 !== 'string' || !base64) throw new Error('MP4 não recebido.');
    const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
    const file = new File([bytes], 'dramatika-publicacao.mp4', { type: 'video/mp4' });
    if (await digest(file) !== data.file.sha256) throw new Error('MP4 recebido difere da ficha pronta.');
    const upload = find('upload');
    const transfer = new DataTransfer();
    transfer.items.add(file);
    upload.files = transfer.files;
    upload.dispatchEvent(new Event('input', { bubbles: true }));
    upload.dispatchEvent(new Event('change', { bubbles: true }));
    // O TikTok pode montar os controles só depois do upload. Espera limitada, sem reenviar nem publicar.
    const deadline = Date.now() + 15000;
    while (!document.querySelector(S.fields.caption) && Date.now() < deadline) await new Promise(r => setTimeout(r, 100));
    input(find('caption'), description);
    enable(find('ai'), 'ai');
    enable(find('schedule'), 'schedule');
    input(find('date'), data.date);
    input(find('time'), data.time);
    await new Promise(r => setTimeout(r, 300));
    return verify(data);
  }
  globalThis.DTTAssistant = { inspect, fill, verify, validate };
})();
