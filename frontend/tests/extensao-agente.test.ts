// Tela de conversa do Flow (extensao/alterlife-flow/agent.js): um único ponto de clique, com as travas — nunca “Salvar”
// nem “Enviar mídia”; o botão de enviar só no passo “enviar”. Roda o script num DOM simulado (jsdom).
// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const DIR = resolve(process.cwd(), "../extensao/alterlife-flow");
const AGENT = readFileSync(resolve(DIR, "agent.js"), "utf-8");
const SELECTORS = readFileSync(resolve(DIR, "selectors.js"), "utf-8");
const CODE = AGENT.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");

type Listener = (m: unknown, s: { id: string }, r: (x: any) => void) => unknown;
function load(): Listener {
  let listener: Listener | null = null;
  delete (globalThis as Record<string, unknown>).__alterlifeAgent;
  new Function(SELECTORS)();
  new Function("chrome", CODE)({ runtime: { id: "ext", onMessage: { addListener: (fn: Listener) => (listener = fn) } } });
  return listener!;
}
const call = (l: Listener, message: unknown) => new Promise<any>((done) => l(message, { id: "ext" }, done));

describe("tela de conversa do Flow pela fila", () => {
  it("um único ponto de clique no código", () => {
    expect(CODE.match(/\.click\(\)/g)).toHaveLength(1);
    expect(CODE).toMatch(/function clicar\(el, motivo\)/);
  });

  it("lê as configurações sem salvar e recusa enviar fora do passo de envio", async () => {
    document.body.innerHTML = `
      <button aria-label="Configurações">tune</button>
      <div role="dialog"><h2>Configurações do agente</h2><button aria-label="Fechar">close</button>
        <div role="radio" aria-checked="true">Sempre</div><div role="radio" aria-checked="false">Nunca</div>
        <div>Padrão da geração de imagens</div><button aria-pressed="false">16:9</button><button aria-pressed="true">9:16</button>
        <button aria-pressed="false">x1</button><button aria-pressed="true">x2</button><button aria-haspopup="listbox">🍌 Nano Banana Pro arrow_drop_down</button>
        <div>Padrão para geração de vídeo</div><button aria-pressed="true">16:9</button><button aria-pressed="true">x1</button>
        <button class="salvar">Salvar</button></div>
      <flow-creative-agent-prompt-box><flow-rich-text-editor><div class="ProseMirror" contenteditable="true"></div></flow-rich-text-editor>
        <flow-generate-icon-button><button aria-label="Iniciar geração">→</button></flow-generate-icon-button></flow-creative-agent-prompt-box>`;
    const rect = { left: 0, top: 0, right: 10, bottom: 10, width: 10, height: 10, x: 0, y: 0, toJSON() {} };
    const original = Element.prototype.getBoundingClientRect;
    Element.prototype.getBoundingClientRect = () => rect as DOMRect;
    let salvar = 0;
    let enviar = 0;
    document.querySelector(".salvar")!.addEventListener("click", () => salvar++);
    document.querySelector("flow-generate-icon-button button")!.addEventListener("click", () => enviar++);
    document.querySelector("button[aria-label='Fechar']")!.addEventListener("click", () => document.querySelector("[role='dialog']")!.remove());
    try {
      const l = load();
      const lido = await call(l, { type: "AL_AG_SETTINGS" });
      expect(lido.settings).toEqual({ aspect: "9:16", count: 2, model: "Nano Banana Pro", confirm: "Sempre" });
      expect(lido.fechou).toBe(true);
      expect(salvar).toBe(0);
      // Caixa vazia: o passo “enviar” recusa (o texto não confere) e nada é clicado.
      const envio = await call(l, { type: "AL_AG_SEND", text: "Imagem de referência — x", refs: 0 });
      expect(envio.ok).toBe(false);
      expect(enviar).toBe(0);
    } finally {
      Element.prototype.getBoundingClientRect = original;
    }
  });
});
