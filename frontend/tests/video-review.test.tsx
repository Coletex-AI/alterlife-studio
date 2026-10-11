import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { VideoReview } from "../src/api/agentRequests";
import { VideoReviewPanel } from "../src/pages/production/VideoReviewPanel";

function review(findings: NonNullable<VideoReview["findings"]>, current = true): VideoReview {
  return { proposal_id: "1", result_id: "r1", source: "scene", current,
    actor: "Agente", created_at: "2026-10-11T12:00:00Z", request_id: "p1",
    findings, limitations: ["Sem transcrição; boca/fala não avaliável."],
    frames_viewed: [{ evidence_id: "q1", time_us: 400_000, frame_sha256: "b".repeat(64) }],
    result_revision: 1, result_sha256: "a".repeat(64), rationale: "Parecer." };
}
function show(opinion: VideoReview) {
  vi.spyOn(api, "agentRequests").mockResolvedValue([]);
  vi.spyOn(api, "videoReviews").mockResolvedValue([opinion]);
  return render(<VideoReviewPanel targetId="r1" />);
}
const finding = { frame_id: "q1", time_us: 400_000, category: "continuidade", confidence: 0.9, observation: "Os óculos voltam ao rosto." };

describe("Parecer de vídeo", () => {
  it("inclui o limite de alta confiança e não mostra suspeitas abaixo dele", async () => {
    show(review([finding, { ...finding, confidence: 0.899, observation: "Cor incerta sob luz quente." }]));
    expect(await screen.findByText(finding.observation, { exact: false })).toBeVisible();
    expect(screen.queryByText("Cor incerta sob luz quente.", { exact: false })).not.toBeInTheDocument();
    expect(screen.queryByText("Não vi problema nos quadros avaliados.")).not.toBeInTheDocument();
    expect(screen.getByRole("img")).toHaveAttribute("src", expect.stringContaining("time_us=400000"));
  });
  it("filtrar todos os apontamentos não afirma ausência de problemas", async () => {
    show(review([{ ...finding, confidence: 0.89 }]));
    expect(await screen.findByText("Nenhum apontamento de alta confiança. Isso não significa ausência de problemas.")).toBeVisible();
    expect(screen.queryByText("Não vi problema nos quadros avaliados.")).not.toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
  it("lista realmente vazia mantém os limites da observação", async () => {
    show(review([]));
    expect(await screen.findByText("Não vi problema nos quadros avaliados.")).toBeVisible();
    expect(screen.getByText("Sem transcrição; boca/fala não avaliável.")).toBeVisible();
  });
  it("parecer antigo não oferece quadro extraído do vídeo atual", async () => {
    show(review([finding], false));
    expect(await screen.findByText("Parecer de outra revisão/arquivo; não corresponde ao vídeo atual.")).toBeVisible();
    expect(screen.getByText(finding.observation, { exact: false })).toBeVisible();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });
  it("trocar o MP4 não atribui o parecer anterior ao novo alvo enquanto carrega", async () => {
    const view = show(review([finding]));
    await screen.findByText(finding.observation, { exact: false });
    vi.spyOn(api, "videoReviews").mockResolvedValue([]);
    view.rerender(<VideoReviewPanel targetId="r2" />);
    expect(screen.queryByText(finding.observation, { exact: false })).not.toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});
