/**
 * AlterLife Flow — inspeção da tela do Flow, SÓ DE LEITURA.
 *
 * Responde a uma única mensagem (AL_INSPECT) e devolve uma descrição da página: candidatos a campo do prompt,
 * entradas de arquivo, botões (com a marca “parece enviar”), menus e seletores, imagens e vídeos da conversa e as
 * chamadas de rede já carregadas (só endereço, sem query string). Travas:
 *  - não clica, não foca, não digita, não cola, não anexa, não muda nada na página;
 *  - do campo do prompt lê só o tipo e o tamanho do texto, nunca o conteúdo;
 *  - endereços sem query string nem fragmento; nada de cookie, token ou valor de atributo data-*.
 * Do painel de conversa lê só o texto já visível (mensagens e respostas), para comparar com o texto do pacote.
 * Este arquivo não tem nenhuma chamada de ação (click, focus, dispatchEvent, execCommand, value =): um teste confere.
 */
(function () {
  "use strict";
  if (globalThis.__alterlifeInspect) return;
  globalThis.__alterlifeInspect = true;

  // Botões que podem enviar ou gerar: a inspeção só os MARCA; nunca há clique em nenhum elemento.
  const SEND_RE = /\b(criar|create|gerar|generate|enviar|send|submit|executar|run|produzir|make)\b/i;
  const MAX_ITEMS = 120;

  const limpo = (texto, max = 80) => String(texto || "").replace(/\s+/g, " ").trim().slice(0, max);
  const semQuery = (url) => {
    const s = String(url || "");
    if (s.startsWith("data:")) return "data:(omitido)";
    if (s.startsWith("blob:")) return "blob:(omitido)";
    return s.split(/[?#]/)[0].slice(0, 300);
  };

  // innerText (o texto como aparece) quando existe; textContent como reserva.
  const textoDe = (el) => String(typeof el.innerText === "string" ? el.innerText : el.textContent || "");

  function caixa(el) {
    const r = el.getBoundingClientRect();
    return { x: Math.round(r.left), y: Math.round(r.top), largura: Math.round(r.width), altura: Math.round(r.height) };
  }

  function visivel(el) {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const st = getComputedStyle(el);
    return st.visibility !== "hidden" && st.display !== "none" && Number(st.opacity || 1) > 0.05;
  }

  /** Atributos que ajudam a montar seletor; de data-* só os NOMES (os valores podem trazer ids de sessão). */
  function atributos(el) {
    const out = {
      tag: el.tagName.toLowerCase(),
      id: el.id ? limpo(el.id, 60) : undefined,
      role: el.getAttribute("role") || undefined,
      aria_label: limpo(el.getAttribute("aria-label")) || undefined,
      title: limpo(el.getAttribute("title")) || undefined,
      placeholder: limpo(el.getAttribute("placeholder")) || undefined,
      type: el.getAttribute("type") || undefined,
      aria_haspopup: el.getAttribute("aria-haspopup") || undefined,
      aria_expanded: el.getAttribute("aria-expanded") || undefined,
      aria_pressed: el.getAttribute("aria-pressed") || undefined,
      aria_selected: el.getAttribute("aria-selected") || undefined,
      disabled: el.disabled === true || el.getAttribute("aria-disabled") === "true" || undefined,
      classes: limpo(el.className && typeof el.className === "string" ? el.className : "", 120) || undefined,
      data_attrs: Array.from(el.attributes).map((a) => a.name).filter((n) => n.startsWith("data-")).slice(0, 12),
      caixa: caixa(el),
      visivel: visivel(el),
    };
    if (!out.data_attrs.length) delete out.data_attrs;
    return out;
  }

  function rotulo(el) {
    return limpo(el.getAttribute("aria-label") || el.getAttribute("title") || el.innerText || el.textContent, 80);
  }

  function caminho(el) {
    // Caminho curto (até 5 níveis) para achar o elemento de novo na análise; só tags, ids e roles.
    const partes = [];
    for (let n = el, i = 0; n && n.nodeType === 1 && i < 5; n = n.parentElement, i++) {
      let p = n.tagName.toLowerCase();
      if (n.id) p += "#" + n.id.slice(0, 40);
      else if (n.getAttribute("role")) p += `[role="${n.getAttribute("role")}"]`;
      partes.unshift(p);
    }
    return partes.join(" > ");
  }

  function lista(seletor, montar) {
    const vistos = new Set();
    const out = [];
    for (const el of document.querySelectorAll(seletor)) {
      if (vistos.has(el) || out.length >= MAX_ITEMS) continue;
      vistos.add(el);
      out.push(montar(el));
    }
    return out;
  }

  function camposDeTexto() {
    return lista('[contenteditable="true"], [contenteditable=""], textarea, [role="textbox"], input[type="text"]', (el) => ({
      ...atributos(el),
      caminho: caminho(el),
      // Só o tamanho: o texto do prompt não sai daqui.
      texto_tamanho: (el.value !== undefined ? String(el.value) : el.textContent || "").length,
      slate: el.getAttribute("data-slate-editor") === "true" || undefined,
    }));
  }

  function entradasDeArquivo() {
    return lista('input[type="file"]', (el) => ({
      ...atributos(el), caminho: caminho(el), accept: limpo(el.getAttribute("accept"), 120), multiple: el.multiple,
    }));
  }

  function botoes() {
    return lista('button, [role="button"], [role="menuitem"], [role="option"], [role="tab"], a[href]', (el) => {
      const texto = rotulo(el);
      const icone = limpo(Array.from(el.querySelectorAll("i, span.material-icons, span.google-symbols, mat-icon"))
        .map((i) => i.textContent).join(" "), 40);
      return {
        ...atributos(el),
        rotulo: texto || undefined,
        icone: icone || undefined,
        href: el.tagName === "A" ? semQuery(el.getAttribute("href")) : undefined,
        parece_enviar: SEND_RE.test(texto + " " + icone + " " + (el.getAttribute("type") || "")),
        caminho: caminho(el),
      };
    });
  }

  function menusESeletores() {
    return lista('[role="combobox"], [role="listbox"], [role="menu"], [role="radiogroup"], [aria-haspopup], select, [role="switch"]', (el) => ({
      ...atributos(el),
      rotulo: rotulo(el) || undefined,
      opcoes_visiveis: Array.from(el.querySelectorAll('[role="option"], [role="menuitem"], [role="radio"], option'))
        .slice(0, 30).map((o) => rotulo(o)).filter(Boolean),
      caminho: caminho(el),
    }));
  }

  function midias() {
    const imagens = lista("img", (el) => ({
      tag: "img",
      src: semQuery(el.currentSrc || el.src),
      alt: limpo(el.alt) || undefined,
      natural: { largura: el.naturalWidth, altura: el.naturalHeight },
      caixa: caixa(el),
      visivel: visivel(el),
      // Botões próximos (até 4 níveis acima): onde ficam “baixar”, “mais opções”, “usar como referência”.
      botoes_perto: (() => {
        let n = el.parentElement;
        for (let i = 0; i < 4 && n; i++, n = n.parentElement) {
          const bs = n.querySelectorAll('button, [role="button"]');
          if (bs.length) return Array.from(bs).slice(0, 8).map((b) => rotulo(b)).filter(Boolean);
        }
        return [];
      })(),
      caminho: caminho(el),
    })).filter((i) => i.natural.largura >= 96 || i.caixa.largura >= 96);
    const videos = lista("video", (el) => ({
      tag: "video", src: semQuery(el.currentSrc || el.src), caixa: caixa(el), visivel: visivel(el), caminho: caminho(el),
    }));
    return { imagens, videos };
  }

  /**
   * Painel de conversa (tela nova do Flow): o texto VISÍVEL das mensagens já trocadas — as da pessoa e as do
   * assistente —, para comparar com o texto do pacote e saber se o Flow usa o texto como está ou o reescreve. O campo
   * de digitação fica de fora (só o tamanho dele, em campos_de_texto).
   */
  function conversa() {
    const campo = document.querySelector('[contenteditable="true"], textarea, [role="textbox"]');
    // O painel: o ancestral do campo que ocupa boa parte da altura da janela (sem passar do <body>).
    let painel = null;
    for (let n = campo && campo.parentElement; n && n !== document.body; n = n.parentElement) {
      if (n.getBoundingClientRect().height >= innerHeight * 0.5) {
        painel = n;
        break;
      }
    }
    if (!painel) return { achado: false, blocos: [] };
    const blocos = [];
    const vistos = new Set();
    for (const el of painel.querySelectorAll("p, li, pre, span, div, [role='article'], [role='listitem']")) {
      if (blocos.length >= 80 || (campo && (el === campo || el.contains(campo) || campo.contains(el)))) continue;
      if (!visivel(el)) continue;
      // Só blocos “folha” de texto: sem outro bloco com o mesmo texto dentro.
      const texto = textoDe(el).trim();
      if (texto.length < 20 || vistos.has(texto)) continue;
      const filhoIgual = Array.from(el.children).some((c) => textoDe(c).trim() === texto);
      if (filhoIgual) continue;
      vistos.add(texto);
      blocos.push({ texto_longo: texto.slice(0, 6000), tamanho: texto.length, caixa: caixa(el), caminho: caminho(el) });
    }
    return {
      achado: true,
      titulo: (() => { const h = painel.querySelector("h1, h2, h3, [role='heading']"); return h ? limpo(textoDe(h), 120) || undefined : undefined; })(),
      caixa: caixa(painel),
      caminho: caminho(painel),
      blocos,
    };
  }

  /** Menu à esquerda (Todas as mídias, Personagens, Cenas, Ferramentas, Lixeira…) e o que a grade mostra. */
  function navegacao() {
    const itens = lista("nav a, nav button, aside a, aside button, [role='navigation'] a, [role='navigation'] button, [role='tab']",
      (el) => ({ rotulo: rotulo(el), selecionado: el.getAttribute("aria-selected") === "true" || el.getAttribute("aria-current") || undefined, caixa: caixa(el) }));
    const textosDeMidia = lista("img[alt], img[title], [role='img'][aria-label], video[title]", (el) => ({
      tag: el.tagName.toLowerCase(),
      alt: limpo(el.getAttribute("alt"), 2000) || undefined,
      title: limpo(el.getAttribute("title"), 2000) || undefined,
      aria_label: limpo(el.getAttribute("aria-label"), 2000) || undefined,
      caixa: caixa(el),
    })).filter((m) => (m.alt || m.title || m.aria_label || "").length >= 20);
    return { itens, textos_de_midia: textosDeMidia };
  }

  function redeCarregada() {
    // Performance API: o que a página já carregou. Só tipo e endereço sem query (o método não aparece aqui).
    return performance.getEntriesByType("resource")
      .filter((e) => e.initiatorType === "fetch" || e.initiatorType === "xmlhttprequest")
      .slice(-300)
      .map((e) => ({ tipo: e.initiatorType, caminho: semQuery(e.name), inicio_ms: Math.round(e.startTime) }));
  }

  function estrutura() {
    const titulos = lista("h1, h2, h3, [role='heading']", (el) => ({ tag: el.tagName.toLowerCase(), texto: rotulo(el) }));
    const regioes = lista("main, nav, header, footer, aside, [role='main'], [role='dialog'], [role='region'], form",
      (el) => ({ ...atributos(el), rotulo: limpo(el.getAttribute("aria-label")) || undefined, caminho: caminho(el) }));
    return { titulos, regioes };
  }

  function edicaoDeVideo() {
    const S = globalThis.FLOW_VIDEO_EDIT_SELECTORS;
    if (!S) return { seletores: "não conferidos" };
    const campos = lista(`${S.box} ${S.editor}`, el => ({
      ...atributos(el), caminho: caminho(el), texto_tamanho: textoDe(el).length,
    }));
    return {
      seletores: S.status,
      campos,
      compositores: lista(S.box, (el) => ({ ...atributos(el), caminho: caminho(el) })),
      envio_video: entradasDeArquivo().filter((e) => /video|mp4/i.test(e.accept)),
      adicionar: lista(S.add, el => ({ ...atributos(el), caminho: caminho(el) })),
      anexos: lista(`${S.source}, ${S.reference}`, (el) => ({
        ...atributos(el), caminho: caminho(el),
        tipo: el.matches(S.source) ? "video" : "image",
        midias: Array.from(el.querySelectorAll(S.media)).map((m) => ({
          tag: m.tagName.toLowerCase(), src: semQuery(m.currentSrc || m.src),
        })),
      })),
      configuracoes: menusESeletores(),
      controles: botoes().filter((b) => /omni|720p|\d+\s?s\b|[×x]1|configura|settings/i.test(b.rotulo || "")),
    };
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id || message?.type !== "AL_INSPECT") return;
    try {
      const { imagens, videos } = midias();
      sendResponse({
        ok: true,
        relatorio: {
          pagina: {
            endereco: semQuery(location.href),
            titulo: limpo(document.title, 120),
            janela: { largura: innerWidth, altura: innerHeight, escala: devicePixelRatio },
            idioma: document.documentElement.lang || undefined,
          },
          elementos: {
            campos_de_texto: camposDeTexto(),
            entradas_de_arquivo: entradasDeArquivo(),
            botoes: botoes(),
            menus_e_seletores: menusESeletores(),
            imagens,
            videos,
          },
          estrutura: estrutura(),
          conversa: conversa(),
          navegacao: navegacao(),
          edicao_de_video: edicaoDeVideo(),
          rede: { carregadas: redeCarregada() },
          travas: [
            "nada foi clicado, focado, digitado, colado ou anexado",
            "do campo de digitação do prompt só o tamanho do texto",
            "da conversa, só o texto já visível na tela (para comparar com o texto do pacote)",
            "endereços sem query string; sem cookies, tokens ou valores de data-*",
          ],
        },
      });
    } catch (e) {
      sendResponse({ ok: false, error: String(e?.message || e) });
    }
  });
})();
