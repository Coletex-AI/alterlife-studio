(() => {
  const local = url => { try { const u = new URL(url); return u.protocol === 'http:' && ['127.0.0.1', 'localhost'].includes(u.hostname); } catch { return false; } };
  const upload = url => { try { const u = new URL(url); return (u.origin === 'https://www.tiktok.com' && /^\/(tiktokstudio|creator-center)\/upload\/?$/.test(u.pathname)) || (local(url) && u.pathname === '/tiktok-simulado.html'); } catch { return false; } };
  async function studio(tabId, request) {
    const tab = await chrome.tabs.get(tabId);
    if (!local(tab.url) || new URL(tab.url).pathname === '/tiktok-simulado.html') throw new Error('Escolha a aba local do Estúdio.');
    // Executa fetch na origem da aba do Estúdio: a extensão não ganha exceção de CORS nem token do Flow.
    const [{ result }] = await chrome.scripting.executeScript({ target: { tabId }, func: async (req, origin) => {
      if (location.origin !== origin) throw new Error('A aba do Estúdio mudou.');
      const allowed = /^\/api\/publicacao(?:\/agenda)?$|^\/api\/projects\/[^/]+\/publicacao(?:\/arquivo\?expected_revision=\d+|\/vaga(?:\/agendado|\/tiktok-studio)?)?$/;
      if (!allowed.test(req.path) || !['GET', 'PUT', 'POST'].includes(req.method || 'GET')) throw new Error('Rota não permitida.');
      try {
        const response = await fetch(req.path, { method: req.method || 'GET', credentials: 'omit',
          headers: req.body ? { 'Content-Type': 'application/json' } : {}, body: req.body ? JSON.stringify(req.body) : undefined });
        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          return { error: data.detail?.message || `HTTP ${response.status}`, status: response.status };
        }
        if (req.binary) {
          if (!(response.headers.get('content-type') || '').startsWith('video/mp4')) throw new Error('A rota não retornou MP4.');
          const bytes = new Uint8Array(await response.arrayBuffer());
          const chunks = [];
          for (let i = 0; i < bytes.length; i += 32768) chunks.push(String.fromCharCode(...bytes.subarray(i, i + 32768)));
          return { data: btoa(chunks.join('')) };
        }
        return { data: await response.json() };
      } catch (e) { return { error: e.message, status: 0 }; }
    }, args: [request, new URL(tab.url).origin] });
    if (!result) throw new Error('A aba não respondeu.');
    if (result.error) { const e = new Error(result.error); e.status = result.status; throw e; }
    return result.data;
  }
  async function page(tabId, action, data, file) {
    const tab = await chrome.tabs.get(tabId);
    if (!upload(tab.url)) throw new Error('Escolha a página de envio do TikTok Studio ou a página simulada.');
    await chrome.scripting.executeScript({ target: { tabId }, files: ['selectors.js', 'assistant.js'] });
    const [{ result }] = await chrome.scripting.executeScript({ target: { tabId }, func: async (action, data, file, expectedPage) => {
      try {
        if (location.origin + location.pathname !== expectedPage) throw new Error('A aba de envio mudou.');
        if (action === 'inspect') return { data: DTTAssistant.inspect() };
        if (action === 'fill') return { data: await DTTAssistant.fill(data, file) };
        if (action === 'verify') return { data: await DTTAssistant.verify(data) };
        throw new Error('Ação não permitida.');
      } catch (e) { return { error: e.message }; }
    }, args: [action, data || null, file || null, new URL(tab.url).origin + new URL(tab.url).pathname] });
    if (!result || result.error) throw new Error(result?.error || 'A página não respondeu.');
    return result.data;
  }
  async function download(value, filename) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
    try { await chrome.downloads.download({ url, filename, saveAs: true }); }
    finally { setTimeout(() => URL.revokeObjectURL(url), 60000); }
  }
  globalThis.DTTBridge = { local, upload, studio, page, download };
})();
