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
 */
(function () {
  const LOG_PREFIX = "[AlterLife Flow]";
  const SELECTORS = globalThis.FLOW_BATCH_DEFAULT_SELECTORS;

  function log(...args) {
    console.log(LOG_PREFIX, ...args);
  }

  function sleep(ms) {
    return new Promise((r) => setTimeout(r, ms));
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

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return;
    const reply = (promise) => {
      promise.then(sendResponse).catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
      return true;
    };
    switch (message?.type) {
      case "AL_PING":
        sendResponse({ ok: true, href: location.href, projectId: getProjectIdFromUrl(), editor: !!findFlowPromptEditor() });
        return;
      case "AL_PREPARE":
        return reply(prepare(message));
      case "AL_CLEAR":
        return reply(clearAll());
      case "AL_SUBMIT":
        return reply(submit(message));
      case "AL_LIST_MEDIA":
        return reply(fetchProjectMediaList().then((media) => ({ ok: true, media, projectId: getProjectIdFromUrl() })));
      case "AL_FAILURES":
        sendResponse({ ok: true, ...failureCards() });
        return;
      default:
        return;
    }
  });

  log("pronto em", location.href);
})();
