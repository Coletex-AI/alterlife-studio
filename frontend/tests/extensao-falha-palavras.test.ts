// O texto do bloco do Flow inclui o título do pedido (o começo do prompt). O detector de falha olhava “erro” e “error”
// dentro de outras palavras: “Baú de FERRO” (ep. 5, 08/10/2026) marcava a imagem como falha e parava a fila.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const SELECTORS = readFileSync(resolve(process.cwd(), "../extensao/alterlife-flow/selectors.js"), "utf-8");
new Function(SELECTORS)();
const S = (globalThis as unknown as { FLOW_DIRECT_SELECTORS: { failure: RegExp } }).FLOW_DIRECT_SELECTORS;

describe("detector de falha do bloco", () => {
  it("não confunde palavras do prompt que contêm “erro”, “error” ou “cota”", () => {
    for (const texto of [
      "AL-41f4e1-R01 · Baú de ferro rústico aberto com barras pretas",
      "image 0% Baú de ferro rústico",
      "Seu Abacaxi em terror absoluto, olhos esbugalhados",
      "Morango segura a cotovelada do irmão",
      "a escotilha do cofre de ferro",
    ]) {
      expect(S.failure.test(texto), texto).toBe(false);
    }
  });

  it("continua reconhecendo as falhas reais", () => {
    for (const texto of [
      "Falha na geração",
      "Ocorreu um erro. Tente de novo",
      "Erro ao gerar",
      "Não foi possível gerar este vídeo",
      "Pedido recusado pela política de uso",
      "Você atingiu a cota diária",
      "Generation failed",
      "Something went wrong: error",
    ]) {
      expect(S.failure.test(texto), texto).toBe(true);
    }
  });
});
