// T67: Arquivados lista tudo o que a pessoa arquivou, por tipo, e Restaurar devolve; o botão Arquivar pergunta antes,
// mostra o motivo quando o servidor recusa (item em andamento) e está em Mais.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api, ApiError, type ArchivedItem } from "../src/api/client";
import { ArchiveButton } from "../src/components/ArchiveButton";
import { parseHash, paths } from "../src/navigation";
import { ArchivedPage } from "../src/pages/ArchivedPage";
import { answerDialog, renderApp, toastText } from "./render";

const item = (kind: ArchivedItem["kind"], kind_label: string, item_id: string, label: string): ArchivedItem => ({
  kind, kind_label, item_id, project_id: null, label, state: "archived", archived_by: "Coletex", archived_at: "2026-10-13T12:00:00Z",
});

beforeEach(() => {
  vi.spyOn(api, "pendingDecisions").mockRejectedValue(new Error("sem caixa no teste"));
});

it("rota própria em Mais", () => {
  expect(paths.archived).toBe("#/arquivados");
  expect(parseHash(paths.archived)).toEqual({ page: "archived" });
});

it("agrupa por tipo e Restaurar devolve e some da lista", async () => {
  const voz = item("voz", "Voz", "v1", "Narradora calma");
  const juca = item("influencer", "Influencer", "e1", "Juca");
  const list = vi.spyOn(api, "archived").mockResolvedValue([voz, juca]);
  const restore = vi.spyOn(api, "restoreItem").mockResolvedValue({ ...juca, state: "restored" });
  renderApp(<ArchivedPage />);
  const group = await screen.findByRole("region", { name: "Influencer" });
  expect(within(group).getByText("Juca")).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Voz" })).toHaveTextContent("Narradora calma");
  list.mockResolvedValue([voz]);
  await userEvent.setup().click(within(group).getByRole("button", { name: "Restaurar Juca" }));
  expect(restore).toHaveBeenCalledWith("influencer", "e1");
  await waitFor(() => expect(screen.queryByRole("region", { name: "Influencer" })).not.toBeInTheDocument());
  expect(toastText()).toContain("“Juca” voltou para a lista de influencer.");
});

it("vazio explica onde fica o Arquivar", async () => {
  vi.spyOn(api, "archived").mockResolvedValue([]);
  renderApp(<ArchivedPage />);
  expect(await screen.findByText("Nada arquivado.")).toBeInTheDocument();
  expect(screen.getByText(/use “Arquivar” no próprio item/)).toBeInTheDocument();
});

it("Cancelar não arquiva; recusa do servidor aparece e não recarrega", async () => {
  const archive = vi.spyOn(api, "archiveItem").mockRejectedValue(
    new ApiError(422, "archive_blocked", "A voz Narradora está escolhida para Dona Voz. Troque a voz antes."),
  );
  const done = vi.fn();
  renderApp(<ArchiveButton kind="voz" itemId="v1" name="Narradora" onArchived={done} />);
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "Arquivar Narradora" }));
  expect(screen.getByRole("dialog")).toHaveTextContent("Arquivar a voz “Narradora”?");
  await answerDialog(user, "Cancelar");
  expect(archive).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "Arquivar Narradora" }));
  await answerDialog(user, "Arquivar");
  await waitFor(() => expect(toastText()).toContain("Troque a voz antes."));
  expect(done).not.toHaveBeenCalled();
});
