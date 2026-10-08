// Revezamento de contas do Flow (08/10/2026): o Flow escolhe a conta pelo endereço (/u/N/). Quando uma conta chega ao
// limite de uso, a extensão marca a conta e passa para a próxima já logada no Edge — sem tela de login do Google.
import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";

const require = createRequire(import.meta.url);
const U = require("../../extensao/alterlife-flow/sidepanel/util.js") as {
  projetoDoFlow: (url: string) => string | null;
  contaDoFlow: (url: string) => number | null;
  limiteDeUso: (texto: string) => boolean;
  proximaConta: (ordem: number[], atual: number, esgotadas: Record<string, number>, agora: number) => number | null;
  enderecoDaConta: (conta: number, projeto?: string | null) => string;
  lerOrdemDeContas: (texto: string) => number[];
};

const P = "56d15a52-c9ea-4c5b-8c93-57ca7f13785b";
const HORA = 3600_000;

describe("contas do Flow", () => {
  it("reconhece o projeto também em /u/N/ (antes só sem /u/)", () => {
    expect(U.projetoDoFlow(`https://flow.google.com/u/1/project/${P}`)).toBe(P);
    expect(U.projetoDoFlow(`https://flow.google.com/u/12/project/${P}?x=1`)).toBe(P);
    expect(U.projetoDoFlow(`https://flow.google.com/project/${P}`)).toBe(P);
    expect(U.projetoDoFlow("https://flow.google.com/u/1/?pli=1")).toBeNull();
  });

  it("lê a conta do endereço; sem /u/ é a conta 0; fora do Flow, nada", () => {
    expect(U.contaDoFlow("https://flow.google.com/u/1/?pli=1")).toBe(1);
    expect(U.contaDoFlow(`https://flow.google.com/u/3/project/${P}`)).toBe(3);
    expect(U.contaDoFlow(`https://flow.google.com/project/${P}`)).toBe(0);
    expect(U.contaDoFlow("https://accounts.google.com/AccountChooser")).toBeNull();
  });

  it("reconhece a mensagem de limite de uso, em português e inglês, e não confunde com outras falhas", () => {
    expect(U.limiteDeUso("warning Falha Você chegou ao limite de uso. Tente de novo mais tarde.")).toBe(true);
    expect(U.limiteDeUso("You've reached your usage limit. Try again later.")).toBe(true);
    expect(U.limiteDeUso("Falha: o pedido viola a política de conteúdo")).toBe(false);
    expect(U.limiteDeUso("")).toBe(false);
  });

  it("escolhe a próxima conta na ordem, pulando as esgotadas há menos de 20 h, e volta ao começo", () => {
    const agora = 100 * HORA;
    expect(U.proximaConta([0, 1, 2], 0, {}, agora)).toBe(1);
    expect(U.proximaConta([0, 1, 2], 2, {}, agora)).toBe(0);
    expect(U.proximaConta([0, 1, 2], 0, { "1": agora - HORA }, agora)).toBe(2);
    expect(U.proximaConta([0, 1, 2], 0, { "1": agora - 21 * HORA }, agora)).toBe(1);
    expect(U.proximaConta([0, 1], 0, { "1": agora - HORA }, agora)).toBeNull();
    expect(U.proximaConta([1, 3], 2, {}, agora)).toBe(1); // conta atual fora da lista: começa pela primeira
  });

  it("monta o endereço da conta, com o projeto conhecido ou na página inicial", () => {
    expect(U.enderecoDaConta(2, P)).toBe(`https://flow.google.com/u/2/project/${P}`);
    expect(U.enderecoDaConta(2)).toBe("https://flow.google.com/u/2/");
  });

  it("lê a ordem das contas digitada no painel, ignorando lixo e repetições", () => {
    expect(U.lerOrdemDeContas("0, 1,2 ; 3")).toEqual([0, 1, 2, 3]);
    expect(U.lerOrdemDeContas("1,1,x,-2,40")).toEqual([1]);
    expect(U.lerOrdemDeContas("")).toEqual([]);
  });
});
