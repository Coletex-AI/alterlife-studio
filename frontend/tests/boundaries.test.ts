// Limites dos blocos: falas antes, exatamente no limite e depois; efeitos de mover um limite.
import { describe, expect, it } from "vitest";
import { boundaryEffects, crossings, cutEvidenceAt, describeRelation, framesBetween, framesNear, speechRelation } from "../src/lib/boundaries";
import { block, frame, workspace } from "./fixtures";

const seg = (start: number, end: number) => ({ start_us: start, end_us: end });

describe("fala × limite (pelos tempos registrados)", () => {
  it("termina antes, exatamente no limite, cruza, começa no limite e depois", () => {
    const limit = 5_500_000;
    expect(speechRelation(seg(4_000_000, 5_000_000), limit)).toEqual({ kind: "before", gapUs: 500_000 });
    expect(speechRelation(seg(4_000_000, 5_500_000), limit)).toEqual({ kind: "ends-at" });
    expect(speechRelation(seg(4_200_000, 5_760_000), limit)).toEqual({ kind: "crosses", beforeUs: 1_300_000, afterUs: 260_000 });
    expect(speechRelation(seg(5_500_000, 6_000_000), limit)).toEqual({ kind: "starts-at" });
    expect(speechRelation(seg(5_800_000, 6_000_000), limit)).toEqual({ kind: "after", gapUs: 300_000 });
  });

  it("a frase diz “pelos tempos registrados” e quanto passa do limite", () => {
    const text = describeRelation(speechRelation(seg(4_200_000, 5_760_000), 5_500_000), 5_500_000);
    expect(text).toBe("Pelos tempos registrados, esta fala passa do limite de 5,50 s em 0,26 s (começa 1,30 s antes dele).");
    expect(describeRelation({ kind: "ends-at" }, 5_500_000)).toBe("Termina exatamente no limite de 5,50 s.");
  });

  it("uma fala que termina exatamente no limite não conta como cruzamento; usa os tempos atuais", () => {
    const blocks = workspace().blocks; // limites 4 s e 7 s
    expect(crossings(seg(3_000_000, 4_000_000), blocks)).toEqual([]);
    const crossed = crossings(seg(3_000_000, 5_000_000), blocks);
    expect(crossed.map((c) => [c.limitUs, c.left.position, c.right.position, c.afterUs])).toEqual([[4_000_000, 1, 2, 1_000_000]]);
    // Depois de mover o limite para 5 s, a mesma fala termina exatamente nele.
    const moved = [{ ...blocks[0]!, source_end_us: 5_000_000 }, { ...blocks[1]!, source_start_us: 5_000_000 }, blocks[2]!];
    expect(crossings(seg(3_000_000, 5_000_000), moved)).toEqual([]);
  });
});

describe("mover um limite", () => {
  it("o vizinho ganha ou perde o mesmo tempo, sem lacuna; aprovações e prompts que ficam desatualizados", () => {
    const ws = workspace();
    ws.blocks[1] = { ...ws.blocks[1]!, review: { state: "approved", approved_revision: 1, last_decision: null } };
    const result = boundaryEffects(ws.blocks, ws.blocks[0]!, { startUs: 0, endUs: 4_500_000 }, new Map([["b2", "approved"]]));
    expect(result.errors).toEqual([]);
    expect(result.effects).toEqual([
      "Este bloco passa a 0,00–4,50 s (4,50 s).",
      "O início do bloco 02 passa de 4,00 s para 4,50 s (ele perde 0,50 s).",
    ]);
    expect(result.stale).toEqual(["A aprovação do bloco 02 ficará desatualizada.", "O prompt aprovado da cena 02 ficará desatualizado."]);
  });

  it("primeiro início e último fim ficam travados; não deixa engolir o vizinho", () => {
    const blocks = workspace().blocks;
    expect(boundaryEffects(blocks, blocks[0]!, { startUs: 100_000, endUs: 4_000_000 }).errors).toContain("O primeiro bloco começa sempre no começo do vídeo.");
    expect(boundaryEffects(blocks, blocks[2]!, { startUs: 7_000_000, endUs: 9_000_000 }).errors).toContain("O último bloco termina sempre no fim do vídeo.");
    expect(boundaryEffects(blocks, blocks[1]!, { startUs: 4_000_000, endUs: 10_000_000 }).errors).toContain(
      "O fim precisa ficar antes do fim do bloco 03 (10,00 s).",
    );
    expect(boundaryEffects(blocks, blocks[1]!, { startUs: 4_000_000, endUs: 7_000_000 }).changed).toBe(false);
  });
});

describe("frames perto do limite", () => {
  it("até dois de cada lado, o do instante exato conta como depois", () => {
    const frames = [frame(1, 2_000_000), frame(2, 4_000_000), frame(3, 6_000_000), frame(4, 8_000_000), frame(5, 1_000_000)];
    const near = framesNear(frames, 4_000_000);
    expect(near.before.map((f) => f.id)).toEqual(["f5", "f1"]);
    expect(near.after.map((f) => f.id)).toEqual(["f2", "f3"]);
    expect(block(1, 0, 1).id).toBe("b1");
  });
});

describe("passo de um quadro", () => {
  it("vem da taxa do vídeo; sem ela, 1/30 s dito como aproximado", async () => {
    const { frameDurationUs } = await import("../src/components/BoundaryEditor");
    expect(frameDurationUs("30")).toEqual({ us: 33_333, known: true });
    expect(frameDurationUs("30000/1001")).toEqual({ us: 33_367, known: true });
    expect(frameDurationUs(null)).toEqual({ us: 33_333, known: false });
    expect(frameDurationUs("0/0")).toEqual({ us: 33_333, known: false });
  });
});

describe("corte de imagem × limite (evidência da análise)", () => {
  const moved = {
    position: 6,
    time_us: 37_600_000,
    method: "visual_change",
    crosses_speech: false,
    evidence: [
      { kind: "visual_change", time_us: 38_000_000, transition: "cut", window_us: [37_966_667, 38_000_000] },
      { kind: "moved_out_of_speech", from_us: 38_000_000, shift_us: -400_000, to: "intervalo entre falas" },
    ],
  };
  it("só há evidência quando a análise levou o limite para fora do corte", () => {
    expect(cutEvidenceAt([moved], 37_600_000)).toEqual({ cutUs: 38_000_000, transition: "cut", shiftUs: -400_000, to: "intervalo entre falas" });
    // Limite movido à mão (outro instante) ou limite no próprio corte: nenhuma evidência.
    expect(cutEvidenceAt([moved], 38_000_000)).toBeNull();
    expect(cutEvidenceAt([{ ...moved, time_us: 38_000_000, evidence: [moved.evidence[0]!] }], 38_000_000)).toBeNull();
  });
  it("frames entre o limite e o corte", () => {
    const frames = [frame(1, 37_500_000), frame(2, 37_733_333), frame(3, 38_266_667)];
    expect(framesBetween(frames, 37_600_000, 38_000_000).map((f) => f.id)).toEqual(["f2"]);
  });
});
