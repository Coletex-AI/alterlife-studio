// Aceite autorizado por Coletex: só espera humana se não houver botão utilizável ou o diálogo persistir após o clique.
// @vitest-environment jsdom
// @vitest-environment-options {"url":"https://flow.google.com/u/3/project/00000000-0000-0000-0000-000000000000"}
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const DIR = resolve(process.cwd(), "../extensao/alterlife-flow");
const DIRETO = readFileSync(resolve(DIR, "direto.js"), "utf-8");
const SELECTORS = readFileSync(resolve(DIR, "selectors.js"), "utf-8");
const CODE = DIRETO;

type Listener = (m: unknown, s: { id: string }, r: (x: any) => void) => unknown;
function load(): Listener {
  let listener: Listener | null = null;
  delete (globalThis as Record<string, unknown>).__alterlifeDireto;
  new Function(SELECTORS)();
  new Function("chrome", CODE)({ runtime: { id: "ext", onMessage: { addListener: (fn: Listener) => (listener = fn) } } });
  return listener!;
}
const call = (l: Listener, message: unknown) => new Promise<any>((done) => l(message, { id: "ext" }, done));
const overlay = (html: string) => {
  const c = document.createElement("div");
  c.className = "cdk-overlay-container";
  c.innerHTML = `<div class="cdk-overlay-pane"><div role="dialog">${html}</div></div>`;
  document.body.appendChild(c);
  return c;
};

const original = Element.prototype.getBoundingClientRect;
let clicks = 0;
beforeEach(() => {
  const rect = { left: 0, top: 0, right: 10, bottom: 10, width: 10, height: 10, x: 0, y: 0, toJSON() {} };
  Element.prototype.getBoundingClientRect = () => rect as DOMRect;
  document.body.innerHTML = "<flow-base-prompt-box><flow-rich-text-editor><div contenteditable='true'></div></flow-rich-text-editor></flow-base-prompt-box>";
  clicks = 0;
});
afterEach(() => {
  Element.prototype.getBoundingClientRect = original;
  vi.useRealTimers();
});

describe("janela de direitos de imagem", () => {
  it("relata conta da URL e mascara só o e-mail visível da identidade, não o texto do prompt", async () => {
    document.body.innerHTML += `<button aria-label="Conta do Google: Nome (nome.real@gmail.com)">N</button>
      <flow-rich-text-editor>contato errada@example.com</flow-rich-text-editor>`;
    const l = load();
    const r = await call(l, { type: "AL_DIR_RIGHTS" });
    expect(r.conta_flow).toEqual({ indice: 3, email_mascarado: "n***@gmail.com" });
    document.querySelector("button")!.remove();
    expect((await call(l, { type: "AL_DIR_STATE" })).conta_flow).toEqual({ indice: 3, email_mascarado: null });
  });

  it("espera a grade tardia até a terceira nova tentativa, sem enviar", async () => {
    vi.useFakeTimers();
    document.body.innerHTML = "";
    let concluido = false;
    const reset = call(load(), { type: "AL_DIR_RESET" }).then((r) => { concluido = true; return r; });
    await vi.advanceTimersByTimeAsync(1000);
    expect(concluido).toBe(false);
    document.body.innerHTML = "<flow-base-prompt-box><flow-rich-text-editor><div contenteditable='true'></div></flow-rich-text-editor></flow-base-prompt-box>";
    await vi.advanceTimersByTimeAsync(200);
    expect((await reset).ok).toBe(true);
    expect(clicks).toBe(0);
  });

  it("termina após três novas tentativas se a grade não aparecer", async () => {
    vi.useFakeTimers();
    document.body.innerHTML = "";
    let concluido = false;
    const leitura = call(load(), { type: "AL_DIR_SETTINGS" }).then((r) => { concluido = true; return r; });
    await vi.advanceTimersByTimeAsync(1199);
    expect(concluido).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    const r = await leitura;
    expect(r.settings).toBeNull();
    expect(r.ok).toBe(false);
    expect(r.error).toContain("não achei a caixa da grade");
    expect(clicks).toBe(0);
  });

  it("reconhece a declaração em português; só a leitura não clica", async () => {
    overlay(`<p>Ao enviar, você confirma que tem os direitos necessários sobre esta imagem.</p>
      <button>Cancelar</button><button>Concordo</button>`);
    document.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => clicks++));
    const r = await call(load(), { type: "AL_DIR_RIGHTS" });
    expect(r.ok).toBe(true);
    expect(r.pedindo).toBe(true);
    expect(clicks).toBe(0);
  });

  it("não clica em Concordo de diálogo que não fala de direitos", async () => {
    const c = overlay(`<p>Atualizamos os termos do serviço.</p><button>Concordo</button>`);
    c.querySelector("button")!.addEventListener("click", () => clicks++);
    const r = await call(load(), { type: "AL_DIR_RIGHTS", concordar: true });
    expect(r.concordadas).toBe(0);
    expect(clicks).toBe(0);
  });

  it("concorda em cada janela empilhada ao começar o item, sem clicar em Cancelar", async () => {
    for (let i = 0; i < 4; i++) {
      const c = overlay(`<p>Confira os direitos necessários sobre esta imagem.</p>
        <button>Cancelar</button><button>Concordo</button>`);
      c.querySelector("button")!.addEventListener("click", () => { throw new Error("clicou em Cancelar"); });
      c.querySelectorAll("button")[1]!.addEventListener("click", () => { clicks++; c.remove(); });
    }
    const l = load();
    expect((await call(l, { type: "AL_DIR_RESET" })).ok).toBe(true);
    expect(clicks).toBe(4);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).pedindo).toBe(false);
  });

  it("continua sem espera humana quando o Concordo fecha o diálogo", async () => {
    const c = overlay(`<p>Direitos necessários para enviar esta imagem.</p><button>Concordo</button>`);
    c.querySelector("button")!.addEventListener("click", () => { clicks++; c.remove(); });
    const l = load();
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).espera_humano).toBe(false);
    expect((await call(l, { type: "AL_DIR_RESET" })).ok).toBe(true);
    expect(clicks).toBe(1);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).espera_humano).toBe(false);
  });

  it("se continuar aberta após concordar, espera e retoma a mesma chamada ao sumir", async () => {
    vi.useFakeTimers();
    const c = overlay(`<p>Direitos necessários para enviar esta imagem.</p><button>Concordo</button>`);
    c.querySelector("button")!.addEventListener("click", () => clicks++);
    const l = load();
    let concluido = false;
    const reset = call(l, { type: "AL_DIR_RESET" }).then((r) => { concluido = true; return r; });
    await vi.advanceTimersByTimeAsync(2999);
    expect(clicks).toBe(1);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).espera_humano).toBe(false);
    await vi.advanceTimersByTimeAsync(251);
    expect(concluido).toBe(false);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).espera_humano).toBe(true);
    await vi.advanceTimersByTimeAsync(5000);
    expect(clicks).toBe(1); // não repete clique num aceite que não fechou a janela
    c.remove();
    await vi.advanceTimersByTimeAsync(250);
    expect((await reset).ok).toBe(true);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).espera_humano).toBe(false);
  });

  it.each(["", "<button disabled>Concordo</button>"])("espera sem botão utilizável (%s), nunca usa Cancelar", async (botao) => {
    vi.useFakeTimers();
    const c = overlay(`<p>Direitos necessários para enviar esta imagem.</p><button>Cancelar</button>${botao}`);
    c.querySelectorAll("button").forEach(b => b.addEventListener("click", () => clicks++));
    const l = load();
    let concluido = false;
    const reset = call(l, { type: "AL_DIR_RESET" }).then((r) => { concluido = true; return r; });
    await vi.advanceTimersByTimeAsync(1000);
    expect(concluido).toBe(false);
    expect(clicks).toBe(0);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).espera_humano).toBe(true);
    c.remove();
    await vi.advanceTimersByTimeAsync(250);
    expect((await reset).ok).toBe(true);
  });

  it("o pedido explícito de concordar também usa apenas o botão de aceite", async () => {
    const c = overlay(`<p>Confira os direitos necessários sobre esta imagem.</p>
      <button>Cancelar</button><button>I agree</button>`);
    c.querySelectorAll("button")[1]!.addEventListener("click", () => { clicks++; c.remove(); });
    const r = await call(load(), { type: "AL_DIR_RIGHTS", concordar: true });
    expect(r.ok).toBe(true);
    expect(r.concordadas).toBe(1);
    expect(r.pedindo).toBe(false);
    expect(clicks).toBe(1);
  });

  it("reconhece a versão em inglês", async () => {
    overlay(`<p>You confirm you have the rights to upload this image.</p><button>I agree</button>`);
    expect((await call(load(), { type: "AL_DIR_RIGHTS" })).pedindo).toBe(true);
  });

  it("não confunde com o menu de configurações nem com a tela sem diálogo", async () => {
    const l = load();
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).pedindo).toBe(false);
    overlay(`<button role="tab" aria-selected="true">Imagem</button><button role="radio">9:16</button>
      <div>Esta geração usará 2 créditos</div>`);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).pedindo).toBe(false);
  });

  it("diálogo com Concordo sem falar de direitos não conta", async () => {
    overlay(`<p>Atualizamos os termos do serviço.</p><button>Concordo</button>`);
    expect((await call(load(), { type: "AL_DIR_RIGHTS" })).pedindo).toBe(false);
  });
});
