import { describe, expect, it } from "vitest";
import { nextStep } from "../src/lib/nextStep";
import { workspace } from "./fixtures";

const base = () => workspace().project;

describe("próximo passo do projeto", () => {
  it("segue a ordem do fluxo: importar, blocos, falas, aprovações do conjunto", () => {
    expect(nextStep({ ...base(), has_media: false, block_count: 0 })).toEqual({ text: "Importar um pacote neste projeto", done: false });
    expect(nextStep(base())).toEqual({ text: "Revisar 3 blocos pendentes", done: false });
    expect(nextStep({ ...base(), blocks_approved: 2 }).text).toBe("Revisar 1 bloco pendente");
    expect(nextStep({ ...base(), blocks_approved: 3 }).text).toBe("Revisar 4 falas pendentes");
    const items = { ...base(), blocks_approved: 3, segments_approved: 4 };
    expect(nextStep(items).text).toBe("Aprovar o storyboard inteiro");
    expect(nextStep({ ...items, storyboard_state: "approved" }).text).toBe("Aprovar a transcrição inteira");
    expect(nextStep({ ...items, storyboard_state: "approved", transcript_state: "approved" })).toEqual({
      text: "Tudo aprovado — exporte o pacote de revisão",
      done: true,
    });
  });
});
