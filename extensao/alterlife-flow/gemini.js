/**
 * AlterLife · Gemini Imagens (X01): content script de gemini.google.com.
 *
 * Um pedido por vez, mandado pelo painel: conversa nova já aberta pelo painel → anexa a(s) referência(s) → cola o
 * prompt → confere o texto → envio com entrada confiável (faixa de depuração, como no Flow) → espera a imagem NOVA
 * (fora da linha de base), o aviso de limite ou a resposta sem imagem → devolve o endereço/bytes da imagem.
 *
 * Seletores conferidos na leitura headless (sem login) de 11/10/2026: campo `rich-textarea .ql-editor[role=textbox]`,
 * botão “Envio e ferramentas” (ícone plus) e seletor de modo `[data-test-id=bard-mode-menu-button]`. O botão de
 * enviar, a imagem gerada e o aviso de limite só aparecem logado: seguem o desenho público do Gemini web (single-image /
 * generated-image dentro de model-response; ícone send/arrow_upward) e ficam a confirmar pela inspeção logada.
 * Nunca clica em nada além de: anexar (menu de envio), enviar. Não lê cookies nem tokens.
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

  function modo() {
    const b = document.querySelector("[data-test-id='bard-mode-menu-button']");
    return b ? String(b.innerText || b.textContent || "").trim().slice(0, 60) : null;
  }

  function arquivoDe(ref, i) {
    const bin = atob(ref.data_base64);
    const bytes = new Uint8Array(bin.length);
    for (let k = 0; k < bin.length; k++) bytes[k] = bin.charCodeAt(k);
    const ext = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp" }[ref.mime] || "png";
    return new File([bytes], `referencia-${i + 1}.${ext}`, { type: ref.mime || "image/png" });
  }

  /** Anexa colando o arquivo no campo; se a caixa não mostrar o anexo, solta (drop) sobre ela. */
  async function anexar(file, ms) {
    const antes = anexosNaCaixa();
    const mais1 = () => anexosNaCaixa() > antes;
    const ed = campo();
    ed.focus();
    const dt = new DataTransfer();
    dt.items.add(file);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    if (await esperar(mais1, ms)) return "colou";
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

  async function escrever(ed, texto) {
    ed.focus();
    const dt = new DataTransfer();
    dt.setData("text/plain", texto);
    ed.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    const alvo = texto.replace(/\s+/g, " ").trim();
    if (!(await esperar(() => textoDoCampo(ed) === alvo, 2000))) {
      ed.textContent = "";
      document.execCommand("insertText", false, texto);
    }
    return textoDoCampo(ed) === alvo;
  }

  async function cliqueConfiavel(el) {
    const r = el.getBoundingClientRect();
    return chrome.runtime.sendMessage({ type: "AL_TRUSTED_INPUT", tipo: "clique", x: r.left + r.width / 2, y: r.top + r.height / 2 });
  }

  async function gerar(msg) {
    const prazo = Math.min(Number(msg.prazo_ms) || 300000, 15 * 60000);
    // Resposta terminada (sem botão parar) e sem imagem por este tempo: o Gemini recusou ou só respondeu em texto.
    const semImagemMs = Number(msg.sem_imagem_ms) || 20000;
    const ed = await esperar(campo, 20000);
    if (!ed) return { ok: false, etapa: "campo", error: "não achei o campo de texto do Gemini (a conta está logada?)" };
    if (ed.textContent.trim() || anexosNaCaixa() > 0) {
      return { ok: false, etapa: "campo", error: "a caixa do Gemini já tem texto ou anexo; o pedido precisa de conversa nova" };
    }
    const base = new Set(imagensGeradas().map((i) => i.currentSrc || i.getAttribute("src")));
    const respostasAntes = respostas().length;
    const como = [];
    for (const [i, ref] of (msg.refs || []).entries()) {
      const jeito = await anexar(arquivoDe(ref, i), Number(msg.anexo_ms) || 8000);
      if (!jeito) return { ok: false, etapa: "anexo", error: `a referência ${i + 1} não apareceu na caixa do Gemini` };
      como.push(jeito);
    }
    if (!(await esperar(() => !anexoCarregando(), 60000))) return { ok: false, etapa: "anexo", error: "o anexo não terminou de subir em 60 s" };
    if (!(await escrever(ed, msg.prompt))) return { ok: false, etapa: "texto", error: "o texto colado não conferiu com o prompt" };
    const enviar = await esperar(() => { const b = botaoEnviar(); return b && !desativado(b) ? b : null; }, 30000);
    if (!enviar) return { ok: false, etapa: "enviar", error: "o botão de enviar não ficou disponível" };
    const inicio = Date.now();
    const clique = await cliqueConfiavel(enviar);
    if (!clique || !clique.ok) return { ok: false, etapa: "enviar", error: "entrada confiável falhou: " + ((clique && clique.error) || "sem resposta") };
    // O envio só conta se a resposta começou (nova resposta, botão parar ou campo esvaziado).
    const saiu = await esperar(() => respostas().length > respostasAntes || botaoParar() || !textoDoCampo(ed), 20000);
    if (!saiu) return { ok: false, etapa: "enviar", enviado: false, error: "o Gemini não começou a responder em 20 s" };
    let semImagemDesde = null;
    for (;;) {
      const novas = imagensGeradas().filter((i) => !base.has(i.currentSrc || i.getAttribute("src")));
      if (novas.length) {
        await sleep(800);
        const img = novas[novas.length - 1];
        const src = img.currentSrc || img.getAttribute("src");
        const r = { ok: true, src, largura_exibida: img.naturalWidth, altura_exibida: img.naturalHeight, conta: conta(),
          modo: modo(), anexo: como.join(",") || null, tempo_ms: Date.now() - inicio };
        if (/^blob:|^data:/.test(src)) Object.assign(r, await bytesDaPagina(src));
        return r;
      }
      const texto = textoDaUltima();
      if (respostas().length > respostasAntes && U.limiteGemini(texto)) {
        return { ok: false, limite: true, conta: conta(), texto: texto.slice(0, 300), tempo_ms: Date.now() - inicio };
      }
      if (respostas().length > respostasAntes && !botaoParar() && texto) {
        semImagemDesde = semImagemDesde || Date.now();
        if (Date.now() - semImagemDesde > semImagemMs) {
          return { ok: false, etapa: "resposta", enviado: true, conta: conta(), error: "o Gemini respondeu sem imagem: " + texto.slice(0, 300), tempo_ms: Date.now() - inicio };
        }
      } else semImagemDesde = null;
      if (Date.now() - inicio > prazo) {
        return { ok: false, etapa: "resposta", enviado: true, conta: conta(), error: `nenhuma imagem em ${Math.round(prazo / 1000)} s`, tempo_ms: Date.now() - inicio };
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
    if (msg?.type === "AL_GEMINI_GERAR") {
      gerar(msg).then(responder, (e) => responder({ ok: false, etapa: "erro", error: String(e?.message || e) }));
      return true;
    }
  });
})();
