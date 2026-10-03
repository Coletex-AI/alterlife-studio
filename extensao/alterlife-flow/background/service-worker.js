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

/**
 * Injetada no MAIN world da aba do Flow, só durante a inspeção: anota MÉTODO e CAMINHO (sem query string, sem
 * cabeçalhos, sem corpo) das chamadas fetch/XHR que a própria página fizer por `ms` milissegundos e depois devolve
 * fetch e XMLHttpRequest.open como estavam. Não faz nenhuma chamada nem muda nenhum pedido.
 */
async function observarRede(ms) {
  var vistos = [];
  var semQuery = function (u) {
    try {
      var url = new URL(String(u), location.href);
      return url.origin + url.pathname;
    } catch (e) {
      return String(u).split(/[?#]/)[0].slice(0, 300);
    }
  };
  var anotar = function (metodo, u) {
    if (vistos.length < 400) vistos.push({ metodo: String(metodo || "GET").toUpperCase(), caminho: semQuery(u), em_ms: Math.round(performance.now()) });
  };
  var fetchOriginal = window.fetch;
  var openOriginal = XMLHttpRequest.prototype.open;
  var fetchAnotado = function (entrada, init) {
    try {
      var metodo = (init && init.method) || (entrada && entrada.method) || "GET";
      anotar(metodo, entrada && entrada.url ? entrada.url : entrada);
    } catch (e) { /* só anota */ }
    return fetchOriginal.apply(this, arguments);
  };
  window.fetch = fetchAnotado;
  XMLHttpRequest.prototype.open = function (metodo, u) {
    try { anotar(metodo, u); } catch (e) { /* só anota */ }
    return openOriginal.apply(this, arguments);
  };
  await new Promise(function (r) { setTimeout(r, Math.max(1000, Math.min(ms || 10000, 30000))); });
  if (window.fetch === fetchAnotado) window.fetch = fetchOriginal;
  XMLHttpRequest.prototype.open = openOriginal;
  return { ok: true, janela_ms: ms, observadas: vistos };
}

/**
 * Injetada no MAIN world da aba do Flow (fila de pacotes): baixa o ARQUIVO INTEIRO de uma opção. Tenta os endereços
 * na ordem e aceita o primeiro que vier como imagem maior que a prévia (lado maior > 512 px). Só leitura (GET).
 */
async function buscarInteiro(urls) {
  var erros = [];
  for (var i = 0; i < urls.length; i++) {
    try {
      var resp = await fetch(urls[i], { credentials: "include" });
      if (!resp.ok) { erros.push("HTTP " + resp.status); continue; }
      var blob = await resp.blob();
      if (!/^image\//i.test(blob.type)) { erros.push(blob.type || "sem tipo"); continue; }
      var bmp = await createImageBitmap(blob);
      var largura = bmp.width, altura = bmp.height;
      if (bmp.close) bmp.close();
      if (Math.max(largura, altura) <= 512) { erros.push("prévia " + largura + "×" + altura); continue; }
      var dataUrl = await new Promise(function (res, rej) {
        var fr = new FileReader();
        fr.onload = function () { res(fr.result); };
        fr.onerror = function () { rej(fr.error || new Error("FileReader falhou")); };
        fr.readAsDataURL(blob);
      });
      return { ok: true, dataUrl: dataUrl, largura: largura, altura: altura, tentativa: i };
    } catch (e) {
      erros.push(String((e && e.message) || e));
    }
  }
  return { ok: false, error: "não consegui o arquivo inteiro (" + erros.join("; ") + ")" };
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
  if (msg?.type === "AL_INSPECT_NETWORK") {
    // Inspeção só de leitura: escuta método e caminho por alguns segundos e desfaz.
    chrome.scripting
      .executeScript({ target: { tabId: msg.tabId }, world: "MAIN", func: observarRede, args: [msg.ms || 10000] })
      .then((results) => sendResponse(results?.[0]?.result || { ok: false, error: "sem resultado" }))
      .catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
    return true;
  }
  if (msg?.type === "AL_FETCH_FULL") {
    chrome.scripting
      .executeScript({ target: { tabId: msg.tabId }, world: "MAIN", func: buscarInteiro, args: [msg.urls || []] })
      .then((results) => sendResponse(results?.[0]?.result || { ok: false, error: "sem resultado" }))
      .catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
    return true;
  }
  if (msg?.type === "AL_CAPTURE_TAB") {
    // Captura da aba visível (PNG). Pede a aba do Flow em primeiro plano na janela dela.
    chrome.tabs
      .captureVisibleTab(msg.windowId, { format: "png" })
      .then((dataUrl) => sendResponse({ ok: true, dataUrl }))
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
