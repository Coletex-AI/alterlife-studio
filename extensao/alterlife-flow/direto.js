/**
 * AlterLife Flow — MODO DIRETO do Flow (Agente desligado): fila a partir dos pacotes de imagens do estúdio.
 *
 * Usa só a caixa da GRADE (flow-base-prompt-box fora da do Agente e da de edição). Cada mensagem faz UMA etapa e
 * devolve o que viu; a ordem é do painel, e o “vou enviar” do estúdio vem imediatamente antes do clique em
 * “Iniciar geração” (clicar já gera e gasta). Travas:
 *  - um único ponto de clique (`clicar`), por motivos listados; nunca “Salvar”, “Enviar mídia”, “Tentar novamente”,
 *    “Agente” nem apagar; o botão de enviar só no passo “enviar”;
 *  - configurações: lê o “Gatilho de configurações”; se precisar abrir o menu, só lê e fecha (Esc), sem escolher nada;
 *  - resultados: só blocos novos da grade (fora da linha de base); o editor da mídia é aberto só para ler o histórico
 *    e o endereço do arquivo exibido, e a página volta à grade;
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
  const idDoArquivo = (u) => (String(u || "").match(/\/image\/([0-9a-f-]{8,})/i) || [])[1] || null;
  const visivel = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const rotulo = (el) => norm(el.getAttribute("aria-label") || el.getAttribute("title") || textOf(el));
  const selecionado = (el) =>
    ["aria-pressed", "aria-checked", "aria-selected"].some((a) => el.getAttribute(a) === "true") ||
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

  /** Único lugar que clica. Recusa a lista proibida; o botão de enviar só com o motivo “enviar”. */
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
  const anexos = (box) => (box ? Array.from(box.querySelectorAll(S.chip)) : []);
  const anexoCarregado = (chip) => {
    const img = chip.querySelector("img");
    return !!img && img.complete && img.naturalWidth > 0;
  };
  const enviarBotao = (box) => box && box.querySelector(S.generateButton);

  // ── grade ─────────────────────────────────────────────────────────────────────────────────────────────────

  function blocos() {
    return Array.from(document.querySelectorAll(S.tile))
      .filter((t) => !t.closest(S.editorPage))
      .map((t, n) => {
        const img = t.querySelector("img");
        const src = img ? img.currentSrc || img.src : "";
        const texto = norm(textOf(t));
        const falha = S.failure.test(texto) ? texto.slice(0, 300) : null;
        return {
          el: t,
          key: src ? semQuery(src) : `sem-imagem:${n}`,
          carregado: !!img && img.complete && img.naturalWidth > 0,
          progresso: !falha && (!img || S.progress.test(texto) || !!t.querySelector("[role='progressbar'], mat-progress-bar, mat-progress-spinner")),
          falha,
        };
      });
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
      enviar_disponivel: !!botao && !botao.disabled,
      // Linha de base: blocos carregados + quantos blocos com falha já havia (blocos sem imagem não têm chave estável).
      blocos: blocos().filter((b) => b.carregado && !b.falha).map((b) => b.key)
        .concat([FALHAS_ANTES + blocos().filter((b) => b.falha).length]),
      blocos_em_progresso: blocos().filter((b) => b.progresso).length,
    };
  }

  // ── configurações (só leitura) ────────────────────────────────────────────────────────────────────────────

  function lerTexto(texto) {
    const t = norm(texto);
    const modelo = (t.match(/nano banana (?:2 lite|2|pro)/i) || [])[0] || null;
    return {
      mode: /\bv[íi]deo\b/i.test(t) && !/\bimagem\b/i.test(t) ? "Vídeo" : /\bimagem\b/i.test(t) ? "Imagem" : null,
      aspect: (t.match(/(16:9|4:3|1:1|3:4|9:16)/) || [])[1] || null,
      count: Number((t.match(/\bx([1-4])\b/i) || [])[1]) || null,
      model: modelo ? modelo.replace(/\s+/g, " ").replace(/nano banana/i, "Nano Banana").replace(/lite/i, "Lite").replace(/pro/i, "Pro") : null,
    };
  }

  async function lerConfiguracoes() {
    const box = caixa();
    const agente = agenteLigado(box);
    if (!box) return { ok: true, agent_on: agente, settings: null, cost_credits: null, cost_text: null, message: "não achei a caixa da grade (Agente ligado?)" };
    const gatilho = box.querySelector(S.settingsTrigger);
    if (!gatilho) throw new Error("não achei o “Gatilho de configurações” na caixa da grade");
    let lido = lerTexto(textOf(gatilho));
    let custo = (norm(textOf(box)).match(S.credits) || []);
    let fonte = "gatilho";
    if (!lido.mode || !lido.aspect || !lido.count || !lido.model || !custo.length) {
      // Abre o menu do gatilho só para LER (modo, formato, quantidade, modelo, custo) e fecha com Esc.
      clicar(gatilho, "abrir o gatilho de configurações (só leitura)");
      const menu = await esperar(() => document.querySelector(".cdk-overlay-pane [role='dialog'], .cdk-overlay-pane mat-menu-content, .cdk-overlay-pane .settings, .cdk-overlay-pane"), 4000);
      if (menu) {
        const botoes = Array.from(menu.querySelectorAll("button, [role='tab'], [role='radio'], [role='option'], mat-button-toggle"));
        const marcado = (re) => botoes.find((b) => re.test(norm(textOf(b))) && selecionado(b));
        const modo = marcado(/^(imagem|v[íi]deo)$/i);
        const formato = botoes.find((b) => ASPECTS.includes((textOf(b).match(/(16:9|4:3|1:1|3:4|9:16)/) || [])[1]) && selecionado(b));
        const qtd = marcado(/^x[1-4]$/i);
        const doMenu = lerTexto(textOf(menu));
        lido = {
          mode: modo ? (/imagem/i.test(textOf(modo)) ? "Imagem" : "Vídeo") : lido.mode,
          aspect: formato ? (textOf(formato).match(/(16:9|4:3|1:1|3:4|9:16)/) || [])[1] : lido.aspect,
          count: qtd ? Number(norm(textOf(qtd)).slice(1)) : lido.count,
          model: lido.model || doMenu.model,
        };
        custo = custo.length ? custo : norm(textOf(menu)).match(S.credits) || [];
        fonte = "gatilho e menu";
      }
      fecharMenu();
      await esperar(() => !document.querySelector(".cdk-overlay-pane .settings, .cdk-overlay-backdrop"), 3000);
    }
    return {
      ok: true, settings: lido, agent_on: agente, fonte,
      cost_credits: custo.length ? Number(custo[1]) : null,
      cost_text: custo.length ? custo[0] : null,
    };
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

  /** Linha do seletor cujo título traz o nome exato do arquivo (o nome inclui o hash do conteúdo). */
  function opcaoPorNome(raiz, nome) {
    const alvo = norm(nome).toLowerCase();
    const achadas = opcoes(raiz).filter((o) => norm(textOf(o)).toLowerCase().split(" ").includes(alvo));
    return achadas.length === 1 ? achadas[0] : null;
  }

  /**
   * Um anexo, passo a passo, conferindo cada passo: abrir o seletor → achar o recurso pelo nome exato (ou subir o
   * arquivo) → selecionar → “Incluir no comando” se o clique não tiver anexado → exatamente +1 anexo → imagem do anexo
   * carregada. Qualquer passo sem confirmação para tudo antes do envio.
   */
  async function anexar(box, ref) {
    const antes = anexos(box).length;
    const mais1 = () => anexos(box).length === antes + 1;
    clicar(box.querySelector(S.addButton), "abrir o seletor de recursos");
    const seletor = await esperar(() => document.querySelector(S.pickerContent), 6000);
    if (!seletor) throw new Error("o seletor de recursos não abriu");
    const busca = seletor.querySelector(S.pickerSearch);
    if (!busca) throw new Error("não achei “Pesquisar recursos” no seletor");
    escrever(busca, ref.name);
    let opcao = await esperar(() => opcaoPorNome(seletor, ref.name), 3000);
    let subiu = false;
    let entrou = false;
    if (!opcao) {
      // Não está no projeto: entrega o arquivo à entrada de arquivo do seletor (sem clicar em “Enviar mídia”).
      // CAMINHO NÃO VALIDADO NO FLOW REAL: é o ponto a provar no piloto. Depois de subir, aceita (a) o anexo entrar
      // sozinho, (b) uma linha com o nome exato ou (c) exatamente UMA linha nova na lista sem filtro.
      escrever(busca, "");
      await sleep(300);
      const vistas = new Set(opcoes(seletor).map(chaveOpcao));
      const entrada = seletor.querySelector("input[type='file']") || document.querySelector("flow-add-menu input[type='file']");
      if (!entrada) throw new Error("não achei a entrada de arquivo do seletor de recursos (subida ainda não validada no Flow real)");
      const blob = await (await fetch(ref.dataUrl)).blob();
      const dt = new DataTransfer();
      dt.items.add(new File([blob], ref.name, { type: blob.type || "image/jpeg" }));
      entrada.files = dt.files;
      entrada.dispatchEvent(new Event("change", { bubbles: true }));
      subiu = true;
      const achado = await esperar(() => {
        if (mais1()) return { anexou: true };
        const porNome = opcaoPorNome(seletor, ref.name);
        if (porNome) return { opcao: porNome };
        const novas = opcoes(seletor).filter((o) => !vistas.has(chaveOpcao(o)));
        return novas.length === 1 && novas[0].querySelector("img")?.complete ? { opcao: novas[0] } : null;
      }, 90000, 400);
      if (!achado) throw new Error(`o arquivo ${ref.name} não apareceu no seletor depois de subir`);
      entrou = !!achado.anexou;
      opcao = achado.opcao || null;
    }
    if (!entrou) {
      clicar(opcao, "selecionar o recurso");
      // Às vezes o primeiro clique já anexa; senão, conferir a prévia e “Incluir no comando”.
      entrou = !!(await esperar(mais1, 2500));
      if (!entrou) {
        const incluir = await esperar(() => {
          const painel = document.querySelector(S.pickerDetail);
          return painel && Array.from(painel.querySelectorAll("button")).find((b) => S.includeText.test(norm(textOf(b))));
        }, 5000);
        if (!incluir) throw new Error(`selecionei ${ref.name}, mas não apareceu “Incluir no comando”`);
        clicar(incluir, "incluir no comando");
        entrou = !!(await esperar(mais1, 8000));
      }
    }
    if (!entrou) throw new Error(`o anexo ${ref.name} não entrou na caixa (+1 anexo não confirmado)`);
    await sleep(300);
    if (anexos(box).length !== antes + 1) throw new Error("entrou mais de um anexo de uma vez");
    const chip = anexos(box)[antes];
    if (!(await esperar(() => anexoCarregado(chip), 60000, 250))) throw new Error(`a imagem do anexo ${ref.name} não carregou`);
    if (document.querySelector(S.pickerContent)) fecharMenu();
    await esperar(() => !document.querySelector(S.pickerContent), 3000);
    const img = chip.querySelector("img");
    return { subiu, file_id: idDoArquivo(img && (img.currentSrc || img.src)) };
  }

  async function colarTexto(box, texto) {
    const ed = editor(box);
    ed.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", texto);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (!(await esperar(() => norm(textOf(ed)) === norm(texto), 2000))) document.execCommand("insertText", false, texto);
    if (!(await esperar(() => norm(textOf(ed)) === norm(texto), 3000))) {
      throw new Error("o texto na caixa não ficou igual ao do pacote");
    }
  }

  async function preparar({ text, refs }) {
    const box = caixa();
    if (!box) throw new Error("não achei a caixa da grade (o Agente está ligado?)");
    if (agenteLigado(box)) throw new Error("o Agente está ligado: desligue para usar o modo direto");
    const ed = editor(box);
    if (!ed) throw new Error("não achei o campo do comando na caixa da grade");
    if (norm(textOf(ed)) || anexos(box).length) {
      throw new Error("a caixa não está vazia (texto ou anexos de antes): limpe à mão; nada foi enviado");
    }
    const anexados = [];
    for (const ref of refs) {
      const r = await anexar(box, ref);
      anexados.push({ index: ref.index, sha256: ref.sha256, name: ref.name, subiu: r.subiu, file_id: r.file_id });
    }
    await colarTexto(box, text);
    return { ok: true, attached: anexados, anexos: anexos(box).length };
  }

  // ── envio ─────────────────────────────────────────────────────────────────────────────────────────────────

  async function enviar({ text, refs }) {
    const box = caixa();
    const ed = editor(box);
    if (!ed || norm(textOf(ed)) !== norm(text)) throw new Error("o texto da caixa mudou antes do envio; nada foi enviado");
    if (anexos(box).length !== refs || !anexos(box).every(anexoCarregado)) throw new Error("os anexos mudaram ou não carregaram; nada foi enviado");
    const botao = enviarBotao(box);
    if (!botao || botao.disabled) throw new Error("“Iniciar geração” está indisponível; nada foi enviado");
    const t0 = performance.now();
    clicar(botao, "enviar");
    const aceito = await esperar(() => !norm(textOf(editor(caixa()) || ed)), 15000, 100);
    return { ok: true, aceito: !!aceito, ms_ate_aceitar: aceito ? Math.round(performance.now() - t0) : null };
  }

  // ── resultados: só blocos novos ───────────────────────────────────────────────────────────────────────────

  function resultados({ baseline }) {
    const base = new Set(baseline || []);
    const marca = (baseline || []).find((k) => k.startsWith(FALHAS_ANTES));
    const falhasAntes = marca ? Number(marca.slice(FALHAS_ANTES.length)) || 0 : 0;
    const todos = blocos();
    const comFalha = todos.filter((b) => b.falha);
    const novos = todos.filter((b) => !b.falha && !base.has(b.key));
    // Bloco com falha a mais do que antes do clique = falha deste pedido (o Flow põe o bloco novo no começo).
    const falha = comFalha.length > falhasAntes ? comFalha[0].falha : null;
    const alerta = Array.from(document.querySelectorAll("[role='alert'], mat-snack-bar-container"))
      .map((a) => norm(textOf(a))).find((t) => S.failure.test(t)) || null;
    return {
      ok: true,
      novos: novos.map((b) => ({ key: b.key, carregado: b.carregado, progresso: b.progresso })),
      carregados: novos.filter((b) => b.carregado && !b.progresso).map((b) => b.key),
      em_progresso: novos.filter((b) => b.progresso).length,
      falha: falha || alerta,
    };
  }

  /** Abre o bloco no editor e LÊ: id do editor, texto COMPLETO do histórico, anexos e o arquivo exibido. */
  async function detalhes({ key }) {
    const bloco = blocos().find((b) => b.key === key);
    if (!bloco) throw new Error("o bloco novo não está mais na grade");
    const alvo = bloco.el.querySelector("img") || bloco.el;
    clicar(alvo, "abrir a mídia no editor (só leitura; não gera nada)");
    const aberto = await esperar(() => /\/edit\/[0-9a-f-]{8,}/i.test(location.pathname) && document.querySelector(S.editorPage), 10000);
    if (!aberto) throw new Error("o editor da mídia não abriu");
    const editId = (location.pathname.match(/\/edit\/([0-9a-f-]+)/i) || [])[1];
    const painel = await esperar(() => document.querySelector(S.historyPanel), 8000);
    if (!painel) throw new Error("não achei o histórico da mídia");
    const passos = Array.from(painel.querySelectorAll(S.historyStep));
    const passo = passos.find((p) => selecionado(p)) || passos[passos.length - 1] || painel;
    let prompt = passo.querySelector(S.historyPrompt) || painel.querySelector(S.historyPrompt);
    if (!prompt) throw new Error("não achei o comando no histórico");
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
    const refs = Array.from(passo.querySelectorAll("img"))
      .filter((i) => !i.closest(S.historyPrompt) && i.getBoundingClientRect().width < 80)
      .map((i) => idDoArquivo(i.currentSrc || i.src));
    const principal = await esperar(() => {
      const i = document.querySelector(S.mainImage);
      return i && i.complete && i.naturalWidth > 0 ? i : null;
    }, 15000);
    const src = principal ? principal.currentSrc || principal.src : null;
    // No editor, “Baixar mídia” fica indisponível durante o processamento: mais um sinal de conclusão.
    const baixar = document.querySelector(S.downloadButton);
    return {
      baixar_disponivel: !!baixar && !baixar.disabled && baixar.getAttribute("aria-disabled") !== "true",
      ok: true,
      edit_id: editId,
      file_id: idDoArquivo(src),
      url: src,
      largura_exibida: principal ? principal.naturalWidth : null,
      altura_exibida: principal ? principal.naturalHeight : null,
      history_text: texto,
      history_ref_count: refs.length,
      history_ref_ids: refs.every(Boolean) ? refs : null,
    };
  }

  async function voltar() {
    if (location.pathname.includes("/edit/")) history.back();
    const ok = await esperar(() => !location.pathname.includes("/edit/") && caixa(), 8000);
    return { ok: !!ok };
  }

  // ── mensagens ─────────────────────────────────────────────────────────────────────────────────────────────

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (sender.id !== chrome.runtime.id) return;
    const responder = (p) => {
      Promise.resolve().then(p).then(sendResponse).catch((e) => sendResponse({ ok: false, error: String(e?.message || e) }));
      return true;
    };
    switch (message?.type) {
      case "AL_DIR_STATE":
        sendResponse(estado());
        return;
      case "AL_DIR_SETTINGS":
        return responder(() => lerConfiguracoes());
      case "AL_DIR_PREPARE":
        return responder(() => preparar(message));
      case "AL_DIR_SEND":
        return responder(() => enviar(message));
      case "AL_DIR_RESULTS":
        sendResponse(resultados(message));
        return;
      case "AL_DIR_DETAILS":
        return responder(() => detalhes(message));
      case "AL_DIR_BACK":
        return responder(() => voltar());
      default:
        return;
    }
  });
})();
