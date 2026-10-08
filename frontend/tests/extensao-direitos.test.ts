// Janela de direitos de imagem do Flow (08/10/2026): no 1º envio de imagem de uma conta nova, o Flow pede para
// concordar com a declaração de direitos sobre a imagem, uma janela por imagem. Coletex autorizou (08/10/2026) a
// extensão a concordar sozinha (1.5.3-alterlife.30). A janela de configurações do gatilho, que também é um diálogo,
// e diálogos com “Concordo” que não falam de direitos não contam: nesses ela não clica.
// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

const DIR = resolve(process.cwd(), "../extensao/alterlife-flow");
const DIRETO = readFileSync(resolve(DIR, "direto.js"), "utf-8");
const SELECTORS = readFileSync(resolve(DIR, "selectors.js"), "utf-8");
const CODE = DIRETO.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");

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
  document.body.innerHTML = "<flow-base-prompt-box></flow-base-prompt-box>";
  clicks = 0;
});
afterEach(() => {
  Element.prototype.getBoundingClientRect = original;
});

describe("janela de direitos de imagem", () => {
  it("reconhece a declaração em português; só a leitura não clica", async () => {
    overlay(`<p>Ao enviar, você confirma que tem os direitos necessários sobre esta imagem.</p>
      <button>Cancelar</button><button>Concordo</button>`);
    document.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => clicks++));
    const r = await call(load(), { type: "AL_DIR_RIGHTS" });
    expect(r.ok).toBe(true);
    expect(r.pedindo).toBe(true);
    expect(clicks).toBe(0);
  });

  it("concorda sozinha com cada janela empilhada (uma por imagem) e nunca clica em Cancelar", async () => {
    const cancelados: string[] = [];
    for (let i = 0; i < 4; i++) {
      const c = overlay(`<h2>Direitos de uso desta imagem</h2><p>Confira se você tem os direitos necessários.</p>
        <button class="cancelar">Cancelar</button><button class="ok">Concordo</button>`);
      c.querySelector(".ok")!.addEventListener("click", () => {
        clicks++;
        c.remove();
      });
      c.querySelector(".cancelar")!.addEventListener("click", () => cancelados.push("x"));
    }
    const l = load();
    const r = await call(l, { type: "AL_DIR_RIGHTS", concordar: true });
    expect(r.ok).toBe(true);
    expect(r.concordadas).toBe(4);
    expect(clicks).toBe(4);
    expect(cancelados).toHaveLength(0);
    expect((await call(l, { type: "AL_DIR_RIGHTS" })).pedindo).toBe(false);
  });

  it("não clica em Concordo de diálogo que não fala de direitos", async () => {
    const c = overlay(`<p>Atualizamos os termos do serviço.</p><button>Concordo</button>`);
    c.querySelector("button")!.addEventListener("click", () => clicks++);
    const r = await call(load(), { type: "AL_DIR_RIGHTS", concordar: true });
    expect(r.concordadas).toBe(0);
    expect(clicks).toBe(0);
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
