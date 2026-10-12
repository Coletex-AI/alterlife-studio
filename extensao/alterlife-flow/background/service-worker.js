/**
 * AlterLife Flow — service worker. Adaptado da ELTON FLOW 1.5.3 (Elton Machado): mantém o clique pelo React no
 * MAIN world (o Flow ignora cliques sintéticos) e a busca da mídia no contexto da própria aba do Flow (o Flow exige
 * Referer/Sec-Fetch same-origin). Retirados: downloads para a pasta do usuário e o documento offscreen — a imagem
 * vai direto ao estúdio pelo painel. Nada aqui fala com o estúdio nem guarda cookie ou senha.
 */

// Funções puras do painel (endereços do Gemini, X01), as mesmas testadas fora do navegador.
importScripts("../sidepanel/util.js");

// A abertura explícita pelo ícone usa o gesto que concede activeTab; abrir pela barra lateral não concede.
const configurarPainel = () => chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: false }).catch(() => {});
chrome.runtime.onInstalled.addListener(configurarPainel);
chrome.runtime.onStartup.addListener(configurarPainel);
configurarPainel();

// Depois da atualização automática, as abas já abertas do Flow e do Gemini ficam com o script antigo desligado e só
// voltavam com F5 (Coletex, 12/10: "A aba do Flow não respondeu" a cada 3 s). Reinjeta os scripts do mundo isolado;
// o do mundo MAIN (hijack_bypass) não depende da extensão e continua valendo na página.
async function reconectarAbasAbertas() {
  for (const cs of chrome.runtime.getManifest().content_scripts || []) {
    if (cs.world === "MAIN") continue;
    const abas = await chrome.tabs.query({ url: cs.matches }).catch(() => []);
    for (const aba of abas) {
      await chrome.scripting.executeScript({ target: { tabId: aba.id }, files: cs.js })
        .catch((e) => console.warn(`[AlterLife] reconectar aba ${aba.id}: ${e.message}`));
    }
  }
}
chrome.runtime.onInstalled.addListener(({ reason }) => {
  if (reason === "update") reconectarAbasAbertas();
});
chrome.action.onClicked.addListener(tab => {
  chrome.sidePanel.open({ tabId: tab.id }).catch(e => console.warn("[AlterLife] painel: " + e.message));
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
 * Fila de pacotes (modo direto): baixa o arquivo pelo endereço assinado EFETIVAMENTE exibido no editor da mídia
 * (flow-content.google/image/<uuid>…). Só GET, sem cookies; não deriva endereço nenhum a partir da prévia da grade.
 * Devolve tipo, tamanho e dimensões lidas dos bytes, para o estúdio conferir.
 */
async function baixarAssinado(url) {
  let endereco;
  try {
    endereco = new URL(String(url || ""));
  } catch (e) {
    return { ok: false, error: "endereço inválido" };
  }
  // Imagem (/image/…) ou vídeo (/video/…, a conferir no Flow real): sempre o host do conteúdo do Flow.
  if (endereco.protocol !== "https:" || endereco.hostname !== "flow-content.google" || !/^\/(image|video)\//.test(endereco.pathname)) {
    return { ok: false, error: "só baixo de https://flow-content.google/image|video/… (o arquivo exibido no editor)" };
  }
  try {
    const resp = await fetch(endereco.href, { credentials: "omit", cache: "no-store" });
    if (!resp.ok) return { ok: false, error: "HTTP " + resp.status };
    const blob = await resp.blob();
    const video = /^video\/(mp4|webm|quicktime)$/i.test(blob.type);
    if (!video && !/^image\/(jpeg|png|webp)$/i.test(blob.type)) return { ok: false, error: "tipo inesperado: " + (blob.type || "sem tipo") };
    let largura = null;
    let altura = null;
    if (!video) {
      const bmp = await createImageBitmap(blob);
      largura = bmp.width;
      altura = bmp.height;
      if (bmp.close) bmp.close();
    }
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return { ok: true, dataUrl: "data:" + blob.type + ";base64," + btoa(bin), type: blob.type, size: blob.size, largura, altura };
  } catch (e) {
    return { ok: false, error: String((e && e.message) || e) };
  }
}

/**
 * Vídeo: o editor do Flow não mostra o arquivo; ele vem pelo menu “Baixar mídia → 720p Tamanho original”, que o
 * NAVEGADOR baixa. Armada antes do clique, a captura pega o PRIMEIRO download que começar no prazo (só de MP4/vídeo),
 * deixa terminar e devolve o caminho no disco — o estúdio (local) lê o arquivo dali. Não cancela nem apaga nada.
 */
let downloadArmado = null;
function armarDownload(ms) {
  downloadArmado = new Promise((resolve) => {
    let item = null;
    let feito = false;
    const fim = (r) => {
      if (feito) return;
      feito = true;
      chrome.downloads.onCreated.removeListener(criado);
      chrome.downloads.onChanged.removeListener(mudou);
      clearTimeout(prazo);
      resolve(r);
    };
    const concluido = (id) =>
      chrome.downloads.search({ id }, (achados) => {
        const d = achados && achados[0];
        if (!d) return fim({ ok: false, error: "o download sumiu da lista do navegador" });
        if (!/^video\//i.test(d.mime || "") && !/\.(mp4|webm|mov)$/i.test(d.filename || "")) {
          return fim({ ok: false, error: `o download não é um vídeo (${d.mime || "sem tipo"})` });
        }
        fim({ ok: true, arquivo: d.filename, tamanho: d.fileSize, mime: d.mime, host: (() => { try { return new URL(d.finalUrl || d.url).hostname; } catch (e) { return null; } })() });
      });
    const criado = (d) => {
      if (item) return;
      item = d;
      if (d.state === "complete") concluido(d.id);
    };
    const mudou = (delta) => {
      if (!item || delta.id !== item.id || !delta.state) return;
      if (delta.state.current === "complete") concluido(item.id);
      else if (delta.state.current === "interrupted") fim({ ok: false, error: "o download foi interrompido" + (delta.error ? ` (${delta.error.current})` : "") });
    };
    chrome.downloads.onCreated.addListener(criado);
    chrome.downloads.onChanged.addListener(mudou);
    const prazo = setTimeout(() => fim({ ok: false, error: item ? "o download começou mas não terminou no prazo" : "nenhum download começou" }), ms);
  });
}

/**
 * Injetada no MAIN world da aba do Flow (fila de pacotes, “Enviar mídia”): arma por `ms` a CAPTURA da escolha de
 * arquivo que a página fizer — input file por click()/showPicker(), clique (de rótulo) que chegaria ao input, e
 * showOpenFilePicker — sem abrir a janela do Windows. O input capturado ganha `data-alterlife-captura` (e vai para o
 * documento, se estava solto) para o content script entregar o arquivo; showOpenFilePicker devolve o arquivo que o
 * content script mandou por postMessage. Tudo volta ao normal ao desarmar ou no fim do prazo.
 */
function armarCapturaDeArquivo(ms) {
  var w = window;
  if (w.__alterlifeCaptura) w.__alterlifeCaptura.desarmar();
  var html = document.documentElement;
  html.removeAttribute("data-alterlife-captura");
  var arquivo = null;
  var proto = HTMLInputElement.prototype;
  var origClick = proto.click;
  var origPicker = proto.showPicker;
  var origAbrir = w.showOpenFilePicker;
  function aoMensagem(e) {
    if (e.data && e.data.__alterlifeArquivo && e.data.file) arquivo = e.data.file;
  }
  function capturar(input) {
    input.setAttribute("data-alterlife-captura", "1");
    if (!input.isConnected) {
      input.style.display = "none";
      document.body.appendChild(input);
    }
    html.setAttribute("data-alterlife-captura", "input");
  }
  function aoClicar(e) {
    var t = e.target;
    if (t && t.tagName === "INPUT" && String(t.type).toLowerCase() === "file") {
      e.preventDefault();
      capturar(t);
    }
  }
  w.addEventListener("message", aoMensagem);
  w.addEventListener("click", aoClicar, true);
  proto.click = function () {
    if (String(this.type).toLowerCase() === "file") return void capturar(this);
    return origClick.apply(this, arguments);
  };
  if (origPicker) {
    proto.showPicker = function () {
      if (String(this.type).toLowerCase() === "file") return void capturar(this);
      return origPicker.apply(this, arguments);
    };
  }
  if (origAbrir) {
    w.showOpenFilePicker = function () {
      html.setAttribute("data-alterlife-captura", "seletor");
      return new Promise(function (resolve, reject) {
        var fim = Date.now() + 10000;
        (function espera() {
          if (arquivo) return resolve([{ kind: "file", name: arquivo.name, getFile: function () { return Promise.resolve(arquivo); } }]);
          if (Date.now() > fim) return reject(new DOMException("Sem arquivo", "AbortError"));
          setTimeout(espera, 100);
        })();
      });
    };
  }
  var timer = setTimeout(desarmar, Math.max(1000, Math.min(ms || 20000, 30000)));
  function desarmar() {
    clearTimeout(timer);
    proto.click = origClick;
    if (origPicker) proto.showPicker = origPicker;
    if (origAbrir) w.showOpenFilePicker = origAbrir;
    w.removeEventListener("message", aoMensagem);
    w.removeEventListener("click", aoClicar, true);
    w.__alterlifeCaptura = null;
  }
  w.__alterlifeCaptura = { desarmar: desarmar };
  return { ok: true };
}

/**
 * Injetada no MAIN world da aba do Flow (fila de pacotes): lê o texto que o EDITOR guarda (ProseMirror, pela
 * `pmViewDesc` do campo da caixa da grade), para conferir que o texto colado entrou no estado e não só na tela.
 * Só leitura.
 */
function lerEstadoDoEditor() {
  var caixas = Array.from(document.querySelectorAll("flow-base-prompt-box")).filter(function (b) {
    return !b.closest("flow-creative-agent-prompt-box") && !b.closest("flow-edit-image-prompt-box") && !b.closest("flow-editor-page");
  });
  var campo = null;
  for (var i = 0; i < caixas.length && !campo; i++) {
    var c = caixas[i].querySelector("flow-rich-text-editor [contenteditable='true']");
    if (c && c.getBoundingClientRect().width > 1) campo = c;
  }
  if (!campo) return { ok: false, error: "não achei o campo da caixa da grade" };
  var desc = campo.pmViewDesc;
  if (desc && desc.node && typeof desc.node.textContent === "string") {
    return { ok: true, estado: "ProseMirror", texto: desc.node.textContent };
  }
  return { ok: true, estado: null };
}

function desarmarCapturaDeArquivo() {
  if (window.__alterlifeCaptura) window.__alterlifeCaptura.desarmar();
  return { ok: true };
}

/**
 * Entrada CONFIÁVEL (isTrusted) na aba do Flow pela API chrome.debugger: o Flow só aceita o envio por eventos de
 * verdade (o Enter manual do usuário funcionou; eventos criados pela página foram ignorados). Anexa à aba só agora,
 * manda UMA ação e solta logo depois. Enquanto anexado, o Edge mostra a faixa “começou a depurar este navegador”.
 * Ações: "enter" (Enter no elemento com foco — o campo do comando) e "clique" (no ponto x,y da janela, em px CSS).
 * Usado só para enviar e para o botão de apagar a caixa; nada de RPC, token ou reCAPTCHA.
 */
/** Aba que estava à frente antes de trazermos o Gemini, por janela (para devolver depois do envio). */
const abaAnteriorPorJanela = new Map();

async function alternarVisibilidade(tabId, mostrar) {
  try {
    const aba = await chrome.tabs.get(tabId);
    const janela = await chrome.windows.get(aba.windowId);
    if (mostrar) {
      if (janela.state === "minimized") return { ok: false, error: "a janela do navegador com o Gemini está minimizada" };
      if (!aba.active) {
        const [frente] = await chrome.tabs.query({ windowId: aba.windowId, active: true });
        if (frente && frente.id !== tabId) abaAnteriorPorJanela.set(aba.windowId, frente.id);
        await chrome.tabs.update(tabId, { active: true });
      }
      return { ok: true, trouxe: !aba.active };
    }
    const anterior = abaAnteriorPorJanela.get(aba.windowId);
    abaAnteriorPorJanela.delete(aba.windowId);
    // Só devolve se o Gemini ainda é a aba da frente: se a pessoa trocou de aba nesse meio-tempo, não mexe.
    if (anterior && aba.active) await chrome.tabs.update(anterior, { active: true }).catch(() => {});
    return { ok: true, devolveu: Boolean(anterior && aba.active) };
  } catch (e) {
    return { ok: false, error: String(e?.message || e) };
  }
}

async function entradaConfiavel(tabId, acao) {
  const alvo = { tabId };
  const mandar = (metodo, params) => chrome.debugger.sendCommand(alvo, metodo, params);
  try {
    await chrome.debugger.attach(alvo, "1.3");
  } catch (e) {
    return { ok: false, anexou: false, error: "não consegui usar a entrada confiável (" + String(e?.message || e) + ")" };
  }
  try {
    await mandar("Emulation.setFocusEmulationEnabled", { enabled: true }).catch(() => {});
    if (acao.tipo === "enter") {
      const tecla = { key: "Enter", code: "Enter", windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13 };
      await mandar("Input.dispatchKeyEvent", { type: "keyDown", ...tecla, text: "\r", unmodifiedText: "\r" });
      await mandar("Input.dispatchKeyEvent", { type: "keyUp", ...tecla });
    } else if (acao.tipo === "clique") {
      const x = Number(acao.x);
      const y = Number(acao.y);
      if (!Number.isFinite(x) || !Number.isFinite(y)) throw new Error("coordenadas inválidas");
      await mandar("Input.dispatchMouseEvent", { type: "mouseMoved", x, y });
      await mandar("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", buttons: 1, clickCount: 1 });
      await mandar("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", buttons: 0, clickCount: 1 });
    } else {
      throw new Error("ação desconhecida");
    }
    await mandar("Emulation.setFocusEmulationEnabled", { enabled: false }).catch(() => {});
    return { ok: true, anexou: true };
  } catch (e) {
    return { ok: false, anexou: true, error: String(e?.message || e) };
  } finally {
    await chrome.debugger.detach(alvo).catch(() => {});
  }
}

/** Só captura a aba Flow ativa solicitada; troca de aba/navegação durante a captura descarta o PNG. */
async function capturarAba(msg) {
  let mudou = false;
  const ativou = info => { if (info.windowId === msg.windowId && info.tabId !== msg.tabId) mudou = true; };
  const atualizou = (id, info) => { if (id === msg.tabId && (info.url || info.status === "loading")) mudou = true; };
  chrome.tabs.onActivated.addListener(ativou);
  chrome.tabs.onUpdated.addListener(atualizou);
  try {
    const antes = await chrome.tabs.get(msg.tabId);
    if (!antes.active || antes.windowId !== msg.windowId || !/^https:\/\/(?:flow\.google\.com\/|labs\.google\/fx\/)/.test(antes.url || "")) {
      throw new Error("a aba Flow solicitada não está ativa; sem captura");
    }
    const dataUrl = await chrome.tabs.captureVisibleTab(msg.windowId, { format: "png" });
    const depois = await chrome.tabs.get(msg.tabId);
    if (mudou || !depois.active || depois.url !== antes.url || depois.windowId !== antes.windowId) {
      throw new Error("a aba mudou durante a captura; PNG descartado");
    }
    return { ok: true, dataUrl };
  } catch (e) {
    return { ok: false, error: String(e?.message || e) };
  } finally {
    chrome.tabs.onActivated.removeListener(ativou);
    chrome.tabs.onUpdated.removeListener(atualizou);
  }
}

/**
 * Gemini Imagens (X01): baixa a imagem gerada exibida na conversa. O lh3.googleusercontent.com não manda CORS para
 * gemini.google.com, e o arquivo só sai para a sessão do navegador: a extensão (host_permission) busca com as
 * credenciais do próprio navegador. Tenta o tamanho cheio antes do exibido e devolve as dimensões lidas dos bytes.
 */
async function baixarImagemGemini(src) {
  let endereco;
  try {
    endereco = new URL(String(src || ""));
  } catch (e) {
    return { ok: false, error: "endereço inválido" };
  }
  if (endereco.protocol !== "https:" || !/(^|\.)googleusercontent\.com$/.test(endereco.hostname)) {
    return { ok: false, error: "só baixo imagem gerada de https://*.googleusercontent.com/" };
  }
  const tentativas = [];
  for (const url of self.ALUtil.enderecosTamanhoCheio(endereco.href)) {
    try {
      const resp = await fetch(url, { credentials: "include", cache: "no-store" });
      if (!resp.ok) {
        tentativas.push(`${self.ALUtil.resumoEndereco(url)}: HTTP ${resp.status} (final ${self.ALUtil.resumoEndereco(resp.url)})`);
        continue;
      }
      const blob = await resp.blob();
      if (!/^image\/(jpeg|png|webp)$/i.test(blob.type)) {
        tentativas.push(`${url.slice(-12)}: tipo ${blob.type || "sem tipo"}`);
        continue;
      }
      const bmp = await createImageBitmap(blob);
      const largura = bmp.width;
      const altura = bmp.height;
      if (bmp.close) bmp.close();
      const bytes = new Uint8Array(await blob.arrayBuffer());
      let bin = "";
      for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      const sufixo = /=[a-z0-9-]*$/i.exec(url);
      return { ok: true, dataUrl: "data:" + blob.type + ";base64," + btoa(bin), largura, altura,
        como_baixou: "googleusercontent " + (sufixo ? sufixo[0] : "exibido") +
          (resp.redirected ? " via " + self.ALUtil.resumoEndereco(resp.url) : ""), tentativas };
    } catch (e) {
      // Registro com host e primeiro trecho do caminho (sem o id longo): mostra se a falha vem de um redirecionamento
      // para outro domínio, de cookie ou de rede.
      tentativas.push(`${self.ALUtil.resumoEndereco(url)}: ${String((e && e.message) || e)}`);
    }
  }
  return { ok: false, error: "não consegui baixar a imagem gerada (" + tentativas.join("; ") + ")" };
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
  if (msg?.type === "AL_TRUSTED_INPUT") {
    // Só a aba do Flow que pediu (o content script da caixa da grade), uma ação por vez.
    const tabId = sender.tab?.id;
    if (!tabId) {
      sendResponse({ ok: false, error: "sem aba" });
      return;
    }
    entradaConfiavel(tabId, { tipo: msg.tipo, x: msg.x, y: msg.y }).then(sendResponse);
    return true;
  }
  if (msg?.type === "AL_GEMINI_VISIVEL") {
    // T68: aba do Gemini escondida não envia (4 de 4 tentativas lentas falharam em 11–12/10). Na hora do envio a
    // aba vem para a frente na própria janela; depois volta a aba que a pessoa estava usando, se ela não trocou.
    const tabId = sender.tab?.id;
    if (!tabId) {
      sendResponse({ ok: false, error: "sem aba" });
      return;
    }
    alternarVisibilidade(tabId, Boolean(msg.mostrar)).then(sendResponse);
    return true;
  }
  if (msg?.type === "AL_EDITOR_STATE") {
    const tabId = sender.tab?.id;
    if (!tabId) {
      sendResponse({ ok: false, error: "sem aba" });
      return;
    }
    chrome.scripting
      .executeScript({ target: { tabId }, world: "MAIN", func: lerEstadoDoEditor })
      .then((results) => sendResponse(results?.[0]?.result || { ok: false, error: "sem resultado" }))
      .catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
    return true;
  }
  if (msg?.type === "AL_ARM_FILE_CAPTURE" || msg?.type === "AL_DISARM_FILE_CAPTURE") {
    // Só a aba do Flow que pediu (content script), no mundo da página.
    const tabId = sender.tab?.id;
    if (!tabId) {
      sendResponse({ ok: false, error: "sem aba" });
      return;
    }
    const arma = msg.type === "AL_ARM_FILE_CAPTURE";
    chrome.scripting
      .executeScript({ target: { tabId }, world: "MAIN", func: arma ? armarCapturaDeArquivo : desarmarCapturaDeArquivo, args: arma ? [msg.ms || 20000] : [] })
      .then((results) => sendResponse(results?.[0]?.result || { ok: false, error: "sem resultado" }))
      .catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
    return true;
  }
  if (msg?.type === "AL_FETCH_SIGNED") {
    baixarAssinado(msg.url).then(sendResponse);
    return true;
  }
  if (msg?.type === "AL_GEMINI_FETCH") {
    baixarImagemGemini(msg.url).then(sendResponse);
    return true;
  }
  if (msg?.type === "AL_DOWNLOAD_ARM") {
    armarDownload(Math.min(Number(msg.ms) || 300000, 15 * 60000));
    sendResponse({ ok: true });
    return;
  }
  if (msg?.type === "AL_DOWNLOAD_WAIT") {
    (downloadArmado || Promise.resolve({ ok: false, error: "a captura do download não estava armada" })).then(sendResponse);
    return true;
  }
  if (msg?.type === "AL_CAPTURE_TAB") {
    // activeTab já existe no manifesto; não pedir <all_urls> nem ativar outra aba.
    capturarAba(msg).then(sendResponse);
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
