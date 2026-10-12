// Gemini Imagens (X01): content script gemini.js num Gemini simulado (jsdom) e o módulo do painel com a aba, o
// service worker e o estúdio simulados. Nada aqui fala com o Google.
// Relógio falso dirige as esperas do content script e da página simulada, sem atraso real.
// @vitest-environment jsdom
// @vitest-environment-options {"url": "https://gemini.google.com/u/2/app"}
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const DIR = resolve(process.cwd(), "../extensao/alterlife-flow");
const UTIL = readFileSync(resolve(DIR, "sidepanel/util.js"), "utf-8");
const CONTENT = readFileSync(resolve(DIR, "gemini.js"), "utf-8");
const require = createRequire(import.meta.url);
const U = require("../../extensao/alterlife-flow/sidepanel/util.js") as {
  contaDoGemini: (url: string) => number | null;
  enderecoGemini: (conta: number) => string;
  limiteGemini: (texto: string) => boolean;
  conversaDoGemini: (url: string) => string | null;
  recusaGemini: (texto: string) => boolean;
  enderecosTamanhoCheio: (src: string) => string[];
  resumoEndereco: (url: string) => string;
  sha256Hex: (b: ArrayBuffer) => Promise<string>;
};
const { criarGemini } = require("../../extensao/alterlife-flow/sidepanel/gemini.js") as {
  criarGemini: (deps: object) => { carregar: () => Promise<void>; executar: (task: object) => Promise<void>; contaDaVez: () => number };
};

type Json = Record<string, unknown>;
type Resposta = Json & { ok: boolean; error?: string; relatorio?: Json & { botao_enviar: { icone: string } } };
type Listener = (m: unknown, s: { id: string }, r: (x: Resposta) => void) => unknown;
// O jsdom não tem DataTransfer nem ClipboardEvent: o teste põe substitutos mínimos no escopo global.
const G = globalThis as unknown as Record<string, unknown>;
class FakeDataTransfer {
  d: Record<string, string> = {};
  files: File[] = [];
  items = { add: (f: File) => this.files.push(f) };
  setData(k: string, v: string) { this.d[k] = v; }
  getData(k: string) { return this.d[k] ?? ""; }
} // prettier-ignore
class FakeClipboardEvent extends Event {
  clipboardData: FakeDataTransfer;
  constructor(t: string, init: EventInit & { clipboardData: FakeDataTransfer }) { super(t, init); this.clipboardData = init.clipboardData; }
} // prettier-ignore
class FakeDragEvent extends Event {
  dataTransfer: FakeDataTransfer;
  constructor(t: string, init: EventInit & { dataTransfer: FakeDataTransfer }) { super(t, init); this.dataTransfer = init.dataTransfer; }
} // prettier-ignore

const GERADA = "https://lh3.googleusercontent.com/gg/AbC123=s1024-rj";
const ENVIAR = "button[aria-label='Enviar mensagem']";
const RECUSA = "Não consigo gerar a imagem solicitada devido às políticas de fornecedores de conteúdo terceirizados.";

/** Telas g1–g3: menus +, modelo/nível e Proporção; upload pela entrada de arquivo, sem estilo pronto. */
function gemini(resposta: "imagem" | "limite" | "texto" | "recusa" | "travou", { aceitaAnexo = true, menuUpload = true, selecionaNivel = true, proporcaoNoBotao = true, refazPro = false, proMs = 150 } = {}) {
  document.body.innerHTML = `
    <chat-window><model-response><img src="https://lh3.googleusercontent.com/gg/antiga=s1024"></model-response></chat-window>
    <input-area-v2><div class="text-input-field">
      <rich-textarea><div class="ql-editor" contenteditable="true" role="textbox"></div></rich-textarea>
      <div class="previews"></div>
      <button aria-label="Enviar mensagem" aria-disabled="true"><mat-icon fonticon="send"></mat-icon></button>
    </div></input-area-v2>
    <button aria-label="Envio e ferramentas"><mat-icon fonticon="plus"></mat-icon></button>
    <button data-test-id="bard-mode-menu-button">Flash</button>
    <button id="proporcao">Proporção</button><button id="estilo">Cinematográfico</button>`;
  const ed = document.querySelector<HTMLElement>(".ql-editor")!;
  const enviar = document.querySelector<HTMLButtonElement>(ENVIAR)!;
  const s = { cliques: 0, anexos: 0, enviado: "", modelo: "3.5 Flash Lite", nivel: "Mín.", proporcao: "1:1", estilos: 0, uploads: 0, refeitos: 0, proporcaoAoRefazer: "" };
  const preview = () => {
    if (!aceitaAnexo) return;
    s.anexos++;
    document.querySelector(".previews")!.innerHTML += `<uploader-file-preview><img src="blob:https://gemini.google.com/x${s.anexos}"></uploader-file-preview>`;
  };
  const fechar = () => document.querySelectorAll(".menu, .cdk-overlay-backdrop").forEach((el) => el.remove());
  function menu(opcoes: string[], clicar: (texto: string) => void, marcados: string[] = []) {
    fechar();
    const overlay = document.createElement("div");
    overlay.className = "menu";
    for (const texto of opcoes) {
      const b = document.createElement("button");
      b.setAttribute("role", "menuitemradio");
      b.setAttribute("aria-checked", String(marcados.includes(texto)));
      b.textContent = texto;
      if (texto === "Refazer com o Pro") b.setAttribute("data-x", "2000"); // alvo da entrada confiável simulada
      b.onclick = () => { clicar(texto); fechar(); };
      overlay.appendChild(b);
    }
    const fundo = document.createElement("div");
    fundo.className = "cdk-overlay-backdrop";
    fundo.onclick = fechar;
    document.body.append(overlay, fundo);
  }
  document.querySelector<HTMLButtonElement>("#estilo")!.onclick = () => s.estilos++;
  document.querySelector<HTMLButtonElement>("[aria-label='Envio e ferramentas']")!.onclick = () => {
    menu(["Criar imagem", ...(menuUpload ? ["Enviar arquivos"] : []), "Criar vídeo"], (t) => {
      if (t === "Criar imagem") ed.setAttribute("data-placeholder", "Descreva sua imagem");
      if (t === "Enviar arquivos") {
        s.uploads++;
        const input = document.createElement("input");
        input.type = "file";
        // FakeDataTransfer fornece files como array; o DOM real usa FileList.
        Object.defineProperty(input, "files", { writable: true, value: [] });
        input.onchange = preview;
        document.body.appendChild(input);
        input.click();
      }
    });
  };
  document.querySelector<HTMLButtonElement>("[data-test-id='bard-mode-menu-button']")!.onclick = () =>
    menu(["3.5 Flash Lite", "3.8 Flash", "3.1 Pro", "Mín.", "Médio", "Máx."], (t) => {
      if (t.startsWith("3.")) s.modelo = t;
      else if (selecionaNivel) s.nivel = t;
    }, [s.modelo, s.nivel]);
  document.querySelector<HTMLButtonElement>("#proporcao")!.onclick = () =>
    menu(["1:1", "9:16", "3:4", "4:3", "16:9"], (t) => {
      s.proporcao = t;
      if (proporcaoNoBotao) document.querySelector("#proporcao")!.textContent = `Proporção ${t}`;
    }, [s.proporcao]);
  ed.addEventListener("paste", (e) => {
    const dt = (e as unknown as FakeClipboardEvent).clipboardData; // o evento é o substituto instalado no beforeEach
    if (dt.files.length) {
      preview();
    } else ed.textContent = dt.getData("text/plain");
    enviar.setAttribute("aria-disabled", ed.textContent ? "false" : "true");
  });
  enviar.addEventListener("click", () => {
    s.cliques++;
    s.enviado = ed.textContent || "";
    ed.textContent = "";
    document.querySelector(".previews")!.innerHTML = "";
    history.replaceState({}, "", "/u/2/app/personagem");
    const q = document.createElement("user-query");
    q.textContent = s.enviado;
    document.querySelector("chat-window")!.appendChild(q);
    const r = document.createElement("model-response");
    r.innerHTML = `<button aria-label="Parar resposta"><mat-icon fonticon="stop"></mat-icon></button>`;
    document.querySelector("chat-window")!.appendChild(r);
    setTimeout(() => {
      r.innerHTML = resposta === "imagem" ? `Aqui está.<single-image><img src="${GERADA}${s.cliques > 1 ? '&n=' + s.cliques : ''}"></single-image>`
        : resposta === "limite" ? "Posso criar mais imagens quando seu limite for redefinido. Tente amanhã."
        : resposta === "recusa" ? RECUSA : resposta === "travou" ? r.innerHTML : "Resposta apenas textual.";
      if (resposta === "imagem" && refazPro) {
        // Menu ⋯ da resposta (tela de Coletex, 12/10): “Refazer com o Pro” troca a imagem desta resposta.
        const mais = document.createElement("button");
        mais.setAttribute("aria-label", "Mais opções");
        mais.setAttribute("data-x", "1000");
        mais.innerHTML = `<mat-icon fonticon="more_vert"></mat-icon>`;
        mais.onclick = () => menu(["Ramificar em uma nova conversa", "Copiar imagem", "Baixar imagem", "Refazer com o Pro", "Mostrar etapas do raciocínio"], (t) => {
          if (t !== "Refazer com o Pro") return;
          s.refeitos++;
          s.proporcaoAoRefazer = s.proporcao;
          setTimeout(() => { r.querySelector("img")!.setAttribute("src", `${GERADA}&pro=${s.refeitos}`); }, proMs);
        });
        r.appendChild(mais);
      }
    }, 150);
  });
  return s;
}

// T68: visibilidade da aba (o Chrome esconde a aba de trás; o Gemini não envia escondido).
let visibilidade: DocumentVisibilityState = "visible";
const pedidosDeVisibilidade: boolean[] = [];

function carregar(avancarRelogio = true) {
  delete G.__alterlifeGemini;
  new Function("module", UTIL)(undefined);
  let listener: Listener | null = null;
  const chrome = {
    runtime: {
      id: "ext",
      onMessage: { addListener: (fn: Listener) => (listener = fn) },
      // Entrada confiável: o service worker clica no ponto pedido (aqui, no botão de enviar).
      sendMessage: async (m: { type: string; x?: number }) => {
        if (m.type === "AL_GEMINI_VISIVEL") {
          const mostrar = Boolean((m as { mostrar?: boolean }).mostrar);
          pedidosDeVisibilidade.push(mostrar);
          if (mostrar) visibilidade = "visible";
          return { ok: true };
        }
        if (m.type !== "AL_TRUSTED_INPUT") return { ok: false };
        if (visibilidade === "hidden") return { ok: true }; // aba escondida: o clique "passa", mas o Gemini não envia
        // Clica no elemento do ponto pedido (data-x marca alvos além do botão de enviar).
        const alvo = [...document.querySelectorAll<HTMLElement>("[data-x]")].find((el) => Number(el.dataset.x) + 150 === m.x);
        (alvo ?? document.querySelector<HTMLButtonElement>(ENVIAR)!).click();
        return { ok: true, anexou: true };
      },
    },
  };
  new Function("chrome", CONTENT)(chrome);
  return async (m: unknown) => {
    const { promise, resolve } = Promise.withResolvers<Resposta>();
    listener!(m, { id: "ext" }, resolve);
    if (avancarRelogio) await vi.runAllTimersAsync();
    return promise;
  };
}

const REF = { name: "referencia.png", mime: "image/png", sha256: "a".repeat(64), data_base64: btoa("PNGDATA") };
const PEDIDO = { type: "AL_GEMINI_GERAR", prompt: "Gere uma imagem   da lontra", refs: [REF], modelo: "3.8 Flash", nivel: "Máx.", proporcao: "9:16", sem_imagem_ms: 300, anexo_ms: 1000 };

describe("gemini.js no Gemini simulado", { timeout: 20000 }, () => {
  const original = { DataTransfer: G.DataTransfer, ClipboardEvent: G.ClipboardEvent, DragEvent: G.DragEvent };
  const rects = { b: Element.prototype.getBoundingClientRect, c: Element.prototype.getClientRects };
  const pontoOriginal = document.elementFromPoint;
  beforeEach(() => {
    vi.useFakeTimers();
    Object.assign(G, { DataTransfer: FakeDataTransfer, ClipboardEvent: FakeClipboardEvent, DragEvent: FakeDragEvent });
    const rect = { left: 0, top: 0, right: 300, bottom: 300, width: 300, height: 300, x: 0, y: 0, toJSON() {} } as DOMRect;
    Element.prototype.getBoundingClientRect = function (this: Element) {
      const x = Number(this.getAttribute("data-x") || 0);
      return { ...rect, left: x, x, right: x + 300 } as DOMRect;
    };
    Element.prototype.getClientRects = () => [rect] as unknown as DOMRectList; // basta ter um retângulo
    Object.defineProperty(HTMLImageElement.prototype, "naturalWidth", { configurable: true, get: () => 1024 });
    Object.defineProperty(HTMLImageElement.prototype, "naturalHeight", { configurable: true, get: () => 1024 });
    visibilidade = "visible";
    pedidosDeVisibilidade.length = 0;
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => visibilidade });
    document.elementFromPoint = (x) =>
      [...document.querySelectorAll<HTMLElement>("[data-x]")].find((el) => Number(el.dataset.x) + 150 === x) ??
      document.querySelector(ENVIAR);
  });
  afterEach(() => {
    vi.useRealTimers();
    document.elementFromPoint = pontoOriginal;
    Object.assign(G, original);
    Element.prototype.getBoundingClientRect = rects.b;
    Element.prototype.getClientRects = rects.c;
  });

  it("seleciona Imagens/Flash/Máx./9:16, anexa pelo + e envia uma vez sem tocar em estilo", async () => {
    const s = gemini("imagem");
    const r = await carregar()(PEDIDO);
    expect(r).toMatchObject({ ok: true, src: GERADA, conta: 2, modo: "3.8 Flash", nivel_lido: "Máx.", proporcao_lida: "9:16", anexo: "+ › Enviar arquivos" });
    expect(s).toMatchObject({ cliques: 1, anexos: 1, uploads: 1, enviado: "Gere uma imagem   da lontra", modelo: "3.8 Flash", nivel: "Máx.", proporcao: "9:16", estilos: 0 });
  });

  it("aba escondida: traz para a frente só para enviar e devolve a aba anterior depois do início", async () => {
    visibilidade = "hidden";
    const s = gemini("imagem");
    const r = await carregar()(PEDIDO);
    expect(r).toMatchObject({ ok: true, src: GERADA });
    expect(s.cliques).toBe(1);
    expect(pedidosDeVisibilidade).toEqual([true, false]);
    expect((r.passos as { passo: string }[]).map((p) => p.passo)).toContain("aba escondida atrás de outra; trazendo para a frente só para enviar");
  });

  it("aba visível não troca de aba", async () => {
    const s = gemini("imagem");
    expect(await carregar()(PEDIDO)).toMatchObject({ ok: true });
    expect(s.cliques).toBe(1);
    expect(pedidosDeVisibilidade).toEqual([]);
  });

  it("confirma a proporção no menu quando o botão continua escrito só Proporção", async () => {
    const s = gemini("imagem", { proporcaoNoBotao: false });
    const r = await carregar()({ ...PEDIDO, modelo: "3.1 Pro", nivel: "Médio", proporcao: "16:9" });
    expect(r).toMatchObject({ ok: true, modo: "3.1 Pro", nivel_lido: "Médio", proporcao_lida: "16:9" });
    expect(s).toMatchObject({ cliques: 1, proporcao: "16:9", estilos: 0 });
  });

  it("não envia se o nível clicado não permanece selecionado; devolve o erro com horário", async () => {
    const s = gemini("imagem", { selecionaNivel: false });
    const r = await carregar()(PEDIDO);
    expect(r).toMatchObject({ ok: false, etapa: "seletor" });
    expect(s).toMatchObject({ cliques: 0, anexos: 0 });
    const passos = r.passos as { t: string; ok: boolean; passo: string }[];
    expect(passos.at(-1)).toMatchObject({ ok: false, passo: "falhou: seletor" });
    expect(Number.isFinite(Date.parse(passos.at(-1)!.t))).toBe(true);
  });

  it("usa colar apenas como reserva quando Enviar arquivos não aparece", async () => {
    const s = gemini("imagem", { menuUpload: false });
    expect(await carregar()(PEDIDO)).toMatchObject({ ok: true, anexo: "colou" });
    expect(s).toMatchObject({ cliques: 1, anexos: 1, uploads: 0 });
  });

  it("limite de geração: avisa o limite (sem imagem) para o painel trocar de conta", async () => {
    const s = gemini("limite");
    expect(await carregar()(PEDIDO)).toMatchObject({ ok: false, limite: true, conta: 2 });
    expect(s.cliques).toBe(1);
  });

  it("recusa por política devolve o texto integral e não envia outra mensagem", async () => {
    const s = gemini("recusa");
    const r = await carregar()(PEDIDO);
    expect(r).toMatchObject({ ok: false, recusa: true, enviado: true, texto: RECUSA });
    expect(s.cliques).toBe(1);
  });

  it("envia vistas e ajuste na mesma conversa, sem anexos, ignorando imagens anteriores", async () => {
    const s = gemini("imagem");
    const send = carregar();
    await send(PEDIDO);
    const second = await send({ ...PEDIDO, refs: [], prompt: "Agora o MESMO personagem, visto de costas." });
    expect(second).toMatchObject({ ok: true, src: GERADA + "&n=2", conversation_url: "https://gemini.google.com/u/2/app/personagem" });
    const edited = await send({ ...PEDIDO, refs: [], prompt: "Deixe o nariz ainda maior." });
    expect(edited).toMatchObject({ ok: true, src: GERADA + "&n=3", conversation_url: "https://gemini.google.com/u/2/app/personagem" });
    expect(s).toMatchObject({ cliques: 3, anexos: 1, enviado: "Deixe o nariz ainda maior." });
  });


  it("folha: ⋯ → Refazer com o Pro na mesma resposta, com a proporção conferida; o resultado do Pro é o que vale", async () => {
    const s = gemini("imagem", { refazPro: true });
    const r = await carregar()({ ...PEDIDO, proporcao: "16:9", refazer_pro: true });
    expect(r).toMatchObject({ ok: true, src: GERADA + "&pro=1", refeito_pro: true, modo: "Pro (Refazer com o Pro)", proporcao_lida: "16:9" });
    expect(s).toMatchObject({ cliques: 1, refeitos: 1, proporcaoAoRefazer: "16:9" });
  });

  it("sem a opção Refazer com o Pro: fica a imagem original e a trilha diz por quê", async () => {
    const s = gemini("imagem");
    const r = await carregar()({ ...PEDIDO, proporcao: "16:9", refazer_pro: true });
    expect(r).toMatchObject({ ok: true, src: GERADA, refeito_pro: false });
    expect(s).toMatchObject({ cliques: 1, refeitos: 0 });
    const passos = r.passos as { passo: string; ok: boolean; detalhe: string }[];
    expect(passos.find((p) => p.passo === "Refazer com o Pro")).toMatchObject({ ok: false });
  });

  it("anexo que não aparece na caixa: não envia", async () => {
    const s = gemini("imagem", { aceitaAnexo: false });
    expect(await carregar()(PEDIDO)).toMatchObject({ ok: false, etapa: "anexo" });
    expect(s.cliques).toBe(0);
  });

  it("caixa já com texto (não é conversa nova): recusa sem tocar em nada", async () => {
    const s = gemini("imagem");
    document.querySelector(".ql-editor")!.textContent = "rascunho da pessoa";
    expect(await carregar()(PEDIDO)).toMatchObject({ ok: false, etapa: "campo" });
    expect(s).toMatchObject({ cliques: 0, anexos: 0 });
    expect(document.querySelector(".ql-editor")!.textContent).toBe("rascunho da pessoa");
  });

  it("inspeção só lê: campo, botão de enviar, modo e imagens das respostas, sem cliques", async () => {
    const s = gemini("imagem");
    const r = await carregar()({ type: "AL_GEMINI_INSPECT" });
    expect(r.relatorio).toMatchObject({ conta: 2, modo: "Flash", respostas: 1, imagens_geradas: 1, sinal_de_limite: false });
    expect(r.relatorio!.botao_enviar.icone).toBe("send");
    expect(s.cliques).toBe(0);
  });
  it.each([
    ["prefixo igual, final diferente", "Crie o mesmo personagem em uma folha de quatro vistas, com fundo branco. De costas."],
    ["prompt vazio", ""],
  ])("colher recusa %s, mesmo com imagem pronta", async (_caso, prompt) => {
    gemini("imagem");
    const q = document.createElement("user-query");
    q.textContent = "Crie o mesmo personagem em uma folha de quatro vistas, com fundo branco. De frente.";
    document.querySelector("chat-window")!.prepend(q);
    const r = await carregar()({ type: "AL_GEMINI_COLHER", prompt, ms: 100 });
    expect(r.ok).toBe(false);
  });

  it("última user-query diferente não colhe", async () => {
    gemini("imagem");
    document.querySelector("chat-window")!.insertAdjacentHTML("afterbegin", "<user-query>Outro pedido</user-query>");
    expect(await carregar()({ type: "AL_GEMINI_COLHER", prompt: PEDIDO.prompt })).toMatchObject({ ok: false });
  });

  it("query nova sem resposta não colhe a imagem da resposta anterior", async () => {
    vi.useFakeTimers();
    gemini("imagem");
    const q = document.createElement("user-query");
    q.textContent = PEDIDO.prompt;
    document.querySelector("chat-window")!.appendChild(q);
    const result = carregar(false)({ type: "AL_GEMINI_COLHER", prompt: PEDIDO.prompt, ms: 100 });
    await vi.runAllTimersAsync();
    expect(await result).toMatchObject({ ok: false });
  });

  it("query que muda enquanto a imagem estabiliza invalida a colheita", async () => {
    vi.useFakeTimers();
    gemini("imagem");
    const chat = document.querySelector("chat-window")!;
    chat.insertAdjacentHTML("afterbegin", `<user-query>${PEDIDO.prompt}</user-query>`);
    const result = carregar(false)({ type: "AL_GEMINI_COLHER", prompt: PEDIDO.prompt, ms: 100 });
    setTimeout(() => chat.insertAdjacentHTML("beforeend", "<user-query>Outro pedido</user-query><model-response></model-response>"), 300);
    await vi.runAllTimersAsync();
    expect(await result).toMatchObject({ ok: false });
  });

  it.each(["fora do alvo", "alvo sem retângulo depois de rolar"])("clique recusado: %s, sem enviar", async (caso) => {
    vi.useFakeTimers();
    const s = gemini("imagem");
    if (caso === "fora do alvo") document.elementFromPoint = () => document.body;
    else {
      const enviar = document.querySelector<HTMLElement>(ENVIAR)!;
      enviar.scrollIntoView = () => {
        enviar.getBoundingClientRect = () => ({ left: 0, top: 0, width: 0, height: 0 }) as DOMRect;
      };
      document.elementFromPoint = () => enviar;
    }
    const result = carregar(false)(PEDIDO);
    await vi.runAllTimersAsync();
    expect(await result).toMatchObject({ ok: false, etapa: "enviar" });
    expect(s.cliques).toBe(0);
  });

  it.each(["travou", "texto"] as const)("%s → painel recarrega → colhe e entrega bytes, sem reenviar", async (tipo) => {
    vi.useFakeTimers();
    const s = gemini(tipo);
    let send = carregar(false);
    const eventos: string[] = [];
    const entregas: { corpo: Blob; cabecalhos: Record<string, string> }[] = [];
    const g = criarGemini({
      chamar: async (url: string, opts: { corpo: Blob; cabecalhos: Record<string, string> }) => {
        if (url.endsWith("/preparar")) return { prompt: PEDIDO.prompt, references: [] };
        if (url.endsWith("/resultado")) {
          entregas.push(opts);
          return { width: 1024, height: 1024, sha256: "f".repeat(64) };
        }
        if (url.endsWith("/falha")) throw new Error("recuperação não deveria falhar");
        return {};
      },
      registrar: () => {}, contas: { ordem: [2] }, versao: "teste",
      espera: (ms: number) => {
        const { promise, resolve } = Promise.withResolvers<void>();
        setTimeout(resolve, ms);
        return promise;
      },
      storage: { get: async () => ({}), set: async () => {} },
      tabs: {
        query: async () => [{ id: 7, url: location.href }],
        get: async () => ({ id: 7, url: location.href, status: "complete" }),
        update: async () => {}, reload: async () => {
          eventos.push("reload");
          document.querySelector("model-response:last-child")!.innerHTML = `<img src="${GERADA}">`;
          send = carregar(false);
        },
        sendMessage: async (_id: number, msg: Json) => {
          eventos.push(String(msg.type));
          return send(msg.type === "AL_GEMINI_GERAR" ? { ...msg, travado_ms: 2000, sem_imagem_ms: 300 } : msg);
        },
      },
      runtime: { sendMessage: async () => ({ ok: true, dataUrl: "data:image/png;base64,iVBORwECAw==", como_baixou: "smoke" }) },
    });
    const result = g.executar({ id: "p1", name: "Lontra", label: "Frente", attempt: 1, model: PEDIDO.modelo, level_label: PEDIDO.nivel });
    await vi.runAllTimersAsync();
    await result;
    expect(eventos).toEqual(["AL_GEMINI_PING", "AL_GEMINI_GERAR", "reload", "AL_GEMINI_PING", "AL_GEMINI_COLHER"]);
    expect(s.cliques).toBe(1);
    expect(entregas).toHaveLength(1);
    expect([...new Uint8Array(await entregas[0]!.corpo.arrayBuffer())]).toEqual([137, 80, 78, 71, 1, 2, 3]);
    expect(decodeURIComponent(entregas[0]!.cabecalhos["x-conversa"]!)).toBe("https://gemini.google.com/u/2/app/personagem");
  });

  it("Refazer com o Pro em andamento não sai como travou após o prazo do Flash", async () => {
    vi.useFakeTimers();
    const s = gemini("imagem", { refazPro: true, proMs: 5000 });
    const result = carregar(false)({ ...PEDIDO, refazer_pro: true, travado_ms: 2000 });
    await vi.runAllTimersAsync();
    expect(await result).toMatchObject({ ok: true, src: GERADA + "&pro=1", refeito_pro: true });
    expect(s).toMatchObject({ cliques: 1, refeitos: 1 });
  });
});

describe("util do Gemini", () => {
  it("conta pelo endereço, conversa nova por conta e limite em pt/en sem confundir recusa", () => {
    expect(U.contaDoGemini("https://gemini.google.com/app")).toBe(0);
    expect(U.contaDoGemini("https://gemini.google.com/u/3/app/abc")).toBe(3);
    expect(U.contaDoGemini("https://flow.google.com/u/3/")).toBeNull();
    expect(U.enderecoGemini(1)).toBe("https://gemini.google.com/u/1/app");
    expect(U.limiteGemini("I can create more images as soon as your limit resets")).toBe(true);
    expect(U.limiteGemini("Você atingiu o limite de geração de imagens por hoje")).toBe(true);
    expect(U.limiteGemini("Não posso criar imagens de pessoas reais")).toBe(false);
  });

  it("tamanho cheio primeiro no googleusercontent; outros endereços ficam como estão", () => {
    expect(U.enderecosTamanhoCheio(GERADA)).toEqual([
      "https://lh3.googleusercontent.com/gg/AbC123=s0", "https://lh3.googleusercontent.com/gg/AbC123=s2048", GERADA,
    ]);
    expect(U.enderecosTamanhoCheio("blob:https://gemini.google.com/x")).toEqual(["blob:https://gemini.google.com/x"]);
    // Registro de falha de download: host + 1º trecho + sufixo, sem o id longo da imagem.
    expect(U.resumoEndereco("https://lh3.googleusercontent.com/gg-dl/AbCdEf123456789=s1024-rj")).toBe("lh3.googleusercontent.com/gg-dl=s1024-rj");
    expect(U.resumoEndereco("https://work.fife.usercontent.google.com/rd-gg-dl/XyZ=s0")).toBe("work.fife.usercontent.google.com/rd-gg-dl=s0");
  });
});

describe("painel: um pedido do estúdio", () => {
  const PNG = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 1, 2, 3]);
  const TASK = { id: "p1", name: "Lontrinha", label: "Frente", attempt: 1, prompt: "x", references: [REF] };
  type Opts = { json?: Json; cabecalhos?: Record<string, string>; url?: string };

  /** Aba, service worker e estúdio simulados. `abre` diz que conta o Google abre ao pedir /u/N/ (logada ou não). */
  function montar(respostaAba: (conta: number) => Json, { ordem = [0, 1, 2], abre = (c: number) => c, paginaInicial = "https://gemini.google.com/u/0/app", storageInicial = {} as Json, falhaPassos = false, conversaPerdida = false, baixa = (_n: number): Json => ({ ok: true }) } = {}) {
    const chamadas: { url: string; opts: Opts }[] = [];
    const navegou: string[] = [];
    let url = paginaInicial;
    const storage: Json = storageInicial;
    let envios = 0;
    const g = criarGemini({
      chamar: async (u: string, opts: Opts) => {
        chamadas.push({ url: u, opts });
        if (falhaPassos && u.endsWith("/passos")) throw new Error("passos indisponíveis");
        if (u.endsWith("/preparar")) return { prompt: "x", references: [REF] };
        return u.endsWith("/resultado") ? { width: 1024, height: 1024, sha256: "f".repeat(64), candidate_id: null } : { state: "queued" };
      },
      registrar: () => {},
      contas: { revezar: true, ordem },
      versao: "teste",
      espera: async () => {},
      storage: { get: async () => storage, set: async (o: Json) => Object.assign(storage, o) },
      tabs: {
        query: async () => [{ id: 7, url }],
        update: async (_id: number, o: { url: string }) => {
          navegou.push(o.url);
          const contaPedida = U.contaDoGemini(o.url)!;
          url = abre(contaPedida) === contaPedida ? o.url : U.enderecoGemini(abre(contaPedida));
          if (conversaPerdida && U.conversaDoGemini(o.url)) url = U.enderecoGemini(contaPedida);
        },
        create: async (o: { url: string }) => { url = o.url; return { id: 7 }; },
        get: async () => ({ id: 7, url, status: "complete" }),
        sendMessage: async (_id: number, m: { type: string }) => {
          if (m.type === "AL_GEMINI_PING") return { ok: true, campo: true };
          if (m.type === "AL_GEMINI_ULTIMA_IMAGEM") return { ok: true, src: GERADA + "-atual" };
          envios++;
          if (!U.conversaDoGemini(url)) url += "/personagem";
          return respostaAba(U.contaDoGemini(url)!);
        },
      },
      runtime: {
        sendMessage: async (m: Opts & { type: string }) => {
          chamadas.push({ url: "sw:" + m.type, opts: m });
          const sw = baixa(chamadas.filter((c) => c.url === "sw:AL_GEMINI_FETCH").length);
          if (!sw.ok) return sw;
          return { ok: true, dataUrl: "data:image/png;base64," + btoa(String.fromCharCode(...PNG)), como_baixou: "googleusercontent =s0" };
        },
      },
    });
    return { g, chamadas, navegou, storage, envios: () => envios, falhas: () => chamadas.filter((c) => c.url.endsWith("/falha")).map((c) => c.opts.json) };
  }

  it("imagem: baixa pelo service worker e entrega os bytes com SHA-256, conta e modo", async () => {
    const { g, chamadas, navegou } = montar((conta) => ({ ok: true, src: GERADA, conta, modo: "Rápido", anexo: "colou" }));
    await g.executar(TASK);
    expect(navegou).toEqual(["https://gemini.google.com/u/0/app"]);
    expect(chamadas.find((c) => c.url === "sw:AL_GEMINI_FETCH")!.opts.url).toBe(GERADA);
    const entrega = chamadas.find((c) => c.url.endsWith("/resultado"))!;
    expect(entrega.url).toBe("/api/ponte/gemini/pedidos/p1/resultado");
    expect(entrega.opts.cabecalhos!["x-sha256"]).toBe(await U.sha256Hex(PNG.buffer));
    expect(entrega.opts.cabecalhos!["x-conta"]).toBe("0");
    expect(decodeURIComponent(entrega.opts.cabecalhos!["x-modo"] ?? "")).toBe("Rápido");
  });

  it("download que falha tenta de novo SÓ o download, com o endereço atual da imagem, sem gerar outra", async () => {
    const { g, chamadas, envios, falhas } = montar((conta) => ({ ok: true, src: GERADA, conta }),
      { baixa: (n) => (n === 1 ? { ok: false, error: "não consegui baixar (lh3.googleusercontent.com/gg=s0: Failed to fetch)" } : { ok: true }) });
    await g.executar(TASK);
    const baixadas = chamadas.filter((c) => c.url === "sw:AL_GEMINI_FETCH").map((c) => c.opts.url);
    expect(baixadas).toEqual([GERADA, GERADA + "-atual"]);
    expect(envios()).toBe(1);
    expect(falhas()).toEqual([]);
    expect(chamadas.some((c) => c.url.endsWith("/resultado"))).toBe(true);
  });

  it("download que falha duas vezes para o pedido (kind download) com a conversa, sem reenviar o prompt", async () => {
    const { g, chamadas, envios, falhas } = montar((conta) => ({ ok: true, src: GERADA, conta }),
      { baixa: () => ({ ok: false, error: "Failed to fetch" }) });
    await g.executar(TASK);
    expect(envios()).toBe(1);
    expect(falhas()).toEqual([expect.objectContaining({ kind: "download", conversation_url: "https://gemini.google.com/u/0/app/personagem" })]);
    expect(String(falhas()[0]!.message)).toContain("2ª tentativa");
    expect(chamadas.some((c) => c.url.endsWith("/resultado"))).toBe(false);
  });

  it("limite: avisa o estúdio (sem gastar tentativa) e o próximo pedido vai pela conta seguinte", async () => {
    const { g, chamadas, navegou, falhas } = montar((conta) => (conta === 0 ? { ok: false, limite: true, conta, texto: "limite" } : { ok: true, src: GERADA, conta }));
    await g.executar(TASK);
    expect(falhas()).toEqual([expect.objectContaining({ kind: "limite", account: 0 })]);
    expect(chamadas.some((c) => c.url.endsWith("/resultado"))).toBe(false);
    await g.executar(TASK);
    expect(navegou).toEqual(["https://gemini.google.com/u/0/app", "https://gemini.google.com/u/1/app"]);
    expect(chamadas.find((c) => c.url.endsWith("/resultado"))!.opts.cabecalhos!["x-conta"]).toBe("1");
  });

  it("conta da lista que não está logada (o Google abre outra): não envia nela e passa à seguinte", async () => {
    const { g, chamadas, navegou, falhas } = montar((conta) => ({ ok: true, src: GERADA, conta }), { ordem: [1, 2], abre: (c) => (c === 1 ? 0 : c) });
    await g.executar(TASK);
    expect(falhas()).toEqual([expect.objectContaining({ kind: "limite", account: 1 })]);
    expect(chamadas.some((c) => c.url.endsWith("/resultado"))).toBe(false);
    expect(g.contaDaVez()).toBe(2);
    await g.executar(TASK);
    expect(navegou.at(-1)).toBe("https://gemini.google.com/u/2/app");
    expect(chamadas.find((c) => c.url.endsWith("/resultado"))!.opts.cabecalhos!["x-conta"]).toBe("2");
  });

  it("erro na aba: falha comum (conta como tentativa) com etapa e mensagem", async () => {
    const { g, falhas } = montar(() => ({ ok: false, etapa: "anexo", error: "a referência 1 não apareceu" }));
    await g.executar(TASK);
    expect(falhas()).toEqual([expect.objectContaining({ kind: "erro", message: "anexo: a referência 1 não apareceu" })]);
  });

  it("retoma vistas e edição sem navegar nem criar aba; outro personagem ganha contexto novo", async () => {
    const conversa = "https://gemini.google.com/u/2/app/personagem";
    const s = montar((conta) => ({ ok: true, src: GERADA, conta }), { paginaInicial: conversa });
    await s.g.executar({ ...TASK, conversation_url: conversa, label: "Costas" });
    await s.g.executar({ ...TASK, id: "ajuste", conversation_url: conversa, label: "Ajuste" });
    expect(s.navegou).toEqual([]);
    expect(s.envios()).toBe(2);
    await s.g.executar({ ...TASK, id: "outro", conversation_url: null, name: "Outro personagem" });
    expect(s.navegou).toEqual(["https://gemini.google.com/u/2/app"]);
    expect(s.envios()).toBe(3);
  });

  it("conversa perdida abre contexto novo e prepara recuperação antes de enviar", async () => {
    const s = montar((conta) => ({ ok: true, src: GERADA, conta }), { conversaPerdida: true });
    await s.g.executar({ ...TASK, conversation_url: "https://gemini.google.com/u/2/app/perdida" });
    expect(s.navegou).toEqual(["https://gemini.google.com/u/2/app/perdida", "https://gemini.google.com/u/2/app"]);
    expect(s.chamadas.find((c) => c.url.endsWith("/preparar"))!.opts.json).toEqual({ recover_identity: true });
    expect(s.envios()).toBe(1);
    expect(s.falhas()).toEqual([]);
    expect(decodeURIComponent(s.chamadas.find((c) => c.url.endsWith("/resultado"))!.opts.cabecalhos!["x-conversa"]!)).toBe("https://gemini.google.com/u/2/app/personagem");
  });

  it("recusa não vira erro retentável, mesmo com passos falhando e reinício do painel", async () => {
    const s = montar((conta) => ({ ok: false, recusa: true, texto: RECUSA, conta }), { falhaPassos: true });
    await s.g.executar(TASK);
    expect(s.falhas()).toEqual([expect.objectContaining({ kind: "recusa", message: RECUSA })]);
    expect(s.envios()).toBe(1);
    const retomada = montar(() => { throw new Error("não pode reenviar"); }, { storageInicial: s.storage });
    await retomada.g.carregar();
    await retomada.g.executar(TASK);
    expect(retomada.envios()).toBe(0);
    expect(retomada.falhas()).toEqual([expect.objectContaining({ kind: "recusa", message: RECUSA })]);
    expect(retomada.navegou).toEqual([]);
  });
});
