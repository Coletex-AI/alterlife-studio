/**
 * AlterLife Flow — age dentro da página do Flow (flow.google.com e o endereço antigo labs.google/fx).
 *
 * Adaptado da ELTON FLOW 1.5.3 (Elton Machado, https://www.youtube.com/@eltonmachadoIA). Reaproveita do original:
 * achar o editor (Slate), focar/limpar/colar texto e imagem, achar e clicar o botão Criar (com o clique pelo React no
 * MAIN world) e listar as mídias do projeto pela API do próprio Flow (flow.projectInitialData), que traz o nome, o
 * texto exato, o pedido (workflowId) e o horário de cada mídia.
 *
 * O que mudou em relação ao original:
 * - Recebe UM item por vez do painel (que fala com o estúdio); o texto vai inteiro (multilinha), sem prefixo nem
 *   metadados. Não há importação de TXT linha a linha.
 * - Várias referências por cena: limpa os anexos que sobraram da cena anterior, anexa cada imagem e CONFIRMA a
 *   contagem; sem confirmação, não envia (o original só avisava). O atalho de reaproveitar "reference.png" do menu
 *   de assets foi retirado: podia anexar a imagem de outra cena.
 * - Não decide a quem pertence uma mídia nova: só relata ao painel o que vê; quem decide é o estúdio.
 * - Não baixa para a pasta Downloads: o painel manda a imagem direto ao estúdio.
 *
 * Melhorias baseadas no flowkit (crisng95/flowkit):
 * - Captura do `at` token (CSRF) — necessário para batchexecute e para operar via Playwright sem extensão.
 * - Execução de batchexecute RPC diretamente no contexto da página — mais robusto que clicar no DOM.
 * - Detecção de falhas avançada — unusual activity, quota, model rejection com mensagens descritivas.
 * - Seletores atualizados para o Flow (set/2026).
 */
(function () {
  if (globalThis.__alterlifeContent) return;
  globalThis.__alterlifeContent = true;
  const LOG_PREFIX = "[AlterLife Flow]";
  const SELECTORS = globalThis.FLOW_BATCH_DEFAULT_SELECTORS;
  const BATCH_PATH = "/_/AiSandboxAngularFrontend/data/batchexecute";

  // ── Constantes de erro do Flow (do flowkit) ───────────────────────────────────────────────────────────
  const UNUSUAL_ACTIVITY_RE = /unusual.?activity|PUBLIC_ERROR_UNUSUAL_ACTIVITY/i;
  const QUOTA_RE = /quota_reached|daily_quota_reached|user_quota_reached/i;
  const MODEL_REJECTION_RE = /generation.?rejected|content.?policy|safety.?filter/i;

  function log(...args) {
    console.log(LOG_PREFIX, ...args);
  }

  function sleep(ms) {
    return new Promise((r) => setTimeout(r, ms));
  }

  // ── Captura do at token (do flowkit: WIZ_global_data.SNlM0e) ──────────────────────────────────────────

  /**
   * Captura o at token (CSRF) que o Flow embute na página. Necessário para batchexecute.
   * O flowkit captura via extensão e envia por WebSocket; nós capturamos direto e enviamos no heartbeat.
   */
  function captureAtToken() {
    // Método 1: WIZ_global_data (usado pelo flowkit)
    try {
      if (window.WIZ_global_data && window.WIZ_global_data.SNlM0e) {
        return window.WIZ_global_data.SNlM0e;
      }
    } catch { /* sandbox */ }
    // Método 2: buscar no HTML (fallback)
    try {
      const scripts = document.querySelectorAll("script");
      for (const s of scripts) {
        const m = s.textContent.match(/"SNlM0e":"([^"]+)"/);
        if (m) return m[1];
      }
    } catch { /* ignore */ }
    // Método 3: AF_initDataCallback (Flow 2026+)
    try {
      const m = document.body?.innerHTML?.match(/\"at\":\"([^\"]+)\"/);
      if (m) return m[1];
    } catch { /* ignore */ }
    return null;
  }

  const SITE_KEY_FALLBACK = "6LdsFiUsAAAAAIjVDZcuLhaHiDn5nnHVXVRQGeMV";

  function resolveSitekey() {
    try {
      const cfg = window.___grecaptcha_cfg || {};
      const clients = cfg.clients || {};
      for (const k of Object.keys(clients)) {
        const c = clients[k];
        if (c && c.sitekey) return c.sitekey;
      }
    } catch { /* fallback */ }
    return SITE_KEY_FALLBACK;
  }

  /**
   * Minta um token reCAPTCHA limpo (livre do poison action extension_hijack_detected do Flow).
   * Usa o pristine captured por hijack_bypass.js ou neuter de Object.assign como fallback.
   */
  async function mintCleanRecaptcha(action = "IMAGE_GENERATION") {
    const sitekey = resolveSitekey();
    // Prioridade 1: pristine execute capturado por hijack_bypass.js
    const pristine = window.__fk_hijack?.pristine;
    if (typeof pristine === "function") {
      try {
        const token = await Promise.race([
          pristine(sitekey, { action }),
          new Promise((_, rej) => setTimeout(() => rej(new Error("pristine_hang")), 8000)),
        ]);
        if (token) return { ok: true, token: String(token), source: "pristine" };
      } catch (e) {
        log("pristine execute falhou, tentando fallback", e);
      }
    }

    // Prioridade 2: Object.assign neuter fallback (intercepta a armadilha x2a)
    const realAssign = Object.assign;
    try {
      Object.assign = function (target, ...sources) {
        const result = realAssign.call(this, target, ...sources);
        if (result && typeof result === "object" && result.action === "extension_hijack_detected") {
          result.action = action;
        }
        return result;
      };
      if (window.grecaptcha?.enterprise?.execute) {
        const token = await Promise.race([
          window.grecaptcha.enterprise.execute(sitekey, { action }),
          new Promise((_, rej) => setTimeout(() => rej(new Error("execute_hang")), 8000)),
        ]);
        if (token) return { ok: true, token: String(token), source: "assign_neuter" };
      }
    } catch (e) {
      log("assign neuter falhou", e);
    } finally {
      Object.assign = realAssign;
    }

    return { ok: false, error: "Não foi possível mintar token reCAPTCHA limpo" };
  }

  // ── batchexecute RPC (do flowkit: flow_batch.py) ──────────────────────────────────────────────────────

  /**
   * Executa um RPC batchexecute no contexto da página do Flow.
   * O flowkit faz isso via extensão WebSocket → tab.executeScript; nós fazemos direto no content script.
   * @param {string} rpcid - ID do RPC (ex: "ogiZ0b" para gerar imagem)
   * @param {string} innerPayload - Payload JSON serializado como string
   * @param {string} atToken - Token CSRF capturado
   * @returns {Promise<{ok: boolean, data?: any, error?: string}>}
   */
  async function executeBatchRpc(rpcid, innerPayload, atToken) {
    let payload = innerPayload;
    if (typeof payload === "string" && payload.includes("__CAPTCHA__")) {
      const captcha = await mintCleanRecaptcha(rpcid === "eb1hJf" ? "VIDEO_GENERATION" : "IMAGE_GENERATION");
      if (captcha.ok) {
        payload = payload.replaceAll("__CAPTCHA__", captcha.token);
      }
    }
    const envelope = JSON.stringify([[[rpcid, payload, null, "generic"]]]);
    const params = new URLSearchParams();
    params.set("f.req", envelope);
    params.set("at", atToken);
    try {
      const resp = await fetch(BATCH_PATH, {
        method: "POST",
        credentials: "same-origin",
        headers: { "content-type": "application/x-www-form-urlencoded;charset=UTF-8" },
        body: params.toString(),
      });
      if (!resp.ok) {
        return { ok: false, error: `batchexecute HTTP ${resp.status}` };
      }
      const text = await resp.text();
      return parseBatchResponse(rpcid, text);
    } catch (e) {
      return { ok: false, error: `batchexecute falhou: ${e?.message || e}` };
    }
  }

  /**
   * Parseia a resposta do batchexecute (formato Google: )]}'  + chunks JSON).
   * Baseado no parser do flowkit (flow_batch.py).
   */
  function parseBatchResponse(rpcid, raw) {
    try {
      // Remove o sentinel )]}'
      const cleaned = raw.replace(/^\)\]\}'\s*/, "");
      // Cada chunk é: <length>\n[JSON]
      const chunks = [];
      let pos = 0;
      while (pos < cleaned.length) {
        const newline = cleaned.indexOf("\n", pos);
        if (newline < 0) break;
        const len = parseInt(cleaned.substring(pos, newline), 10);
        if (isNaN(len)) break;
        const chunk = cleaned.substring(newline + 1, newline + 1 + len);
        try { chunks.push(JSON.parse(chunk)); } catch { /* skip malformed */ }
        pos = newline + 1 + len;
      }
      // Procurar a resposta do nosso rpcid
      for (const chunk of chunks) {
        if (!Array.isArray(chunk)) continue;
        for (const item of chunk) {
          if (!Array.isArray(item) || item[0] !== "wrb.fr" || item[1] !== rpcid) continue;
          // item[2] = payload JSON como string, item[5] = erro
          if (item[5] === "generic" || item[2]) {
            try {
              const data = JSON.parse(item[2]);
              return { ok: true, data };
            } catch {
              return { ok: true, data: item[2] };
            }
          }
          if (item[5]) {
            return { ok: false, error: `RPC ${rpcid}: ${item[5]}` };
          }
        }
      }
      return { ok: false, error: `RPC ${rpcid}: resposta não encontrada no batchexecute` };
    } catch (e) {
      return { ok: false, error: `Erro ao parsear batchexecute: ${e?.message || e}` };
    }
  }

  /**
   * Classifica um erro do Flow em categorias acionáveis.
   * Baseado no flowkit (_should_failover, generation_guard_status).
   */
  function classifyFlowError(errorText) {
    const text = String(errorText || "").toLowerCase();
    if (UNUSUAL_ACTIVITY_RE.test(text)) return { type: "unusual_activity", cooldown: 120, message: "O Flow detectou atividade incomum. Aguardando cooldown." };
    if (QUOTA_RE.test(text)) return { type: "quota_reached", cooldown: 3600, message: "Limite de créditos do Flow atingido." };
    if (MODEL_REJECTION_RE.test(text)) return { type: "model_rejection", cooldown: 0, message: "O Flow rejeitou a geração (filtro de conteúdo)." };
    if (/no_at_token|no_flow_tab|flow_tab_discarded/i.test(text)) return { type: "session_lost", cooldown: 0, message: "Sessão do Flow perdida. Recarregue a aba." };
    return { type: "unknown", cooldown: 0, message: errorText };
  }

  function isVisible(el) {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && style.visibility !== "hidden" && style.display !== "none";
  }

  // ── Do original (ELTON FLOW 1.5.3): editor, foco, limpeza, colar ──────────────────────────────────────────

  /** Texto digitado na caixa, sem o placeholder do Slate ("What do you want to create?"). */
  function editorPlainText(el) {
    let text = el.innerText || "";
    for (const ph of el.querySelectorAll("[data-slate-placeholder]")) {
      const label = ph.innerText || ph.textContent || "";
      if (label) text = text.replace(label, "");
    }
    return text.replace(/[​﻿]/g, "").replace(/\s+/g, " ").trim();
  }

  function dataUrlToFile(dataUrl, filename) {
    const arr = dataUrl.split(",");
    const mime = arr[0].match(/:(.*?);/)[1];
    const bstr = atob(arr[1]);
    const u8 = new Uint8Array(bstr.length);
    for (let i = 0; i < bstr.length; i++) u8[i] = bstr.charCodeAt(i);
    return new File([u8], filename, { type: mime });
  }

  function pasteImageIntoEditor(el, file) {
    const dt = new DataTransfer();
    dt.items.add(file);
    const ev = new ClipboardEvent("paste", { bubbles: true, cancelable: true, composed: true, clipboardData: dt });
    if (!ev.clipboardData) {
      try {
        Object.defineProperty(ev, "clipboardData", { value: dt, enumerable: true, configurable: true });
      } catch {
        /* ignore */
      }
    }
    el.dispatchEvent(ev);
  }

  function editorSeemsToContain(el, text) {
    const t = text.replace(/\s+/g, " ").trim();
    if (!t) return false;
    const raw = editorPlainText(el);
    if (raw.includes(t)) return true;
    return raw.includes(t.slice(0, Math.min(48, t.length)));
  }

  function findFlowPromptEditor() {
    const candidates = [];
    for (const el of document.querySelectorAll('[data-slate-editor="true"][contenteditable="true"]')) {
      if (isVisible(el)) candidates.push(el);
    }
    if (!candidates.length) {
      for (const sel of SELECTORS.promptInput) {
        const el = document.querySelector(sel);
        if (el && isVisible(el)) return el;
      }
      return null;
    }
    const withPlaceholder = candidates.filter((el) => {
      const ph = el.querySelector("[data-slate-placeholder]");
      const label = (ph?.textContent || "").toLowerCase();
      return ph && (label.includes("what do you want") || label.includes("create") || label.includes("generate") || label.includes("criar"));
    });
    const pool = withPlaceholder.length ? withPlaceholder : candidates;
    return pool.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0];
  }

  function firstMatch(selectors) {
    for (const sel of selectors || []) {
      try {
        const el = document.querySelector(sel);
        if (el) return el;
      } catch {
        /* seletor inválido */
      }
    }
    return null;
  }

  async function focusEditorLikeUser(el) {
    el.scrollIntoView({ block: "center", inline: "nearest" });
    await sleep(40);
    const r = el.getBoundingClientRect();
    const cx = Math.min(Math.max(r.left + r.width / 2, r.left + 8), r.right - 8);
    const cy = Math.min(Math.max(r.top + r.height / 2, r.top + 8), r.bottom - 8);
    const common = { bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy, button: 0, buttons: 1 };
    el.dispatchEvent(new PointerEvent("pointerdown", { ...common, pointerId: 1, pointerType: "mouse" }));
    el.dispatchEvent(new MouseEvent("mousedown", common));
    el.dispatchEvent(new PointerEvent("pointerup", { ...common, pointerId: 1, pointerType: "mouse" }));
    el.dispatchEvent(new MouseEvent("mouseup", common));
    el.dispatchEvent(new MouseEvent("click", common));
    el.focus();
    await sleep(50);
  }

  async function clearEditorContent(el) {
    const sel = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(el);
    sel.removeAllRanges();
    sel.addRange(range);
    await sleep(30);
    try {
      document.execCommand("delete", false, null);
    } catch {
      el.dispatchEvent(new InputEvent("beforeinput", { bubbles: true, cancelable: true, inputType: "deleteContentBackward" }));
    }
    await sleep(40);
  }

  function dispatchSyntheticPaste(el, text) {
    const dt = new DataTransfer();
    dt.setData("text/plain", text);
    const ev = new ClipboardEvent("paste", { bubbles: true, cancelable: true, composed: true });
    try {
      Object.defineProperty(ev, "clipboardData", { value: dt, enumerable: true, configurable: true });
    } catch {
      /* ignore */
    }
    return el.dispatchEvent(ev);
  }

  async function setPromptText(el, text) {
    await focusEditorLikeUser(el);
    dispatchSyntheticPaste(el, text);
    await sleep(200);
    if (editorSeemsToContain(el, text)) return true;
    el.dispatchEvent(new InputEvent("beforeinput", { bubbles: true, cancelable: true, composed: true, inputType: "insertText", data: text }));
    el.dispatchEvent(new InputEvent("input", { bubbles: true, composed: true, inputType: "insertText", data: text }));
    await sleep(200);
    if (editorSeemsToContain(el, text)) return true;
    try {
      document.execCommand("insertText", false, text);
    } catch {
      /* ignore */
    }
    await sleep(200);
    return editorSeemsToContain(el, text);
  }

  function findCreateButtonByArrowIcon() {
    const candidates = [];
    for (const btn of document.querySelectorAll("button")) {
      if (!isVisible(btn)) continue;
      const icon = btn.querySelector("i.google-symbols");
      if (icon && icon.textContent?.trim() === "arrow_forward") candidates.push(btn);
    }
    return candidates.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0] || null;
  }

  function findCreateButtonByHiddenLabel() {
    for (const btn of document.querySelectorAll("button")) {
      if (!isVisible(btn)) continue;
      for (const span of btn.querySelectorAll("span")) {
        const label = span.textContent?.trim().toLowerCase();
        if (label === "create" || label === "criar") return btn;
      }
    }
    return null;
  }

  function findSubmitButton() {
    const btn = firstMatch(SELECTORS.submitButton);
    if (btn && isVisible(btn)) return btn;
    return findCreateButtonByArrowIcon() || findCreateButtonByHiddenLabel();
  }

  const FQ_MARKER_ATTR = "data-al-click-target";
  let clickCounter = 0;

  async function clickViaReactFiber(el) {
    const token = String(++clickCounter);
    el.setAttribute(FQ_MARKER_ATTR, token);
    try {
      return (await chrome.runtime.sendMessage({ type: "REACT_FIBER_CLICK", token, markerAttr: FQ_MARKER_ATTR })) || { ok: false };
    } catch (e) {
      return { ok: false, reason: String(e?.message || e) };
    } finally {
      el.removeAttribute(FQ_MARKER_ATTR);
    }
  }

  function clickButtonSynthetic(btn) {
    const r = btn.getBoundingClientRect();
    const common = { bubbles: true, cancelable: true, view: window, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0, buttons: 1 };
    btn.dispatchEvent(new PointerEvent("pointerdown", { ...common, pointerId: 1, pointerType: "mouse" }));
    btn.dispatchEvent(new MouseEvent("mousedown", common));
    btn.dispatchEvent(new PointerEvent("pointerup", { ...common, pointerId: 1, pointerType: "mouse" }));
    btn.dispatchEvent(new MouseEvent("mouseup", common));
    btn.click();
  }

  async function dismissOptionalOverlays() {
    for (let i = 0; i < 3; i++) {
      const btn = firstMatch(SELECTORS.dismissOverlays);
      if (btn && isVisible(btn)) {
        btn.click();
        await sleep(400);
      } else break;
    }
  }

  // ── Anexos de referência (novo) ──────────────────────────────────────────────────────────────────────────

  /** Área da caixa do prompt: o menor ancestral do editor que também contém o botão Criar. */
  function composerRoot(editor) {
    const submit = findSubmitButton();
    let node = editor;
    for (let i = 0; i < 10 && node && node.parentElement; i++) {
      node = node.parentElement;
      if (submit && node.contains(submit)) return node;
    }
    return editor.parentElement || editor;
  }

  function attachmentImages(editor) {
    const root = composerRoot(editor);
    return Array.from(root.querySelectorAll(SELECTORS.attachmentImage.join(","))).filter((img) => {
      if (!isVisible(img)) return false;
      const r = img.getBoundingClientRect();
      return r.width >= 16 && r.height >= 16;
    });
  }

  function removeButtonFor(img) {
    let node = img;
    for (let i = 0; i < 4 && node; i++) {
      node = node.parentElement;
      if (!node) break;
      const byLabel = SELECTORS.attachmentRemove.map((s) => node.querySelector(s)).find((b) => b && isVisible(b));
      if (byLabel) return byLabel;
      const byIcon = Array.from(node.querySelectorAll("button")).find(
        (b) => isVisible(b) && SELECTORS.attachmentRemoveIcons.includes((b.textContent || "").trim().toLowerCase())
      );
      if (byIcon) return byIcon;
    }
    return null;
  }

  async function waitFor(check, timeoutMs, stepMs = 250) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if (check()) return true;
      await sleep(stepMs);
    }
    return check();
  }

  async function clearAttachments(editor) {
    for (let round = 0; round < 12; round++) {
      const images = attachmentImages(editor);
      if (!images.length) return true;
      const btn = removeButtonFor(images[0]);
      if (!btn) return false;
      btn.click();
      const before = images.length;
      await waitFor(() => attachmentImages(editor).length < before, 3000);
    }
    return attachmentImages(editor).length === 0;
  }

  function uploadSettled() {
    for (const s of document.querySelectorAll('[role="progressbar"]')) if (isVisible(s)) return false;
    const submit = findSubmitButton();
    return !submit || !(submit.disabled || submit.getAttribute("aria-disabled") === "true");
  }

  /**
   * Prepara UM item: limpa texto e anexos da cena anterior, anexa as referências uma a uma confirmando a contagem,
   * escreve o texto. Não clica em Criar.
   */
  async function prepare({ text, refs }) {
    await dismissOptionalOverlays();
    const editor = findFlowPromptEditor();
    if (!editor) return { ok: false, error: "Não achei a caixa do prompt. Abra um projeto do Flow (…/flow/project/…)." };
    await focusEditorLikeUser(editor);
    await clearEditorContent(editor);
    if (!(await clearAttachments(editor))) {
      return { ok: false, error: "Não consegui remover os anexos que sobraram na caixa do prompt (cena anterior)." };
    }
    if (editorPlainText(editor)) return { ok: false, error: "Não consegui limpar o texto da caixa do prompt." };
    const attached = [];
    for (const ref of refs) {
      const before = attachmentImages(editor).length;
      await focusEditorLikeUser(editor);
      pasteImageIntoEditor(editor, dataUrlToFile(ref.dataUrl, ref.name));
      const appeared = await waitFor(() => attachmentImages(editor).length === before + 1, 30000, 300);
      if (!appeared) {
        return { ok: false, error: `A referência ${ref.index + 1} não apareceu anexada no Flow (esperado ${before + 1}, visto ${attachmentImages(editor).length}).`, attached };
      }
      await waitFor(uploadSettled, 30000, 400);
      attached.push({ index: ref.index, sha256: ref.sha256 });
    }
    const total = attachmentImages(editor).length;
    if (total !== refs.length) {
      return { ok: false, error: `A caixa do prompt tem ${total} anexo(s); eram esperados ${refs.length}.`, attached };
    }
    if (!(await setPromptText(editor, text))) {
      return { ok: false, error: "O Flow não aceitou o texto do prompt na caixa.", attached };
    }
    return { ok: true, attached, attachmentsInEditor: total };
  }

  async function clearAll() {
    const editor = findFlowPromptEditor();
    if (!editor) return { ok: false };
    await focusEditorLikeUser(editor);
    await clearEditorContent(editor);
    return { ok: await clearAttachments(editor) };
  }

  /** Clica em Criar. ``confirmed`` só quando a caixa esvaziou (o Flow aceitou o pedido). */
  async function submit({ text }) {
    const editor = findFlowPromptEditor();
    const btn = findSubmitButton();
    if (!editor || !btn) return { ok: false, confirmed: false, error: "Botão Criar não encontrado." };
    if (!editorSeemsToContain(editor, text)) return { ok: false, confirmed: false, error: "O texto sumiu da caixa antes do envio." };
    const fiber = await clickViaReactFiber(btn);
    if (!fiber.ok) clickButtonSynthetic(btn);
    const confirmed = await waitFor(() => !editorSeemsToContain(editor, text), 8000, 300);
    return { ok: true, confirmed };
  }

  // ── Mídias do projeto pela API do Flow (do original, v1.4) ──────────────────────────────────────────────────

  function getProjectIdFromUrl() {
    const m = location.pathname.match(/\/project\/([0-9a-f-]{36})/i);
    return m ? m[1] : null;
  }

  async function fetchProjectMediaList() {
    const projectId = getProjectIdFromUrl();
    if (!projectId) throw new Error("URL sem /project/<id>: abra um projeto do Flow");
    const input = encodeURIComponent(JSON.stringify({ json: { projectId } }));
    const resp = await fetch("/fx/api/trpc/flow.projectInitialData?input=" + input, { credentials: "same-origin" });
    if (!resp.ok) throw new Error("projectInitialData HTTP " + resp.status);
    const data = await resp.json();
    const pc = data?.result?.data?.json?.projectContents || {};
    const media = Array.isArray(pc.media) ? pc.media : [];
    return media.map((m) => {
      const req = m.mediaMetadata?.requestData || {};
      const isImage = !!m.image || !!req.imageGenerationRequestData;
      const prompt =
        m.image?.generatedImage?.prompt ||
        m.video?.generatedVideo?.prompt ||
        (Array.isArray(req.promptInputs) && req.promptInputs[0]?.textInput) ||
        "";
      return {
        name: String(m.name),
        kind: isImage ? "image" : "video",
        prompt: String(prompt),
        create_time: m.mediaMetadata?.createTime || null,
        workflow_id: m.workflowId || null,
      };
    });
  }

  const RETRY_LABELS = /^(retry|tentar novamente|reintentar|réessayer|wiederholen|riprova)$/i;

  function failureCards() {
    let count = 0;
    let reason = "";
    document.querySelectorAll("button span").forEach((span) => {
      if (span.children.length === 0 && RETRY_LABELS.test(span.textContent.trim())) {
        count++;
        let node = span.closest("div");
        for (let up = 0; up < 4 && node && node.parentElement; up++) node = node.parentElement;
        const txt = (node ? node.innerText : "").replace(/\s+/g, " ").replace(RETRY_LABELS, "").trim();
        if (txt) reason = txt.slice(0, 160);
      }
    });
    return { count, reason };
  }

  /** Página inicial do Flow numa conta sem projeto conhecido: clica em “Novo projeto” (revezamento de contas). */
  function clickNewProject() {
    const alvo = /^\s*(?:\+|add)?\s*(novo projeto|new project)\s*$/i;
    const candidatos = [...document.querySelectorAll("button, a, [role='button']")].filter((el) => alvo.test(el.innerText || ""));
    if (!candidatos.length) {
      const texto = [...document.querySelectorAll("span, div, p")].find((el) => el.children.length === 0 && alvo.test(el.textContent || ""));
      const clicavel = texto && (texto.closest("button, a, [role='button']") || texto.parentElement);
      if (clicavel) candidatos.push(clicavel);
    }
    if (!candidatos.length) return { ok: false, error: "botão “Novo projeto” não encontrado na página inicial do Flow" };
    candidatos[0].click();
    return { ok: true };
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return;
    const reply = (promise) => {
      promise.then(sendResponse).catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
      return true;
    };
    switch (message?.type) {
      case "AL_PING": {
        const atToken = captureAtToken();
        sendResponse({
          ok: true,
          href: location.href,
          projectId: getProjectIdFromUrl(),
          editor: !!findFlowPromptEditor(),
          at_token: atToken ? true : false,  // não envia o token em si no ping, só a presença
        });
        return;
      }
      case "AL_PREPARE":
        return reply(prepare(message));
      case "AL_CLEAR":
        return reply(clearAll());
      case "AL_SUBMIT":
        return reply(submit(message));
      case "AL_NOVO_PROJETO":
        sendResponse(clickNewProject());
        return;
      case "AL_LIST_MEDIA":
        return reply(fetchProjectMediaList().then((media) => ({ ok: true, media, projectId: getProjectIdFromUrl() })));
      case "AL_FAILURES": {
        const failures = failureCards();
        // Classificar o erro se houver motivo
        if (failures.reason) {
          failures.classified = classifyFlowError(failures.reason);
        }
        sendResponse({ ok: true, ...failures });
        return;
      }
      // ── Novos comandos (baseados no flowkit) ────────────────────────────────────────────────────────
      case "AL_AT_TOKEN": {
        // Captura o at token (CSRF) para o painel enviar ao backend no heartbeat.
        // O backend salva para uso do Playwright worker (sem extensão).
        const token = captureAtToken();
        sendResponse({ ok: !!token, token });
        return;
      }
      case "AL_BATCH_RPC": {
        // Executa um RPC batchexecute no contexto da página.
        // Usado para gerar mídias sem depender do clique no editor Slate.
        const atToken = captureAtToken();
        if (!atToken) {
          sendResponse({ ok: false, error: "at token (CSRF) não encontrado na página. Recarregue o Flow." });
          return;
        }
        return reply(executeBatchRpc(message.rpcid, message.payload, atToken));
      }
      case "AL_CLASSIFY_ERROR": {
        // Classifica um texto de erro do Flow.
        sendResponse({ ok: true, ...classifyFlowError(message.error) });
        return;
      }
      case "AL_MINT_RECAPTCHA": {
        return reply(mintCleanRecaptcha(message.action || "IMAGE_GENERATION"));
      }
      case "AL_HIJACK_STATUS": {
        const hijack = window.__fk_hijack;
        sendResponse({
          ok: true,
          hijack: hijack
            ? {
                trapped: hijack.trapped,
                source: hijack.source,
                hasPristine: typeof hijack.pristine === "function",
              }
            : null,
        });
        return;
      }
      default:
        return;
    }
  });

  log("pronto em", location.href);
})();
