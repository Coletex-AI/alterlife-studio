// Funções puras do painel da extensão AlterLife Flow (extensao/alterlife-flow/sidepanel/util.js).
import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";

const require = createRequire(import.meta.url);
const U = require("../../extensao/alterlife-flow/sidepanel/util.js") as {
  validarEstudio: (t: string) => { ok: boolean; url?: string; erro?: string };
  novasDoPedido: (m: { name: string; kind: string; prompt: string }[], base: string[], texto: string) => { name: string }[];
  estavel: (a: string[] | null, b: string[]) => boolean;
};

describe("painel da extensão", () => {
  it("só aceita o estúdio neste computador, sem caminho", () => {
    expect(U.validarEstudio("http://127.0.0.1:8742")).toEqual({ ok: true, url: "http://127.0.0.1:8742" });
    expect(U.validarEstudio("http://localhost:8742/")).toEqual({ ok: true, url: "http://localhost:8742" });
    for (const bad of ["https://127.0.0.1:8742", "http://192.168.0.5:8742", "http://exemplo.com", "http://127.0.0.1:8742/api", "http://u:p@127.0.0.1:8742", "lixo"]) {
      expect(U.validarEstudio(bad).ok, bad).toBe(false);
    }
  });

  it("filtra mídias novas do mesmo texto (multilinha normalizado) e espera a lista parar de mudar", () => {
    const texto = "Bloco 01 — Abertura\nIdentidade:\n• 6 verde";
    const midias = [
      { name: "velha", kind: "image", prompt: texto },
      { name: "nova", kind: "image", prompt: "Bloco 01 — Abertura Identidade: • 6 verde" },
      { name: "outra", kind: "image", prompt: "Bloco 02" },
      { name: "video", kind: "video", prompt: texto },
    ];
    expect(U.novasDoPedido(midias, ["velha"], texto).map((m) => m.name)).toEqual(["nova"]);
    expect(U.estavel(null, ["a"])).toBe(false);
    expect(U.estavel(["a"], ["a", "b"])).toBe(false);
    expect(U.estavel(["b", "a"], ["a", "b"])).toBe(true);
    expect(U.estavel([], [])).toBe(false);
  });
});
