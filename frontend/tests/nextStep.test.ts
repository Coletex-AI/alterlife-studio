import { describe, expect, it } from "vitest";
import { nextStep } from "../src/lib/nextStep";
import { workspace } from "./fixtures";

describe("próximo passo do projeto", () => {
  it("somente vídeo com itens e conjuntos aprovados é dado como concluído", () => {
    const reviewed = { ...workspace().project, origin_kind: "video" as const, blocks_approved: 3, segments_approved: 4, storyboard_state: "approved" as const, transcript_state: "approved" as const };
    expect(nextStep(reviewed).done).toBe(true);
    expect(nextStep({ ...reviewed, blocks_approved: 2 }).done).toBe(false);
    expect(nextStep({ ...reviewed, segments_approved: 3 }).done).toBe(false);
    expect(nextStep({ ...reviewed, storyboard_state: "stale" }).done).toBe(false);
    expect(nextStep({ ...reviewed, transcript_state: "stale" }).done).toBe(false);
    expect(nextStep({ ...reviewed, origin_kind: "autoral", has_media: false }).done).toBe(false);
    expect(nextStep({ ...reviewed, origin_kind: "vazio", has_media: false, block_count: 0 }).done).toBe(false);
  });
});
