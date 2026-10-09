(() => {
  const S = globalThis.DTTSelectors;
  const visible = (el) => {
    if (el.closest('[hidden], [inert], [aria-hidden="true"]')) return false;
    for (let node = el; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.display === 'none' || style.visibility === 'hidden') return false;
    }
    return true;
  };
  function label(el) {
    const aria = el.getAttribute('aria-label');
    if (aria) return aria.trim();
    const ids = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    if (ids.length) return ids.map(id => document.getElementById(id)?.textContent || '').join(' ').trim();
    if (el.labels?.length) return [...el.labels].map(l => l.textContent).join(' ').trim();
    if (el.matches('button, [role="button"], [role="radio"], [role="switch"], [role="checkbox"]')) {
      return (el.textContent || '').trim();
    }
    return (el.getAttribute('placeholder') || '').trim();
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
  function candidates(key) {
    const scope = S.containers[key === 'date' || key === 'time' ? 'schedule' : key];
    const roots = scope ? [...document.querySelectorAll(scope)] : [];
    const nodes = [...document.querySelectorAll(S.fields[key])];
    return nodes.filter(el => {
      const root = roots.find(r => r.contains(el));
      if (roots.length && !root) return false;
      // O switch nativo tem input oculto dentro do contêiner IA visível.
      if (!visible(el) && !(root && key === 'ai' && visible(root) && el.matches('input[type="checkbox"]'))) return false;
      if (key === 'caption' && el.querySelector(S.fields.caption)) return false;
      if (root && ['caption', 'ai'].includes(key)) return true;
      return el.type === key || S.labels[key].test(label(el));
    });
  }
  function find(key) {
    const found = candidates(key);
    if (found.length !== 1) throw new Error(`Campo ${key}: ${found.length} candidatos. Abra Exibir mais/See more para IA, escolha Programar/Schedule e inspecione a página; nada será publicado.`);
    const el = found[0];
    if (el.disabled || el.readOnly || el.getAttribute('aria-disabled') === 'true') throw new Error(`Campo ${key} indisponível.`);
    return el;
  }
  function uploadInput() {
    const found = [...document.querySelectorAll(S.fields.upload)];
    if (found.length > 1) throw new Error('Inputs de vídeo ambíguos. Escolha o MP4 manualmente e inspecione.');
    return found[0] || null; // pós-upload real não expôs input no retrato 2
  }
  function finalButton() {
    const found = [...document.querySelectorAll(S.fields.final)].filter(visible)
      .filter(el => !['radio', 'switch', 'checkbox'].includes(el.getAttribute('role')))
      .filter(el => S.labels.schedule.test(label(el)) || S.labels.publish.test(label(el)));
    if (found.length !== 1) throw new Error('Botão final ausente ou ambíguo. Confira manualmente; nada será publicado.');
    return found[0];
  }
  function captionValue(el) {
    if (el.matches('textarea')) return el.value;
    const blocks = [...el.querySelectorAll('[data-block="true"]')];
    if (blocks.length) return blocks.map(b => b.innerText ?? b.textContent).join('\n');
    return el.innerText ?? el.textContent;
  }
  function input(el, value) {
    if (el.matches(S.fields.caption) && !el.matches('textarea')) {
      // Edição nativa em Chromium: input do navegador, não textContent + evento sintético.
      // Não acessa estado privado do framework; aceitação no editor real exige revisão humana.
      el.focus();
      const range = document.createRange();
      range.selectNodeContents(el);
      const selection = window.getSelection();
      selection.removeAllRanges(); selection.addRange(range);
      const edit = (command, text = '') => {
        if (typeof document.execCommand !== 'function' || !document.execCommand(command, false, text)) {
          throw new Error('Editor não aceitou edição nativa. Preencha a legenda/hashtags como texto manualmente; não publique.');
        }
      };
      // insertText multilinha cria parágrafos/divs e pode acrescentar uma linha visual.
      // Quebras nativas explícitas mantêm o texto exato, sem HTML ou sugestões de hashtag.
      value.split('\n').forEach((line, index) => {
        if (index) edit('insertLineBreak');
        if (line) edit('insertText', line);
      });
      el.blur();
    } else {
      const prototype = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(prototype, 'value').set.call(el, value);
      el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertReplacementText', data: value }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
      el.blur();
    }
  }
  function checked(el) { return el.matches('input') ? el.checked : el.getAttribute('aria-checked') === 'true'; }
  function enable(el, key) {
    if (checked(el)) return;
    const native = el.matches(key === 'ai' ? 'input[type="checkbox"]' : 'input[type="radio"]');
    const role = el.getAttribute('role');
    const root = S.containers[key] && el.closest(S.containers[key]);
    const identified = (key === 'ai' && root) || S.labels[key].test(label(el));
    if (!identified || !(native || (key === 'ai' ? ['switch', 'checkbox'].includes(role) : role === 'radio')) ||
        el.closest(S.fields.finalAction) || S.labels.publish.test(label(el)) ||
        el.closest('button')?.type === 'submit' || el.closest('input[type="submit"]')) {
      throw new Error('Controle inseguro; ajuste os seletores após inspeção.');
    }
    // Apenas checkbox IA e radio de modo: click nativo aciona onChange de editores React.
    // Não existe caminho de click para button Publicar/Programar-confirmar nem para sugestões.
    el.click();
  }
  function dateText(el, iso) {
    if (el.type === 'date' || /^\d{4}-\d{2}-\d{2}$/.test(el.value)) return iso;
    const hint = `${el.getAttribute('placeholder') || ''} ${document.documentElement.lang}`;
    const [year, month, day] = iso.split('-');
    if (/dd.?mm|pt/i.test(hint)) return `${day}/${month}/${year}`;
    if (/mm.?dd|en/i.test(hint)) return `${month}/${day}/${year}`;
    throw new Error('Formato de data não identificado. Preencha manualmente e inspecione após Programar.');
  }
  async function waitFor(key) {
    const deadline = Date.now() + 15000;
    while (!candidates(key).length && Date.now() < deadline) await new Promise(r => setTimeout(r, 100));
    return find(key);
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
  const fileName = data => data.file.path.split(/[\\/]/).pop();
  async function fileCheck(data) {
    const meta = data.fileMeta;
    if (!meta || meta.name !== fileName(data) || !Number.isSafeInteger(meta.size) || meta.size <= 0) {
      throw new Error('Metadados do MP4 ausentes. Preencha a partir da ficha primeiro.');
    }
    const uploaded = uploadInput()?.files;
    if (uploaded?.length === 1) {
      const file = uploaded[0];
      return { ok: file.name === meta.name && file.size === meta.size && await digest(file) === data.file.sha256,
        method: 'filelist', nameVerifiedAutomatically: true, sizeVerifiedAutomatically: true, sha256VerifiedAutomatically: true };
    }
    if (data.uploadMode !== 'manual' || !data.manualFileConfirmed) {
      throw new Error('Input de vídeo indisponível. Escolha o MP4 da ficha manualmente, espere Enviado e confirme nome/tamanho no painel.');
    }
    const statuses = [...document.querySelectorAll(S.containers.uploadStatus)].filter(visible);
    const parts = statuses.length === 1 ? [...statuses[0].querySelectorAll(S.fields.uploadComplete)]
      .filter(visible).map(el => el.textContent.trim()) : [];
    const ok = parts.includes(meta.name) && parts.some(text => S.labels.uploaded.test(text));
    // O retrato real só traz MB arredondados, não bytes nem hash: não inventar conferência exata.
    return { ok, method: 'manual-human', nameVerifiedAutomatically: true,
      sizeVerifiedAutomatically: false, sha256VerifiedAutomatically: false };
  }
  async function verify(data) {
    const description = validate(data);
    const fileEvidence = await fileCheck(data);
    const date = find('date');
    const checks = {
      file: fileEvidence.ok,
      caption: captionValue(find('caption')) === description,
      ai: checked(find('ai')), schedule: checked(find('schedule')),
      date: date.value === dateText(date, data.date), time: find('time').value === data.time,
    };
    if (!Object.values(checks).every(Boolean)) throw new Error(`Conferência falhou: ${Object.keys(checks).filter(k => !checks[k]).join(', ')}. Não clique no botão final.`);
    const button = finalButton();
    button.style.outline = '4px solid #d48200';
    button.style.outlineOffset = '4px';
    return { checks, fileEvidence, expectedFile: data.fileMeta,
      finalEnabled: !button.disabled && button.getAttribute('aria-disabled') !== 'true',
      message: `${fileEvidence.method === 'manual-human' ? 'MP4 manual: nome/Enviado reconhecidos; tamanho e identidade do arquivo confirmados por você, não pelo site. ' : 'MP4: nome, bytes e SHA-256 conferidos no input. '}Confira e clique em Publicar ou Programar-confirmar. A extensão não clica neste botão.`,
      selectorVersion: S.version };
  }
  async function fill(data, base64) {
    const description = validate(data); // antes de qualquer mutação ou clique
    if (typeof base64 !== 'string' || !base64) throw new Error('MP4 não recebido.');
    const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
    const file = new File([bytes], fileName(data), { type: 'video/mp4' });
    if (await digest(file) !== data.file.sha256) throw new Error('MP4 recebido difere da ficha pronta.');
    const prepared = { ...data, fileMeta: { name: file.name, size: file.size } };
    const upload = uploadInput();
    if (data.uploadMode !== 'manual') {
      if (!upload || upload.disabled) throw new Error('Sem input disponível para DataTransfer. Escolha o MP4 manualmente e use o modo manual do painel.');
      const transfer = new DataTransfer();
      transfer.items.add(file);
      try { upload.files = transfer.files; }
      catch { throw new Error('O site recusou DataTransfer. Escolha o MP4 manualmente e use o modo manual do painel.'); }
      if (upload.files.length !== 1 || upload.files[0].name !== file.name || upload.files[0].size !== file.size) {
        throw new Error('DataTransfer não preservou nome/tamanho. Use escolha manual; não publique.');
      }
      upload.dispatchEvent(new Event('input', { bubbles: true }));
      upload.dispatchEvent(new Event('change', { bubbles: true }));
    }
    if (!(await fileCheck(prepared)).ok) throw new Error('Conferência falhou: file. Escolha o MP4 exato da ficha; não publique.');
    const content = await waitFor('caption');
    const ai = find('ai'), schedule = find('schedule'); // ambiguidades antes de editar a legenda
    input(content, description);
    enable(ai, 'ai');
    enable(schedule, 'schedule');
    const date = await waitFor('date'), time = await waitFor('time');
    input(date, dateText(date, data.date));
    input(time, data.time);
    await new Promise(r => setTimeout(r, 300));
    return verify(prepared);
  }
  globalThis.DTTAssistant = { inspect, fill, verify, validate };
})();
