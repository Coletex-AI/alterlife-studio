/**
 * AlterLife Flow — MODO DIRETO do Flow (Agente desligado): fila a partir dos pacotes de imagens do estúdio.
 *
 * Usa só a caixa da GRADE (flow-base-prompt-box fora da do Agente e da de edição). Cada mensagem faz UMA etapa e
 * devolve o que viu; a ordem é do painel, e o “vou enviar” do estúdio vem imediatamente antes do clique em
 * “Iniciar geração” (clicar já gera e gasta). Travas:
 *  - um único ponto de clique comum (`clicar`), por motivos listados; nunca “Salvar”, “Tentar novamente” nem
 *    “Agente”; “Enviar mídia” só para subir uma imagem de apoio com a escolha de arquivo capturada; “Apagar comando”
 *    só para tirar o que a fila colocou depois de um envio não aceito;
 *  - o envio é só pela entrada CONFIÁVEL (chrome.debugger, `confiavel`): Enter no campo e, se nada mudar, um clique em
 *    “Iniciar geração” — o Flow ignora eventos criados pela página;
 *  - subida da imagem de apoio (quando não está no projeto): soltar na caixa → colar no campo → “Enviar mídia”, cada
 *    um conferido antes do seguinte;
 *  - configurações: a LEITURA lê o “Gatilho de configurações” e, se precisar abrir o menu, só lê e fecha (Esc); o
 *    AJUSTE (`ajustarConfiguracoes`) escolhe no menu o que a fila pede — mudar o menu não gera nem gasta — e a leitura
 *    seguinte, nova, é que confere antes de qualquer envio;
 *  - resultados: só blocos novos da grade (fora da linha de base, pelo RECURSO: `/video/<id>` e `/image/<id>` do mesmo
 *    id são o mesmo bloco); o editor da mídia é aberto só para ler o histórico e o endereço do arquivo exibido, e a
 *    página volta à grade;
 *  - nada de cookies, tokens ou download pela pasta Downloads: o painel busca o endereço exibido.
 * Seletores em selectors.js (FLOW_DIRECT_SELECTORS).
 */
(function () {
  "use strict";
  if (globalThis.__alterlifeDireto) return;
  globalThis.__alterlifeDireto = true;

  const S = globalThis.FLOW_DIRECT_SELECTORS;
  const ASPECTS = ["16:9", "4:3", "1:1", "3:4", "9:16"];
  const FALHAS_ANTES = "falhas-antes:";
  const norm = (t) => String(t || "").replace(/\s+/g, " ").trim();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const textOf = (el) => String(typeof el.innerText === "string" ? el.innerText : el.textContent || "");
  const semQuery = (u) => String(u || "").split(/[?#]/)[0];
  const idDoArquivo = (u) => (String(u || "").match(/\/(?:image|video)\/([0-9a-f-]{8,})/i) || [])[1] || null;

  function contaFlow() {
    if (location.hostname !== "flow.google.com") return null;
    const indice = Number((location.pathname.match(/^\/u\/(\d+)\//) || [])[1] || 0);
    // Só elementos de identidade visíveis; nunca confundir e-mail no prompt com a conta.
    const nos = Array.from(document.querySelectorAll("button[aria-label], [role='button'][aria-label], a[href*='accounts.google.com'], [role='menu']"))
      .filter(visivel);
    const texto = nos.map((el) => `${el.getAttribute("aria-label") || ""} ${textOf(el)}`).join(" ");
    const email = texto.match(/[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}/i)?.[0];
    return { indice, email_mascarado: email ? `${email[0]}***@${email.split("@")[1]}` : null };
  }

  async function caixaComEspera() {
    let box = caixa();
    for (let n = 1; !box && n <= 3; n++) {
      console.info(`[AlterLife] caixa da grade: nova tentativa ${n}/3 após 400 ms`);
      await sleep(400);
      box = caixa();
    }
    return box;
  }
  /**
   * Identidade de um bloco da grade, só para COMPARAR (abrir e baixar usam o endereço real). O mesmo recurso aparece
   * como /image/<uuid> (miniatura, pôster do vídeo) ou /video/<uuid>: os dois viram “flow-content.google:<uuid>”. Outro
   * host, id incompleto ou outro formato ficam como estão (nunca são juntados). Vale para linhas de base antigas.
   */
  function identidadeDaMidia(key) {
    const texto = String(key || "").split(/[?#]/)[0];
    const m = texto.match(/^https:\/\/flow-content\.google\/(?:image|video)\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/i);
    return m ? `flow-content.google:${m[1].toLowerCase()}` : texto;
  }
  const visivel = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const rotulo = (el) => norm(el.getAttribute("aria-label") || el.getAttribute("title") || textOf(el));
  // Texto sem os ícones: o Flow desenha ícones por ligadura, e o texto do botão vem “crop_free Frames”.
  const ICONES = "mat-icon, i, .material-icons, .material-icons-outlined, .material-symbols-outlined, .material-symbols-rounded, .google-symbols";
  function textoSemIcone(el) {
    const copia = el.cloneNode(true);
    copia.querySelectorAll(ICONES).forEach((i) => i.remove());
    return norm(copia.textContent);
  }
  // A opção do menu é a última palavra do texto (sobra de ícone antes não atrapalha): “crop_free Frames” → Frames.
  const opcaoE = (el, re) => new RegExp(`(?:^|\\s)(?:${re.source})$`, "i").test(textoSemIcone(el));
  // Só os elementos mais internos (o botão de dentro de um mat-button-toggle, não o invólucro).
  const folhas = (els) => els.filter((el) => !els.some((o) => o !== el && el.contains(o)));
  const selecionado = (el) =>
    ["aria-pressed", "aria-checked", "aria-selected"].some((a) => el.getAttribute(a) === "true") ||
    /\b(selected|checked|active|mat-button-toggle-checked|mat-mdc-button-toggle-checked|mdc-segmented-button--selected|mat-mdc-radio-checked)\b/.test(
      String(el.className || "") + " " + String(el.closest("mat-button-toggle")?.className || el.parentElement?.className || ""),
    );

  async function esperar(fn, ms = 8000, passo = 150) {
    const fim = Date.now() + ms;
    while (Date.now() < fim) {
      const v = fn();
      if (v) return v;
      await sleep(passo);
    }
    return null;
  }

  // “Enviar mídia” só com a captura da escolha de arquivo armada (nunca abre a janela do Windows).
  const SUBIR = "subir a imagem de apoio por “Enviar mídia” (captura armada)";
  let capturaArmada = false;

  const habilitado = (b) => !!b && !b.disabled && b.getAttribute("aria-disabled") !== "true";
  // Apagar a caixa só para tirar o que a própria fila colocou, depois de um envio NÃO aceito (apagar não é envio).
  const LIMPAR = "apagar o que a fila colocou na caixa (o envio não foi aceito)";
  // Pedido do usuário (03/10/2026): cada item começa da caixa VAZIA. O que sobrou (de um erro, de um teste à mão) é
  // apagado por “Apagar comando” antes de ajustar e anexar — senão um erro trava a fila ou mistura pedidos.
  const LIMPAR_INICIO = "apagar o que sobrou na caixa antes do item (a fila começa sempre da caixa vazia)";
  const motivoDeLimpeza = (m) => m === LIMPAR || m === LIMPAR_INICIO;

  /** Centro do elemento, em px CSS da janela (coordenadas da entrada confiável). */
  function centro(el) {
    if (el.scrollIntoView) el.scrollIntoView({ block: "nearest", inline: "nearest" });
    const r = el.getBoundingClientRect();
    return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) };
  }

  /** Foco no campo do comando com o cursor no fim (sem eventos de teclado). */
  function focarNoFim(ed) {
    ed.focus();
    const sel = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(ed);
    range.collapse(false);
    sel.removeAllRanges();
    sel.addRange(range);
  }

  /**
   * Entrada CONFIÁVEL pelo service worker (chrome.debugger): o Flow só aceita o envio por eventos de verdade.
   * Permitida só para: Enter no campo do comando e clique em “Iniciar geração” (motivo “enviar”), e clique em
   * “Apagar comando” (limpeza depois de envio não aceito). Durante o uso o Edge mostra a faixa de depuração.
   */
  async function confiavel(tipo, el, motivo) {
    if (!el) throw new Error("não achei o elemento para " + motivo);
    const r = rotulo(el);
    const ehEnviar = !!el.closest("flow-generate-icon-button") || /iniciar gera/i.test(r);
    const ehCampo = !!el.closest("flow-rich-text-editor") && el.isContentEditable;
    const ehApagar = /^apagar comando$/i.test(r);
    const permitido = motivo === "enviar" ? (tipo === "enter" ? ehCampo : tipo === "clique" && ehEnviar)
      : motivoDeLimpeza(motivo) && tipo === "clique" && ehApagar;  // prettier-ignore
    if (!permitido) throw new Error(`recusei a entrada confiável em “${r || el.tagName}” (${motivo})`);
    if (tipo === "enter") focarNoFim(el);
    const ponto = tipo === "clique" ? centro(el) : {};
    try {
      return (await chrome.runtime.sendMessage({ type: "AL_TRUSTED_INPUT", tipo, ...ponto })) || { ok: false, error: "sem resposta" };
    } catch (e) {
      return { ok: false, error: String(e?.message || e) };
    }
  }

  /**
   * Único lugar que clica com evento comum. Recusa a lista proibida (“Enviar mídia” só com a captura armada; “Apagar
   * comando” só para a limpeza depois de envio não aceito) e o botão de enviar (o envio é só pela entrada confiável).
   */
  function clicar(el, motivo) {
    if (!el) throw new Error("não achei o elemento para " + motivo);
    const r = rotulo(el);
    const subirPermitido = motivo === SUBIR && capturaArmada && /(?:^|\s)enviar m[ií]dia$/i.test(r);
    const limparPermitido = motivoDeLimpeza(motivo) && /^apagar comando$/i.test(r);
    if (S.neverClick.test(r) && !subirPermitido && !limparPermitido) throw new Error(`recusei clicar em “${r}” (${motivo})`);
    const ehEnviar = !!el.closest("flow-generate-icon-button") || /iniciar gera/i.test(r);
    if (ehEnviar) throw new Error(`recusei clicar no botão de enviar (${motivo}): o envio é só pela entrada confiável`);
    el.click();
  }

  function fecharMenu() {
    // Esc para menus/overlays (CDK); senão, o fundo do overlay. Nunca uma opção do menu.
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", code: "Escape", keyCode: 27, bubbles: true }));
    const fundo = document.querySelector(".cdk-overlay-backdrop");
    if (fundo) fundo.click();
  }

  // ── caixa ativa (grade) ───────────────────────────────────────────────────────────────────────────────────

  function caixa() {
    return Array.from(document.querySelectorAll(S.promptBox)).find(
      (b) => visivel(b) && !b.closest(S.agentBox) && !b.closest(S.editBox) && !b.closest(S.editorPage),
    ) || null;
  }

  /**
   * O Agente ligado troca a caixa (flow-creative-agent-prompt-box). Caixa do Agente visível = ligado; botão “Agente”
   * marcado na caixa da grade = ligado; caixa da grade sem a do Agente = desligado; sem caixa nenhuma = não sei.
   */
  function agenteLigado(box) {
    if (Array.from(document.querySelectorAll(S.agentBox)).some(visivel)) return true;
    const botao = box && Array.from(box.querySelectorAll("button")).find((b) => S.agentToggle.test(rotulo(b)));
    if (botao) return selecionado(botao);
    return box ? false : null;
  }

  const editor = (box) => box && box.querySelector(S.editor);
  // T45: o chip de VÍDEO do Flow não mostra <img> (teste real de 11/10, 21:11: subiu, entrou na caixa e foi dado como
  // “não carregou”). Vale imagem carregada, <video> com quadro/poster, <canvas> ou miniatura por background-image;
  // indicador de progresso no chip continua contando como “ainda não”.
  const anexoCarregado = (chip) => {
    // T49: sem a regra "indicador de progresso = não carregado" da T45: no Flow real o chip de vídeo mostra um
    // indicador enquanto processa, mesmo com a miniatura pronta (a .37, sem a regra, passou do passo 2 às 21:44).
    const img = chip.querySelector("img");
    if (img && img.complete && img.naturalWidth > 0) return true;
    const video = chip.querySelector("video");
    if (video && (video.readyState >= 1 || !!video.poster)) return true;
    if (chip.querySelector("canvas")) return true;
    return [chip, ...chip.querySelectorAll("*")].some((el) => /url\(/.test(getComputedStyle(el).backgroundImage || ""));
  };
  /** Pronto para seguir: miniatura carregada, ou chip de VÍDEO sem indicador de progresso (o id é conferido à parte). */
  // T48: o vídeo só vale com o id do arquivo já legível no chip (11/10 21:56: aceito cedo demais, a conferência seguinte
  // achou o anexo "ilegível").
  // T50: o chip de vídeo do Flow real não tem <img>, só <video src="https://flow-content.google/video/<id>…"> (22:14).
  const idDoChip = (chip) => {
    if (!chip) return null;
    const img = chip.querySelector("img");
    const deImg = idDoArquivo(img && (img.currentSrc || img.src));
    if (deImg) return deImg;
    const video = chip.querySelector("video");
    return idDoArquivo(video && (video.currentSrc || video.src || video.getAttribute("src") || video.poster));
  };
  const anexoPronto = (chip) => anexoCarregado(chip) || (chip.matches(S.videoChip) && !!idDoChip(chip));
  /** Para o Monitor: o começo do HTML do chip, quando ele não é reconhecido como carregado. */
  const resumoChip = (chip) => (chip?.outerHTML || "").replace(/\s+/g, " ").slice(0, 400);
  /**
   * Vídeo em Frames: os espaços “Início” e “Fim” na barra de ingredientes, PELA POSIÇÃO (o primeiro e o último em volta
   * do botão “Trocar o primeiro e o último frame”). Vazio é um botão com o rótulo; preenchido vira o chip “Elemento de
   * imagem”, sem o rótulo — por isso não dá para achar o espaço cheio pelo texto (inspeção de 04/10/2026).
   */
  function espacosDeQuadro(box) {
    const barra = box && box.querySelector(S.ingredientBar);
    if (!barra || !barra.querySelector(S.frameSwap)) return null;
    const espacos = Array.from(barra.querySelectorAll(`${S.chip}, ${S.frameEmpty}`)).filter((el) => !el.parentElement?.closest(S.chip));
    return espacos.length === 2 ? espacos : null;
  }
  function quadro(box, which) {
    if (!box) return null;
    const espacos = espacosDeQuadro(box);
    if (espacos) return which === "fim" ? espacos[1] : espacos[0];
    // Sem a barra de Frames: o espaço vazio pelo rótulo (aria-label ou texto).
    const re = which === "fim" ? S.frameEnd : S.frameStart;
    return Array.from(box.querySelectorAll("button, [role='button'], div, span"))
      .filter((el) => visivel(el) && (re.test(norm(el.getAttribute("aria-label") || "")) || (re.test(norm(el.textContent)) && !el.querySelector("button"))))
      .map((el) => el.closest("button, [role='button']") || el)[0] || null;
  }
  const quadroCheio = (el) => !!el && !!el.querySelector("img");
  const quadros = (box) => ["inicio", "fim"].map((w) => quadro(box, w)).filter(quadroCheio);
  // Anexos na caixa: os chips e, em Frames, os espaços preenchidos — sem contar duas vezes (o espaço cheio É um chip).
  const anexos = (box) => {
    if (!box) return [];
    const lista = Array.from(box.querySelectorAll(S.mediaChip));
    for (const q of quadros(box)) if (!lista.some((c) => c === q || c.contains(q) || q.contains(c))) lista.push(q);
    return lista;
  };
  const enviarBotao = (box) => box && box.querySelector(S.generateButton);

  // ── grade ─────────────────────────────────────────────────────────────────────────────────────────────────

  /** O elemento está dentro da área visível da janela (não só “visível” no layout). */
  const naJanela = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
  };

  function blocos() {
    return Array.from(document.querySelectorAll(`${S.tile}, ${S.videoTile}`))
      .filter((t) => !t.closest(S.editorPage) && !t.closest(S.historyPanel))
      .map((t, n) => {
        const img = t.querySelector("img");
        const video = t.querySelector("video");
        const src = img ? img.currentSrc || img.src : video ? video.poster || video.currentSrc || video.src || "" : "";
        const texto = norm(textOf(t));
        const falha = S.failure.test(texto) ? texto.slice(0, 300) : null;
        return {
          el: t,
          key: src ? semQuery(src) : `sem-imagem:${n}`,
          carregado: (!!img && img.complete && img.naturalWidth > 0) || (!img && !!video && video.readyState >= 2),
          motivo: S.progress.test(texto) ? `texto “${(texto.match(S.progress) || [])[0]}”` : t.querySelector("[role='progressbar'], mat-progress-bar, mat-progress-spinner") ? "barra de progresso" : !img && !video ? "sem imagem à vista" : "",
          // Gerando = indicador explícito, ou bloco sem imagem À VISTA. Fora da tela, a miniatura só não carregou
          // ainda (grade preguiçosa): contar isso como geração travava a fila em projetos com muitas mídias.
          progresso: !falha && (S.progress.test(texto) || !!t.querySelector("[role='progressbar'], mat-progress-bar, mat-progress-spinner") ||
            (!img && !video && naJanela(t))),
          // Para o diagnóstico: por que o bloco conta como “gerando”.
          falha,
        };
      });
  }

  /**
   * Leitura ATUAL dos anexos da caixa, na ordem da tela: posição, função (Início/Fim em Frames; elemento) e o id da
   * mídia lido na miniatura do anexo. É ela — não o que o preparo acumulou — que vale na conferência final (R1).
   */
  function lerAnexos(box = caixa()) {
    const inicio = quadro(box, "inicio");
    const fim = quadro(box, "fim");
    const funcao = (el) => {
      const mesmo = (q) => !!q && (q === el || q.contains(el) || el.contains(q));
      return quadroCheio(inicio) && mesmo(inicio) ? "inicio" : quadroCheio(fim) && mesmo(fim) ? "fim" : null;
    };
    return anexos(box).map((el, posicao) => {
      const img = el.querySelector("img");
      return { posicao, slot: funcao(el), file_id: idDoChip(el), carregado: anexoCarregado(el) };
    });
  }

  /** Edição de vídeo: a miniatura é IMG também no vídeo; identidade pelo id e tipo do chip, nunca pela posição. */
  function lerMidias() {
    return anexos(caixa()).map(el => {
      const img = el.querySelector("img");
      return { kind: el.matches(S.videoChip) ? "video" : "image",
        file_id: idDoChip(el), loaded: anexoPronto(el) };
    });
  }

  /**
   * Compara a leitura atual com o esperado: [{index, posicao, slot, ids}] (ids = o conferido e os equivalentes aceitos
   * daquela imagem). Devolve as divergências (vazio = confere). Troca de imagem, inversão, função trocada, anexo a mais
   * ou a menos e id ilegível divergem.
   */
  function divergenciasDosAnexos(lidos, esperados) {
    const out = [];
    if (lidos.length !== esperados.length) out.push(`a caixa tem ${lidos.length} anexo(s), o pacote ${esperados.length}`);
    for (const e of esperados) {
      const l = lidos.find((x) => x.posicao === e.posicao);
      const n = e.index + 1;
      if (!l) {
        out.push(`imagem ${n}: ausente na posição ${e.posicao + 1}`);
        continue;
      }
      if (!l.file_id) out.push(`imagem ${n}: id do anexo ilegível na posição ${e.posicao + 1}`);
      else if (!(e.ids || []).includes(l.file_id)) out.push(`imagem ${n}: na posição ${e.posicao + 1} está outra mídia (${l.file_id.slice(0, 8)})`);
      if ((l.slot || null) !== (e.slot || null)) out.push(`imagem ${n}: função ${l.slot || "elemento"} (esperada ${e.slot || "elemento"})`);
      if (!l.carregado) out.push(`imagem ${n}: anexo não carregado`);
    }
    return out;
  }

  function conferirAnexos({ esperados }) {
    const lidos = lerAnexos();
    return { ok: true, lidos, divergencias: divergenciasDosAnexos(lidos, esperados || []) };
  }

  function estado() {
    const box = caixa();
    const ed = editor(box);
    const botao = enviarBotao(box);
    return {
      ok: true,
      href: semQuery(location.href),
      caixa: !!box,
      agente_ligado: agenteLigado(box),
      texto_tamanho: ed ? norm(textOf(ed)).length : null,
      anexos: anexos(box).length,
      anexos_carregados: anexos(box).every(anexoCarregado),
      anexos_lidos: lerAnexos(box),
      enviar_disponivel: !!botao && !botao.disabled,
      // Linha de base: blocos com imagem (carregada ou não: a grade carrega aos poucos) + quantos blocos com falha já
      // havia (blocos sem imagem não têm chave estável).
      blocos: blocos().filter((b) => !b.falha && !b.key.startsWith("sem-imagem:")).map((b) => b.key)
        .concat([FALHAS_ANTES + blocos().filter((b) => b.falha).length]),
      blocos_em_progresso: blocos().filter((b) => b.progresso).length,
      em_progresso_detalhe: blocos().filter((b) => b.progresso).slice(0, 4).map((b) => `${b.el.tagName.toLowerCase()}: ${b.motivo}`),
    };
  }

  // ── configurações (só leitura) ────────────────────────────────────────────────────────────────────────────

  const MODELOS_DE_VIDEO = [
    [/omni\s*1\.1\s*flash/i, "Omni 1.1 Flash"], [/veo\s*3\.1\W*lite/i, "Veo 3.1 Lite"],
    [/veo\s*3\.1\W*fast/i, "Veo 3.1 Fast"], [/veo\s*3\.1\W*quality/i, "Veo 3.1 Quality"],
  ];  // prettier-ignore

  function lerTexto(texto) {
    const t = norm(texto);
    const modelo = (t.match(/nano banana (?:2 lite|2|pro)/i) || [])[0] || null;
    const video = MODELOS_DE_VIDEO.find(([re]) => re.test(t));
    const modo = /\bv[íi]deo\b/i.test(t) && !/\bimagem\b/i.test(t) ? "Vídeo" : /\bimagem\b/i.test(t) ? "Imagem" : null;
    return {
      mode: modo,
      aspect: (t.match(/(16:9|4:3|1:1|3:4|9:16)/) || [])[1] || null,
      count: Number((t.match(/\bx([1-4])\b/i) || [])[1]) || null,
      model: video ? video[1] : modelo ? modelo.replace(/\s+/g, " ").replace(/nano banana/i, "Nano Banana").replace(/lite/i, "Lite").replace(/pro/i, "Pro") : null,
      resolution: (t.match(/\b(360p|720p|1080p)\b/i) || [])[1] || null,
      duration_s: Number(((t.match(/\b(\d{1,2}(?:[.,]\d+)?)\s?s\b/) || [])[1] || "").replace(",", ".")) || null,
      video_mode: (t.match(/\b(frames|elementos)\b/i) || [])[1] ? (/frames/i.test(t) && !/elementos/i.test(t) ? "Frames" : /elementos/i.test(t) && !/frames/i.test(t) ? "Elementos" : null) : null,
    };
  }

  function lerCusto(raiz) {
    const textos = [raiz, ...raiz.querySelectorAll("*")].flatMap(el => [
      ...Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent),
      el.getAttribute("aria-label") || "",
    ]);
    // Um nó de texto por vez: “20 créditos” sozinho ou no fim da frase (“A geração vai usar 20 créditos”).
    // Nunca juntar nós vizinhos (“x2” + “20 créditos” viraria 220).
    const custos = [...new Set(textos.map(t => String(t).trim().match(/(?:^|\s)(\d+)\s*cr[ée]ditos?\.?$/i))
      .filter(Boolean).map(m => Number(m[1])))];
    if (custos.length > 1) throw new Error("créditos ambíguos; nada foi enviado");
    return custos.length ? [`${custos[0]} créditos`, String(custos[0])] : [];
  }

  // Leituras feitas pelo menu do gatilho. Reaproveitadas enquanto o gatilho mostrar o mesmo (modelo, ícone do
  // formato, quantidade), com os mesmos anexos na caixa e o Agente igual: o menu não abre a cada leitura.
  const leituras = new Map();
  const LEITURA_VALE_MS = 10 * 60 * 1000;

  /** O menu do gatilho, aberto à vista. */
  const menuDoGatilho = () =>
    Array.from(document.querySelectorAll(S.settingsPanel)).find(visivel) ||
    Array.from(document.querySelectorAll(".cdk-overlay-pane [role='dialog'], .cdk-overlay-pane mat-menu-content, .cdk-overlay-pane .settings, .cdk-overlay-pane"))
      .find((m) => visivel(m) && /(16:9|9:16)/.test(textOf(m))) || null;

  /** Fecha o menu do gatilho e confere que fechou: Esc/fundo; se continuar aberto, o próprio gatilho (alterna). */
  async function fecharGatilho(gatilho, menu, lista = null) {
    const fechado = () => !menuDoGatilho() && [menu, lista].every(el => !el || !el.isConnected || !visivel(el));
    fecharMenu();
    if (await esperar(fechado, 1500, 100)) return true;
    if (gatilho && visivel(gatilho)) clicar(gatilho, "fechar o gatilho de configurações");
    return !!(await esperar(fechado, 1500, 100));
  }

  // Diagnóstico do MESMO leitor do envio: só dados públicos do menu, sem HTML, data-*, prompt ou credenciais.
  function registrarMenu(raiz) {
    const opcoes = Array.from(raiz.querySelectorAll("button, [role='option'], [role='radio'], [role='tab'], [role='menuitem'], mat-option, mat-button-toggle"))
      .filter(visivel).map(el => ({
        tag: el.tagName.toLowerCase(), texto: textoSemIcone(el), texto_interno: textOf(el), papel: el.getAttribute("role"),
        aria_label: el.getAttribute("aria-label"), aria_checked: el.getAttribute("aria-checked"), aria_selected: el.getAttribute("aria-selected"),
        aria_pressed: el.getAttribute("aria-pressed"), selecionado: selecionado(el), desabilitado: !habilitado(el),
        classes: String(el.className || ""), classes_toggle: String(el.closest("mat-button-toggle")?.className || ""),
      }));
    // Estrutura plana: índices pai/filho preservam nós de texto vizinhos sem exceder a profundidade do Estúdio.
    const custo = [];
    const nos = new Map();
    const incluir = el => {
      if (!el || el === raiz.parentElement) return null;
      if (nos.has(el)) return nos.get(el);
      const pai = el === raiz ? null : incluir(el.parentElement);
      const indice = custo.length;
      nos.set(el, indice);
      custo.push({ indice, pai, tag: el.tagName.toLowerCase(), papel: el.getAttribute("role"),
        aria_label: el.getAttribute("aria-label"),
        filhos: Array.from(el.childNodes).map(n => n.nodeType === 3
          ? { tipo: "texto", texto: n.textContent } : { tipo: "elemento", tag: n.nodeName.toLowerCase() }) });
      return indice;
    };
    for (const el of [raiz, ...raiz.querySelectorAll("*")]) {
      if (visivel(el) && /cr[ée]ditos?/i.test([...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(" ") +
          " " + (el.getAttribute("aria-label") || ""))) incluir(el);
    }
    return { opcoes, custo };
  }
  function escaparMenu() {
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", code: "Escape", keyCode: 27, bubbles: true }));
  }

  /**
   * Lê a caixa (modo, modelo, formato, quantidade, Agente, custo). `fresco`: na conferência final de um VÍDEO (pago),
   * abre o menu de novo em vez de reaproveitar a última leitura — o gatilho não mostra o modelo, e trocar Omni 8 s por
   * Veo Lite 8 s não muda o gatilho.
   */
  async function lerConfiguracoes(fresco = false, registrar = false) {
    const inspecao = registrar ? { menu: null, modelos: null, fechado: false,
      acoes: "Somente abrir gatilho/lista; fechar com Escape, fundo ou gatilho, conferindo fechado; nenhuma opção, direito ou geração clicada." } : null;
    let resultado;
    const comInspecao = r => (resultado = inspecao ? { ...r, inspecao } : r);
    let menuAberto = null, listaAberta = null, gatilhoLido = null;
    try {
      const box = await caixaComEspera();
      const agente = agenteLigado(box);
      gatilhoLido = box?.querySelector(S.settingsTrigger) || null;
      if (!box) return comInspecao({ ok: false, grade_ausente: true, agent_on: agente, settings: null, cost_credits: null, cost_text: null, error: "não achei a caixa da grade (Agente ligado?)" });
      const gatilho = box.querySelector(S.settingsTrigger);
      if (!gatilho) throw new Error("não achei o “Gatilho de configurações” na caixa da grade");
      let lido = lerTexto(textOf(gatilho));
      let custo = lerCusto(box);
      const edicao = anexos(box).some(el => el.matches(S.videoChip));
      let fonte = "gatilho";
      const chave = [norm(textOf(gatilho)), anexos(box).length, agente].join("|");
      const completo = () => lido.mode && lido.aspect && lido.count && lido.model && custo.length &&
        (lido.mode !== "Vídeo" || (lido.video_mode && lido.resolution && lido.duration_s));
      // Nano Banana só gera imagem: o modo vem do modelo quando não dá para ler a aba marcada.
      const inferirModo = () => {
        if (!lido.mode && /nano banana/i.test(lido.model || "")) {
          lido.mode = "Imagem";
          fonte += " (modo pelo modelo)";
        }
      };
      inferirModo();
      let aviso = null;
      if (fresco || !completo()) {
        const guardada = fresco ? null : leituras.get(chave);
        if (guardada && Date.now() - guardada.em < LEITURA_VALE_MS) {
          lido = Object.assign({}, guardada.lido);
          custo = guardada.custo;
          fonte = "última leitura do menu (o gatilho não mudou)";
        } else {
          // Abre o menu do gatilho só para LER (modo, formato, quantidade, modelo, custo) e fecha conferindo.
          const existente = menuDoGatilho();
          if (!existente) clicar(gatilho, "abrir o gatilho de configurações (só leitura)");
          const menu = existente || await esperar(menuDoGatilho, 4000);
          menuAberto = menu;
          if (menu) {
            if (inspecao) inspecao.menu = registrarMenu(menu);
            const botoes = opcoesDoMenu(menu);
            const marcado = (re) => botoes.find((b) => opcaoE(b, re) && selecionado(b));
            const modo = marcado(/imagem|v[íi]deo/);
            const formato = marcado(/16:9|4:3|1:1|3:4|9:16/);
            const qtd = marcado(/x[1-4]/);
            const doMenu = lerTexto(textOf(menu));
            const familia = seletorDeModelo(menu);
            const modeloAtual = familia ? lerTexto(textoSemIcone(familia)).model : doMenu.model;
            const modo2 = marcado(/frames|elementos/);
            const resolucao = botoes.find((b) => /(360p|720p|1080p)/i.test(textoSemIcone(b)) && selecionado(b));
            const duracao = marcado(/\d{1,2}\s?s/);
            const modoLido = modo ? (/imagem/i.test(textoSemIcone(modo)) ? "Imagem" : "Vídeo") : lido.mode;
            lido = {
              mode: modoLido,
              aspect: formato ? (textoSemIcone(formato).match(/(16:9|4:3|1:1|3:4|9:16)$/) || [])[1] : lido.aspect,
              count: qtd ? Number((textoSemIcone(qtd).match(/x([1-4])$/i) || [])[1]) : lido.count,
              model: familia ? modeloAtual : lido.model || modeloAtual,
              ...(modoLido === "Vídeo"
                ? {
                    video_mode: modo2 ? (/frames$/i.test(textoSemIcone(modo2)) ? "Frames" : "Elementos") : lido.video_mode,
                    resolution: resolucao ? (textoSemIcone(resolucao).match(/(360p|720p|1080p)/i) || [])[1] : lido.resolution,
                    duration_s: edicao ? lerTexto(textOf(gatilho)).duration_s :
                      duracao ? Number(textoSemIcone(duracao).match(/(\d{1,2})\s?s$/i)[1]) : lido.duration_s,
                  }
                : {}),
            };
            const custoDoMenu = lerCusto(menu);
            custo = custoDoMenu.length ? custoDoMenu : custo;
            fonte = "gatilho e menu";
            inferirModo();
            if (inspecao) {
              const seletor = seletorDeModelo(menu);
              const abreLista = seletor && !seletor.matches("[role='option'], [role='radio'], [role='menuitem'], mat-option") &&
                (seletor.matches("[role='combobox'], mat-select") || /^(true|listbox|menu)$/.test(seletor.getAttribute("aria-haspopup") || ""));
              if (seletor && !abreLista) {
                inspecao.modelos = { opcoes: [], custo: [], erro: "não confirmei que o controle abre uma lista; preservei as opções" };
              }
              if (abreLista) {
                const anteriores = new Set(document.querySelectorAll(".cdk-overlay-pane"));
                clicar(seletor, "abrir a lista de modelos (só leitura)");
                const lista = await esperar(() => Array.from(document.querySelectorAll(".cdk-overlay-pane"))
                  .find(el => !anteriores.has(el) && visivel(el) && el.querySelector("[role='option'], [role='menuitem'], mat-option")) ||
                  (menu.querySelector("[role='listbox']") || null), 3000);
                inspecao.modelos = lista ? registrarMenu(lista) : { opcoes: [], custo: [], erro: "a lista de modelos não abriu" };
                listaAberta = lista;
                escaparMenu();
                await esperar(() => !lista || !lista.isConnected || !visivel(lista), 1500, 100);
              }
            }
            if (!inspecao && !(await fecharGatilho(gatilho, menu))) aviso = "o menu do gatilho de configurações ficou aberto; feche à mão";
            leituras.set(chave, { lido: Object.assign({}, lido), custo, em: Date.now() });
          } else {
            if (!inspecao) fecharMenu();
            aviso = "o menu do gatilho de configurações não abriu";
          }
        }
      }
      if (lido.mode !== "Vídeo") {
        delete lido.video_mode;
        delete lido.resolution;
        delete lido.duration_s;
      }
      return comInspecao({
        ok: true, settings: lido, agent_on: agente, fonte, message: aviso,
        cost_credits: custo.length ? Number(custo[1]) : null,
        cost_text: custo.length ? custo[0] : null,
      });
    } catch (e) {
      if (!inspecao) throw e;
      return comInspecao({ ok: false, error: String(e?.message || e) });
    } finally {
      if (inspecao) {
        inspecao.fechado = await fecharGatilho(gatilhoLido, menuAberto, listaAberta);
        inspecao.completa = !!(resultado?.ok && !resultado.message && inspecao.menu &&
          inspecao.modelos && !inspecao.modelos.erro && inspecao.fechado && resultado.settings?.model &&
          resultado.settings.mode && resultado.settings.aspect && resultado.settings.count &&
          typeof resultado.agent_on === "boolean" && Number.isInteger(resultado.cost_credits) &&
          (resultado.settings.mode !== "Vídeo" ||
            (resultado.settings.video_mode && resultado.settings.resolution && resultado.settings.duration_s)));
        if (!inspecao.fechado && resultado) {
          resultado.ok = false;
          resultado.message = "o menu ou a lista de modelos ficou aberto; leitura incompleta";
        }
      }
    }
  }

  /** As opções visíveis do menu do gatilho (abas, toggles, rádios), só as mais internas. */
  function opcoesDoMenu(menu) {
    return folhas(Array.from(menu.querySelectorAll("button, [role='tab'], [role='radio'], [role='option'], mat-button-toggle")).filter(visivel));
  }

  const MODELOS = [
    ...MODELOS_DE_VIDEO, [/nano banana 2 lite/i, "Nano Banana 2 Lite"], [/nano banana pro/i, "Nano Banana Pro"],
    [/nano banana 2(?!\s*lite)/i, "Nano Banana 2"],
  ];  // prettier-ignore
  const reDoModelo = (nome) => (MODELOS.find(([, n]) => n === nome) || [])[0] || null;
  /** O seletor de modelo do menu: o elemento que mostra o nome de um modelo conhecido e abre a lista. */
  const seletorDeModelo = (menu) =>
    Array.from(menu.querySelectorAll(S.modelFamily)).find(visivel) ||
    folhas(Array.from(menu.querySelectorAll("button, [role='combobox'], [aria-haspopup], mat-select")).filter(visivel))
      .find((el) => MODELOS.some(([re]) => re.test(textoSemIcone(el)))) || null;

  /**
   * Ajusta a caixa ao que a fila pede, escolhendo no menu do gatilho: modo, Frames/Elementos, formato, modelo,
   * resolução e quantidade; duração só sem vídeo-fonte. Na edição, confere a duração do gatilho sem ajustá-la.
   * Mudar o menu não gera nem gasta; só “Iniciar geração” gasta, pela entrada confiável após aceite do estúdio.
   */
  let ajustandoConfiguracoes = false;
  async function ajustarConfiguracoes(desejado, midiasEsperadas = null) {
    const edicao = midiasEsperadas !== null;
    if (ajustandoConfiguracoes) throw new Error("já estou ajustando as configurações; nada foi enviado");
    if (!desejado || !["Imagem", "Vídeo"].includes(desejado.mode) || (!edicao && !ASPECTS.includes(desejado.aspect)) ||
        !Number.isInteger(desejado.count) || desejado.count < 1 || desejado.count > 4 || !reDoModelo(desejado.model) ||
        (edicao && (desejado.mode !== "Vídeo" || !Array.isArray(midiasEsperadas) || midiasEsperadas.filter(a => a.kind === "video").length !== 1)) ||
        (desejado.mode === "Vídeo" && ((!edicao && !["Frames", "Elementos"].includes(desejado.video_mode)) || desejado.resolution !== "720p" ||
          (edicao ? !Number.isFinite(desejado.duration_s) : !Number.isInteger(desejado.duration_s)) ||
          desejado.duration_s <= 0 || desejado.duration_s > 30 || desejado.count !== 1))) {
      throw new Error("parâmetros de configuração ausentes ou inválidos; nada foi enviado");
    }
    const box = await caixaComEspera();
    if (!box) return { ok: false, error: "não achei a caixa da grade (Agente ligado?)" };
    if (agenteLigado(box) !== false) return { ok: false, error: "o Agente está ligado ou não foi confirmado: não ajustei a caixa" };
    const permitida = () => {
      if (!caixa() || norm(textOf(editor(caixa())))) return false;
      if (!edicao) return anexos(caixa()).length === 0;
      const atuais = lerMidias();
      return atuais.length === midiasEsperadas.length && atuais.every(a => a.loaded && a.file_id &&
        midiasEsperadas.some(e => e.kind === a.kind && e.file_id === a.file_id));
    };
    if (!permitida()) throw new Error("a caixa mudou: preservei o comando e os anexos; nada foi enviado");
    const gatilho = box.querySelector(S.settingsTrigger);
    if (!gatilho) return { ok: false, error: "não achei o “Gatilho de configurações” na caixa da grade" };
    const conferirDuracaoFonte = () => {
      // O Flow mostra a duração arredondada (“7s”); o pacote traz a exata (7,041667 s). Coletex, 12/10: travou aqui.
      if (edicao && !mesmaDuracao(lerTexto(textOf(gatilho)).duration_s, desejado.duration_s)) {
        throw new Error("duração do vídeo-fonte no gatilho difere do pacote; não ajustei nem enviei");
      }
    };
    conferirDuracaoFonte();
    const abrir = async () => {
      if (!permitida() || agenteLigado(caixa()) !== false) throw new Error("a caixa ou o Agente mudou durante o ajuste; nada foi enviado");
      conferirDuracaoFonte();
      const aberto = menuDoGatilho();
      if (aberto) return aberto;
      clicar(caixa().querySelector(S.settingsTrigger), "abrir o gatilho de configurações (ajustar a caixa)");
      return esperar(menuDoGatilho, 4000);
    };
    const video = desejado.mode === "Vídeo";
    const passos = [];
    const alvos = [
      ...(!edicao ? [
        ["modo", video ? /v[íi]deo/ : /imagem/],
        ...(video ? [["Frames/Elementos", desejado.video_mode === "Elementos" ? /elementos/ : /frames/]] : []),
        ["formato", new RegExp(desejado.aspect || "9:16")],
      ] : []),
      ["modelo", null],
      ...(video ? [["resolução", /720p/], ...(!edicao ? [["duração", new RegExp(`${Number(desejado.duration_s)}\\s?s`)]] : [])] : []),
      ["quantidade", new RegExp(`x${Number(desejado.count) || 1}`)],
    ];
    ajustandoConfiguracoes = true;
    leituras.clear();
    try {
      if (!(await abrir())) return { ok: false, error: "o menu do gatilho de configurações não abriu" };
      for (const [nome, re] of alvos) {
        const menu = await abrir();
        if (!menu) {
          throw new Error(`${nome}: o menu fechou e não abriu de novo`);
        }
        if (nome === "modelo") {
          passos.push(...(await escolherModelo(menu, desejado.model, abrir)));
          continue;
        }
        const achar = (m) => {
          const candidatas = opcoesDoMenu(m).filter((el) => opcaoE(el, re));
          if (candidatas.length > 1) throw new Error(`${nome}: opção ambígua no menu`);
          return candidatas[0];
        };
        const opcao = achar(menu);
        if (!opcao || !habilitado(opcao)) throw new Error(`${nome}: opção “${re.source}” indisponível no menu`);
        if (selecionado(opcao)) continue;
        clicar(opcao, `ajustar a caixa: ${nome}`);
        await abrir();
        const marcou = await esperar(() => {
          const m = menuDoGatilho();
          const o = m && achar(m);
          return !!o && selecionado(o);
        }, 2500, 100);
        if (!marcou) throw new Error(`${nome}: não confirmei a seleção “${re.source}”; nada foi enviado`);
        passos.push(`${nome}: escolhido`);
        await sleep(200);
      }
      leituras.clear();
      conferirDuracaoFonte();
      const menu = menuDoGatilho();
      if (menu && !(await fecharGatilho(caixa().querySelector(S.settingsTrigger), menu))) throw new Error("o menu do gatilho ficou aberto");
      return { ok: true, passos };
    } finally {
      const menu = menuDoGatilho();
      if (menu && caixa()) await fecharGatilho(caixa().querySelector(S.settingsTrigger), menu);
      leituras.clear();
      ajustandoConfiguracoes = false;
    }
  }

  /** Modelo: abre a lista pelo seletor do menu e escolhe pelo nome. */
  async function escolherModelo(menu, nome, abrir) {
    const re = reDoModelo(nome);
    if (!re) throw new Error(`modelo: não conheço “${nome}”`);
    const seletor = seletorDeModelo(menu);
    if (!seletor) throw new Error("modelo: não achei o seletor de modelo no menu");
    if (re.test(textoSemIcone(seletor))) return [];
    clicar(seletor, "abrir a lista de modelos (ajustar a caixa)");
    const opcao = await esperar(() =>
      folhas(Array.from(document.querySelectorAll("[role='option'], [role='menuitem'], [role='menuitemradio'], mat-option, .cdk-overlay-pane button")).filter(visivel))
        .find((el) => el !== seletor && !el.contains(seletor) && !seletor.contains(el) && re.test(textoSemIcone(el))), 3000);
    if (!opcao) {
      fecharMenu();
      throw new Error(`modelo: a lista não mostrou “${nome}”`);
    }
    if (!habilitado(opcao)) throw new Error(`modelo: “${nome}” indisponível`);
    clicar(opcao, "ajustar a caixa: modelo");
    const escolhido = await esperar(() => {
      const m = menuDoGatilho();
      const s = m && seletorDeModelo(m);
      return !!s && re.test(textoSemIcone(s));
    }, 2500, 100);
    if (escolhido) return ["modelo: escolhido"];
    // A lista pode fechar o menu inteiro: abre de novo e confere.
    const m = await abrir();
    const s = m && seletorDeModelo(m);
    if (!(s && re.test(textoSemIcone(s)))) throw new Error(`modelo: não confirmei “${nome}”`);
    return ["modelo: escolhido"];
  }

  // ── anexos e texto ────────────────────────────────────────────────────────────────────────────────────────

  function escrever(campo, valor) {
    // Campo de busca do SELETOR DE RECURSOS (não é a caixa do comando).
    campo.value = valor;
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  }

  const opcoes = (raiz) => Array.from(raiz.querySelectorAll(S.pickerOption));
  const chaveOpcao = (o) => {
    const img = o.querySelector("img");
    return semQuery(img && (img.currentSrc || img.src)) + "|" + norm(textOf(o));
  };

  /**
   * Linha do seletor cujo título traz o nome exato do arquivo (o nome inclui o hash do conteúdo). O Flow mostra o vídeo
   * sem a extensão (“source.mp4” vira “source”, inspeção de 11/10/2026); a imagem mantém. Vale o nome ou o nome sem ela.
   */
  /** Duração lida no Flow (arredondada) × a do pacote: até meio segundo de diferença é a mesma. */
  const mesmaDuracao = (lida, pacote) => Number.isFinite(lida) && Number.isFinite(pacote) && Math.abs(lida - pacote) <= 0.5;

  function opcaoPorNome(raiz, nome) {
    const alvo = norm(nome).toLowerCase();
    const semExtensao = alvo.replace(/\.[a-z0-9]{2,4}$/, "");
    const achadas = opcoes(raiz).filter((o) => norm(textOf(o)).toLowerCase().split(" ").some((t) => t === alvo || t === semExtensao));
    // Com hash no nome (“source-20e727b275fe”), cópias de mesmo nome são o mesmo conteúdo: usa a primeira pronta.
    // Antes, duas cópias davam “ambíguo” e a extensão subia uma terceira (Coletex, 12/10).
    if (achadas.length > 1 && /-[0-9a-f]{12}$/.test(semExtensao)) return achadas.find(linhaPronta) || achadas[0];
    return achadas.length === 1 ? achadas[0] : null;
  }

  // T44: a subida no Flow mostra a linha com um círculo girando antes da miniatura. Só a linha com miniatura carregada e
  // sem indicador de progresso pode ser incluída; antes disso “Incluir no comando” fica desligado.
  const ESPERA_SUBIDA_MS = 5 * 60000;
  const linhaPronta = (o) => {
    const img = o.querySelector("img"), video = o.querySelector("video");
    const miniatura = (!!img && img.complete && img.naturalWidth > 0) || (!!video && video.readyState >= 2);
    return miniatura && !o.querySelector("[role='progressbar'], mat-progress-spinner, mat-spinner, mat-progress-bar, .mat-mdc-progress-spinner");
  };

  /** Abre o seletor de recursos (+) e devolve o painel e a busca. */
  async function abrirSeletor() {
    let seletor = document.querySelector(S.pickerContent);
    if (!seletor) {
      clicar(caixa()?.querySelector(S.addButton), "abrir o seletor de recursos");
      seletor = await esperar(() => document.querySelector(S.pickerContent), 6000);
    }
    if (!seletor) throw new Error("o seletor de recursos não abriu");
    const busca = seletor.querySelector(S.pickerSearch);
    if (!busca) throw new Error("não achei “Pesquisar recursos” no seletor");
    return { seletor, busca };
  }

  async function fecharSeletor() {
    if (document.querySelector(S.pickerContent)) fecharMenu();
    await esperar(() => !document.querySelector(S.pickerContent), 3000);
  }

  // T44 correção 1: quem anexa pode receber cada etapa da subida (o painel mostra no Monitor, com horário).
  let avisoSubida = null;
  const avisar = (texto) => { try { avisoSubida?.(texto); } catch { /* aviso nunca interrompe a subida */ } };

  /** Procura o recurso pelo nome exato no seletor. Achou: espera terminar de subir e devolve a linha (seletor aberto). */
  async function acharPorNome(ref, ms) {
    const { seletor, busca } = await abrirSeletor();
    // O Flow mostra o vídeo sem a extensão; a busca pelo nome sem ela acha os dois (imagem mantém “.png”).
    escrever(busca, String(ref.name || "").replace(/\.[a-z0-9]{2,4}$/i, ""));
    const opcao = await esperar(() => opcaoPorNome(seletor, ref.name), ms);
    if (opcao) {
      if (!linhaPronta(opcao)) avisar(`${ref.name} já está no projeto do Flow, ainda subindo; esperando terminar`);
      const pronta = await esperar(() => { const o = opcaoPorNome(seletor, ref.name); return o && linhaPronta(o) ? o : null; }, ESPERA_SUBIDA_MS, 500);
      if (pronta) { avisar(`${ref.name} já está no projeto do Flow: reaproveitando, sem subir de novo`); return pronta; }
      throw new Error(`${ref.name} está no projeto do Flow, mas não terminou de subir em ${ESPERA_SUBIDA_MS / 60000} min`);
    }
    escrever(busca, "");
    await fecharSeletor();
    return null;
  }

  /** Seleciona a linha; se o clique não anexou, “Incluir no comando” — só quando ligado (a subida acabou). Confere +1. */
  async function incluirOpcao(opcao, ref, mais1) {
    clicar(opcao, "selecionar o recurso");
    if (await esperar(mais1, 2500)) return;
    const botao = () => {
      const painel = document.querySelector(S.pickerDetail);
      return painel && Array.from(painel.querySelectorAll("button")).find((b) => S.includeText.test(norm(textOf(b))));
    };
    if (!(await esperar(botao, 5000))) throw new Error(`selecionei ${ref.name}, mas não apareceu “Incluir no comando”`);
    const incluir = await esperar(() => { const b = botao(); return b && habilitado(b) ? b : null; }, ESPERA_SUBIDA_MS, 500);
    if (!incluir) throw new Error(`“Incluir no comando” continuou desligado para ${ref.name} (a mídia não terminou de subir)`);
    clicar(incluir, "incluir no comando");
    if (!(await esperar(mais1, 8000))) throw new Error(`o anexo ${ref.name} não entrou na caixa (+1 anexo não confirmado)`);
  }

  /** Elemento mais interno à vista com “Adicionar referência” (a área que o Flow mostra ao arrastar um arquivo). */
  function zonaDeSoltar() {
    const re = /adicionar refer[êe]ncia/i;
    const achados = Array.from(document.querySelectorAll("body *")).filter((e) => re.test(e.textContent || "") && visivel(e));
    return achados.find((e) => !Array.from(e.children).some((c) => re.test(c.textContent || ""))) || null;
  }

  /** (a) Solta o arquivo na caixa do comando, como um arraste do Windows. */
  async function soltarNaCaixa(file, mais1, alvoInicial) {
    const dt = new DataTransfer();
    dt.items.add(file);
    const inicio = alvoInicial || editor(caixa()) || caixa();
    const evento = (tipo, el) => {
      const r = el.getBoundingClientRect();
      el.dispatchEvent(new DragEvent(tipo, {
        bubbles: true, cancelable: true, composed: true, dataTransfer: dt,
        clientX: r.left + r.width / 2, clientY: r.top + r.height / 2,
      }));  // prettier-ignore
    };
    evento("dragenter", inicio);
    evento("dragover", inicio);
    // O Flow troca a caixa pela área “Adicionar referência”: solta nela, se aparecer.
    const zona = await esperar(zonaDeSoltar, 1500, 100);
    const alvo = zona || inicio;
    if (zona) {
      evento("dragenter", alvo);
      evento("dragover", alvo);
    }
    evento("drop", alvo);
    if (await esperar(mais1, 15000, 250)) return "anexou";
    // Sem anexo: desfaz o arraste para a caixa voltar.
    const resto = zonaDeSoltar();
    if (resto) {
      evento("dragleave", resto);
      document.dispatchEvent(new DragEvent("dragend", { bubbles: true, dataTransfer: dt }));
    }
    if (!(await esperar(() => caixa() && !zonaDeSoltar(), 3000))) throw new Error("a área “Adicionar referência” não sumiu");
    return zona ? "a área “Adicionar referência” apareceu, mas o anexo não entrou" : "a área “Adicionar referência” não apareceu";
  }

  /** (b) Cola o arquivo no campo do comando. */
  async function colarArquivo(file, mais1) {
    const ed = editor(caixa());
    if (!ed) throw new Error("não achei o campo do comando");
    ed.focus();
    const dt = new DataTransfer();
    dt.items.add(file);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (await esperar(mais1, 15000, 250)) return "anexou";
    if (norm(textOf(ed))) {
      // O colar deixou texto (ex.: o nome do arquivo) no NOSSO campo: limpa e confere.
      ed.focus();
      document.execCommand("selectAll", false);
      document.execCommand("delete", false);
      if (norm(textOf(ed))) throw new Error("o colar deixou texto na caixa e não consegui limpar");
    }
    return "o colar não criou anexo";
  }

  /**
   * (c) “Enviar mídia” com a escolha de arquivo capturada: o service worker arma, no mundo da página, a captura da
   * entrada de arquivo que o Flow cria (click/showPicker de input file, clique em rótulo, showOpenFilePicker), sem abrir
   * a janela do Windows; o arquivo vai à página por postMessage. A captura dura no máximo 20 s e é sempre desarmada.
   */
  async function enviarMidiaCapturado(file, ref, mais1) {
    const armado = await chrome.runtime.sendMessage({ type: "AL_ARM_FILE_CAPTURE", ms: 20000 });
    if (!armado?.ok) throw new Error("não consegui preparar a captura do arquivo (" + (armado?.error || "sem resposta") + ")");
    capturaArmada = true;
    try {
      window.postMessage({ __alterlifeArquivo: true, file }, "*");
      const { seletor, busca } = await abrirSeletor();
      escrever(busca, "");
      await sleep(300);
      const vistas = new Set(opcoes(seletor).map(chaveOpcao));
      const botao = Array.from(seletor.querySelectorAll("button")).find((b) => /(?:^|\s)enviar m[ií]dia$/i.test(rotulo(b)) || /(?:^|\s)enviar m[ií]dia$/i.test(norm(textOf(b))));
      if (!botao) throw new Error("não achei “Enviar mídia” no seletor");
      clicar(botao, SUBIR);
      const html = document.documentElement;
      const tipo = await esperar(() => html.getAttribute("data-alterlife-captura"), 5000, 100);
      if (!tipo) return "“Enviar mídia” não criou entrada de arquivo que desse para capturar";
      if (tipo === "input") {
        const entrada = document.querySelector("input[type='file'][data-alterlife-captura]");
        if (!entrada) throw new Error("a entrada de arquivo capturada sumiu");
        const dt = new DataTransfer();
        dt.items.add(file);
        entrada.files = dt.files;
        entrada.dispatchEvent(new Event("input", { bubbles: true }));
        entrada.dispatchEvent(new Event("change", { bubbles: true }));
      }
      // Mesmo arquivo, sem nova subida: aceitar o diálogo antes de esperar o anexo/linha. T44: a linha nova aparece
      // girando; só segue com ela pronta (miniatura carregada), nunca durante a subida.
      const fim = Date.now() + ESPERA_SUBIDA_MS;
      let achado = null, vista = false;
      while (Date.now() < fim) {
        await concordarComDireitos();
        if (mais1()) { achado = { anexou: true }; break; }
        const porNome = opcaoPorNome(seletor, ref.name);
        const novas = opcoes(seletor).filter(o => !vistas.has(chaveOpcao(o)));
        const candidata = porNome || (novas.length === 1 ? novas[0] : null);
        if (candidata && !vista && !linhaPronta(candidata)) avisar(`${ref.name} apareceu no seletor, ainda subindo; esperando terminar`);
        vista ||= !!candidata;
        if (candidata && linhaPronta(candidata)) {
          avisar(`${ref.name} terminou de subir; incluindo no comando`);
          achado = { opcao: candidata };
          break;
        }
        await sleep(400);
      }
      if (!achado) {
        return vista ? `o arquivo apareceu no seletor, mas não terminou de subir em ${ESPERA_SUBIDA_MS / 60000} min`
          : `o arquivo foi entregue (${tipo}), mas não apareceu no seletor`;
      }
      if (achado.opcao) await incluirOpcao(achado.opcao, ref, mais1);
      return "anexou";
    } finally {
      capturaArmada = false;
      document.documentElement.removeAttribute("data-alterlife-captura");
      await chrome.runtime.sendMessage({ type: "AL_DISARM_FILE_CAPTURE" }).catch(() => {});
    }
  }

  // Coletex autorizou o aceite na .30. Só diálogos visíveis com texto de direitos; nunca Cancelar.
  const direitosPendentes = new WeakSet();
  function dialogosDeDireitos() {
    const achados = [];
    for (const d of folhas(Array.from(document.querySelectorAll(S.rightsDialog)).filter(visivel))) {
      const texto = norm(textOf(d));
      if (!S.rightsText.test(texto)) continue;
      const botoes = Array.from(d.querySelectorAll("button, [role='button']")).filter(visivel);
      const escolhido = botoes.find(b => S.rightsAgreePreferred.test(rotulo(b))) ||
        botoes.find(b => S.rightsAgree.test(rotulo(b)));
      const botao = habilitado(escolhido) ? escolhido : null;
      achados.push({ elemento: d, botao, texto });
    }
    return achados;
  }
  function pedidoDeDireitos() {
    const ds = dialogosDeDireitos();
    return {
      pedindo: ds.length > 0,
      espera_humano: ds.some(d => !d.botao || direitosPendentes.has(d.elemento)),
      ...(ds.length ? { texto: ds[0].texto.slice(0, 200) } : {}),
    };
  }
  async function concordarComDireitos() {
    let n = 0;
    while (true) {
      const [d] = dialogosDeDireitos();
      if (!d) return n;
      const presente = () => dialogosDeDireitos().some(atual => atual.elemento === d.elemento);
      let fechou = false;
      if (d.botao && !direitosPendentes.has(d.elemento)) {
        clicar(d.botao, "concordar com a declaração de direitos (autorizado por Coletex)");
        console.info("[AlterLife] concordei com a janela de direitos da mídia (autorização de Coletex)");
        fechou = await esperar(() => !presente(), 3000, 100);
      }
      if (!fechou) {
        direitosPendentes.add(d.elemento);
        while (presente()) await sleep(250);
      }
      n += 1;
    }
  }

  const METODOS = [
    ["soltar na caixa", (file, ref, mais1) => soltarNaCaixa(file, mais1)],
    ["colar no campo", (file, ref, mais1) => colarArquivo(file, mais1)],
    ["Enviar mídia (entrada capturada)", (file, ref, mais1) => enviarMidiaCapturado(file, ref, mais1)],
  ];

  /**
   * Um anexo, conferindo cada passo. Primeiro o recurso pelo NOME EXATO no projeto (seleção, “Incluir no comando” se
   * preciso). Se não estiver lá, sobe o arquivo tentando, nesta ordem, soltar na caixa, colar no campo e “Enviar mídia”
   * com a entrada capturada; cada método é conferido (+1 anexo, ou o nome exato no seletor) antes do seguinte. No fim:
   * exatamente +1 anexo e a imagem do anexo carregada. Subir não gasta crédito; nada aqui clica em “Iniciar geração”.
   */
  async function anexar(ref, config = {}) {
    avisoSubida = config.aviso || null;
    try {
      return await anexarUm(ref, config);
    } finally {
      avisoSubida = null;
    }
  }
  async function anexarUm(ref, { semBuscaPorNome = false, tipo = "image", apenasEnvioCapturado = false } = {}) {
    const originais = lerMidias();
    const antes = originais.length;
    const mais1 = () => anexos(caixa()).length === antes + 1;
    let metodo = "já no projeto (nome exato)";
    let subiu = false;
    let direitos = 0;
    // Com mídias registradas (desde 04/10/2026), a busca pelo nome do estúdio não decide nada: só sobe (primeira vez ou
    // cópia autorizada). O nome só serve, depois, para achar a subida DESTA tentativa que não acusou o anexo.
    const doProjeto = semBuscaPorNome ? null : await acharPorNome(ref, 3000);
    if (doProjeto) await incluirOpcao(doProjeto, ref, mais1);
    else {
      const blob = await (await fetch(ref.dataUrl)).blob();
      if (tipo === "video" ? blob.type !== "video/mp4" : !blob.type.startsWith("image/")) throw new Error("tipo da mídia não confere");
      const file = new File([blob], ref.name, { type: blob.type || "image/jpeg" });
      direitos += await concordarComDireitos();
      avisar(`${ref.name} não está no projeto do Flow: subindo por “Enviar mídia”`);
      const tentativas = [];
      let ok = false;
      for (const [nome, subir] of apenasEnvioCapturado ? METODOS.slice(-1) : METODOS) {
        if (anexos(caixa()).length !== antes) throw new Error("a caixa mudou durante a subida (anexo a mais): confira à mão");
        let r;
        try {
          r = await subir(file, ref, mais1);
        } catch (e) {
          r = String(e?.message || e);
        }
        // Concorda após cada subida; se a janela persistir, mantém a mesma subida em espera.
        const aceitas = await concordarComDireitos();
        direitos += aceitas;
        if (aceitas && await esperar(mais1, 20000, 250)) {
          metodo = `${nome} (após aceite dos direitos)`;
          ok = true;
          break;
        }
        if (r === "anexou") {
          metodo = nome;
          ok = true;
          break;
        }
        // Não anexou: o arquivo pode ter ido para o projeto mesmo assim — procura pelo nome antes de subir de novo.
        const depois = await acharPorNome(ref, 2000).catch(() => null);
        if (depois) {
          await incluirOpcao(depois, ref, mais1);
          metodo = `${nome} (achado no seletor)`;
          ok = true;
          break;
        }
        // O diálogo pode ter aparecido durante a procura pelo nome. Confere de novo antes de outra subida.
        const aceitasTardias = await concordarComDireitos();
        if (aceitasTardias) {
          direitos += aceitasTardias;
          if (await esperar(mais1, 20000, 250)) {
            metodo = `${nome} (após concordar com os direitos)`;
            ok = true;
            break;
          }
          const achado = await acharPorNome(ref, 3000).catch(() => null);
          if (achado) {
            await incluirOpcao(achado, ref, mais1);
            metodo = `${nome} (após concordar, achado no seletor)`;
            ok = true;
            break;
          }
        }
        tentativas.push(`${nome}: ${r}`);
      }
      if (!ok) throw new Error(`não consegui subir a mídia ${ref.name} — ${tentativas.join("; ")}.`);
      subiu = true;
    }
    await sleep(300);
    if (anexos(caixa()).length !== antes + 1) throw new Error("entrou mais de um anexo de uma vez");
    const novas = anexos(caixa()).filter(chip => {
      const img = chip.querySelector("img");
      const id = idDoChip(chip);
      return !originais.some(a => a.file_id === id);
    });
    if (novas.length !== 1 || (novas[0].matches(S.videoChip) ? "video" : "image") !== tipo ||
        !originais.every(a => lerMidias().some(atual => atual.kind === a.kind && atual.file_id === a.file_id))) {
      throw new Error("a mídia anexada não confere por tipo/id; nada foi enviado");
    }
    const chip = novas[0];
    // Vídeo já conferido por tipo e id na caixa: sem indicador de progresso, a miniatura é só aparência (T45).
    if (!(await esperar(() => anexoPronto(chip), 90000, 250))) {
      avisar(`anexo ${ref.name} não reconhecido como carregado; HTML do chip: ${resumoChip(chip)}`);
      throw new Error(`a miniatura do anexo ${ref.name} não carregou`);
    }
    if (!anexoCarregado(chip)) avisar(`${ref.name}: vídeo conferido por tipo e id na caixa, sem miniatura reconhecível; seguindo`);
    await fecharSeletor();
    const img = chip.querySelector("img");
    return { subiu, metodo, direitos, file_id: idDoChip(chip) };
  }

  const semEspaco = (t) => String(t || "").replace(/\s+/g, "");

  /** Texto que o EDITOR do Flow guarda (ProseMirror), lido no mundo da página pelo service worker; não só a tela. */
  async function estadoDoEditor() {
    try {
      return (await chrome.runtime.sendMessage({ type: "AL_EDITOR_STATE" })) || { ok: false, error: "sem resposta" };
    } catch (e) {
      return { ok: false, error: String(e?.message || e) };
    }
  }

  function limparCampo(ed) {
    ed.focus();
    document.execCommand("selectAll", false);
    document.execCommand("delete", false);
  }

  /**
   * Cola o texto e confere: na tela, no estado do editor (quando dá para ler) e o botão “Iniciar geração” habilitado.
   * Se a tela mostrar o texto mas o editor não o tiver, refaz pelo caminho de digitação (insertText), uma vez.
   */
  /**
   * Vídeo em Frames: põe a imagem no espaço Início (ou Fim), conferindo. Primeiro a mídia que já está no projeto (o
   * espaço abre o seletor; nome exato); senão, arrasta o arquivo PARA O ESPAÇO e espera a subida terminar (a imagem do
   * espaço carregada) — só então o próximo. A CONFERIR NO FLOW REAL.
   */
  async function anexarQuadro(ref, { semBuscaPorNome = false } = {}) {
    const nome = ref.slot === "fim" ? "Fim" : "Início";
    const alvo = () => quadro(caixa(), ref.slot);
    const cheio = () => quadroCheio(alvo());
    if (!alvo()) throw new Error(`não achei o espaço “${nome}” da caixa (o Gatilho está em Vídeo → Frames?)`);
    if (cheio()) throw new Error(`o espaço “${nome}” já tem uma imagem: limpe a caixa; nada foi enviado`);
    let metodo = null;
    if (!semBuscaPorNome) clicar(alvo(), `abrir o seletor do quadro ${nome}`);
    const seletor = semBuscaPorNome ? null : await esperar(() => document.querySelector(S.pickerContent), 3000);
    if (seletor) {
      const busca = seletor.querySelector(S.pickerSearch);
      if (busca) {
        escrever(busca, ref.name);
        const opcao = await esperar(() => opcaoPorNome(seletor, ref.name), 3000);
        if (opcao) {
          clicar(opcao, "selecionar o recurso");
          if (!(await esperar(cheio, 2500))) {
            const incluir = await esperar(() => {
              const painel = document.querySelector(S.pickerDetail);
              return painel && Array.from(painel.querySelectorAll("button")).find((b) => S.includeText.test(norm(textOf(b))));
            }, 4000);
            if (incluir) clicar(incluir, "incluir no comando");
            await esperar(cheio, 8000);
          }
          if (cheio()) metodo = "já no projeto (nome exato)";
        }
      }
      if (!metodo) await fecharSeletor();
    }
    if (!metodo) {
      await concordarComDireitos();
      const blob = await (await fetch(ref.dataUrl)).blob();
      const file = new File([blob], ref.name, { type: blob.type || "image/jpeg" });
      const r = await soltarNaCaixa(file, cheio, alvo());
      const aceitas = await concordarComDireitos();
      if (r !== "anexou" && !(aceitas && await esperar(cheio, 20000, 250))) {
        throw new Error(`não consegui pôr a imagem no espaço “${nome}”: ${r}`);
      }
      metodo = `soltar no espaço ${nome}`;
    }
    // A subida termina quando a imagem do espaço carrega: só então o próximo quadro.
    const pronto = await esperar(() => {
      const img = alvo()?.querySelector("img");
      return img && img.complete && img.naturalWidth > 0 ? img : null;
    }, 90000, 250);
    if (!pronto) throw new Error(`a imagem do espaço “${nome}” não terminou de carregar`);
    await fecharSeletor();
    return { subiu: !metodo.startsWith("já"), metodo, file_id: idDoArquivo(pronto.currentSrc || pronto.src) };
  }

  async function colarTexto(texto) {
    const ed = editor(caixa());
    ed.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", texto);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (!(await esperar(() => norm(textOf(ed)) === norm(texto), 2000))) document.execCommand("insertText", false, texto);
    if (!(await esperar(() => norm(textOf(ed)) === norm(texto), 3000))) {
      throw new Error("o texto na caixa não ficou igual ao do pacote");
    }
    let estado = await estadoDoEditor();
    let como = "colar";
    if (estado.ok && estado.estado && semEspaco(estado.texto) !== semEspaco(texto)) {
      limparCampo(ed);
      document.execCommand("insertText", false, texto);
      como = "digitação (insertText)";
      await sleep(300);
      estado = await estadoDoEditor();
      if (norm(textOf(ed)) !== norm(texto) || (estado.ok && estado.estado && semEspaco(estado.texto) !== semEspaco(texto))) {
        throw new Error("o texto aparece na caixa, mas o editor do Flow não o registrou; nada foi enviado");
      }
    }
    if (!(await esperar(() => habilitado(enviarBotao(caixa())), 3000))) {
      throw new Error("o texto entrou, mas “Iniciar geração” continua desabilitado; nada foi enviado");
    }
    return {
      como,
      editor: estado.ok && estado.estado ? `estado do editor conferido (${estado.estado})` : "estado do editor não lido (conferido na tela)",
    };
  }

  // ── reuso das mídias já no projeto do Flow (04/10/2026) ──────────────────────────────────────────────────────
  // O seletor “+” NÃO mostra o id da mídia (inspeções 20261004-132729 e -133206: só título e miniatura opaca). A
  // identidade só se confirma no ANEXO: busca pelo título, inclui, lê o id do anexo e só aceita id do grupo daquela
  // imagem. Candidata errada: a caixa é esvaziada e refeita, conferindo cada id de novo. Nada aqui envia.

  const MAX_CANDIDATAS = 5;
  const MAX_RECONSTRUCOES = 5;
  const ESPERA_ESCOLHA_MANUAL_MS = 300000;

  class NaoLocalizada extends Error {
    constructor(info) {
      super(`não localizei a imagem ${info.index + 1} nesta busca (${info.reason})`);
      this.info = info;
    }
  }

  /** Título do bloco da grade (rodapé), sem o ícone desenhado por ligadura (“image”, “play_circle”…). */
  function tituloDoBloco(tile) {
    const rodape = tile.querySelector("flow-tile-hover-footer [role='button']") || tile.querySelector("flow-tile-hover-footer");
    if (!rodape) return null;
    const copia = rodape.cloneNode(true);
    copia.querySelectorAll("mat-icon, i, [class*='icon']").forEach((e) => e.remove());
    const t = norm(textOf(copia)).replace(/^(image|play_circle|videocam|movie)\s*/i, "");
    return t || null;
  }

  /** O seletor ATUAL para esta imagem: o “+” da caixa, ou o espaço Início/Fim (Frames). */
  async function seletorPara(ref) {
    if (!ref.slot) return abrirSeletor();
    let seletor = document.querySelector(S.pickerContent);
    if (!seletor) {
      clicar(quadro(caixa(), ref.slot), `abrir o seletor do quadro ${ref.slot}`);
      seletor = await esperar(() => document.querySelector(S.pickerContent), 6000);
    }
    if (!seletor) throw new Error("o seletor de recursos não abriu");
    const busca = seletor.querySelector(S.pickerSearch);
    if (!busca) throw new Error("não achei “Pesquisar recursos” no seletor");
    return { seletor, busca };
  }

  /** As linhas de IMAGEM do seletor atual para um termo — lidas de novo a cada chamada (nada de interface antiga). */
  async function linhasDeImagem(ref, termo) {
    const { seletor, busca } = await seletorPara(ref);
    escrever(busca, termo);
    await sleep(500);
    await esperar(() => opcoes(seletor).every((o) => o.querySelector("img")?.complete !== false), 3000, 200);
    return opcoes(seletor).filter((o) => /imagem$/i.test(norm(textOf(o))));
  }

  /** Id da mídia no anexo da posição `pos` (ou no espaço Início/Fim, em Frames). */
  function idDoAnexo(ref, pos) {
    const alvo = ref.slot ? quadro(caixa(), ref.slot) : anexos(caixa())[pos];
    const img = alvo && alvo.querySelector("img");
    return idDoChip(alvo);
  }

  /** Inclui a linha na caixa (ou no espaço): o clique, ou “Incluir no comando”; confere que entrou. */
  async function incluirLinha(linha, ref, entrou) {
    if (!ref.slot) return incluirOpcao(linha, ref, entrou);
    clicar(linha, "selecionar o recurso");
    if (await esperar(entrou, 2500)) return;
    const incluir = await esperar(() => {
      const painel = document.querySelector(S.pickerDetail);
      return painel && Array.from(painel.querySelectorAll("button")).find((b) => S.includeText.test(norm(textOf(b))));
    }, 4000);
    if (!incluir) throw new Error(`selecionei a candidata para ${ref.slot}, mas não apareceu “Incluir no comando”`);
    clicar(incluir, "incluir no comando");
    if (!(await esperar(entrou, 8000))) throw new Error(`a candidata não entrou no espaço ${ref.slot}`);
  }

  /** Recoloca um anexo já conferido (pela mesma linha do seletor, ou pelo nome do arquivo enviado) e confere o id. */
  async function recolocar(c, pos) {
    const antes = anexos(caixa()).length;
    const entrou = () => (c.ref.slot ? quadroCheio(quadro(caixa(), c.ref.slot)) : anexos(caixa()).length === antes + 1);
    const termo = c.termo || c.name;
    const linhas = await linhasDeImagem(c.ref, termo);
    const { seletor } = await seletorPara(c.ref);
    const linha = c.chave ? linhas.find((l) => chaveOpcao(l) === c.chave) : opcaoPorNome(seletor, c.name);
    if (!linha) return false;
    await incluirLinha(linha, c.ref, entrou);
    await esperar(() => idDoAnexo(c.ref, pos), 8000, 250);
    await fecharSeletor();
    return idDoAnexo(c.ref, pos) === c.file_id;
  }

  /** Esvazia a caixa (“Apagar comando”) e recoloca os anexos já conferidos, conferindo cada id de novo. */
  async function reconstruir(confirmados) {
    await fecharSeletor();
    await caixaVazia();
    for (const [n, c] of confirmados.entries()) {
      if (!(await recolocar(c, n))) return false;
    }
    return true;
  }

  /**
   * Uma imagem. (1) Escolha manual: espera a pessoa incluir (até 5 min) e confere o id. (2) Mídia conhecida no projeto
   * do Flow: busca pelos termos (digitados e títulos do grupo), inclui cada candidata NOVA do seletor atual e confere o
   * id do anexo; errada → esvazia, refaz e segue (até 5 candidatas e 5 reconstruções). (3) Grupo vazio, ou cópia
   * autorizada: sobe o arquivo. Nunca escolhe sem conferir o id; nunca sobe com mídia conhecida não localizada.
   */
  async function anexarConferido(ref, pos, confirmados) {
    const ids = new Set((ref.known_media || []).map((m) => m.file_id));
    const antes = anexos(caixa()).length;
    const entrou = () => (ref.slot ? quadroCheio(quadro(caixa(), ref.slot)) : anexos(caixa()).length === antes + 1);
    const desistir = async (info) => {
      await fecharSeletor().catch(() => {});
      await caixaVazia().catch(() => {});
      throw new NaoLocalizada({ index: ref.index, terms: [], candidates: [], ...info });
    };
    if (ref.manual_pick) {
      if (!(await esperar(entrou, ESPERA_ESCOLHA_MANUAL_MS, 500))) await desistir({ reason: "escolha_manual_sem_inclusao" });
      await esperar(() => idDoAnexo(ref, pos), 8000, 250);
      const id = idDoAnexo(ref, pos);
      if (!id || !ids.has(id)) await desistir({ reason: "escolha_manual_errada", candidates: [{ file_id: id }] });
      return { file_id: id, como: "escolha_manual", metodo: "incluída à mão (id conferido)", titulo: null };
    }
    if (ids.size && !ref.copy_allowed) {
      const termos = [...new Set([...(ref.search_terms || []), ...(ref.known_media || []).map((m) => m.title).filter(Boolean)])];
      if (!termos.length) await desistir({ reason: "sem_titulo" });
      const vistas = new Set();
      const conferidas = [];
      let reconstrucoes = 0;
      for (const termo of termos) {
        while (conferidas.length < MAX_CANDIDATAS) {
          let linha;
          try {
            linha = (await linhasDeImagem(ref, termo)).find((l) => !vistas.has(chaveOpcao(l)));
          } catch {
            await desistir({ reason: "falha_de_leitura", terms: termos, candidates: conferidas });
          }
          if (!linha) break; // nenhuma candidata nova para este termo
          const chave = chaveOpcao(linha);
          vistas.add(chave);
          const titulo = norm(textOf(linha)).replace(/\s*imagem$/i, "");
          try {
            await incluirLinha(linha, ref, entrou);
          } catch {
            conferidas.push({ title: titulo, file_id: null });
            await desistir({ reason: "falha_de_leitura", terms: termos, candidates: conferidas });
          }
          await esperar(() => idDoAnexo(ref, pos), 8000, 250);
          const id = idDoAnexo(ref, pos);
          conferidas.push({ title: titulo, file_id: id });
          await fecharSeletor();
          if (id && ids.has(id)) return { file_id: id, como: "reusada", metodo: `reusada (id conferido; termo “${termo}”)`, titulo, chave, termo };
          // Candidata errada: esvazia e recoloca as já conferidas (cada id de novo) antes da próxima.
          reconstrucoes += 1;
          let refeita = false;
          try {
            refeita = reconstrucoes <= MAX_RECONSTRUCOES && (await reconstruir(confirmados));
          } catch {
            refeita = false;
          }
          if (!refeita) await desistir({ reason: "falha_de_leitura", terms: termos, candidates: conferidas });
        }
        if (conferidas.length >= MAX_CANDIDATAS) break;
      }
      const reason = conferidas.length >= MAX_CANDIDATAS ? "limite" : conferidas.length ? "nenhuma_confere" : "sem_candidata";
      await desistir({ reason, terms: termos, candidates: conferidas });
    }
    // Grupo vazio (primeira subida desta imagem neste projeto do Flow) ou cópia autorizada: sobe o arquivo.
    const r = ref.slot ? await anexarQuadro(ref, { semBuscaPorNome: true }) : await anexar(ref, { semBuscaPorNome: true });
    return { file_id: r.file_id, como: "enviada", metodo: r.metodo, titulo: ref.name };
  }

  async function preparar({ text, refs }) {
    await concordarComDireitos();
    const box = await caixaComEspera();
    if (!box) throw new Error("não achei a caixa da grade (o Agente está ligado?)");
    if (agenteLigado(box)) throw new Error("o Agente está ligado: desligue para usar o modo direto");
    const ed = editor(box);
    if (!ed) throw new Error("não achei o campo do comando na caixa da grade");
    if (norm(textOf(ed)) || anexos(box).length) {
      throw new Error("a caixa não está vazia (texto ou anexos de antes): limpe à mão; nada foi enviado");
    }
    const anexados = [];
    const publico = (a) => ({
      index: a.index, sha256: a.sha256, name: a.name, file_id: a.file_id, metodo: a.metodo, como: a.como,
      posicao: a.posicao, slot: a.slot, titulo: a.titulo, direitos: a.direitos,
    }); // prettier-ignore
    // Frames: o Início antes do Fim (cada um esperando a subida); imagem: na ordem do pacote.
    const ordem = refs.some((r) => r.slot) ? [...refs].sort((a, b) => (a.slot === "fim") - (b.slot === "fim")) : refs;
    try {
      for (const ref of ordem) {
        const r = await anexarConferido(ref, anexados.length, anexados);
        anexados.push({
          index: ref.index, sha256: ref.sha256, name: ref.name, file_id: r.file_id, metodo: r.metodo, como: r.como,
          posicao: anexados.length, slot: ref.slot || null, titulo: r.titulo, ref, chave: r.chave, termo: r.termo,
        }); // prettier-ignore
      }
    } catch (e) {
      // O que já entrou vai junto (o painel registra cada mídia; uma retomada não sobe de novo a mesma imagem).
      const parcial = anexados.map(publico);
      if (e instanceof NaoLocalizada) return { ok: false, error: e.message, attached: parcial, nao_localizada: e.info };
      return { ok: false, error: String(e?.message || e), attached: parcial };
    }
    if (norm(textOf(editor(caixa())))) throw new Error("apareceu texto na caixa durante os anexos; nada foi enviado");
    const texto = await colarTexto(text);
    // R1: depois de colar o texto, a caixa é LIDA de novo — ids, posições e funções efetivos — e comparada com o que
    // foi conferido. O que vai ao estúdio é esta leitura, não a lista acumulada no preparo.
    await esperar(() => anexos(caixa()).every(anexoCarregado), 15000, 250); // miniatura lenta não é divergência
    const lidos = lerAnexos();
    const esperados = anexados.map((a) => ({ index: a.index, posicao: a.posicao, slot: a.slot, ids: [a.file_id] }));
    const divergencias = divergenciasDosAnexos(lidos, esperados);
    if (divergencias.length) {
      return {
        ok: false, error: `os anexos da caixa mudaram depois de conferidos (${divergencias.join("; ")}); nada foi enviado`,
        attached: anexados.map(publico), divergencias, lidos,
      }; // prettier-ignore
    }
    const atual = anexados.map((a) => ({ ...publico(a), file_id: lidos.find((l) => l.posicao === a.posicao).file_id }));
    return { ok: true, attached: atual, anexos: lidos.length, lidos, texto };
  }

  // ── envio ─────────────────────────────────────────────────────────────────────────────────────────────────

  /** O que conta para saber se o Flow aceitou: texto e anexos da caixa, blocos da grade, progresso e o botão. */
  function retrato() {
    const box = caixa();
    const ed = editor(box);
    const todos = blocos();
    return {
      texto: ed ? norm(textOf(ed)) : null, anexos: anexos(box).length, n: todos.length,
      chaves: todos.filter((b) => !b.falha).map((b) => b.key), progresso: todos.filter((b) => b.progresso).length,
      falhas: todos.filter((b) => b.falha).length, botao: habilitado(enviarBotao(box)),
      // R1-F: os anexos pelo que SÃO (posição, função e id), não só pela quantidade.
      anexos_ids: lerAnexos(box).map((l) => `${l.posicao}:${l.slot || "elemento"}:${l.file_id || "?"}`).join("|"),
    };  // prettier-ignore
  }

  /** Sinal de que o Flow aceitou: a caixa esvaziou, bloco novo, progresso ou falha nova na grade. */
  function aceitoDesde(antes) {
    const agora = retrato();
    if (!agora.texto) return "a caixa esvaziou";
    if (agora.n > antes.n || agora.chaves.some((k) => !antes.chaves.includes(k))) return "bloco novo na grade";
    if (agora.progresso > antes.progresso) return "geração em andamento na grade";
    if (agora.falhas > antes.falhas) return "falha nova na grade";
    return null;
  }

  /** Nada mudou: o mesmo texto e anexos na caixa, a mesma grade, sem progresso, o botão no mesmo estado. */
  function nadaMudou(antes) {
    const agora = retrato();
    return agora.texto === antes.texto && agora.anexos === antes.anexos && agora.anexos_ids === antes.anexos_ids && agora.n === antes.n &&
      agora.progresso === antes.progresso && agora.falhas === antes.falhas && agora.botao === antes.botao &&
      agora.chaves.every((k) => antes.chaves.includes(k));
  }

  /**
   * Limpa a caixa depois de um envio NÃO aceito — só se ela tem exatamente o que a fila colocou (o texto do pacote e os
   * anexos): “Apagar comando” (evento comum; se o Flow ignorar, entrada confiável). Confere que esvaziou.
   */
  async function limparCaixa(text, refs) {
    const box = caixa();
    const ed = editor(box);
    if (!ed || norm(textOf(ed)) !== norm(text) || anexos(box).length !== refs) {
      return "não limpei: a caixa não tem só o que a fila colocou; confira à mão";
    }
    const apagar = box.querySelector(S.clearButton);
    if (!apagar) return "não limpei: não achei “Apagar comando” na caixa; limpe à mão";
    const vazia = () => {
      const b = caixa();
      return !!b && !norm(textOf(editor(b))) && anexos(b).length === 0;
    };
    clicar(apagar, LIMPAR);
    if (await esperar(vazia, 2000, 100)) return "caixa limpa (texto e anexos)";
    const r = await confiavel("clique", caixa()?.querySelector(S.clearButton) || apagar, LIMPAR);
    if (await esperar(vazia, 3000, 100)) return "caixa limpa (texto e anexos)";
    return "não consegui limpar a caixa" + (r.ok ? "" : ` (${r.error})`) + "; limpe à mão";
  }

  /**
   * Antes de cada item: deixa a caixa VAZIA (sem texto, sem anexos, Início/Fim vazios), apagando o que sobrou por
   * “Apagar comando” (clique comum; se não bastar, entrada confiável). Apagar não gera nem gasta. Com o Agente ligado
   * ou a caixa que não esvazia, recusa: a fila não segue com uma caixa que ela não controla.
   */
  async function caixaVazia() {
    const vazia = () => {
      const b = caixa();
      return !!b && !norm(textOf(editor(b))) && anexos(b).length === 0;
    };
    // A aba ficou no editor de uma mídia (leitura anterior, ou à mão): volta à grade antes de tudo.
    if (location.pathname.includes("/edit/") && !(await voltar()).ok) {
      throw new Error("a aba do Flow está no editor de uma mídia e não consegui voltar à grade");
    }
    const box = caixa();
    if (!box) throw new Error("não achei a caixa da grade (Agente ligado?)");
    if (agenteLigado(box) !== false) throw new Error("o Agente está ligado ou não foi confirmado; não mexi na caixa");
    if (vazia()) return { ok: true, limpou: false };
    const antes = { texto: norm(textOf(editor(box))).length, anexos: anexos(box).length };
    const apagar = box.querySelector(S.clearButton);
    if (!apagar) throw new Error("a caixa tem sobras e não achei “Apagar comando”; nada foi enviado");
    clicar(apagar, LIMPAR_INICIO);
    if (!(await esperar(vazia, 2000, 100))) {
      const r = await confiavel("clique", caixa()?.querySelector(S.clearButton) || apagar, LIMPAR_INICIO);
      if (!(await esperar(vazia, 3000, 100))) {
        throw new Error("não consegui esvaziar a caixa" + (r.ok ? "" : ` (${r.error})`) + "; nada foi enviado");
      }
    }
    return { ok: true, limpou: true, antes };
  }

  /**
   * Envio com entrada CONFIÁVEL: Enter no campo do comando (o caminho do envio manual que funcionou); sem sinal de aceite
   * e com nada mudado, UM clique em “Iniciar geração”. Ainda nada → confere de novo a caixa e a grade e, só então,
   * “não aceito” (e a fila limpa o que colocou na caixa).
   */
  async function enviar({ text, refs, esperados }) {
    const box = caixa();
    const ed = editor(box);
    if (!ed || norm(textOf(ed)) !== norm(text)) throw new Error("o texto da caixa mudou antes do envio; nada foi enviado");
    // R1: imediatamente antes da primeira entrada que pode enviar, os anexos efetivos (ids, posições, funções) são
    // relidos e comparados com o pacote. Qualquer divergência recusa ANTES do Enter: nada é enviado.
    if (!Array.isArray(esperados)) throw new Error("faltou a conferência dos anexos (ids, posições e funções); nada foi enviado");
    const divergencias = divergenciasDosAnexos(lerAnexos(box), esperados);
    if (divergencias.length) {
      return { ok: false, antes_de_enviar: true, divergencias, error: `os anexos da caixa não conferem com o pacote (${divergencias.join("; ")}); nada foi enviado` };
    }
    if (anexos(box).length !== (refs ?? esperados.length) || !anexos(box).every(anexoCarregado)) throw new Error("os anexos mudaram ou não carregaram; nada foi enviado");
    if (!habilitado(enviarBotao(box))) throw new Error("“Iniciar geração” está indisponível; nada foi enviado");
    const antes = retrato();
    const t0 = performance.now();
    const falhas = [];
    let como = "Enter no campo (entrada confiável)";
    const r1 = await confiavel("enter", ed, "enviar");
    if (!r1.ok) falhas.push("Enter: " + r1.error);
    let sinal = await esperar(() => aceitoDesde(antes), 8000, 100);
    if (!sinal) {
      // R1-F: o clique de fallback também é uma entrada que pode enviar — os anexos são relidos ANTES dele. Divergiram
      // depois do Enter: não clica. Como o Enter JÁ foi tentado, o efeito é incerto (não “nada enviado”): a fila
      // procura o resultado sem reenviar.
      const depois = divergenciasDosAnexos(lerAnexos(caixa()), esperados);
      if (depois.length) {
        return {
          ok: true, aceito: false, nao_aceito: false, incerto: true, como, divergencias: depois,
          motivo: `depois do Enter sem sinal de aceite, os anexos da caixa mudaram (${depois.join("; ")}); não cliquei ` +
            "em “Iniciar geração”. O Enter já tinha sido tentado: o efeito é incerto",
        }; // prettier-ignore
      }
    }
    if (!sinal && nadaMudou(antes)) {
      como = "clique em “Iniciar geração” (entrada confiável)";
      const r2 = await confiavel("clique", enviarBotao(caixa()), "enviar");
      if (!r2.ok) falhas.push("clique: " + r2.error);
      sinal = await esperar(() => aceitoDesde(antes), 8000, 100);
    }
    if (!sinal) {
      // Antes de dizer “não aceito”: mais uma olhada na caixa e na grade.
      await sleep(1500);
      sinal = aceitoDesde(antes);
    }
    const ms = Math.round(performance.now() - t0);
    if (sinal) return { ok: true, aceito: true, como, sinal, ms_ate_aceitar: ms };
    if (nadaMudou(antes)) {
      const limpeza = await limparCaixa(text, refs);
      return {
        ok: true, aceito: false, nao_aceito: true, como, limpeza,
        motivo: "o Flow não aceitou o envio; nada foi enviado (Enter e clique pela entrada confiável sem efeito" +
          (falhas.length ? "; " + falhas.join("; ") : "") +
          ": o texto e os anexos continuavam na caixa, a grade não mudou e não havia progresso)",
      };  // prettier-ignore
    }
    return { ok: true, aceito: false, nao_aceito: false, como, motivo: "a caixa mudou sem sinal claro de envio" };
  }

  /**
   * Verificação (sem clicar): a caixa ainda tem o pedido inteiro — o texto e OS MESMOS anexos (ids, posições e funções
   * conferidos contra `esperados`, não só a quantidade) — e a grade não mudou → o envio não foi aceito. Sem a
   * conferência dos anexos, ou com eles diferentes, não conclui “intacto”: a procura segue (incerteza preservada).
   */
  function intacto({ text, refs, baseline, esperados }) {
    const box = caixa();
    const ed = editor(box);
    const r = resultados({ baseline });
    const divergencias = Array.isArray(esperados) ? divergenciasDosAnexos(lerAnexos(box), esperados) : ["sem a conferência dos anexos"];
    return {
      ok: true,
      intacto: !!ed && norm(textOf(ed)) === norm(text) && anexos(box).length === refs && !divergencias.length &&
        !r.novos.length && !r.em_progresso && !r.falha,
      divergencias,
    };  // prettier-ignore
  }

  // ── resultados: só blocos novos ───────────────────────────────────────────────────────────────────────────

  function resultados({ baseline, media }) {
    // Pelo RECURSO, não pelo texto do endereço: o bloco antigo /video/<id> da base pode voltar como /image/<id>.
    const base = new Set((baseline || []).map(identidadeDaMidia));
    const marca = (baseline || []).find((k) => k.startsWith(FALHAS_ANTES));
    const falhasAntes = marca ? Number(marca.slice(FALHAS_ANTES.length)) || 0 : 0;
    const grade = blocos();
    // Uma fila de vídeo não deve esperar nem conferir imagens antigas cujo endereço mudou.
    const todos = media === "video" ? grade.filter((b) => b.el.matches(S.videoTile)) : grade;
    const comFalha = todos.filter((b) => b.falha);
    const vistos = new Set();
    // O mesmo recurso na grade duas vezes conta uma (fica o primeiro endereço, o real, para abrir e baixar).
    const novos = todos.filter((b) => {
      const id = identidadeDaMidia(b.key);
      if (b.falha || base.has(id) || vistos.has(id)) return false;
      vistos.add(id);
      return true;
    });
    // Bloco com falha a mais do que antes do clique = falha deste pedido (o Flow põe o bloco novo no começo).
    const falha = comFalha.length > falhasAntes ? comFalha[0].falha : null;
    const alerta = Array.from(document.querySelectorAll("[role='alert'], mat-snack-bar-container"))
      .map((a) => norm(textOf(a))).find((t) => S.failure.test(t)) || null;
    return {
      ok: true,
      novos: novos.map((b) => ({ key: b.key, carregado: b.carregado, progresso: b.progresso, titulo: tituloDoBloco(b.el) })),
      carregados: novos.filter((b) => b.carregado && !b.progresso).map((b) => b.key),
      em_progresso: novos.filter((b) => b.progresso).length,
      falha: falha || alerta,
      // Na página da mídia (/edit/…) ou sem bloco nenhum, a grade não está à vista: nada aqui prova “0 bloco novo”.
      grade_visivel: !location.pathname.includes("/edit/") && grade.length > 0,
      no_editor: location.pathname.includes("/edit/"),
    };
  }

  /** O editor aberto é de VÍDEO? (sem player: linha do tempo e histórico próprios do vídeo — inspeção de 04/10/2026) */
  const editorDeVideo = () =>
    !!document.querySelector("flow-scene-builder, flow-thumbnail-strip, flow-video-edit-history-hotbar, flow-editor-history-step-video") ||
    Array.from(document.querySelectorAll("*")).some((e) => /^flow-video-edit/i.test(e.tagName));

  /** Abre o bloco no editor e LÊ (ver `lerEditor`). */
  async function detalhes({ key, expected_ref_count }) {
    const bloco = blocos().find((b) => b.key === key) || blocos().find((b) => identidadeDaMidia(b.key) === identidadeDaMidia(key));
    if (!bloco) throw new Error("o bloco novo não está mais na grade");
    const alvo = bloco.el.querySelector("img") || bloco.el;
    clicar(alvo, "abrir a mídia no editor (só leitura; não gera nada)");
    const aberto = await esperar(() => /\/edit\/[0-9a-f-]{8,}/i.test(location.pathname) && document.querySelector(S.editorPage), 10000);
    if (!aberto) throw new Error("o editor da mídia não abriu");
    return lerEditor(expected_ref_count);
  }

  /**
   * LÊ o editor aberto: id do editor, texto COMPLETO do histórico, anexos e o arquivo exibido. No vídeo não há player
   * nem endereço exibido: o arquivo vem pelo menu “Baixar mídia” (ver `baixarVideo`) e `url` fica vazio.
   */
  async function lerEditor(expectedRefs) {
    const editId = (location.pathname.match(/\/edit\/([0-9a-f-]+)/i) || [])[1];
    const video = editorDeVideo();
    const painel = await esperar(() => document.querySelector(S.historyPanel), 8000);
    if (!painel) throw new Error("não achei o histórico da mídia");
    await esperar(() => painel.querySelector(S.historyPrompt), video ? 8000 : 3000);
    const passos = Array.from(painel.querySelectorAll(S.historyStep));
    // Vídeo: o passo do histórico com a miniatura do vídeo gerado; imagem: o passo marcado (ou o último).
    const doVideo = video ? passos.find((p) => p.querySelector("img[alt*='vídeo' i], img[alt*='video' i]")) : null;
    const passo = doVideo || passos.find((p) => selecionado(p)) || passos[passos.length - 1] || painel;
    let prompt = passo.querySelector(S.historyPrompt) || painel.querySelector(S.historyPrompt);
    if (!prompt) throw new Error(`não achei o comando no histórico${video ? " do vídeo" : ""}`);
    // Texto truncado na tela: expande (só leitura). O texto lido não inclui botões nem ícones do componente.
    const expandir = Array.from((prompt.closest(S.historyStep) || passo).querySelectorAll("button")).find((b) => S.expandLabels.test(rotulo(b)));
    if (expandir && expandir.getAttribute("aria-expanded") !== "true") {
      clicar(expandir, "expandir o comando no histórico (só leitura)");
      await sleep(400);
      prompt = passo.querySelector(S.historyPrompt) || prompt;
    }
    const copia = prompt.cloneNode(true);
    copia.querySelectorAll("button, mat-icon, .material-icons, .google-symbols").forEach((b) => b.remove());
    const texto = String(copia.textContent || "");
    const lerRefs = () => Array.from(passo.querySelectorAll("img"))
      .filter((i) => !i.closest(S.historyPrompt) && i.getBoundingClientRect().width < 80 &&
        (!/v[íi]deo/i.test(i.alt || "") || i.closest(S.videoChip) || /^imagem do elemento de v[íi]deo$/i.test(i.alt || "")))
      .map((i) => idDoArquivo(i.currentSrc || i.src));
    // O texto chega antes dos chips de Início/Fim. Esperar a quantidade pedida evita um falso “0 anexos”.
    if (Number.isInteger(expectedRefs) && expectedRefs > 0) {
      await esperar(() => { const refs = lerRefs(); return refs.length === expectedRefs && refs.every(Boolean); }, 8000);
    }
    const refs = lerRefs();
    const principal = video ? document.querySelector(S.mainVideo) : await esperar(() => {
      const v = document.querySelector(S.mainVideo);
      if (v && (v.currentSrc || v.src || v.querySelector("source")?.src) && v.readyState >= 1) return v;
      const i = document.querySelector(S.mainImage);
      return i && i.complete && i.naturalWidth > 0 ? i : null;
    }, 15000);
    const src = principal ? principal.currentSrc || principal.src || principal.querySelector?.("source")?.src || null : null;
    const ehVideo = video || principal?.tagName === "VIDEO";
    // No editor, “Baixar mídia” fica indisponível durante o processamento: mais um sinal de conclusão.
    const baixar = document.querySelector(S.downloadButton);
    return {
      baixar_disponivel: !!baixar && !baixar.disabled && baixar.getAttribute("aria-disabled") !== "true",
      ok: true,
      edit_id: editId,
      file_id: idDoArquivo(src),
      url: src,
      midia: ehVideo ? "video" : "image",
      largura_exibida: principal ? (ehVideo ? principal.videoWidth : principal.naturalWidth) : null,
      altura_exibida: principal ? (ehVideo ? principal.videoHeight : principal.naturalHeight) : null,
      history_text: texto,
      history_ref_count: refs.length,
      history_ref_ids: refs.every(Boolean) ? refs : null,
    };
  }

  /**
   * Vídeo: abre o bloco no editor e escolhe “720p Tamanho original” no menu “Baixar mídia” (o navegador baixa o MP4;
   * o painel captura o download e manda o caminho ao estúdio). Nunca “Aprimorada” (1080p/4K) nem o GIF.
   */
  async function baixarVideo({ key }) {
    if (!location.pathname.includes("/edit/")) {
      const bloco = blocos().find((b) => b.key === key) || blocos().find((b) => identidadeDaMidia(b.key) === identidadeDaMidia(key));
      if (!bloco) throw new Error("o bloco do vídeo não está mais na grade");
      clicar(bloco.el.querySelector("img") || bloco.el, "abrir o vídeo no editor para baixar");
      if (!(await esperar(() => /\/edit\/[0-9a-f-]{8,}/i.test(location.pathname) && document.querySelector(S.editorPage), 10000))) {
        throw new Error("o editor do vídeo não abriu");
      }
    }
    const botao = await esperar(() => {
      const b = document.querySelector(S.downloadButton);
      return b && habilitado(b) ? b : null;
    }, 15000);
    if (!botao) throw new Error("“Baixar mídia” não apareceu ou está indisponível");
    clicar(botao, "abrir o menu “Baixar mídia”");
    const opcao = await esperar(() =>
      Array.from(document.querySelectorAll(".cdk-overlay-pane [role='menuitem']")).filter(visivel)
        .find((el) => S.download720.test(textoSemIcone(el))), 4000);
    if (!opcao) {
      fecharMenu();
      throw new Error("o menu “Baixar mídia” não mostrou “720p Tamanho original”");
    }
    if (!habilitado(opcao)) {
      fecharMenu();
      throw new Error("“720p Tamanho original” está indisponível");
    }
    clicar(opcao, "baixar o vídeo em 720p (tamanho original)");
    return { ok: true, opcao: textoSemIcone(opcao) };
  }

  /**
   * Diagnóstico do editor da mídia, para a inspeção (não gera nem baixa): a árvore resumida dos componentes de
   * histórico (o vídeo usa outro componente que a imagem) e as opções do menu “Baixar mídia” — abre o menu só se ele
   * for um menu (aria-haspopup="menu", então o clique não baixa nada), lê as opções e fecha com Esc.
   */
  async function diagnosticoDoEditor() {
    if (!location.pathname.includes("/edit/")) return { ok: false, error: "a aba não está no editor de uma mídia" };
    let nos = 0;
    const resumo = (el, prof = 0) => {
      if (!el || prof > 18 || ++nos > 900) return null;
      const filhos = Array.from(el.children).slice(0, 30).map((c) => resumo(c, prof + 1)).filter(Boolean);
      const out = {
        tag: el.tagName.toLowerCase(),
        cls: String(el.className && typeof el.className === "string" ? el.className : "").slice(0, 80) || undefined,
        aria: el.getAttribute("aria-label") || undefined,
        role: el.getAttribute("role") || undefined,
        texto: el.children.length ? undefined : norm(el.textContent).slice(0, 300) || undefined,
        arquivo: el.tagName === "IMG" || el.tagName === "VIDEO" ? idDoArquivo(el.currentSrc || el.src) || semQuery(el.currentSrc || el.src).slice(0, 80) : undefined,
      };
      if (filhos.length) out.filhos = filhos;
      return out;
    };
    // Componentes de histórico (flow-editor-history-panel na imagem; flow-video-edit-history-* no vídeo): só os de fora.
    const historicos = Array.from(document.querySelectorAll("*")).filter((e) => /history/i.test(e.tagName));
    const raizes = historicos.filter((e) => !historicos.some((o) => o !== e && o.contains(e))).slice(0, 4);
    // Antes do menu: o Esc que fecha o menu desmonta o histórico do editor de vídeo (inspeção de 04/10/2026).
    // O que a fila leria neste editor (texto do histórico resumido; o completo vai só na conferência).
    let leitura;
    try {
      const l = await lerEditor();
      leitura = { ...l, history_text: undefined, texto_tamanho: l.history_text.length, texto_inicio: norm(l.history_text).slice(0, 200) };
    } catch (e) {
      leitura = { ok: false, error: String(e?.message || e) };
    }
    const arvore = raizes.map((r) => resumo(r));
    const video = editorDeVideo();
    const menu = { aberto: false, opcoes: [] };
    const baixar = document.querySelector(S.downloadButton) || document.querySelector("button[aria-label='Baixar mídia']");
    if (baixar && baixar.getAttribute("aria-haspopup") === "menu") {
      clicar(baixar, "abrir o menu “Baixar mídia” só para ler as opções (não escolhe nada)");
      const itens = await esperar(() => {
        const achados = Array.from(document.querySelectorAll(".cdk-overlay-pane [role='menuitem'], .cdk-overlay-pane button, .cdk-overlay-pane a")).filter(visivel);
        return achados.length ? achados : null;
      }, 3000, 100);
      menu.aberto = !!itens;
      menu.opcoes = (itens || []).map((el) => ({
        tag: el.tagName.toLowerCase(), role: el.getAttribute("role") || undefined, rotulo: rotulo(el),
        texto: textoSemIcone(el).slice(0, 120), desabilitado: !habilitado(el) || undefined,
        href: el.href ? semQuery(el.href).slice(0, 120) : undefined,
      }));  // prettier-ignore
      fecharMenu();
      await esperar(() => !document.querySelector(".cdk-overlay-pane [role='menuitem']"), 2000, 100);
    }
    return {
      ok: true,
      editor_de_video: video,
      leitura,
      tem_video: !!document.querySelector("video"),
      historico: arvore,
      menu_baixar: baixar ? { aria_haspopup: baixar.getAttribute("aria-haspopup"), ...menu } : null,
    };
  }

  /** Volta do editor de uma mídia para a grade: “voltar” do navegador; se não bastar, o botão “Voltar” do Flow. */
  async function voltar() {
    const naGrade = () => !location.pathname.includes("/edit/") && caixa();
    if (!location.pathname.includes("/edit/")) return { ok: !!(await esperar(naGrade, 8000)) };
    history.back();
    if (await esperar(naGrade, 5000)) return { ok: true };
    const botao = Array.from(document.querySelectorAll(S.navBack)).find((b) => visivel(b) && habilitado(b));
    if (botao) {
      clicar(botao, "voltar do editor para a grade do projeto");
      if (await esperar(naGrade, 6000)) return { ok: true, como: "botão Voltar do Flow" };
    }
    return { ok: false, error: "não consegui voltar do editor para a grade" };
  }

  // F2-37 compartilha subida capturada, configuração e recuperação/download; nenhuma API privada do Flow.
  globalThis.ALDirectVideoSupport = { esperar, visivel, habilitado, selecionado, clicar, confiavel,
    estado, resultados, detalhes, voltar, baixarVideo, textoSemIcone, fecharMenu,
    anexar, lerMidias, ajustarConfiguracoes, lerConfiguracoes, concordarComDireitos,
    resumoAnexos: () => anexos(caixa()).map(resumoChip) };

  // ── mensagens ─────────────────────────────────────────────────────────────────────────────────────────────

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return;
    const responder = (p) => {
      Promise.resolve().then(async () => {
        if (["AL_DIR_PREPARE", "AL_DIR_RESET", "AL_DIR_SETTINGS", "AL_DIR_ADJUST", "AL_DIR_SEND"].includes(message.type) && !message.inspect) {
          await concordarComDireitos();
          if (message.type === "AL_DIR_RESET" && !location.pathname.includes("/edit/")) await caixaComEspera();
        }
        return p();
      }).then((r) => sendResponse({ ...r, conta_flow: contaFlow() }))
        .catch((e) => sendResponse({ ok: false, error: String(e?.message || e), conta_flow: contaFlow() }));
      return true;
    };
    switch (message?.type) {
      case "AL_DIR_STATE":
        sendResponse({ ...estado(), conta_flow: contaFlow() });
        return;
      case "AL_DIR_SETTINGS":
        return responder(() => lerConfiguracoes(!!message.fresh || !!message.inspect, !!message.inspect));
      case "AL_DIR_DOWNLOAD_VIDEO":
        return responder(() => baixarVideo(message));
      case "AL_DIR_EDITOR_DIAG":
        return responder(() => diagnosticoDoEditor());
      case "AL_DIR_RESET":
        return responder(() => caixaVazia());
      case "AL_DIR_ADJUST":
        return responder(() => ajustarConfiguracoes(message.expected || {}));
      case "AL_DIR_PREPARE":
        return responder(() => preparar(message));
      case "AL_DIR_SEND":
        return responder(() => enviar(message));
      case "AL_DIR_CHECK_ATTACHED":
        sendResponse({ ...conferirAnexos(message), conta_flow: contaFlow() });
        return;
      case "AL_DIR_RESULTS":
        sendResponse({ ...resultados(message), conta_flow: contaFlow() });
        return;
      case "AL_DIR_DETAILS":
        return responder(() => detalhes(message));
      case "AL_DIR_BACK":
        return responder(() => voltar());
      case "AL_DIR_RIGHTS":
        if (message.concordar) return responder(async () => ({
          ok: true, concordadas: await concordarComDireitos(), ...pedidoDeDireitos(),
        }));
        sendResponse({ ok: true, ...pedidoDeDireitos(), conta_flow: contaFlow() });
        return;
      case "AL_DIR_UNSENT":
        sendResponse({ ...intacto(message), conta_flow: contaFlow() });
        return;
      case "AL_DIR_CLEAR":
        return responder(async () => ({ ok: true, limpeza: await limparCaixa(message.text, message.refs) }));
      default:
        return;
    }
  });
})();
