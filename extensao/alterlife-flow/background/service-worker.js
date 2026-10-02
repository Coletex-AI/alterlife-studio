/**
 * AlterLife Flow — service worker. Adaptado da ELTON FLOW 1.5.3 (Elton Machado): mantém o clique pelo React no
 * MAIN world (o Flow ignora cliques sintéticos) e a busca da mídia no contexto da própria aba do Flow (o Flow exige
 * Referer/Sec-Fetch same-origin). Retirados: downloads para a pasta do usuário e o documento offscreen — a imagem
 * vai direto ao estúdio pelo painel. Nada aqui fala com o estúdio nem guarda cookie ou senha.
 */

chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
});
chrome.runtime.onStartup.addListener(() => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
});

/** Injetada no MAIN world: chama o onSubmit/onClick do React do botão marcado (do original). */
function reactFiberSubmit(token, markerAttr) {
  var el = document.querySelector("[" + markerAttr + '="' + token + '"]');
  if (!el) return { ok: false, reason: "element not found in MAIN world" };
  var fiberKey = Object.keys(el).find(function (k) {
    return k.startsWith("__reactFiber$") || k.startsWith("__reactInternalInstance$");
  });
  if (!fiberKey) return { ok: false, reason: "no React fiber on element" };
  var fiber = el[fiberKey];
  var depth = 0;
  var onSubmit = null;
  var onClick = null;
  while (fiber && depth < 30) {
    var props = fiber.memoizedProps;
    if (props) {
      if (!onSubmit && typeof props.onSubmit === "function") onSubmit = props.onSubmit;
      if (!onClick && typeof props.onClick === "function") onClick = props.onClick;
    }
    fiber = fiber.return;
    depth++;
  }
  if (onSubmit) {
    try {
      onSubmit(true);
      return { ok: true, method: "onSubmit" };
    } catch (e) {
      /* tenta onClick */
    }
  }
  if (onClick) {
    try {
      var rect = el.getBoundingClientRect();
      onClick({
        type: "click", target: el, currentTarget: el, clientX: rect.left + rect.width / 2,
        clientY: rect.top + rect.height / 2, button: 0, isTrusted: true, preventDefault: function () {},
        stopPropagation: function () {}, isPropagationStopped: function () { return false; },
        isDefaultPrevented: function () { return false; }, nativeEvent: { type: "click", isTrusted: true },
      });
      return { ok: true, method: "onClick" };
    } catch (e) {
      return { ok: false, reason: "onClick threw: " + e.message };
    }
  }
  return { ok: false, reason: "neither onSubmit nor onClick found" };
}

/** Injetada no MAIN world da aba do Flow: busca a mídia como a própria página e devolve data URL (do original). */
async function fetchMediaAsDataUrl(url) {
  var tentativas = 5;
  var espera = 4000;
  var ultimo = "";
  for (var t = 1; t <= tentativas; t++) {
    try {
      var resp = await fetch(url, { credentials: "same-origin" });
      if (resp.ok) {
        var blob = await resp.blob();
        if (/text\/html/i.test(blob.type)) ultimo = "o Flow devolveu HTML";
        else if (blob.size === 0) ultimo = "0 bytes";
        else {
          var dataUrl = await new Promise(function (res, rej) {
            var fr = new FileReader();
            fr.onload = function () { res(fr.result); };
            fr.onerror = function () { rej(fr.error || new Error("FileReader falhou")); };
            fr.readAsDataURL(blob);
          });
          return { ok: true, dataUrl: dataUrl, type: blob.type, size: blob.size };
        }
      } else ultimo = "HTTP " + resp.status;
    } catch (e) {
      ultimo = String((e && e.message) || e);
    }
    if (t < tentativas) {
      await new Promise(function (r) { setTimeout(r, espera); });
      espera = Math.min(espera * 1.4, 12000);
    }
  }
  return { ok: false, error: "imagem não disponível no Flow após " + tentativas + " tentativas (" + ultimo + ")" };
}

// Caminho da 1.5.3, resolvido na origem da própria aba (flow.google.com ou labs.google). No endereço novo ainda não
// foi conferido no Flow real.
const MEDIA_REDIRECT_PATH = "/fx/api/trpc/media.getMediaUrlRedirect?name=";

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id) return;
  if (msg?.type === "AL_FETCH_MEDIA") {
    chrome.scripting
      .executeScript({
        target: { tabId: msg.tabId },
        world: "MAIN",
        func: fetchMediaAsDataUrl,
        args: [MEDIA_REDIRECT_PATH + encodeURIComponent(msg.name)],
      })
      .then((results) => sendResponse(results?.[0]?.result || { ok: false, error: "sem resultado" }))
      .catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
    return true;
  }
  if (msg?.type === "REACT_FIBER_CLICK") {
    const tabId = sender.tab?.id;
    if (!tabId) {
      sendResponse({ ok: false, reason: "no tab id" });
      return;
    }
    chrome.scripting
      .executeScript({ target: { tabId }, world: "MAIN", func: reactFiberSubmit, args: [msg.token, msg.markerAttr] })
      .then((results) => sendResponse(results?.[0]?.result || { ok: false, reason: "no result" }))
      .catch((e) => sendResponse({ ok: false, reason: String(e?.message || e) }));
    return true;
  }
});
