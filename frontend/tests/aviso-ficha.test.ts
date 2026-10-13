import { expect, it } from "vitest";
import type { GeminiSheet } from "../src/api/candidates";
import { describeChange } from "../src/lib/sheetWatch";

const base = (state: GeminiSheet["state"], views: [string, string, string?][]): GeminiSheet => ({
  id: "s1", name: "Georginho", kind: "character", style: "", description: "", state, variation_of: null, candidate_id: state === "done" ? "c1" : null,
  created_at: "", finished_at: null, message: state === "failed" ? "parado para conferir" : null, requested_by: "Coletex", conversation_url: null, conversation_images: 0,
  requests: views.map(([id, st, err]) => ({ id, view: id, label: id === "f" ? "Frente" : "Folha (4 vistas)", state: st, attempts: 1, last_error: err ?? null })),
} as unknown as GeminiSheet);

it("anuncia a imagem pronta, a parada com o motivo e o fim com o resultado", () => {
  const a = base("queued", [["f", "sending"], ["h", "queued"]]);
  const b = base("queued", [["f", "done"], ["h", "sending"]]);
  expect(describeChange(a, b).map(n => n.text)).toEqual(["Frente de Georginho ficou pronta.", "Gerando folha (4 vistas) de Georginho."]);
  const c = base("failed", [["f", "done"], ["h", "review", "folha: achei 1 figura(s) na folha, não 4"]]);
  const parada = describeChange(b, c);
  expect(parada).toHaveLength(1);
  expect(parada[0]).toMatchObject({ tone: "error" });
  expect(parada[0]!.text).toContain("achei 1 figura(s) na folha, não 4");
  const d = base("done", [["f", "done"], ["h", "done"]]);
  expect(describeChange(c, d)).toEqual([expect.objectContaining({ tone: "success", candidateId: "c1", text: expect.stringContaining("Pronto: as 2 imagens de Georginho") })]);
});

it("sem mudança, nenhum aviso", () => {
  const a = base("queued", [["f", "sending"]]);
  expect(describeChange(a, a)).toEqual([]);
});
