"""
Playwright CDP bridge — acessa o Flow no Chrome do usuário sem extensão.

Pré-requisito do usuário (executar UMA VEZ):
    chrome.exe --remote-debugging-port=9222 --profile-directory=Default

O estúdio conecta ao Chrome já autenticado via CDP. Nenhuma senha ou cookie passa pelo estúdio.
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import urllib.request
from typing import TYPE_CHECKING

try:
    from playwright.async_api import async_playwright

    _playwright_available = True
except ImportError:
    async_playwright = None  # type: ignore[assignment]
    _playwright_available = False

if TYPE_CHECKING:
    from playwright.async_api import Browser, BrowserContext, Page, Playwright

DEBUGGING_PORT = 9222
DEBUGGING_URL = f"http://localhost:{DEBUGGING_PORT}"

FLOW_URL_RE = re.compile(
    r"https://(labs\.google/fx|flow\.google\.com)/(?:[a-z-]+/)?(?:tools/flow/)?project/([0-9a-f-]{36})",
    re.I,
)
MEDIA_REDIRECT_URL = "https://labs.google/fx/api/trpc/media.getMediaUrlRedirect?name="
PROJECT_DATA_PATH = "/fx/api/trpc/flow.projectInitialData"

# Seletores idênticos ao selectors.js da extensão
_SELECTORS = {
    "promptInput": [
        'div[role="textbox"][data-slate-editor="true"][contenteditable="true"]',
        'div[contenteditable="true"][data-slate-editor="true"]',
        'div[contenteditable="true"][aria-multiline="true"][role="textbox"]',
        '[data-testid*="prompt" i]',
        "textarea",
    ],
    "submitButton": ['button[aria-label="Create"]', 'button[aria-label*="Create" i]', 'button[type="submit"]'],
    "dismissOverlays": ['button[aria-label="Close"]', 'button[aria-label="Dismiss"]'],
    "attachmentImage": ["img"],
    "attachmentRemove": [
        'button[aria-label*="remove" i]',
        'button[aria-label*="remover" i]',
        'button[aria-label*="excluir" i]',
        'button[aria-label*="delete" i]',
        'button[aria-label*="close" i]',
        'button[aria-label*="fechar" i]',
    ],
    "attachmentRemoveIcons": ["close", "cancel", "clear", "delete", "remove"],
}

# ── Scripts JS (transplantados do content.js) ──────────────────────────────────────────────────

# Script para o AL_PING: verifica se há editor do Flow e retorna o projectId da URL
_JS_PING = r"""
(function(selectors) {
  function isVisible(el) {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
  }
  function findFlowPromptEditor() {
    const candidates = [];
    for (const el of document.querySelectorAll('[data-slate-editor="true"][contenteditable="true"]')) {
      if (isVisible(el)) candidates.push(el);
    }
    if (!candidates.length) {
      for (const sel of selectors.promptInput) {
        try {
          const el = document.querySelector(sel);
          if (el && isVisible(el)) return el;
        } catch(e) {}
      }
      return null;
    }
    const withPlaceholder = candidates.filter((el) => {
      const ph = el.querySelector('[data-slate-placeholder]');
      const label = (ph?.textContent || '').toLowerCase();
      return ph && (label.includes('what do you want') || label.includes('create') || label.includes('generate') || label.includes('criar'));
    });
    const pool = withPlaceholder.length ? withPlaceholder : candidates;
    return pool.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0];
  }
  function getProjectIdFromUrl() {
    const m = location.pathname.match(/\\/project\\/([0-9a-f-]{36})/i);
    return m ? m[1] : null;
  }
  const editor = findFlowPromptEditor();
  return { ok: true, href: location.href, projectId: getProjectIdFromUrl(), editor: !!editor };
})(SELECTORS_ARG)
"""

# Script para o AL_PREPARE: limpa editor, remove anexos, cola imagens, escreve texto
_JS_PREPARE = r"""
(async function(selectors, text, refs) {
  function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }
  function isVisible(el) {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
  }
  function editorPlainText(el) {
    let text = el.innerText || '';
    for (const ph of el.querySelectorAll('[data-slate-placeholder]')) {
      const label = ph.innerText || ph.textContent || '';
      if (label) text = text.replace(label, '');
    }
    return text.replace(/[\u200b\ufeff]/g, '').replace(/\s+/g, ' ').trim();
  }
  function dataUrlToFile(dataUrl, filename) {
    const arr = dataUrl.split(',');
    const mime = arr[0].match(/:(.*?);/)[1];
    const bstr = atob(arr[1]);
    const u8 = new Uint8Array(bstr.length);
    for (let i = 0; i < bstr.length; i++) u8[i] = bstr.charCodeAt(i);
    return new File([u8], filename, { type: mime });
  }
  function pasteImageIntoEditor(el, file) {
    const dt = new DataTransfer();
    dt.items.add(file);
    const ev = new ClipboardEvent('paste', { bubbles: true, cancelable: true, composed: true, clipboardData: dt });
    if (!ev.clipboardData) {
      try { Object.defineProperty(ev, 'clipboardData', { value: dt, enumerable: true, configurable: true }); } catch {}
    }
    el.dispatchEvent(ev);
  }
  function editorSeemsToContain(el, text) {
    const t = text.replace(/\s+/g, ' ').trim();
    if (!t) return false;
    const raw = editorPlainText(el);
    if (raw.includes(t)) return true;
    return raw.includes(t.slice(0, Math.min(48, t.length)));
  }
  function firstMatch(sels) {
    for (const sel of sels || []) {
      try { const el = document.querySelector(sel); if (el) return el; } catch {}
    }
    return null;
  }
  function findFlowPromptEditor() {
    const candidates = [];
    for (const el of document.querySelectorAll('[data-slate-editor="true"][contenteditable="true"]')) {
      if (isVisible(el)) candidates.push(el);
    }
    if (!candidates.length) {
      for (const sel of selectors.promptInput) {
        try { const el = document.querySelector(sel); if (el && isVisible(el)) return el; } catch {}
      }
      return null;
    }
    const withPlaceholder = candidates.filter((el) => {
      const ph = el.querySelector('[data-slate-placeholder]');
      const label = (ph?.textContent || '').toLowerCase();
      return ph && (label.includes('what do you want') || label.includes('create') || label.includes('generate') || label.includes('criar'));
    });
    const pool = withPlaceholder.length ? withPlaceholder : candidates;
    return pool.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0];
  }
  function findCreateButtonByArrowIcon() {
    const candidates = [];
    for (const btn of document.querySelectorAll('button')) {
      if (!isVisible(btn)) continue;
      const icon = btn.querySelector('i.google-symbols');
      if (icon && icon.textContent?.trim() === 'arrow_forward') candidates.push(btn);
    }
    return candidates.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0] || null;
  }
  function findCreateButtonByHiddenLabel() {
    for (const btn of document.querySelectorAll('button')) {
      if (!isVisible(btn)) continue;
      for (const span of btn.querySelectorAll('span')) {
        const label = span.textContent?.trim().toLowerCase();
        if (label === 'create' || label === 'criar') return btn;
      }
    }
    return null;
  }
  function findSubmitButton() {
    const btn = firstMatch(selectors.submitButton);
    if (btn && isVisible(btn)) return btn;
    return findCreateButtonByArrowIcon() || findCreateButtonByHiddenLabel();
  }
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
    return Array.from(root.querySelectorAll(selectors.attachmentImage.join(','))).filter((img) => {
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
      const byLabel = selectors.attachmentRemove.map(s => node.querySelector(s)).find(b => b && isVisible(b));
      if (byLabel) return byLabel;
      const byIcon = Array.from(node.querySelectorAll('button')).find(
        b => isVisible(b) && selectors.attachmentRemoveIcons.includes((b.textContent || '').trim().toLowerCase())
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
    return !submit || !(submit.disabled || submit.getAttribute('aria-disabled') === 'true');
  }
  async function focusEditorLikeUser(el) {
    el.scrollIntoView({ block: 'center', inline: 'nearest' });
    await sleep(40);
    const r = el.getBoundingClientRect();
    const cx = Math.min(Math.max(r.left + r.width / 2, r.left + 8), r.right - 8);
    const cy = Math.min(Math.max(r.top + r.height / 2, r.top + 8), r.bottom - 8);
    const common = { bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy, button: 0, buttons: 1 };
    el.dispatchEvent(new PointerEvent('pointerdown', { ...common, pointerId: 1, pointerType: 'mouse' }));
    el.dispatchEvent(new MouseEvent('mousedown', common));
    el.dispatchEvent(new PointerEvent('pointerup', { ...common, pointerId: 1, pointerType: 'mouse' }));
    el.dispatchEvent(new MouseEvent('mouseup', common));
    el.dispatchEvent(new MouseEvent('click', common));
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
    try { document.execCommand('delete', false, null); } catch {
      el.dispatchEvent(new InputEvent('beforeinput', { bubbles: true, cancelable: true, inputType: 'deleteContentBackward' }));
    }
    await sleep(40);
  }
  function dispatchSyntheticPaste(el, text) {
    const dt = new DataTransfer();
    dt.setData('text/plain', text);
    const ev = new ClipboardEvent('paste', { bubbles: true, cancelable: true, composed: true });
    try { Object.defineProperty(ev, 'clipboardData', { value: dt, enumerable: true, configurable: true }); } catch {}
    return el.dispatchEvent(ev);
  }
  async function setPromptText(el, text) {
    await focusEditorLikeUser(el);
    dispatchSyntheticPaste(el, text);
    await sleep(200);
    if (editorSeemsToContain(el, text)) return true;
    el.dispatchEvent(new InputEvent('beforeinput', { bubbles: true, cancelable: true, composed: true, inputType: 'insertText', data: text }));
    el.dispatchEvent(new InputEvent('input', { bubbles: true, composed: true, inputType: 'insertText', data: text }));
    await sleep(200);
    if (editorSeemsToContain(el, text)) return true;
    try { document.execCommand('insertText', false, text); } catch {}
    await sleep(200);
    return editorSeemsToContain(el, text);
  }
  async function dismissOptionalOverlays() {
    for (let i = 0; i < 3; i++) {
      const btn = firstMatch(selectors.dismissOverlays);
      if (btn && isVisible(btn)) { btn.click(); await sleep(400); } else break;
    }
  }

  await dismissOptionalOverlays();
  const editor = findFlowPromptEditor();
  if (!editor) return { ok: false, error: 'Não achei a caixa do prompt. Abra um projeto do Flow (…/flow/project/…).' };
  await focusEditorLikeUser(editor);
  await clearEditorContent(editor);
  if (!(await clearAttachments(editor))) {
    return { ok: false, error: 'Não consegui remover os anexos que sobraram na caixa do prompt (cena anterior).' };
  }
  if (editorPlainText(editor)) return { ok: false, error: 'Não consegui limpar o texto da caixa do prompt.' };
  const attached = [];
  for (const ref of refs) {
    const before = attachmentImages(editor).length;
    await focusEditorLikeUser(editor);
    pasteImageIntoEditor(editor, dataUrlToFile(ref.data_url, ref.name));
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
    return { ok: false, error: 'O Flow não aceitou o texto do prompt na caixa.', attached };
  }
  return { ok: true, attached, attachmentsInEditor: total };
})(SELECTORS_ARG, TEXT_ARG, REFS_ARG)
"""

# Script para o AL_SUBMIT (react fiber click + fallback sintético)
_JS_SUBMIT = r"""
(async function(selectors, text) {
  function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }
  function isVisible(el) {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
  }
  function editorPlainText(el) {
    let t = el.innerText || '';
    for (const ph of el.querySelectorAll('[data-slate-placeholder]')) {
      const label = ph.innerText || ph.textContent || '';
      if (label) t = t.replace(label, '');
    }
    return t.replace(/[\u200b\ufeff]/g, '').replace(/\s+/g, ' ').trim();
  }
  function editorSeemsToContain(el, text) {
    const t = text.replace(/\s+/g, ' ').trim();
    if (!t) return false;
    const raw = editorPlainText(el);
    if (raw.includes(t)) return true;
    return raw.includes(t.slice(0, Math.min(48, t.length)));
  }
  function firstMatch(sels) {
    for (const sel of sels || []) {
      try { const el = document.querySelector(sel); if (el) return el; } catch {}
    }
    return null;
  }
  function findFlowPromptEditor() {
    const candidates = [];
    for (const el of document.querySelectorAll('[data-slate-editor="true"][contenteditable="true"]')) {
      if (isVisible(el)) candidates.push(el);
    }
    if (!candidates.length) {
      for (const sel of selectors.promptInput) {
        try { const el = document.querySelector(sel); if (el && isVisible(el)) return el; } catch {}
      }
      return null;
    }
    const pool = candidates.filter(el => {
      const ph = el.querySelector('[data-slate-placeholder]');
      const label = (ph?.textContent || '').toLowerCase();
      return ph && (label.includes('what do you want') || label.includes('create') || label.includes('generate') || label.includes('criar'));
    });
    const p2 = pool.length ? pool : candidates;
    return p2.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0];
  }
  function findCreateButtonByArrowIcon() {
    const candidates = [];
    for (const btn of document.querySelectorAll('button')) {
      if (!isVisible(btn)) continue;
      const icon = btn.querySelector('i.google-symbols');
      if (icon && icon.textContent?.trim() === 'arrow_forward') candidates.push(btn);
    }
    return candidates.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0] || null;
  }
  function findCreateButtonByHiddenLabel() {
    for (const btn of document.querySelectorAll('button')) {
      if (!isVisible(btn)) continue;
      for (const span of btn.querySelectorAll('span')) {
        const label = span.textContent?.trim().toLowerCase();
        if (label === 'create' || label === 'criar') return btn;
      }
    }
    return null;
  }
  function findSubmitButton() {
    const btn = firstMatch(selectors.submitButton);
    if (btn && isVisible(btn)) return btn;
    return findCreateButtonByArrowIcon() || findCreateButtonByHiddenLabel();
  }
  function reactFiberClick(el) {
    const fiberKey = Object.keys(el).find(k => k.startsWith('__reactFiber$') || k.startsWith('__reactInternalInstance$'));
    if (!fiberKey) return false;
    let fiber = el[fiberKey];
    let depth = 0, onSubmit = null, onClick = null;
    while (fiber && depth < 30) {
      const props = fiber.memoizedProps;
      if (props) {
        if (!onSubmit && typeof props.onSubmit === 'function') onSubmit = props.onSubmit;
        if (!onClick && typeof props.onClick === 'function') onClick = props.onClick;
      }
      fiber = fiber.return; depth++;
    }
    if (onSubmit) { try { onSubmit(true); return true; } catch {} }
    if (onClick) {
      try {
        const rect = el.getBoundingClientRect();
        onClick({ type: 'click', target: el, currentTarget: el, clientX: rect.left + rect.width / 2,
          clientY: rect.top + rect.height / 2, button: 0, isTrusted: true, preventDefault: () => {},
          stopPropagation: () => {}, isPropagationStopped: () => false, isDefaultPrevented: () => false,
          nativeEvent: { type: 'click', isTrusted: true } });
        return true;
      } catch { return false; }
    }
    return false;
  }
  function clickButtonSynthetic(btn) {
    const r = btn.getBoundingClientRect();
    const common = { bubbles: true, cancelable: true, view: window, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0, buttons: 1 };
    btn.dispatchEvent(new PointerEvent('pointerdown', { ...common, pointerId: 1, pointerType: 'mouse' }));
    btn.dispatchEvent(new MouseEvent('mousedown', common));
    btn.dispatchEvent(new PointerEvent('pointerup', { ...common, pointerId: 1, pointerType: 'mouse' }));
    btn.dispatchEvent(new MouseEvent('mouseup', common));
    btn.click();
  }
  async function waitFor(check, timeoutMs, stepMs = 250) {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if (check()) return true;
      await sleep(stepMs);
    }
    return check();
  }

  const editor = findFlowPromptEditor();
  const btn = findSubmitButton();
  if (!editor || !btn) return { ok: false, confirmed: false, error: 'Botão Criar não encontrado.' };
  if (!editorSeemsToContain(editor, text)) return { ok: false, confirmed: false, error: 'O texto sumiu da caixa antes do envio.' };
  const fiberOk = reactFiberClick(btn);
  if (!fiberOk) clickButtonSynthetic(btn);
  const confirmed = await waitFor(() => !editorSeemsToContain(editor, text), 8000, 300);
  return { ok: true, confirmed };
})(SELECTORS_ARG, TEXT_ARG)
"""

# Script para o AL_LIST_MEDIA
_JS_LIST_MEDIA = r"""
(async function(projectId) {
  const input = encodeURIComponent(JSON.stringify({ json: { projectId } }));
  const resp = await fetch('/fx/api/trpc/flow.projectInitialData?input=' + input, { credentials: 'same-origin' });
  if (!resp.ok) throw new Error('projectInitialData HTTP ' + resp.status);
  const data = await resp.json();
  const pc = data?.result?.data?.json?.projectContents || {};
  const media = Array.isArray(pc.media) ? pc.media : [];
  return media.map((m) => {
    const req = m.mediaMetadata?.requestData || {};
    const isImage = !!m.image || !!req.imageGenerationRequestData;
    const prompt = m.image?.generatedImage?.prompt || m.video?.generatedVideo?.prompt ||
      (Array.isArray(req.promptInputs) && req.promptInputs[0]?.textInput) || '';
    return {
      name: String(m.name),
      kind: isImage ? 'image' : 'video',
      prompt: String(prompt),
      create_time: m.mediaMetadata?.createTime || null,
      workflow_id: m.workflowId || null,
    };
  });
})(PROJECT_ID_ARG)
"""

# Script para AL_FAILURES
_JS_FAILURES = r"""
(function() {
  const RETRY_LABELS = /^(retry|tentar novamente|reintentar|réessayer|wiederholen|riprova)$/i;
  let count = 0, reason = '';
  document.querySelectorAll('button span').forEach((span) => {
    if (span.children.length === 0 && RETRY_LABELS.test(span.textContent.trim())) {
      count++;
      let node = span.closest('div');
      for (let up = 0; up < 4 && node && node.parentElement; up++) node = node.parentElement;
      const txt = (node ? node.innerText : '').replace(/\s+/g, ' ').replace(RETRY_LABELS, '').trim();
      if (txt) reason = txt.slice(0, 160);
    }
  });
  return { count, reason };
})()
"""

# Script para AL_FETCH_MEDIA (busca mesma-origem)
_JS_FETCH_MEDIA = r"""
(async function(url) {
  var tentativas = 5, espera = 4000, ultimo = '';
  for (var t = 1; t <= tentativas; t++) {
    try {
      var resp = await fetch(url, { credentials: 'same-origin' });
      if (resp.ok) {
        var blob = await resp.blob();
        if (/text\\/html/i.test(blob.type)) ultimo = 'o Flow devolveu HTML';
        else if (blob.size === 0) ultimo = '0 bytes';
        else {
          var dataUrl = await new Promise((res, rej) => {
            var fr = new FileReader();
            fr.onload = () => res(fr.result);
            fr.onerror = () => rej(fr.error || new Error('FileReader falhou'));
            fr.readAsDataURL(blob);
          });
          return { ok: true, dataUrl, type: blob.type, size: blob.size };
        }
      } else ultimo = 'HTTP ' + resp.status;
    } catch(e) { ultimo = String((e && e.message) || e); }
    if (t < tentativas) {
      await new Promise(r => setTimeout(r, espera));
      espera = Math.min(espera * 1.4, 12000);
    }
  }
  return { ok: false, error: 'imagem não disponível no Flow após ' + tentativas + ' tentativas (' + ultimo + ')' };
})(MEDIA_URL_ARG)
"""

# Script do hijack_bypass (captura grecaptcha.enterprise.execute pristino contra a armadilha x2a)
_JS_HIJACK_BYPASS = r"""
(function () {
  'use strict';
  if (window.__fk_hijack) return;

  let _pristineExecute = null;
  let _capturedTrapped = false;
  let _captureSource = null;

  function savePristine(fn, enterprise, source) {
    if (_pristineExecute || typeof fn !== 'function') return false;
    try {
      const src = fn.toString();
      if (src.includes('extension_hijack_detected')) {
        _capturedTrapped = true;
        return false;
      }
    } catch (e) {}
    _pristineExecute = fn.bind(enterprise);
    _captureSource = source;
    return true;
  }

  function watchExecute(enterprise) {
    let _val = enterprise.execute;
    if (typeof _val === 'function' && savePristine(_val, enterprise, 'L3-immediate')) return;
    try {
      Object.defineProperty(enterprise, 'execute', {
        get() { return _val; },
        set(fn) {
          _val = fn;
          savePristine(fn, enterprise, 'L3-setter');
        },
        configurable: true,
        enumerable: true,
      });
    } catch (e) {}
  }

  function watchEnterprise(grecaptcha) {
    let _val = grecaptcha.enterprise;
    if (_val && typeof _val === 'object') watchExecute(_val);
    try {
      Object.defineProperty(grecaptcha, 'enterprise', {
        get() { return _val; },
        set(obj) {
          _val = obj;
          if (obj && typeof obj === 'object') watchExecute(obj);
        },
        configurable: true,
        enumerable: true,
      });
    } catch (e) {}
  }

  function installCapture() {
    let _val = window.grecaptcha;
    if (_val && typeof _val === 'object') watchEnterprise(_val);
    try {
      Object.defineProperty(window, 'grecaptcha', {
        get() { return _val; },
        set(obj) {
          _val = obj;
          if (obj && typeof obj === 'object') watchEnterprise(obj);
        },
        configurable: true,
        enumerable: true,
      });
    } catch (e) {}

    const pollId = setInterval(() => {
      if (_pristineExecute) { clearInterval(pollId); return; }
      try {
        const exec = window.grecaptcha?.enterprise?.execute;
        if (typeof exec === 'function') {
          savePristine(exec, window.grecaptcha.enterprise, 'poll-2ms');
          if (_pristineExecute) clearInterval(pollId);
        }
      } catch (e) {}
    }, 2);
    setTimeout(() => clearInterval(pollId), 30000);
  }

  installCapture();

  try {
    Object.defineProperty(window, '__fk_hijack', {
      value: Object.freeze({
        get pristine() { return _pristineExecute; },
        get trapped() { return _capturedTrapped; },
        get source()  { return _captureSource; },
      }),
      writable: false,
      configurable: false,
      enumerable: false,
    });
  } catch (e) {
    window.__fk_hijack = {
      get pristine() { return _pristineExecute; },
      get trapped() { return _capturedTrapped; },
      get source()  { return _captureSource; },
    };
  }
})();
"""


def _inject(script: str, **kwargs: object) -> str:
    """Substitui marcadores no script JS pelos argumentos JSON-serializados."""
    for key, value in kwargs.items():
        placeholder = key.upper() + "_ARG"
        script = script.replace(placeholder, json.dumps(value, ensure_ascii=False))
    return script.replace("SELECTORS_ARG", json.dumps(_SELECTORS, ensure_ascii=False))


# ── Funções utilitárias (sem Playwright) ──────────────────────────────────────

async def find_chrome() -> bool:
    """Testa se Chrome está rodando com --remote-debugging-port. Retorna True se disponível."""
    try:
        loop = asyncio.get_event_loop()
        url = f"{DEBUGGING_URL}/json/version"
        data = await loop.run_in_executor(None, lambda: urllib.request.urlopen(url, timeout=2).read())  # noqa: S310
        info = json.loads(data)
        return bool(info.get("Browser") or info.get("webSocketDebuggerUrl"))
    except Exception:
        return False


async def get_flow_pages() -> list[dict]:
    """Lista abas abertas do Flow (sem conectar ainda com playwright)."""
    try:
        loop = asyncio.get_event_loop()
        url = f"{DEBUGGING_URL}/json"
        data = await loop.run_in_executor(None, lambda: urllib.request.urlopen(url, timeout=2).read())  # noqa: S310
        tabs: list[dict] = json.loads(data)
        result = []
        for tab in tabs:
            tab_url = tab.get("url", "")
            m = FLOW_URL_RE.search(tab_url)
            if m:
                result.append({"url": tab_url, "project_id": m.group(2), "id": tab.get("id")})
        return result
    except Exception:
        return []


# ── Sessão CDP reutilizável ────────────────────────────────────────────────────

class PlaywrightSession:
    """Sessão CDP reutilizável. Conecta ao Chrome, encontra ou abre a aba do Flow."""

    def __init__(self, debugging_url: str = DEBUGGING_URL) -> None:
        self._url = debugging_url
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    async def connect(self) -> None:
        """Conecta ao Chrome via CDP. Lança RuntimeError se Chrome não estiver rodando."""
        if not _playwright_available:
            raise RuntimeError(
                "playwright não instalado. Instale com: pip install playwright>=1.47"
            )
        if not await find_chrome():
            raise RuntimeError(
                f"Chrome não encontrado em {self._url}. "
                "Abra o Chrome com: chrome.exe --remote-debugging-port=9222 --profile-directory=Default"
            )
        self._playwright = await async_playwright().start()
        try:
            self._browser = await self._playwright.chromium.connect_over_cdp(self._url)
        except Exception as exc:
            await self._playwright.stop()
            self._playwright = None
            raise RuntimeError(f"Falha ao conectar ao Chrome via CDP: {exc}") from exc

    async def close(self) -> None:
        """Encerra a sessão sem fechar o Chrome."""
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:
                pass
            self._browser = None
        if self._playwright is not None:
            try:
                await self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

    async def get_flow_page(self, project_id: str | None = None) -> "Page":
        """Encontra aba do Flow. Lança RuntimeError descritivo se não encontrar."""
        if self._browser is None:
            raise RuntimeError("Sessão não conectada. Chame connect() antes.")
        contexts: list[BrowserContext] = self._browser.contexts
        if not contexts:
            raise RuntimeError(
                "Nenhum contexto de navegação encontrado. O Chrome precisa ter pelo menos uma janela aberta."
            )
        for ctx in contexts:
            for page in ctx.pages:
                try:
                    url = page.url
                except Exception:
                    continue
                m = FLOW_URL_RE.search(url)
                if m:
                    if project_id is None or m.group(2) == project_id:
                        await self._ensure_hijack_bypass(page)
                        return page
        if project_id:
            raise RuntimeError(
                f"Projeto do Flow {project_id!r} não encontrado nas abas abertas. "
                "Abra o projeto do Flow no Chrome e tente novamente."
            )
        raise RuntimeError(
            "Nenhuma aba com projeto do Flow encontrada. "
            "Abra um projeto em labs.google/fx/…/tools/flow/project/… e tente novamente."
        )

    async def _ensure_hijack_bypass(self, page: "Page") -> None:
        """Garante que a armadilha hijack_bypass está ativa na página."""
        try:
            await page.evaluate(_JS_HIJACK_BYPASS)
        except Exception:
            pass

    async def ping(self, project_id: str | None = None) -> dict:
        """Equivale ao AL_PING. Retorna {ok, href, projectId, editor}."""
        try:
            page = await self.get_flow_page(project_id)
            script = _inject(_JS_PING)
            result = await page.evaluate(script)
            return result
        except RuntimeError as exc:
            return {"ok": False, "href": None, "projectId": None, "editor": False, "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "href": None, "projectId": None, "editor": False, "error": f"Erro inesperado: {exc}"}

    async def prepare(self, project_id: str, text: str, refs: list[dict]) -> dict:
        """
        Equivale ao AL_PREPARE: limpa editor, remove anexos, cola imagens, escreve texto.
        refs = [{index, sha256, name, data_url}]  # data_url = 'data:image/..;base64,...'
        Retorna {ok, attached: [{index, sha256}], attachmentsInEditor: int, error?}
        """
        try:
            page = await self.get_flow_page(project_id)
            script = _inject(_JS_PREPARE, text=text, refs=refs)
            result = await page.evaluate(script)
            return result
        except RuntimeError as exc:
            return {"ok": False, "error": str(exc), "attached": []}
        except Exception as exc:
            return {"ok": False, "error": f"Erro ao preparar: {exc}", "attached": []}

    async def submit(self, project_id: str, text: str) -> dict:
        """
        Equivale ao AL_SUBMIT: clica em Criar (React fiber primeiro, depois sintético).
        Retorna {ok, confirmed, error?}
        """
        try:
            page = await self.get_flow_page(project_id)
            script = _inject(_JS_SUBMIT, text=text)
            result = await page.evaluate(script)
            return result
        except RuntimeError as exc:
            return {"ok": False, "confirmed": False, "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "confirmed": False, "error": f"Erro ao enviar: {exc}"}

    async def list_media(self, project_id: str) -> list[dict]:
        """
        Equivale ao AL_LIST_MEDIA: fetch /fx/api/trpc/flow.projectInitialData same-origin.
        Retorna [{name, kind, prompt, create_time, workflow_id}]
        """
        try:
            page = await self.get_flow_page(project_id)
            script = _inject(_JS_LIST_MEDIA, project_id=project_id)
            result = await page.evaluate(script)
            return result if isinstance(result, list) else []
        except RuntimeError as exc:
            raise RuntimeError(f"Não consegui ler as mídias do projeto do Flow: {exc}") from exc
        except Exception as exc:
            raise RuntimeError(f"Erro ao listar mídias: {exc}") from exc

    async def count_failures(self, project_id: str) -> dict:
        """Equivale ao AL_FAILURES. Retorna {count, reason}."""
        try:
            page = await self.get_flow_page(project_id)
            result = await page.evaluate(_JS_FAILURES)
            return result
        except Exception as exc:
            return {"count": 0, "reason": f"Erro ao contar falhas: {exc}"}

    async def fetch_image(self, project_id: str, media_name: str) -> bytes:
        """
        Equivale ao AL_FETCH_MEDIA: fetch same-origin via page.evaluate().
        Retorna bytes da imagem. Lança RuntimeError se não conseguir.
        """
        try:
            page = await self.get_flow_page(project_id)
            url = MEDIA_REDIRECT_URL + media_name
            script = _inject(_JS_FETCH_MEDIA, media_url=url)
            result = await page.evaluate(script)
            if not result.get("ok"):
                raise RuntimeError(
                    f"Não consegui buscar a imagem '{media_name}': {result.get('error', 'sem detalhe')}"
                )
            data_url: str = result["dataUrl"]
            # data:image/png;base64,<dados>
            _, b64 = data_url.split(",", 1)
            return base64.b64decode(b64)
        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(f"Erro ao buscar imagem '{media_name}': {exc}") from exc
