// Leitura do roteiro de produção nos blocos da Área de Trabalho da Cena: só quando o texto já vem na forma gravada pelo
// estúdio; o resto fica como está (nada inventado nem perdido). Textos reais da novela (cenas 01 e 07, cópia de 04/10).
import { describe, expect, it } from "vitest";
import { parseAction, parseDialogue } from "../src/pages/scene/scriptText";

const ACTION_07 = [
  "Onde: Cômodo da casa com cortinas, janela azul-escura, arandela com velas, trepadeiras floridas na parede e uma penteadeira de espelho dourado; balde no chão.",
  "O que acontece: O pai manda a moça jabuticaba apressar a limpeza; ela obedece, a lichia pede mais chá e a mãe tenta defender a jabuticaba.",
  "Começa: O pai aponta para a moça jabuticaba, que varre; a lichia toma chá; a mãe olha para baixo.",
  "Termina: A moça jabuticaba continua varrendo de olhos baixos; a mãe e a lichia estão de olhos fechados; o pai a observa.",
  "Atuação:",
  "• Luna (jabuticaba) [Moça]: o que se vê: Varre o chão curvada, de cabeça baixa, em primeiro plano; Ergue os olhos de lado, preocupada, e volta a baixá-los · emoção a transmitir pelo que se vê acima: Apreensão e resignação, contidas.",
  "• Pai (caju): o que se vê: Aponta para a moça jabuticaba com o cenho franzido; Fica de pé olhando-a de cima enquanto ela varre · emoção a transmitir pelo que se vê acima: Irritação e severidade.",
  "Objetos: Vassoura nas mãos da moça jabuticaba, balde no chão e xícara de chá na mão da moça lichia.",
].join("\r\n");

const ACTION_01 =
  "Onde: Varanda de uma casa de madeira à noite.\nAtuação:\n• Figura encapuzada: o que se vê: Toca a campainha com cuidado · intenção: Garantir que a família da casa venha cuidar das bebês.";

const DIALOGUE_07 = [
  "Pai (caju): “Anda logo.” (0,18–1,18 s nesta cena)",
  "Locutor não identificado: “Ela nasceu para servir.” (8,18–10,18 s nesta cena)",
  "Mãe (goiaba): “Filha.” (6,18–8,18 s nesta cena; a voz entra 0,22 s antes do começo da cena)",
  "Sem fala gerada no fim desta cena (0,04 s): “Ninguém jamais viu o novo rei.” é gerada na cena 08, onde fica a maior parte dela.",
  "Falas em português do Brasil.",
].join("\n");

describe("roteiro de produção nos blocos do layout", () => {
  it("separa onde, o que acontece, começo, fim, atuação por personagem e objetos, sem perder texto", () => {
    const parsed = parseAction(ACTION_07)!;
    expect(parsed.where).toMatch(/^Cômodo da casa com cortinas/);
    expect(parsed.what).toMatch(/^O pai manda a moça jabuticaba/);
    expect(parsed.starts).toMatch(/^O pai aponta/);
    expect(parsed.ends).toMatch(/o pai a observa\.$/);
    expect(parsed.objects).toMatch(/^Vassoura/);
    expect(parsed.extra).toEqual([]);
    expect(parsed.acting).toHaveLength(2);
    expect(parsed.acting[0]).toEqual({
      name: "Luna (jabuticaba)", look: "Moça",
      seen: "Varre o chão curvada, de cabeça baixa, em primeiro plano; Ergue os olhos de lado, preocupada, e volta a baixá-los",
      emotion: "Apreensão e resignação, contidas", intention: null, change: null, other: [],
    }); // prettier-ignore
    expect(parsed.acting[1]!.look).toBeNull();
  });

  it("intenção sem emoção fica como intenção (cena 01)", () => {
    const parsed = parseAction(ACTION_01)!;
    expect(parsed.acting[0]).toMatchObject({ name: "Figura encapuzada", emotion: null, intention: "Garantir que a família da casa venha cuidar das bebês" });
  });

  it("texto fora da forma conhecida: nada é separado (fica o texto integral)", () => {
    expect(parseAction("O pai manda a moça jabuticaba apressar a limpeza.")).toBeNull();
    expect(parseAction("")).toBeNull();
    const mixed = parseAction("Onde: Sala.\nDireção: manter a luz quente.")!;
    expect(mixed.where).toBe("Sala.");
    expect(mixed.extra).toEqual(["Direção: manter a luz quente."]);
  });

  it("falas com o tempo na cena e a nota de travessia; avisos de continuidade à parte", () => {
    const parsed = parseDialogue(DIALOGUE_07)!;
    expect(parsed.lines).toEqual([
      { speaker: "Pai (caju)", text: "Anda logo.", time: "0,18–1,18 s", note: null },
      { speaker: "Locutor não identificado", text: "Ela nasceu para servir.", time: "8,18–10,18 s", note: null },
      { speaker: "Mãe (goiaba)", text: "Filha.", time: "6,18–8,18 s", note: "a voz entra 0,22 s antes do começo da cena" },
    ]);
    expect(parsed.notices).toEqual([
      "Sem fala gerada no fim desta cena (0,04 s): “Ninguém jamais viu o novo rei.” é gerada na cena 08, onde fica a maior parte dela.",
      "Falas em português do Brasil.",
    ]);
    expect(parseDialogue("Pai (caju): “Anda logo.”")).toBeNull();
  });
});
