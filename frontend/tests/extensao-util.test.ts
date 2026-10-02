// Funções puras do painel da extensão AlterLife Flow (extensao/alterlife-flow/sidepanel/util.js).
import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";

const require = createRequire(import.meta.url);
const U = require("../../extensao/alterlife-flow/sidepanel/util.js") as {
  validarEstudio: (t: string) => { ok: boolean; url?: string; erro?: string };
  novasDoPedido: (m: { name: string; kind: string; prompt: string }[], base: string[], texto: string) => { name: string }[];
  estavel: (a: string[] | null, b: string[]) => boolean;
  projetoDoFlow: (url: string) => string | null;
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

  it("reconhece o projeto do Flow no endereço novo e no antigo", () => {
    const id = "0f8a3c2e-1b2d-4c5e-9f60-7a8b9c0d1e2f";
    expect(U.projetoDoFlow(`https://flow.google.com/project/${id}`)).toBe(id);
    expect(U.projetoDoFlow(`https://flow.google.com/project/${id}?tab=1`)).toBe(id);
    expect(U.projetoDoFlow(`https://labs.google/fx/tools/flow/project/${id}`)).toBe(id);
    expect(U.projetoDoFlow(`https://labs.google/fx/pt/tools/flow/project/${id}`)).toBe(id);
    for (const bad of ["https://flow.google.com/", `https://evil.example/project/${id}`, `http://flow.google.com/project/${id}`, `https://flow.google.com.evil/project/${id}`]) {
      expect(U.projetoDoFlow(bad), bad).toBeNull();
    }
  });
});
