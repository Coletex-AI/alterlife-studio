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
    const privateTexts = new Set();
    const accountNodes = [...document.querySelectorAll(S.account)];
    for (const el of document.querySelectorAll(S.userContent)) {
      const value = el.matches('input, textarea') ? el.value : el.textContent;
      // O conteúdo do campo nunca é exportado; um valor igual a rótulo fixo não apaga o próprio rótulo UI.
      if (value?.trim() && !kinds(value.trim()).length) privateTexts.add(value.trim());
    }
    for (const el of document.querySelectorAll('input[type="file"]')) {
      for (const file of el.files || []) privateTexts.add(file.name);
    }
    function collectIdentity(root) {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const element = walker.currentNode.parentElement;
        const action = element?.closest('button, [role="button"], [role="menuitem"]');
        if (action && action !== root && !action.matches(S.account)) continue;
        const text = walker.currentNode.textContent.trim();
        if (text) privateTexts.add(text);
        const name = text.replace(/@[\p{L}\p{N}_.]+/gu, '').trim();
        if (name && name !== text) privateTexts.add(name);
      }
      for (const el of [root, ...root.querySelectorAll('[aria-label], img[alt], [title]')]) {
        const action = el.closest('button, [role="button"], [role="menuitem"]');
        if (action && action !== root && !el.matches(S.account)) continue;
        for (const attr of ['aria-label', 'alt', 'title']) {
          const text = el.getAttribute(attr)?.trim();
          if (text) privateTexts.add(text);
        }
      }
    }
    for (const el of accountNodes) collectIdentity(el);
    // Nome vizinho do @ também é identidade, mesmo sem class/data-e2e conhecido.
    const identityWalker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (identityWalker.nextNode()) {
      const node = identityWalker.currentNode;
      const parent = node.parentElement;
      if (!parent || parent.closest(S.userContent) || !/(?:^|[^\p{L}\p{N}_.+-])@[\p{L}\p{N}_.]+/u.test(node.textContent)) continue;
      const group = parent.parentElement;
      if (group && !group.matches('body, html') && group.textContent.trim().length <= 80 &&
          !group.querySelector('input, textarea, button, [contenteditable]')) {
        accountNodes.push(group);
        collectIdentity(group);
      }
    }
    const secrets = [...privateTexts].sort((a, b) => b.length - a.length);
    function redact(value) {
      if (value == null) return null;
      let text = value.trim().replace(/\s+/g, ' ');
      if (text.length > 80) return '[redacted]';
      for (const secret of secrets) {
        const escaped = secret.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+');
        text = text.replace(new RegExp(escaped, 'giu'), '[redacted]');
      }
      return text
        .replace(/[\p{L}\p{N}_.+-]+@[\p{L}\p{N}.-]+\.[\p{L}]{2,}/gu, '[redacted]')
        .replace(/@[\p{L}\p{N}_.]+/gu, '[redacted]')
        .replace(/\+?\d(?:[\d\s().-]*\d)?/g, match => match.replace(/\D/g, '').length >= 7 ? '[redacted]' : match)
        .replace(/[^\s/\\<>:"|?*]+\.(?:mp4|mov|webm|m4v|avi|mkv|jpg|jpeg|png|wav|mp3)\b/giu, '[redacted]');
    }
    function interfaceText(el) {
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      const parts = [];
      while (walker.nextNode()) {
        const node = walker.currentNode;
        if (node.parentElement?.closest('script, style, textarea, [contenteditable], [role="textbox"]')) continue;
        parts.push(node.textContent);
      }
      return redact(parts.join(' '));
    }
    function attributes(el) {
      const result = {};
      for (const key of ['aria-label', 'placeholder', 'role', 'data-e2e']) {
        if (el.hasAttribute(key)) result[key] = redact(el.getAttribute(key));
      }
      return result;
    }
    const controls = [...document.querySelectorAll(S.inspection)].map(el => {
      const attrs = attributes(el);
      const texts = [attrs['aria-label'], attrs.placeholder];
      for (const id of (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean)) {
        const target = document.getElementById(id);
        if (target) texts.push(interfaceText(target));
      }
      for (const l of el.labels || []) texts.push(interfaceText(l));
      if (el.matches('button, [role="button"], [role="radio"], [role="switch"], [role="checkbox"]')) texts.push(interfaceText(el));
      const labels = [...new Set(texts.filter(Boolean))];
      return {
        path: path(el), tag: el.localName, role: attrs.role || null,
        type: redact(el.getAttribute('type')), attributes: attrs,
        labels, kinds: [...new Set(labels.flatMap(kinds))],
        visible: visible(el), disabled: !!el.disabled, required: !!el.required,
      };
    });
    const labels = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const parent = node.parentElement;
      if (!parent || parent.closest('script, style, textarea, [contenteditable], [role="textbox"]')) continue;
      const block = parent.closest('p, button, label, h1, h2, h3, h4, h5, h6, [role="heading"], [role="button"]');
      const text = block && block.textContent.trim().replace(/\s+/g, ' ').length > 80 ? '[redacted]' : redact(node.textContent);
      if (text) labels.push({ path: path(parent), text, kinds: kinds(text), visible: visible(parent) });
    }
    const sections = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6, legend, [role="heading"]')]
      .map(el => ({ path: path(el), text: interfaceText(el), attributes: attributes(el), visible: visible(el) }));
    return { schema: 'dramatika.tiktok.inspection/2', selectorVersion: S.version,
      verifiedReal: S.verifiedReal, controls, labels, sections,
      aiLabelPresent: [...controls, ...labels].some(c => c.kinds.includes('ai')),
      schedulingPresent: [...controls, ...labels].some(c => c.kinds.includes('schedule')) || controls.some(c => c.type === 'date' || c.type === 'time'),
      limits: 'Textos UI até 80 caracteres; identidade por marcadores/links de perfil e nome vizinho do @. Sem valores, cookies, screenshot, HTML bruto, iframe ou shadow DOM.' };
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
