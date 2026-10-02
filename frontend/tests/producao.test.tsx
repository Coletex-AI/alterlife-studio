// Etapa 5 (Flow assistido): a página não gera nada; resultados voltam para a pessoa escolher, e trocar o aprovado pede
// confirmação (o anterior fica como substituído, não some).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type { FlowExport, GenerationResult } from "../src/api/types";
import { ProductionPage } from "../src/pages/production/ProductionPage";
import { block, workspace } from "./fixtures";
import { PROJECT } from "./fixtures3";
import { answerDialog, renderStudio } from "./render";

const BLOCK = block(1, 0, 5);

const EXPORT: FlowExport = {
  id: "e1",
  project_id: PROJECT,
  code: "3f9a2c",
  media_kind: "video",
  created_at: "2026-10-02T12:00:00Z",
  actor: "Coletex",
  items: [
    {
      code: "B01",
      file_prefix: "AL-3f9a2c-B01",
      block_id: BLOCK.id,
      block_position: 1,
      block_revision: 1,
      block_title: "Abertura",
      prompt_id: "p1",
      prompt_revision: 2,
      planned_duration_us: 5_000_000,
      text: "Plano médio.",
      reference_versions: [],
      composition_frame: null,
    },
  ],
  skipped: [{ block_id: "b2", block_position: 2, block_title: "Meio", reason: "prompt ainda não aprovado" }],
  package_sha256: "ab".repeat(32),
  note: "Pacote para gerar fora do estúdio: nada foi gerado e nenhum crédito foi gasto.",
};

function result(extra: Partial<GenerationResult> = {}): GenerationResult {
  return {
    id: "r1",
    project_id: PROJECT,
    media_kind: "video",
    original_name: "AL-3f9a2c-B01_a.mp4",
    mime_type: "video/mp4",
    sha256: "cd".repeat(32),
    size_bytes: 1000,
    duration_us: 4_000_000,
    width: 720,
    height: 1280,
    has_audio: true,
    media_check: "ok",
    media_problem: null,
    export_id: "e1",
    export_code: "3f9a2c",
    item_code: "B01",
    block_id: BLOCK.id,
    block_position: 1,
    prompt_id: "p1",
    prompt_revision: 2,
    planned_duration_us: 5_000_000,
    duration_delta_us: -1_000_000,
    association: "matched",
    association_note: null,
    status: "needs_review",
    status_label: "a revisar",
    stale: false,
    stale_reason: null,
    competing: 1,
    revision: 1,
    decided_by: null,
    decided_at: null,
    decision_note: null,
    created_at: "2026-10-02T12:00:00Z",
    ...extra,
  };
}

describe("página Produção", () => {
  it("mostra o pacote, avisa vídeo mais curto e pede confirmação para trocar o aprovado", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    const approved = result({ id: "r0", original_name: "AL-3f9a2c-B01_ok.mp4", status: "approved", status_label: "aprovado", duration_delta_us: 0 });
    vi.spyOn(api, "listResults").mockResolvedValue([approved, result()]);
    const decide = vi
      .spyOn(api, "decideResult")
      .mockRejectedValueOnce(new ApiError(422, "already_approved", "Já há um aprovado."))
      .mockResolvedValueOnce(result({ status: "approved", status_label: "aprovado", revision: 2 }));
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);

    expect(await screen.findByRole("heading", { name: "Produção", level: 1 })).toBeInTheDocument();
    expect(screen.getByText(/não gera nada, não abre o Flow e não gasta créditos/)).toBeInTheDocument();
    expect(await screen.findByTestId("flow-export")).toHaveTextContent("AL-3f9a2c-B01");
    const cards = await screen.findAllByTestId("result-card");
    expect(cards).toHaveLength(2);
    const pending = cards.find((c) => c.textContent?.includes("_a.mp4"))!;
    expect(pending).toHaveTextContent("Mais curto que o planejado em");
    expect(pending).toHaveTextContent("tem áudio (fica mudo na montagem)");

    await user.click(within(pending).getByRole("button", { name: "Aprovar" }));
    await answerDialog(user, "Trocar");
    await waitFor(() => expect(decide).toHaveBeenCalledTimes(2));
    expect(decide).toHaveBeenNthCalledWith(1, "r1", 1, "approved");
    expect(decide).toHaveBeenNthCalledWith(2, "r1", 1, "approved", { replace: true });
  });

  it("arquivo inválido mostra o motivo e não deixa aprovar", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    vi.spyOn(api, "listResults").mockResolvedValue([
      result({ media_check: "invalid", media_problem: "Não é um vídeo que o FFmpeg reconheça. Substitua o arquivo: este não pode ser aprovado.", duration_us: null, duration_delta_us: null }),
    ]);
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const card = await screen.findByTestId("result-card");
    expect(within(card).getByTestId("result-invalid")).toHaveTextContent("Substitua o arquivo");
    expect(within(card).getByRole("button", { name: "Aprovar" })).toBeDisabled();
    expect(within(card).getByRole("button", { name: "Rejeitar" })).toBeEnabled();
  });
});
