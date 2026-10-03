// Rodada 3.2 — rever pela Esteira a decisão sobre a imagem principal de uma aparência (escolha atual, cenas afetadas,
// o que a mudança desatualiza) e os pacotes de imagens substituídos ou com item desatualizado.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AppearanceDecision, PipelineScene, PipelineView } from "../src/api/types";
import { PipelinePage } from "../src/pages/pipeline/PipelinePage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

const scene = {
  block_id: "b6", position: 6, title: "Seis", start_us: 0, end_us: 9_000_000,
  stages: [{ key: "leitura", label: "Leitura", status: "ok", summary: "Aceita", details: [], warnings: [] }],
  blocker: null, next: null, choices: [], production: "sem_pacote", package: null,
} as unknown as PipelineScene;

const menina: AppearanceDecision = {
  key: "luna:menina", entity_id: "luna", variant_id: "menina", entity_name: "Luna (jabuticaba)", variant_name: "Menina",
  decision: "preparar", decision_label: "preparar a imagem certa", actor: "Claude Code — agente (ensaio técnico)", actor_kind: "agent",
  at: "2026-10-03T07:46:15Z", note: "A imagem é da jabuticaba adulta.", images: ["Gerada no Flow — Jabuticaba"], scenes: [6],
  affected: ["Cena 06: prompt revisão 5 — fica desatualizado (leva a imagem principal); a Esteira atualiza e pede a aprovação de novo",
             "Pacote de imagens 9a1b2c (R01, Personagem: Luna (jabuticaba) — aparência “Menina”): o prompt de imagem desta aparência muda; o item fica desatualizado"],
  options: [
    { value: "apoio", label: "Usar como apoio de identidade (rosto, cores, acabamento); idade, roupa e proporções pelo texto" },
    { value: "remover", label: "Retirar a imagem: a aparência vai só pelo texto" },
    { value: "preparar", label: "Preparar a imagem certa desta aparência (o vídeo da cena espera a imagem aprovada)" },
  ],
  effects: {
    apoio: "A imagem principal vai ao vídeo (cena 06) só como apoio de identidade: rosto, cores e acabamento; idade, roupa e proporções pelo texto. O vídeo não espera.",
    remover: "A imagem principal sai: a aparência vai só pelo texto (cena 06). O vídeo não espera.",
    preparar: "O prompt de imagem desta aparência sai pela ficha (a principal só como apoio de identidade); o vídeo (cena 06) espera a imagem certa aprovada.",
  },
  history: [{ decision: "apoio", label: "usar como apoio de identidade", actor: "Coletex", at: "2026-10-03T06:00:00Z", note: "" }],
};

function view(over: Partial<PipelineView> = {}): PipelineView {
  return { project_id: PROJECT, reading_version: "v", scenes: [scene], export_defaults: { model: null, mode: "adaptation" }, counts: {}, adaptation: false,
           image_packages: [], appearance_decisions: [menina], ...over } as PipelineView;
}

function setup(data: PipelineView) {
  vi.spyOn(api, "getProject").mockResolvedValue({ ...workspace(), project: { ...workspace().project, derived_from_project_id: "p0", derived_from_name: "Novela" } });
  vi.spyOn(api, "pipelineRuns").mockResolvedValue([]);
  return vi.spyOn(api, "pipeline").mockResolvedValue(data);
}

describe("rever a decisão sobre a imagem principal", () => {
  it("mostra a escolha atual, quem decidiu, as cenas e as decisões anteriores", async () => {
    setup(view());
    renderApp(<PipelinePage projectId={PROJECT} />);
    const card = await screen.findByTestId("appearance-decision");
    expect(card).toHaveTextContent("Luna (jabuticaba) — aparência “Menina”");
    expect(within(card).getByTestId("appearance-decision-current")).toHaveTextContent("Escolha atual: preparar a imagem certa");
    expect(within(card).getByTestId("appearance-decision-current")).toHaveTextContent("Claude Code — agente (ensaio técnico) (agente)");
    expect(within(card).getByTestId("appearance-decision-scenes")).toHaveTextContent("Cenas que usam esta aparência: 06");
    expect(card).toHaveTextContent("Decisões anteriores (1)");
  });

  it("antes de confirmar, mostra o efeito da nova escolha e o que fica desatualizado; grava pela decisão da aparência", async () => {
    const user = userEvent.setup();
    const load = setup(view());
    const decide = vi.spyOn(api, "decideAppearanceReference").mockResolvedValue({
      decision: "apoio", reference_ids: ["r1"], note: "Revisto", actor: "Coletex", actor_kind: "human", at: "2026-10-03T12:00:00Z",
    });
    renderApp(<PipelinePage projectId={PROJECT} />);
    const card = await screen.findByTestId("appearance-decision");
    await user.click(within(card).getByRole("button", { name: "Rever decisão" }));
    const form = within(card).getByTestId("appearance-decision-form");
    const confirm = within(form).getByRole("button", { name: "Confirmar a mudança" });
    expect(confirm).toBeDisabled();
    await user.click(within(form).getByRole("radio", { name: /Preparar a imagem certa/ }));
    expect(confirm).toBeDisabled(); // a escolha atual não é mudança
    expect(within(form).queryByTestId("appearance-decision-preview")).toBeNull();
    await user.click(within(form).getByRole("radio", { name: /Usar como apoio de identidade/ }));
    const preview = within(form).getByTestId("appearance-decision-preview");
    expect(preview).toHaveTextContent("O vídeo não espera.");
    expect(preview).toHaveTextContent("Cena 06: prompt revisão 5 — fica desatualizado");
    expect(preview).toHaveTextContent("Pacote de imagens 9a1b2c");
    await user.type(within(form).getByRole("textbox", { name: "Nota da nova decisão: Menina" }), "Revisto");
    await user.click(confirm);
    expect(decide).toHaveBeenCalledWith(PROJECT, { entity_id: "luna", variant_id: "menina", decision: "apoio", note: "Revisto" });
    await waitFor(() => expect(load.mock.calls.length).toBeGreaterThan(1)); // a Esteira recarrega com as dependências novas
  });

  it("pacote de imagens substituído e item desatualizado aparecem marcados", async () => {
    setup(view({
      appearance_decisions: [],
      image_packages: [
        { id: "n", code: "b2c3d4", created_at: "2026-10-03T12:00:00Z", actor: "a", items: [{ code: "R01", file_prefix: "AL-b2c3d4-R01", label: "Personagem: Luna (jabuticaba) — aparência “Menina”" }] },
        { id: "o", code: "f27150", created_at: "2026-10-03T07:50:00Z", actor: "a", superseded_by_code: "b2c3d4",
          items: [{ code: "R02", file_prefix: "AL-f27150-R02", label: "Personagem: Luna (jabuticaba) — aparência “Menina”", stale_reason: "o prompt de imagem mudou depois deste pacote" },
                  { code: "R01", file_prefix: "AL-f27150-R01", label: "Personagem: Alba (lichia)", replaced_by: "b2c3d4" }] },
      ],
    }));
    renderApp(<PipelinePage projectId={PROJECT} />);
    const packs = await screen.findAllByTestId("pipeline-image-package");
    expect(packs[0]).not.toHaveTextContent("substituído");
    expect(packs[1]).toHaveTextContent("substituído pelo pacote b2c3d4 — não use para gerar");
    expect(packs[1]).toHaveTextContent("desatualizado: o prompt de imagem mudou depois deste pacote");
    expect(packs[1]).toHaveTextContent("vai também no pacote b2c3d4");
  });
});
