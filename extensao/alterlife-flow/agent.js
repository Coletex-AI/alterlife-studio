/**
 * AlterLife Flow — tela de CONVERSA do Flow (agente): fila a partir dos pacotes de imagens do estúdio.
 *
 * Cada mensagem faz UMA etapa e devolve o que viu; quem decide a ordem é o painel, e o “vou enviar” do estúdio vem
 * imediatamente antes do clique em enviar (clicar em enviar gasta: não há confirmação depois). Travas:
 *  - só clica pelos motivos listados em `clicar`; nunca em “Salvar” nem em “Enviar mídia” (o arquivo é entregue direto
 *    à entrada de arquivo do seletor); o botão de enviar só no passo “enviar”;
 *  - configurações do agente: abre o painel, LÊ e fecha sem salvar;
 *  - página da mídia (segunda prova): abre pelo bloco da grade, só lê o histórico e volta.
 * Seletores em selectors.js (FLOW_AGENT_SELECTORS).
 */
(function () {
  "use strict";
  if (globalThis.__alterlifeAgent) return;
  globalThis.__alterlifeAgent = true;

  const S = globalThis.FLOW_AGENT_SELECTORS;
  const ASPECTS = ["16:9", "4:3", "1:1", "3:4", "9:16"];
  const norm = (t) => String(t || "").replace(/\s+/g, " ").trim();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const textOf = (el) => String(typeof el.innerText === "string" ? el.innerText : el.textContent || "");
  const semQuery = (u) => String(u || "").split(/[?#]/)[0];
  const one = (list, root = document) => {
    for (const s of list) {
      const el = root.querySelector(s);
      if (el) return el;
    }
    return null;
  };
  const all = (list, root = document) => {
    const out = [];
    for (const s of list) root.querySelectorAll(s).forEach((e) => out.includes(e) || out.push(e));
    return out.sort((a, b) => (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));
  };
  const visivel = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const rotulo = (el) => norm(el.getAttribute("aria-label") || el.getAttribute("title") || textOf(el));
  const selecionado = (el) =>
    ["aria-pressed", "aria-checked", "aria-selected"].some((a) => el.getAttribute(a) === "true") ||
    el.checked === true ||
    /\b(selected|checked|active|mat-mdc-button-toggle-checked|mdc-segmented-button--selected|mat-mdc-radio-checked)\b/.test(
      String(el.className || "") + " " + String(el.parentElement?.className || ""),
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

  /** Único lugar que clica. Recusa “Salvar”/“Enviar mídia”; o botão de enviar só com o motivo “enviar”. */
  function clicar(el, motivo) {
    if (!el) throw new Error("não achei o elemento para " + motivo);
    const r = rotulo(el);
    if (S.neverClick.test(r)) throw new Error(`recusei clicar em “${r}” (${motivo})`);
    const ehEnviar = !!el.closest("flow-generate-icon-button") || /iniciar gera/i.test(r);
    if (ehEnviar !== (motivo === "enviar")) {
      throw new Error(ehEnviar ? `recusei clicar no botão de enviar fora do envio (${motivo})` : "o botão de envio não é o esperado");
    }
    el.click();
  }

  function botaoPorTexto(raiz, re) {
    return Array.from(raiz.querySelectorAll("button, [role='button'], [role='menuitem'], [role='option'], a"))
      .filter(visivel)
      .find((b) => re.test(rotulo(b)));
  }

  const editor = () => one(S.editor);
  const caixa = () => one(S.promptBox);
  const anexosNaCaixa = () => {
    const c = caixa();
    return c ? all(S.ingredientChip, c) : [];
  };
  const bolhas = () => all(S.bubble);
  const daPessoa = (b) => !!one(S.userText, b);
  const bolhasDaPessoa = () => bolhas().filter(daPessoa);

  // ── estado ────────────────────────────────────────────────────────────────────────────────────────────────

  function estado() {
    const ed = editor();
    const botao = one(S.generateButton);
    return {
      ok: true,
      href: semQuery(location.href),
      editor: !!ed,
      texto_tamanho: ed ? norm(textOf(ed)).length : null,
      anexos: anexosNaCaixa().length,
      mensagens_da_pessoa: bolhasDaPessoa().length,
      enviar_disponivel: !!botao && !botao.disabled,
    };
  }

  // ── configurações do agente (só leitura) ──────────────────────────────────────────────────────────────────

  function painelDeConfiguracoes() {
    const titulo = Array.from(document.querySelectorAll("h1, h2, h3, [role='heading'], span, div"))
      .filter((el) => visivel(el) && norm(textOf(el)).length < 40 && S.settingsTitle.test(norm(textOf(el))))
      .pop();
    if (!titulo) return null;
    for (let n = titulo.parentElement; n && n !== document.body; n = n.parentElement) {
      if (botaoPorTexto(n, /^salvar$/i)) return n;
    }
    return null;
  }

  function depoisDe(a, b) {
    return !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
  }

  async function lerConfiguracoes() {
    let painel = painelDeConfiguracoes();
    if (!painel) {
      clicar(one(S.settingsButton), "abrir as configurações do agente (só leitura)");
      painel = await esperar(painelDeConfiguracoes, 6000);
    }
    if (!painel) throw new Error("não achei o painel “Configurações do agente”");
    const marcos = Array.from(painel.querySelectorAll("*")).filter((el) => norm(textOf(el)).length < 60);
    const img = marcos.find((el) => S.imageSection.test(norm(textOf(el))));
    const vid = marcos.find((el) => S.videoSection.test(norm(textOf(el))));
    const daImagem = (el) => (!img || depoisDe(img, el)) && (!vid || depoisDe(el, vid));
    const botoes = Array.from(painel.querySelectorAll("button, [role='radio'], [role='button'], mat-button-toggle, [role='option']"));
    const formato = botoes.filter(daImagem).find((b) => ASPECTS.includes((textOf(b).match(/(16:9|4:3|1:1|3:4|9:16)/) || [])[1]) && selecionado(b));
    const quantidade = botoes.filter(daImagem).find((b) => /^x[1-4]$/i.test(norm(textOf(b))) && selecionado(b));
    const seletorDeModelo = botoes
      .concat(Array.from(painel.querySelectorAll("mat-select, [aria-haspopup]")))
      .filter(daImagem)
      .find((b) => /nano banana/i.test(textOf(b)));
    const confirmar = Array.from(painel.querySelectorAll("[role='radio'], input[type='radio'], mat-radio-button"))
      .find((r) => selecionado(r) && /(sempre|nunca)/i.test(textOf(r.closest("label, mat-radio-button, [role='radio']") || r) || r.value || ""));
    const lido = {
      aspect: formato ? (textOf(formato).match(/(16:9|4:3|1:1|3:4|9:16)/) || [])[1] : null,
      count: quantidade ? Number(norm(textOf(quantidade)).slice(1)) : null,
      model: seletorDeModelo ? (norm(textOf(seletorDeModelo)).match(/nano banana[^·|]*/i) || [""])[0].replace(/\s*(arrow_drop_down|expand_more)\s*$/i, "").trim() : null,
      confirm: confirmar ? (/(sempre)/i.test(textOf(confirmar.closest("label, mat-radio-button, [role='radio']") || confirmar)) ? "Sempre" : "Nunca") : null,
    };
    // Fecha SEM salvar: o botão de fechar/voltar do painel; senão, Esc.
    const fechar = Array.from(painel.querySelectorAll("button")).find((b) => S.closeLabels.test(rotulo(b)));
    if (fechar) clicar(fechar, "fechar as configurações sem salvar");
    else document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    const fechou = await esperar(() => !painelDeConfiguracoes(), 4000);
    return { ok: true, settings: lido, fechou: !!fechou };
  }

  // ── anexos e texto ────────────────────────────────────────────────────────────────────────────────────────

  function escrever(campo, valor) {
    // Campo de busca do SELETOR DE RECURSOS (não é a caixa do comando).
    campo.value = valor;
    campo.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function itemPorNome(raiz, nome) {
    const alvo = norm(nome);
    const caminhante = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    for (let n = caminhante.nextNode(); n; n = caminhante.nextNode()) {
      if (norm(n.textContent) === alvo) {
        const el = n.parentElement;
        return el.closest("[role='option'], [role='button'], button, li, mat-list-item, [tabindex]") || el;
      }
    }
    return null;
  }

  async function anexar(ref) {
    const antes = anexosNaCaixa().length;
    clicar(one(S.addButton), "abrir o seletor de recursos");
    const busca = await esperar(() => one(S.pickerSearch), 6000);
    if (!busca) throw new Error("não achei o seletor de recursos (“Pesquisar recursos”)");
    let seletor = busca;
    for (let n = busca.parentElement; n && n !== document.body; n = n.parentElement) {
      seletor = n;
      if (botaoPorTexto(n, S.includeButton) || n.querySelector("input[type='file']")) break;
    }
    escrever(busca, ref.name);
    let item = await esperar(() => itemPorNome(seletor, ref.name), 3000);
    let subiu = false;
    if (!item) {
      // Não está no projeto: entrega o arquivo à entrada do seletor (sem clicar em “Enviar mídia”).
      const entrada = seletor.querySelector("input[type='file']") || document.querySelector("input[type='file']");
      if (!entrada) throw new Error("não achei a entrada de arquivo do seletor de recursos");
      const blob = await (await fetch(ref.dataUrl)).blob();
      const dt = new DataTransfer();
      dt.items.add(new File([blob], ref.name, { type: blob.type || "image/jpeg" }));
      entrada.files = dt.files;
      entrada.dispatchEvent(new Event("change", { bubbles: true }));
      subiu = true;
      escrever(busca, ref.name);
      item = await esperar(() => itemPorNome(seletor, ref.name), 45000, 400);
      if (!item) throw new Error(`o arquivo ${ref.name} não apareceu no seletor depois de subir`);
    }
    clicar(item, "selecionar o recurso pelo nome exato");
    const incluir = await esperar(() => botaoPorTexto(seletor, S.includeButton), 5000);
    clicar(incluir, "incluir no comando");
    if (!(await esperar(() => anexosNaCaixa().length === antes + 1, 8000))) {
      throw new Error(`o anexo ${ref.name} não apareceu na caixa de comando`);
    }
    return { subiu };
  }

  async function colarTexto(texto) {
    const ed = editor();
    ed.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", texto);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (!(await esperar(() => norm(textOf(ed)) === norm(texto), 2000))) {
      document.execCommand("insertText", false, texto);
    }
    if (!(await esperar(() => norm(textOf(ed)) === norm(texto), 3000))) {
      throw new Error("o texto na caixa de comando não ficou igual ao do pacote");
    }
  }

  async function preparar({ text, refs }) {
    const ed = editor();
    if (!ed) throw new Error("não achei a caixa de comando “O que você quer criar?”");
    if (norm(textOf(ed)) || anexosNaCaixa().length) {
      throw new Error("a caixa de comando não está vazia (texto ou anexos de antes): limpe à mão; nada foi enviado");
    }
    const anexados = [];
    for (const ref of refs) {
      const r = await anexar(ref);
      anexados.push({ index: ref.index, sha256: ref.sha256, name: ref.name, subiu: r.subiu });
    }
    await colarTexto(text);
    return { ok: true, attached: anexados, anexos: anexosNaCaixa().length };
  }

  // ── envio ─────────────────────────────────────────────────────────────────────────────────────────────────

  async function enviar({ text, refs }) {
    const ed = editor();
    if (!ed || norm(textOf(ed)) !== norm(text)) throw new Error("o texto da caixa mudou antes do envio; nada foi enviado");
    if (anexosNaCaixa().length !== refs) throw new Error("os anexos da caixa mudaram antes do envio; nada foi enviado");
    const antes = bolhasDaPessoa().length;
    const botao = one(S.generateButton);
    if (!botao || botao.disabled) throw new Error("o botão de enviar está indisponível; nada foi enviado");
    clicar(botao, "enviar");
    const nova = await esperar(() => bolhasDaPessoa()[antes] || null, 20000, 250);
    if (!nova) return { ok: true, apareceu: false };
    return { ok: true, apareceu: true, texto_confere: norm(textOf(one(S.userText, nova))) === norm(text), mensagens_da_pessoa: bolhasDaPessoa().length };
  }

  // ── opções da resposta logo depois da nossa mensagem ──────────────────────────────────────────────────────

  function resposta(antes) {
    const nossa = bolhasDaPessoa()[antes];
    if (!nossa) return null;
    const lista = bolhas();
    const out = [];
    for (const b of lista.slice(lista.indexOf(nossa) + 1)) {
      if (daPessoa(b)) break;
      out.push(b);
    }
    return { nossa, bolhas: out };
  }

  function opcoes({ before }) {
    const r = resposta(before);
    if (!r) return { ok: true, achou_mensagem: false, options: [], done: false };
    const imagens = r.bolhas.flatMap((b) => all(S.optionImage, b));
    return {
      ok: true,
      achou_mensagem: true,
      texto_da_mensagem: norm(textOf(one(S.userText, r.nossa))).length,
      options: imagens.map((img) => ({ key: semQuery(img.currentSrc || img.src), src: img.currentSrc || img.src, alt: img.alt || null })),
      done: r.bolhas.some((b) => !!one(S.replyDone, b)),
      agent_text: norm(r.bolhas.map((b) => all(S.agentText, b).map(textOf).join(" ")).join(" ")).slice(0, 2000),
    };
  }

  // ── segunda prova: página da mídia (só lendo o histórico) ─────────────────────────────────────────────────

  async function historicoDaMidia({ src, text }) {
    const voltarPara = location.href;
    const bloco = Array.from(document.querySelectorAll("flow-image-tile img")).find((i) => semQuery(i.currentSrc || i.src) === semQuery(src));
    if (!bloco) return { ok: true, prova: "indisponivel", motivo: "a mídia não está na grade" };
    const alvo = bloco.closest("flow-image-tile")?.querySelector("[role='button'], button, a") || bloco;
    if (S.neverClick.test(rotulo(alvo)) || /reutilizar|favorit|mais op/i.test(rotulo(alvo))) {
      return { ok: true, prova: "indisponivel", motivo: "o bloco da grade não abre a mídia sem outro botão" };
    }
    clicar(alvo, "abrir a página da mídia (só leitura; não gera nada)");
    const abriu = await esperar(() => /\/edit\/[0-9a-f-]{8,}/i.test(location.pathname), 8000);
    if (!abriu) return { ok: true, prova: "indisponivel", motivo: "a página da mídia não abriu" };
    const midia = (location.pathname.match(/\/edit\/([0-9a-f-]+)/i) || [])[1];
    await sleep(1500);
    const nosso = norm(text);
    const blocos = Array.from(document.querySelectorAll("p, span, div"))
      .filter((el) => visivel(el) && el.children.length === 0)
      .map((el) => norm(textOf(el)).replace(/(\.\.\.|…)$/, "").trim())
      .filter((t) => t.length >= 40);
    const confere = blocos.some((t) => nosso.startsWith(t) || t === nosso);
    const principal = Array.from(document.querySelectorAll("img")).filter(visivel)
      .sort((a, b) => b.naturalWidth * b.naturalHeight - a.naturalWidth * a.naturalHeight)[0];
    history.back();
    await esperar(() => location.href === voltarPara, 8000);
    await sleep(800);
    return {
      ok: true, midia, prova: confere ? "confere" : blocos.length ? "difere" : "indisponivel",
      principal: principal ? { src: principal.currentSrc || principal.src, largura: principal.naturalWidth, altura: principal.naturalHeight } : null,
    };
  }

  // ── mensagens ─────────────────────────────────────────────────────────────────────────────────────────────

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return;
    const responder = (p) => {
      Promise.resolve().then(p).then(sendResponse).catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
      return true;
    };
    switch (message?.type) {
      case "AL_AG_STATE":
        sendResponse(estado());
        return;
      case "AL_AG_SETTINGS":
        return responder(() => lerConfiguracoes());
      case "AL_AG_PREPARE":
        return responder(() => preparar(message));
      case "AL_AG_SEND":
        return responder(() => enviar(message));
      case "AL_AG_OPTIONS":
        sendResponse(opcoes(message));
        return;
      case "AL_AG_HISTORY":
        return responder(() => historicoDaMidia(message));
      default:
        return;
    }
  });
})();
