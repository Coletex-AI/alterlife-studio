import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError, type EpisodeView } from "../src/api/client";
import { EpisodeSection } from "../src/pages/production/EpisodeSection";
import { renderApp } from "./render";

const STATE: EpisodeView = {
  revision: 8, stage: "identidade", completed: ["roteiro", "objetos", "quadros", "identidade"],
  status: "espera",
  waiting: { code: "aprovacao_pendente", message: "Aprovação dos quadros A: confira o estado inicial.", gate: "quadros" },
  config: { ceiling: 200, flow_project: "simulado", model: "video-omni", allow_copy: true, required_lines: [] },
  credits: { spent: 192, read: 12 }, steps: [{ key: "quadros", status: "feito" }, { key: "identidade", status: "espera" }, { key: "videos", status: "espera" }],
  scenes: { C09: { warnings: ["Estado inicial, não o final."] } },
  redos: [{ scene: "C09", kind: "quadro", reason: "ouro antes da ação", culprit: "ouro reluzente", prompt_patch: "barra ainda preta" }],
};

describe("esteira do episódio", () => {
  it("não permite decisão sem nota; recusa de identidade continua visível sem avançar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getEpisode").mockResolvedValue(STATE);
    vi.spyOn(api, "decideEpisode").mockRejectedValue(new ApiError(422, "identity_check_required", "Falta identidade do Limão."));
    renderApp(<EpisodeSection projectId="ep" />);
    const button = await screen.findByRole("button", { name: "Confirmar aprovação dos quadros A" });
    expect(button).toBeDisabled();
    await user.type(screen.getByLabelText("Nota da decisão da esteira"), "Comparei os quadros");
    await user.click(button);
    expect(await screen.findByRole("alert")).toHaveTextContent("Falta identidade do Limão.");
    expect(screen.getByRole("button", { name: "Confirmar aprovação dos quadros A" })).toBeInTheDocument();
  });

  it("teto abaixo do gasto possível não pode ser registrado, inclusive ao trocar a conta", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getEpisode").mockResolvedValue(STATE);
    renderApp(<EpisodeSection projectId="ep" />);
    expect(await screen.findByText(/192 \/ 200/)).toBeInTheDocument();
    await user.click(screen.getByText("Teto e conta/projeto do Flow"));
    const ceiling = screen.getByLabelText("Teto de créditos do episódio");
    await user.clear(ceiling);
    await user.type(ceiling, "180");
    expect(screen.getByRole("button", { name: "Registrar teto no projeto" })).toBeDisabled();
    await user.click(screen.getByText("Revisão e refações (1)"));
    expect(screen.getByText(/Frase culpada: ouro reluzente/)).toBeInTheDocument();
  });

  it("conflito de revisão exige reler; não reaplica uma decisão no estado novo", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getEpisode").mockResolvedValueOnce(STATE).mockResolvedValue({ ...STATE, revision: 9, waiting: { code: "leitura_divergente", message: "A conta mudou: releia o Flow." } });
    const decide = vi.spyOn(api, "decideEpisode").mockRejectedValue(new ApiError(409, "revision_conflict", "A esteira mudou."));
    renderApp(<EpisodeSection projectId="ep" />);
    await screen.findByRole("button", { name: "Confirmar aprovação dos quadros A" });
    await user.type(screen.getByLabelText("Nota da decisão da esteira"), "Conferido");
    await user.click(screen.getByRole("button", { name: "Confirmar aprovação dos quadros A" }));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Confirmar aprovação dos quadros A" })).not.toBeInTheDocument());
    expect(screen.getByText("A conta mudou: releia o Flow.")).toBeInTheDocument();
    expect(decide).toHaveBeenCalledTimes(1);
  });
  it("emendas precisam de confirmação explícita mesmo com nota registrada", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getEpisode").mockResolvedValue({ ...STATE, waiting: { code: "aprovacao_pendente", message: "Confira os vídeos", gate: "videos", junctions: [{ key: "C01>C02", message: "C01 passa a C02" }] } });
    renderApp(<EpisodeSection projectId="ep" />);
    const button = await screen.findByRole("button", { name: "Confirmar aprovação dos vídeos" });
    await user.type(screen.getByLabelText("Nota da decisão da esteira"), "Ouvi e conferi");
    expect(button).toBeDisabled();
    await user.click(screen.getByRole("checkbox", { name: /Conferi as emendas/ }));
    expect(button).toBeEnabled();
  });
});
