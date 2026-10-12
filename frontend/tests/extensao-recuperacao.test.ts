// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const DIR = resolve(process.cwd(), "../extensao/alterlife-flow");
const require = createRequire(import.meta.url);
const { panel } = require("../../scripts/tests/flow-atualizacao-surface.cjs");

describe("recuperação da extensão", () => {
  it("reinjeta os scripts do Flow sem executar o comando duas vezes", () => {
    delete (globalThis as Record<string, unknown>).__alterlifeContent;
    document.body.innerHTML = "<button>Novo projeto</button>";
    const button = document.querySelector("button")!;
    button.innerText = "Novo projeto";
    let clicks = 0;
    button.onclick = () => { clicks++; };
    const listeners: ((msg: object, sender: object, reply: (r: object) => void) => void)[] = [];
    const chrome = { runtime: { id: "ext", onMessage: { addListener: (fn: typeof listeners[number]) => listeners.push(fn) } } };
    const source = readFileSync(resolve(DIR, "content.js"), "utf8");
    new Function("chrome", source)(chrome);
    new Function("chrome", source)(chrome);
    for (const listener of listeners) listener({ type: "AL_NOVO_PROJETO" }, { id: "ext" }, () => {});
    expect(clicks).toBe(1);
    delete (globalThis as Record<string, unknown>).__alterlifeContent;
  });

  it("aviso Flow sai uma vez por problema, reaparece só após recuperação, Gemini continua consultado", async () => {
    let error: string | null = "A aba do Flow não respondeu";
    const p = await panel({ listen: true, operation: async (msg: { type: string }) => {
      if (msg.type === "AL_DIR_RIGHTS" && error) return { ok: false, error };
      return { ok: true };
    } });
    try {
      await p.tick(0);
      await p.tick(3000);
      await p.tick(3000);
      const log = () => p.dom.window.document.getElementById("registro").textContent;
      expect(log().split("Flow: A aba do Flow não respondeu;").length - 1).toBe(1);
      error = "outro erro";
      await p.tick(3000);
      await p.tick(3000);
      expect(log().split("Flow: outro erro;").length - 1).toBe(1);
      error = null;
      await p.tick(3000);
      await p.tick(3000);
      expect(log().split("Flow: a aba voltou a responder.").length - 1).toBe(1);
      error = "A aba do Flow não respondeu";
      await p.tick(3000);
      expect(log().split("Flow: A aba do Flow não respondeu;").length - 1).toBe(2);
      expect(p.requests.filter((r: { route: string }) => r.route === "/api/ponte/gemini/proxima")).toHaveLength(8);
    } finally { p.close(); }
  });
});
