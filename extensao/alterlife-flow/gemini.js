/**
 * AlterLife · Gemini Imagens (X01): content script de gemini.google.com.
 *
 * Um pedido por vez, mandado pelo painel: conversa do personagem → modo Imagens (menu “+” › Criar imagem) →
 * modelo e nível no seletor → Proporção → referência externa na frente ou recuperação explícita de identidade →
 * cola o prompt → confere o texto
 * → envio com entrada confiável (faixa de depuração, como no Flow) → espera a imagem NOVA (fora da linha de base), o
 * aviso de limite ou a resposta sem imagem → devolve o endereço/bytes da imagem, o que leu na tela e cada passo com
 * horário (o painel mostra ao vivo e o estúdio guarda).
 *
 * Seletores: leitura headless sem login (campo `rich-textarea .ql-editor`, “Envio e ferramentas”, seletor
 * `[data-test-id=bard-mode-menu-button]`) e as telas do Gemini logado enviadas por Coletex em 11/10/2026 (menu “+”,
 * etiqueta “Imagens”, caixa “Descreva sua imagem”, “Proporção”, seletor de modelo e nível). Nunca clica em estilo
 * pronto. Clica só em: menu “+” e seus itens “Criar imagem”/“Enviar arquivos”, seletor de modelo, “Proporção”, enviar.
 * Não lê cookies nem tokens.
 */
(function () {
  if (globalThis.__alterlifeGemini) return;
  globalThis.__alterlifeGemini = true;

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const visivel = (el) => !!el && el.getClientRects().length > 0 && el.getBoundingClientRect().width > 0;
  async function esperar(fn, ms, passo = 250) {
    const fim = Date.now() + ms;
    for (;;) {
      const v = fn();
      if (v) return v;
      if (Date.now() > fim) return null;
      await sleep(passo);
    }
  }
  const icone = (b) => {
    const i = b.querySelector("mat-icon");
    return i ? String(i.getAttribute("fonticon") || i.textContent || "").trim().toLowerCase() : "";
  };
  const rotulo = (b) => `${b.getAttribute("aria-label") || ""} ${b.getAttribute("mattooltip") || ""}`.trim();
  const textoDe = (el) => String(el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();

  // Trilha do pedido em curso: cada passo com horário, ao vivo para o painel e devolvida no fim.
  let trilha = [];
  let pedidoId = null;
  function passo(nome, detalhe, ok = true) {
    const p = { t: new Date().toISOString(), passo: nome, ok, detalhe: detalhe ? String(detalhe).slice(0, 300) : null };
    trilha.push(p);
    const request_id = pedidoId;
    Promise.resolve()
      .then(() => chrome.runtime.sendMessage({ type: "AL_GEMINI_PASSO", request_id, ...p }))
      .catch(() => {});
    return p;
  }

  /** Itens visíveis de menus abertos (Angular Material/CDK). */
  function itensDeMenu() {
    const sel = "[role='menuitem'], [role='menuitemradio'], [role='menuitemcheckbox'], [role='option'], .mat-mdc-menu-item, mat-option, .cdk-overlay-pane button";
    return [...document.querySelectorAll(sel)].filter((el, n, todos) => visivel(el) && todos.indexOf(el) === n);
  }
  const itemDeMenu = (re) => itensDeMenu().find((el) => re.test(textoDe(el))) || null;
  const marcado = (el) =>
    el.getAttribute("aria-checked") === "true" || el.getAttribute("aria-selected") === "true" ||
    /\b(is-selected|selected|checked)\b/.test(String(el.className || "")) || ["check", "done"].includes(icone(el));
  async function fecharMenu() {
    if (!itensDeMenu().length) return;
    const fundo = document.querySelector(".cdk-overlay-backdrop");
    if (fundo) fundo.click();
    else (document.activeElement || document.body).dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", code: "Escape", bubbles: true }));
    await esperar(() => !itensDeMenu().length, 1500, 100);
  }

  function campo() {
    const sels = ["rich-textarea .ql-editor[contenteditable='true']", "div.ql-editor[contenteditable='true']",
      "[role='textbox'][contenteditable='true']"];
    for (const s of sels) {
      const el = [...document.querySelectorAll(s)].find(visivel);
      if (el) return el;
    }
    return null;
  }

  /** Área da caixa de entrada (onde aparecem os anexos). */
  function areaDaCaixa() {
    const c = campo();
    return (c && (c.closest("input-area-v2, .input-area, input-container, .text-input-field") || c.parentElement)) || document;
  }

  function botaoEnviar() {
    return [...document.querySelectorAll("button")].find((b) => {
      if (!visivel(b)) return false;
      const r = rotulo(b);
      return /enviar mensagem|send message|^enviar$|^send$/i.test(r) || ["send", "arrow_upward"].includes(icone(b));
    }) || null;
  }
  const desativado = (b) => !b || b.disabled || b.getAttribute("aria-disabled") === "true";

  function botaoParar() {
    return [...document.querySelectorAll("button")].find((b) => visivel(b) && (icone(b) === "stop" || /parar resposta|stop response|interromper/i.test(rotulo(b)))) || null;
  }

  function anexosNaCaixa() {
    const area = areaDaCaixa();
    return [...area.querySelectorAll("uploader-file-preview, .file-preview, [data-test-id*='file-preview'], [data-test-id*='uploaded'], img")]
      .filter((el) => el.tagName !== "IMG" || /^blob:|^data:|googleusercontent/.test(el.getAttribute("src") || "")).length;
  }

  function anexoCarregando() {
    return !!areaDaCaixa().querySelector("mat-progress-spinner, [role='progressbar'], .loading");
  }

  function respostas() {
    return [...document.querySelectorAll("model-response")];
  }

  const BUSCA = /gstatic\.com|encrypted-tbn|unsplash\.com/i;
  /** Imagens geradas nas respostas: blob/data ou googleusercontent, decodificadas (≥ 200 px), fora de busca. */
  function imagensGeradas() {
    const fonte = (i) => i.currentSrc || i.getAttribute("src") || "";
    return respostas()
      .flatMap((r) => [...r.querySelectorAll("generated-image img, single-image img, img")])
      .filter((i, n, todos) => todos.indexOf(i) === n)
      .filter((i) => {
        const s = fonte(i);
        return s && !BUSCA.test(s) && (/^blob:|^data:image\//.test(s) || /googleusercontent\.com/i.test(s)) && i.naturalWidth >= 200 && i.naturalHeight >= 200;
      });
  }

  function textoDaUltima() {
    const r = respostas().slice(-1)[0];
    return r ? String(r.innerText || r.textContent || "").trim() : "";
  }

  const U = globalThis.ALUtil; // sidepanel/util.js, carregado antes no manifesto
  const conta = () => U.contaDoGemini(location.href) ?? 0;

  function botaoModo() {
    return document.querySelector("[data-test-id='bard-mode-menu-button']");
  }

  function modo() {
    const b = botaoModo();
    return b ? textoDe(b).slice(0, 60) : null;
  }

  /** Botão “+” da caixa (“Envio e ferramentas”), não a etiqueta “Imagens”. */
  function botaoMais() {
    return [...document.querySelectorAll("button")].find((b) => visivel(b) && (
      /envio e ferramentas|abrir menu de envio|enviar arquivos|upload|ferramentas|tools/i.test(rotulo(b)) ||
      ["add", "plus", "add_2"].includes(icone(b)))) || null;  // prettier-ignore
  }

  function emModoImagem() {
    const ed = campo();
    const dica = ed ? `${ed.getAttribute("data-placeholder") || ""} ${ed.getAttribute("aria-label") || ""}` : "";
    if (/descreva sua imagem|describe your image/i.test(dica)) return true;
    return [...document.querySelectorAll("button, [role='button']")].some((b) => visivel(b) && /^(imagens|images)$/i.test(textoDe(b)));
  }

  async function entrarModoImagem() {
    if (emModoImagem()) return passo("modo Imagens já ativo");
    const mais = botaoMais();
    if (!mais) return passo("modo Imagens", "não achei o botão +", false);
    mais.click();
    const item = await esperar(() => itemDeMenu(/^(criar imagem|create image)/i), 3000);
    if (!item) {
      await fecharMenu();
      return passo("modo Imagens", "o menu + não mostrou “Criar imagem”", false);
    }
    item.click();
    return (await esperar(emModoImagem, 5000))
      ? passo("modo Imagens ativo (+ › Criar imagem)")
      : passo("modo Imagens", "cliquei em “Criar imagem”, mas a etiqueta “Imagens” não apareceu", false);
  }

  const NIVEIS = { "Mín.": /^(m[ií]n\.?|minimal)(\s|$)/i, "Médio": /^(m[ée]dio|medium)(\s|$)/i, "Máx.": /^(m[áa]x\.?)(\s|$)/i };
  const MODELO_RE = /^(\d+(?:\.\d+)?\s+(?:Flash Lite|Flash-Lite|Flash|Pro))\b/i;
  const reModelo = (nome) => new RegExp("^" + nome.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+") + (/lite$/i.test(nome) ? "" : "(?!\\s*-?\\s*lite)"), "i");

  async function abrirSeletor() {
    const b = botaoModo();
    if (!b) return null;
    b.click();
    return esperar(() => itemDeMenu(MODELO_RE), 3000);
  }

  /** O que o seletor mostra marcado (modelo e nível); fecha o menu. */
  async function lerSeletor() {
    if (!(await abrirSeletor())) {
      await fecharMenu();
      return { modelo: null, nivel: null };
    }
    const marcados = itensDeMenu().filter(marcado).map(textoDe);
    const m = marcados.map((t) => t.match(MODELO_RE)).find(Boolean);
    const nivel = Object.keys(NIVEIS).find((n) => marcados.some((t) => NIVEIS[n].test(t))) || null;
    await fecharMenu();
    return { modelo: m ? m[1] : null, nivel };
  }

  async function escolherNoSeletor(re, nome) {
    if (!(await abrirSeletor())) {
      await fecharMenu();
      return passo(`seletor: ${nome}`, "o seletor de modelo não abriu", false);
    }
    const item = itemDeMenu(re);
    if (!item) {
      await fecharMenu();
      return passo(`seletor: ${nome}`, `não achei “${nome}” no seletor`, false);
    }
    if (!marcado(item)) item.click();
    await sleep(300);
    await fecharMenu();
    return passo(`seletor: ${nome}`);
  }

  async function escolherModeloENivel(modelo, nivel) {
    // T52: o que vale é o seletor LIDO no fim (às 03:45 ele mostrava "3.8 Flash, Máx." e a tentativa foi recusada porque
    // um clique intermediário falhou ao abrir o menu). Até 2 voltas: escolhe, lê; confere só pelo lido.
    let lido = { modelo: null, nivel: null };
    for (let volta = 0; volta < 2; volta++) {
      lido = await lerSeletor();
      if (modelo && lido.modelo !== modelo) await escolherNoSeletor(reModelo(modelo), modelo);
      if (nivel && NIVEIS[nivel] && lido.nivel !== nivel) await escolherNoSeletor(NIVEIS[nivel], nivel);
      lido = await lerSeletor();
      if ((!modelo || lido.modelo === modelo) && (!nivel || lido.nivel === nivel)) break;
    }
    const confere = (!modelo || lido.modelo === modelo) && (!nivel || lido.nivel === nivel);
    passo("seletor lido", `modelo ${lido.modelo || "?"}, nível ${lido.nivel || "?"}`, confere);
    return { ...lido, ok: confere };
  }

  function botaoProporcao() {
    return [...document.querySelectorAll("button, [role='button']")].find((b) => visivel(b) &&
      (/propor[cç][aã]o|aspect ratio/i.test(`${textoDe(b)} ${rotulo(b)}`))) || null;  // prettier-ignore
  }
  function lerProporcao() {
    const b = botaoProporcao();
    const m = b && `${textoDe(b)} ${rotulo(b)}`.match(/\b(\d+:\d+)\b/);
    return m ? m[1] : null;
  }

  async function escolherProporcao(aspecto) {
    const b = botaoProporcao();
    if (!b) {
      passo(`proporção ${aspecto}`, "não achei o botão Proporção; nada será enviado", false);
      return null;
    }
    b.click();
    const item = await esperar(() => itensDeMenu().find((el) => textoDe(el).split(" ")[0] === aspecto), 3000);
    if (!item) {
      await fecharMenu();
      passo(`proporção ${aspecto}`, "a opção não apareceu no menu Proporção", false);
      return null;
    }
    item.click();
    await sleep(300);
    await fecharMenu();
    let lida = lerProporcao();
    if (!lida) {
      const atual = botaoProporcao();
      atual?.click();
      const selecionada = await esperar(() => itensDeMenu().find(marcado), 1500, 100);
      lida = selecionada ? textoDe(selecionada).match(/\b(\d+:\d+)\b/)?.[1] || null : null;
      await fecharMenu();
    }
    passo(`proporção ${aspecto}`, lida ? `seleção confirmada: ${lida}` : "não consegui confirmar a seleção", lida === aspecto);
    return lida === aspecto ? lida : null;
  }

  function arquivoDe(ref, i) {
    const bin = atob(ref.data_base64);
    const bytes = new Uint8Array(bin.length);
    for (let k = 0; k < bin.length; k++) bytes[k] = bin.charCodeAt(k);
    const ext = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp" }[ref.mime] || "png";
    return new File([bytes], `referencia-${i + 1}.${ext}`, { type: ref.mime || "image/png" });
  }

  const dialogoAberto = () => [...document.querySelectorAll("mat-dialog-container, [role='dialog'], [role='alertdialog']")].some(visivel);
  /** T52: clica no botão de seguir de um aviso aberto (continuar, concordo, aceitar, entendi, ok). Nunca em cancelar/recusar. */
  function aceitarAviso() {
    const dialogos = [...document.querySelectorAll("mat-dialog-container, [role='dialog'], [role='alertdialog']")].filter(visivel);
    for (const d of dialogos) {
      const botao = [...d.querySelectorAll("button, [role='button']")].filter(visivel)
        .find((b) => /^(continuar|concordo|aceitar|aceito|entendi|ok|agree|i agree|continue|accept|got it)\b/i.test(textoDe(b).trim()));
      if (botao) { botao.click(); return true; }
    }
    return false;
  }

  /** Caminho principal (tela g1): menu “+” › Enviar arquivos. O seletor de arquivos do sistema é interceptado: o clique
   * na entrada de arquivo é cancelado e o arquivo é entregue a ela direto. */
  async function anexarPeloMais(file, ms) {
    const antes = anexosNaCaixa();
    const dt = new DataTransfer();
    dt.items.add(file);
    let entregue = null;
    const entregar = (input) => {
      if (entregue) return;
      try {
        input.files = dt.files;
      } catch {
        return;
      }
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
      entregue = input;
    };
    const pegar = (ev) => {
      const t = ev.target;
      if (t && t.tagName === "INPUT" && t.type === "file") {
        ev.preventDefault();
        entregar(t);
      }
    };
    window.addEventListener("click", pegar, true);
    try {
      const mais = botaoMais();
      if (!mais) return { erro: "não achei o botão +" };
      mais.click();
      const item = await esperar(() => itemDeMenu(/^(enviar arquivos|upload files|fazer upload)/i), 3000);
      if (!item) {
        await fecharMenu();
        return { erro: "o menu + não mostrou “Enviar arquivos”" };
      }
      const ja = new Set(document.querySelectorAll("input[type='file']"));
      item.click();
      if (!entregue) {
        const nova = [...document.querySelectorAll("input[type='file']")].find((i) => !ja.has(i));
        if (nova) entregar(nova);
      }
      await esperar(() => entregue || dialogoAberto(), 1500, 100);
      // T52: Coletex autorizou (12/10) "clicar em continuar / concordo sempre que aparecer" no aviso de envio de arquivos.
      if (!entregue && dialogoAberto() && aceitarAviso()) {
        passo("aviso do Gemini aceito", "autorização de Coletex (12/10): continuar/concordo");
        await esperar(() => entregue, 3000, 100);
      }
      if (!entregue && dialogoAberto()) return { erro: "o Gemini abriu um aviso antes de enviar arquivos e não achei o botão de continuar" };
      if (!entregue) {
        const todas = [...document.querySelectorAll("input[type='file']")];
        const nova = todas.find((i) => !ja.has(i)) || todas[todas.length - 1];
        if (nova) entregar(nova);
      }
      await fecharMenu();
      if (!entregue) return { erro: "“Enviar arquivos” não expôs uma entrada de arquivo" };
      if (await esperar(() => anexosNaCaixa() > antes, ms)) return { jeito: "+ › Enviar arquivos" };
      return { erro: "o arquivo foi entregue a “Enviar arquivos”, mas o anexo não apareceu na caixa" };
    } finally {
      window.removeEventListener("click", pegar, true);
    }
  }

  /** Menu “+” › Enviar arquivos; reserva: colar no campo; depois soltar (drop) sobre a caixa. */
  async function anexar(file, ms) {
    const pelo = await anexarPeloMais(file, ms);
    if (pelo.jeito) return pelo.jeito;
    passo("anexo por + › Enviar arquivos", pelo.erro + "; tentando colar", false);
    const antes = anexosNaCaixa();
    const mais1 = () => anexosNaCaixa() > antes;
    const ed = campo();
    ed.focus();
    const dt = new DataTransfer();
    dt.items.add(file);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (await esperar(mais1, ms)) return "colou";
    passo("anexo por colar", "o anexo não apareceu; tentando soltar", false);
    const area = areaDaCaixa() === document ? ed : areaDaCaixa();
    const dt2 = new DataTransfer();
    dt2.items.add(file);
    for (const tipo of ["dragenter", "dragover", "drop"]) {
      area.dispatchEvent(new DragEvent(tipo, { dataTransfer: dt2, bubbles: true, cancelable: true }));
    }
    if (await esperar(mais1, ms)) return "soltou";
    return null;
  }

  function textoDoCampo(ed) {
    return String(ed.innerText || ed.textContent || "").replace(/\s+/g, " ").trim();
  }

  // T52: o campo do Gemini é um Quill (div.ql-editor). Normaliza aspas/travessões/espaços dos dois lados; tenta
  // insertText primeiro (o Quill trata), depois colar; limpa com selecionar-tudo + apagar (não com textContent).
  const comparavel = (s) => String(s).replace(/[“”«»]/g, '"').replace(/[‘’]/g, "'").replace(/[–—]/g, "-").replace(/\s+/g, " ").trim();
  const comando = (nome, valor) => {
    try { return typeof document.execCommand === "function" && document.execCommand(nome, false, valor); } catch { return false; }
  };
  function limparCampo(ed) {
    ed.focus();
    if (!(comando("selectAll") && comando("delete")) && textoDoCampo(ed)) ed.textContent = "";
  }
  async function escrever(ed, texto) {
    const alvo = comparavel(texto);
    const confere = () => comparavel(textoDoCampo(ed)) === alvo;
    limparCampo(ed);
    if (comando("insertText", texto) && (await esperar(confere, 2000))) return true;
    limparCampo(ed);
    const dt = new DataTransfer();
    dt.setData("text/plain", texto);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (await esperar(confere, 2000)) return true;
    const lido = comparavel(textoDoCampo(ed));
    passo("texto lido", `esperado ${alvo.length} caracteres, lido ${lido.length}: “${lido.slice(0, 60)}…${lido.slice(-40)}”`, false);
    return false;
  }

  /**
   * Clique por coordenada só depois de conferir o alvo (Coletex, 12/10: com o ⋯ fora da tela ou o menu ainda abrindo,
   * o clique caiu em outro item e abriu a página “legal” do Google). Traz o elemento para a vista, espera parar de
   * mexer e confere que o ponto do clique é o próprio elemento; se não for, não clica.
   */
  async function cliqueConfiavel(el) {
    if (!el || !el.isConnected) return { ok: false, error: "o alvo sumiu da página" };
    if (typeof el.scrollIntoView === "function") el.scrollIntoView({ block: "center", inline: "center" });
    let r = el.getBoundingClientRect();
    for (let fim = Date.now() + 1500; Date.now() < fim;) {
      await sleep(150);
      const agora = el.getBoundingClientRect();
      const parado = Math.abs(agora.left - r.left) < 1 && Math.abs(agora.top - r.top) < 1 && Math.abs(agora.width - r.width) < 1;
      r = agora;
      if (parado) break;
    }
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const ponto = typeof document.elementFromPoint === "function" ? document.elementFromPoint(x, y) : null;
    if (!el.isConnected || !r.width || !r.height || !ponto || !(ponto === el || el.contains(ponto))) {
      return { ok: false, error: `o ponto do clique não é o alvo (${textoDe(el).slice(0, 40) || "sem texto"}); não cliquei` };
    }
    return chrome.runtime.sendMessage({ type: "AL_TRUSTED_INPUT", tipo: "clique", x, y });
  }

  /** Um pedido; toda saída (imagem, limite, erro ou exceção) leva a trilha de passos com horário. */
  async function gerar(msg) {
    trilha = [];
    pedidoId = msg.id;
    passo("pedido recebido na aba", `conta ${conta()}`);
    let r;
    try {
      r = await executarPedido(msg);
    } catch (e) {
      r = { ok: false, etapa: "erro", error: String(e?.message || e) };
    }
    if (r.ok) passo("imagem nova encontrada", `${r.largura_exibida}×${r.altura_exibida}`);
    else if (r.limite) passo("limite de uso da conta", r.texto, false);
    else if (r.recusa) passo("recusado: revisar o texto", r.texto, false);
    else passo(`falhou: ${r.etapa}`, r.error, false);
    return { ...r, conversation_url: U.conversaDoGemini(location.origin + location.pathname), passos: trilha };
  }

  async function executarPedido(msg) {
    const prazo = Math.min(Number(msg.prazo_ms) || 300000, 15 * 60000);
    // Resposta terminada (sem botão parar) e sem imagem por este tempo: o Gemini recusou ou só respondeu em texto.
    // 90 s (era 20 s): Coletex, 12/10 — a imagem às vezes demora e a extensão desistia e abria conversa nova cedo demais.
    const semImagemMs = Number(msg.sem_imagem_ms) || 90000;
    const travadoMs = Number(msg.travado_ms) || 120000;
    let ed = await esperar(campo, 20000);
    if (!ed) return { ok: false, etapa: "campo", error: "não achei o campo de texto do Gemini (a conta está logada?)" };
    if (ed.textContent.trim() || anexosNaCaixa() > 0) {
      return { ok: false, etapa: "campo", error: "a caixa do Gemini já tem texto ou anexo; não vou alterar o rascunho" };
    }
    passo("caixa vazia, pronta para mensagem");
    const imagem = await entrarModoImagem();
    if (!imagem.ok) return { ok: false, etapa: "modo Imagens", error: imagem.detalhe };
    const lido = await escolherModeloENivel(msg.modelo, msg.nivel);
    if (!lido.ok) return { ok: false, etapa: "seletor", error: "modelo ou nível não conferem com o pedido; nada enviado" };
    const proporcao = msg.proporcao ? await escolherProporcao(msg.proporcao) : lerProporcao();
    if (msg.proporcao && !proporcao) return { ok: false, etapa: "proporção", error: "não consegui confirmar a proporção pedida; nada enviado" };
    ed = campo() || ed; // a caixa pode ser redesenhada ao entrar no modo Imagens
    const base = new Set(imagensGeradas().map((i) => i.currentSrc || i.getAttribute("src")));
    const respostasAntes = respostas().length;
    const como = [];
    for (const [i, ref] of (msg.refs || []).entries()) {
      const jeito = await anexar(arquivoDe(ref, i), Number(msg.anexo_ms) || 8000);
      if (!jeito) return { ok: false, etapa: "anexo", error: `a referência ${i + 1} não apareceu na caixa do Gemini` };
      passo(`referência ${i + 1} anexada`, jeito);
      como.push(jeito);
    }
    if (!(await esperar(() => !anexoCarregando(), 60000))) return { ok: false, etapa: "anexo", error: "o anexo não terminou de subir em 60 s" };
    if (!(await escrever(ed, msg.prompt))) return { ok: false, etapa: "texto", error: "o texto colado não conferiu com o prompt" };
    passo("prompt colado e conferido", `${msg.prompt.length} caracteres`);
    // T68: com a aba escondida (atrás de outra aba) o Gemini não envia — as 4 tentativas lentas de 11–12/10 falharam
    // aqui. Traz a aba para a frente só para o envio e devolve a aba anterior quando a resposta começa.
    const trazida = document.visibilityState === "hidden";
    if (trazida) {
      passo("aba escondida atrás de outra; trazendo para a frente só para enviar");
      const v = await chrome.runtime.sendMessage({ type: "AL_GEMINI_VISIVEL", mostrar: true }).catch((e) => ({ ok: false, error: String(e?.message || e) }));
      if (!v || !v.ok) return { ok: false, etapa: "enviar", error: `não consegui mostrar a aba do Gemini: ${(v && v.error) || "sem resposta"}` };
      if (!(await esperar(() => document.visibilityState === "visible", 5000))) {
        passo("a aba continua escondida", "janela coberta por outra ou minimizada", false);
      }
      await sleep(800); // a página volta a desenhar antes de achar o botão
      ed = campo() || ed;
    }
    const devolver = () => trazida && chrome.runtime.sendMessage({ type: "AL_GEMINI_VISIVEL", mostrar: false }).catch(() => {});
    const enviar = await esperar(() => { const b = botaoEnviar(); return b && !desativado(b) ? b : null; }, 30000);
    if (!enviar) { devolver(); return { ok: false, etapa: "enviar", error: "o botão de enviar não ficou disponível" }; }
    const inicio = Date.now();
    const clique = await cliqueConfiavel(enviar);
    if (!clique || !clique.ok) { devolver(); return { ok: false, etapa: "enviar", error: "entrada confiável falhou: " + ((clique && clique.error) || "sem resposta") }; }
    // O envio só conta se a resposta começou (nova resposta, botão parar ou campo esvaziado).
    const saiu = await esperar(() => respostas().length > respostasAntes || botaoParar() || !textoDoCampo(campo() || ed), 60000);
    devolver();
    if (!saiu) {
      const b = botaoEnviar();
      passo("sem início depois do clique", `aba ${document.visibilityState}; texto na caixa ${textoDoCampo(campo() || ed).length} caracteres; botão enviar ${b ? (desativado(b) ? "desativado" : "ativo") : "sumiu"}`, false);
      return { ok: false, etapa: "enviar", enviado: false, error: "o Gemini não começou a responder em 60 s" };
    }
    passo("enviado; o Gemini começou a responder");
    const leitura = { modelo_lido: lido.modelo, nivel_lido: lido.nivel, proporcao_lida: proporcao };
    let semImagemDesde = null;
    for (;;) {
      ultimaParaAVista();
      const novas = imagensGeradas().filter((i) => !base.has(i.currentSrc || i.getAttribute("src")));
      if (novas.length) {
        let img = novas[novas.length - 1];
        let src = await srcEstavel(img);
        let refeito = null;
        if (msg.refazer_pro) {
          // Folha (X02): o Pro só existe como “Refazer com o Pro” sobre um resultado; o do Pro é o que vale.
          refeito = await refazerComPro(new Set([...base, src]), msg.proporcao, prazo);
          if (refeito) { img = refeito; src = await srcEstavel(img); }
        }
        const r = { ok: true, src, largura_exibida: img.naturalWidth, altura_exibida: img.naturalHeight, conta: conta(),
          modo: refeito ? "Pro (Refazer com o Pro)" : lido.modelo || modo(), ...leitura, anexo: como.join(",") || null,
          refeito_pro: !!refeito, tempo_ms: Date.now() - inicio };
        if (/^blob:|^data:/.test(src)) Object.assign(r, await bytesDaPagina(src));
        return r;
      }
      const texto = textoDaUltima();
      if (respostas().length > respostasAntes && U.limiteGemini(texto)) {
        return { ok: false, limite: true, conta: conta(), texto: texto.slice(0, 300), tempo_ms: Date.now() - inicio };
      }
      if (respostas().length > respostasAntes && !botaoParar() && U.recusaGemini(texto)) {
        return { ok: false, recusa: true, enviado: true, conta: conta(), texto: texto.slice(0, 20000), tempo_ms: Date.now() - inicio };
      }
      if (respostas().length > respostasAntes && !botaoParar() && texto) {
        semImagemDesde = semImagemDesde || Date.now();
        if (Date.now() - semImagemDesde > semImagemMs) {
          // travou: o texto pode dizer "aqui está" com a imagem presa em "gerando" (close do Maracujá, 12/10). O painel
          // recarrega e colhe; se depois do F5 também não houver imagem, falha como antes.
          return { ok: false, travou: true, etapa: "resposta", enviado: true, conta: conta(), ...leitura,
            error: "o Gemini respondeu sem imagem: " + texto.slice(0, 300), tempo_ms: Date.now() - inicio };
        }
      } else semImagemDesde = null;
      if (respostas().length > respostasAntes && Date.now() - inicio > travadoMs) {
        // Coletex, 12/10: o cartão fica "gerando" para sempre e a imagem só aparece com F5. O painel recarrega a
        // conversa e colhe a imagem pronta (AL_GEMINI_COLHER), sem gerar de novo.
        return { ok: false, travou: true, etapa: "resposta", enviado: true, conta: conta(), ...leitura,
          error: `a imagem não apareceu em ${Math.round(travadoMs / 1000)} s; vou recarregar a conversa`, tempo_ms: Date.now() - inicio };
      }
      if (Date.now() - inicio > prazo) {
        return { ok: false, etapa: "resposta", enviado: true, conta: conta(), error: `nenhuma imagem em ${Math.round(prazo / 1000)} s`, tempo_ms: Date.now() - inicio };
      }
      await sleep(1000);
    }
  }

  /**
   * Depois do F5 (manual ou do painel): a imagem da última resposta, só se a última mensagem enviada for este prompt.
   * Nunca gera nada. Espera a página desenhar a imagem por até ``ms``.
   */
  async function colher(prompt, ms) {
    const esperado = comparavel(prompt);
    const ultima = [...document.querySelectorAll("user-query")].slice(-1)[0];
    const confere = () => esperado && ultima?.isConnected &&
      [...document.querySelectorAll("user-query")].slice(-1)[0] === ultima &&
      comparavel(textoDe(ultima)) === esperado;
    if (!confere()) return { ok: false, error: "a última mensagem da conversa não é o prompt deste pedido; não colho imagem de outro" };
    let resposta;
    const img = await esperar(() => {
      if (!confere()) return null;
      ultimaParaAVista();
      resposta = respostas().slice(-1)[0];
      // A última resposta ainda pode ser a do pedido anterior enquanto o novo cartão está sendo desenhado.
      if (!resposta || !(ultima.compareDocumentPosition(resposta) & Node.DOCUMENT_POSITION_FOLLOWING)) return null;
      const dela = imagensGeradas().filter((i) => resposta.contains(i));
      return dela[dela.length - 1] || null;
    }, ms, 1000);
    if (!img) return { ok: false, error: `a última resposta não mostrou imagem em ${Math.round(ms / 1000)} s depois de recarregar` };
    const src = await srcEstavel(img);
    if (!confere() || resposta !== respostas().slice(-1)[0] || !resposta.contains(img)) {
      return { ok: false, error: "a conversa mudou enquanto colhia a imagem; não colho imagem de outro" };
    }
    const r = { ok: true, src, largura_exibida: img.naturalWidth, altura_exibida: img.naturalHeight, conta: conta(),
      modo: modo(), colhida: true };
    if (/^blob:|^data:/.test(src)) Object.assign(r, await bytesDaPagina(src));
    if (!confere() || resposta !== respostas().slice(-1)[0] || !resposta.contains(img)) {
      return { ok: false, error: "a conversa mudou enquanto baixava a imagem; não colho imagem de outro" };
    }
    return r;
  }

  /** Rola até o fim da última resposta (depois de um F5 a página abre no topo e a imagem nova fica fora da vista). */
  function ultimaParaAVista() {
    const ultima = respostas().slice(-1)[0];
    if (ultima && typeof ultima.scrollIntoView === "function") ultima.scrollIntoView({ block: "end" });
  }

  /** O Gemini pode trocar o endereço da imagem logo depois de exibi-la: espera o src ficar estável (até 6 s). */
  async function srcEstavel(img) {
    let src = img.currentSrc || img.getAttribute("src");
    for (let estavelDesde = Date.now(), limite = Date.now() + 6000; Date.now() < limite && Date.now() - estavelDesde < 1500;) {
      await sleep(300);
      const agora = img.currentSrc || img.getAttribute("src");
      if (agora !== src) { src = agora; estavelDesde = Date.now(); }
    }
    return src;
  }

  /** Botão “⋯” (mais opções) da última resposta. Só dentro dela: um ⋯ qualquer da página abre outro menu. */
  function botaoMaisDaUltima() {
    const mais = (b) => visivel(b) && (["more_vert", "more_horiz"].includes(icone(b)) || /mais op[cç][oõ]es|more options|^mais$|^more$/i.test(rotulo(b)));
    const ultima = respostas().slice(-1)[0];
    const dentro = ultima ? [...ultima.querySelectorAll("button")].filter(mais) : [];
    return dentro[dentro.length - 1] || null;
  }

  /**
   * ⋯ → “Refazer com o Pro” na última resposta (Coletex, 12/10: o Pro não gera do zero, só refaz um resultado).
   * Antes, confere a proporção no botão (o refazer usa a que estiver marcada). Devolve a imagem nova do Pro ou null
   * (opção ausente, limite ou sem imagem no prazo): nesse caso fica o resultado do Flash, com o motivo na trilha.
   */
  async function refazerComPro(conhecidas, proporcao, prazo) {
    await fecharMenu();
    if (proporcao && lerProporcao() !== proporcao && !(await escolherProporcao(proporcao))) {
      passo("Refazer com o Pro", "não confirmei a proporção antes de refazer; fica o resultado do Flash", false);
      return null;
    }
    const mais = botaoMaisDaUltima();
    if (!mais) {
      passo("Refazer com o Pro", "não achei o botão ⋯ da resposta; fica o resultado do Flash", false);
      return null;
    }
    ultimaParaAVista();
    const abriu = await cliqueConfiavel(mais);
    if (!abriu || !abriu.ok) {
      passo("Refazer com o Pro", `não cliquei no ⋯: ${(abriu && abriu.error) || "sem resposta"}; fica o resultado do Flash`, false);
      return null;
    }
    const item = await esperar(() => itemDeMenu(/refazer com o pro|redo with pro|regenerate with pro/i), 3000);
    if (!item) {
      const vistos = itensDeMenu().map(textoDe).join(" | ").slice(0, 200);
      await fecharMenu();
      passo("Refazer com o Pro", `a opção não apareceu no menu (${vistos || "menu vazio"}); fica o resultado do Flash`, false);
      return null;
    }
    const inicio = Date.now();
    const clicou = await cliqueConfiavel(item);
    if (!clicou || !clicou.ok || !/refazer com o pro|redo with pro|regenerate with pro/i.test(textoDe(item))) {
      await fecharMenu();
      passo("Refazer com o Pro", `não cliquei na opção: ${(clicou && clicou.error) || "sem resposta"}; fica o resultado do Flash`, false);
      return null;
    }
    passo("Refazer com o Pro", "pedido; esperando a imagem do Pro");
    for (;;) {
      const novas = imagensGeradas().filter((i) => !conhecidas.has(i.currentSrc || i.getAttribute("src")));
      if (novas.length) {
        passo("Refazer com o Pro", `imagem do Pro em ${Math.round((Date.now() - inicio) / 1000)} s`);
        return novas[novas.length - 1];
      }
      const texto = textoDaUltima();
      if (U.limiteGemini(texto)) {
        passo("Refazer com o Pro", "limite do Pro nesta conta; fica o resultado do Flash", false);
        return null;
      }
      if (Date.now() - inicio > prazo) {
        passo("Refazer com o Pro", `sem imagem em ${Math.round(prazo / 1000)} s; fica o resultado do Flash`, false);
        return null;
      }
      await sleep(1000);
    }
  }

  async function bytesDaPagina(src) {
    const resp = await fetch(src);
    const blob = await resp.blob();
    const dataUrl = await new Promise((ok, erro) => {
      const f = new FileReader();
      f.onload = () => ok(String(f.result));
      f.onerror = () => erro(f.error);
      f.readAsDataURL(blob);
    });
    return { dataUrl, como_baixou: "blob da página" };
  }

  /** Inspeção só de leitura (nada clicado, digitado ou enviado): o que a extensão usa e o que existe na tela. */
  function inspecionar() {
    const desc = (el) => ({ tag: el.tagName.toLowerCase(), rotulo: rotulo(el) || null, icone: icone(el) || null,
      testid: el.getAttribute("data-test-id"), texto: String(el.innerText || "").trim().slice(0, 80),
      desativado: desativado(el), caminho: caminho(el) });
    const imgs = respostas().flatMap((r) => [...r.querySelectorAll("img")]).slice(-12).map((i) => ({
      src: i.currentSrc || i.getAttribute("src"), largura: i.naturalWidth, altura: i.naturalHeight, caminho: caminho(i),
      botoes_perto: [...(i.closest("generated-image, single-image, model-response") || document).querySelectorAll("button")]
        .filter(visivel).map((b) => rotulo(b) || icone(b)).slice(0, 12) }));
    return {
      pagina: { endereco: location.origin + location.pathname, titulo: document.title },
      conta: conta(),
      modo: modo(),
      modo_imagem: emModoImagem(),
      botao_mais: botaoMais() ? desc(botaoMais()) : null,
      botao_proporcao: botaoProporcao() ? desc(botaoProporcao()) : null,
      menu_aberto: itensDeMenu().map((el) => ({ texto: textoDe(el).slice(0, 80), marcado: marcado(el) })).slice(0, 30),
      campo: campo() ? caminho(campo()) : null,
      botao_enviar: botaoEnviar() ? desc(botaoEnviar()) : null,
      botao_parar: botaoParar() ? desc(botaoParar()) : null,
      anexos_na_caixa: anexosNaCaixa(),
      entradas_de_arquivo: [...document.querySelectorAll("input[type='file']")].map((i) => ({ accept: i.accept, multiple: i.multiple, caminho: caminho(i) })),
      botoes: [...document.querySelectorAll("button")].filter(visivel).map(desc).slice(0, 80),
      respostas: respostas().length,
      ultima_resposta: textoDaUltima().slice(0, 600),
      sinal_de_limite: U.limiteGemini(textoDaUltima()),
      imagens_nas_respostas: imgs,
      imagens_geradas: imagensGeradas().length,
    };
  }

  function caminho(el) {
    const p = [];
    for (let e = el; e && e !== document.body && p.length < 6; e = e.parentElement) {
      p.unshift(e.tagName.toLowerCase() + (e.classList && e.classList[0] ? "." + e.classList[0] : ""));
    }
    return p.join(" > ");
  }

  chrome.runtime.onMessage.addListener((msg, sender, responder) => {
    if (sender.id !== chrome.runtime.id) return;
    if (msg?.type === "AL_GEMINI_PING") {
      responder({ ok: true, conta: conta(), campo: !!campo() });
      return;
    }
    if (msg?.type === "AL_GEMINI_INSPECT") {
      responder({ ok: true, relatorio: inspecionar() });
      return;
    }
    if (msg?.type === "AL_GEMINI_ULTIMA_IMAGEM") {
      // Nova tentativa de download (X02 c1): o endereço atual da última imagem gerada, sem gerar outra.
      const img = imagensGeradas().slice(-1)[0];
      const src = img ? img.currentSrc || img.getAttribute("src") : null;
      if (!src) responder({ ok: false, error: "não achei a imagem gerada na conversa" });
      else if (/^blob:|^data:/.test(src)) bytesDaPagina(src).then((b) => responder({ ok: true, src, ...b }), (e) => responder({ ok: false, error: String(e?.message || e) }));
      else responder({ ok: true, src });
      return true;
    }
    if (msg?.type === "AL_GEMINI_COLHER") {
      colher(String(msg.prompt || ""), Number(msg.ms) || 60000)
        .then(responder, (e) => responder({ ok: false, error: String(e?.message || e) }));
      return true;
    }
    if (msg?.type === "AL_GEMINI_GERAR") {
      gerar(msg).then(responder, (e) => responder({ ok: false, etapa: "erro", error: String(e?.message || e) }));
      return true;
    }
  });
})();
