// T38: caixa “Para aprovar”: cada item abre a tela que já decide, e o filtro separa quem decide.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { PendingDecisions, PendingItem } from "../src/api/caixa";
import { api } from "../src/api/client";
import { parseHash } from "../src/navigation";
import { InboxPage } from "../src/pages/inbox/InboxPage";
import { renderApp } from "./render";

const P = "11111111-1111-1111-1111-111111111111";
const item = (patch: Partial<PendingItem>): PendingItem => ({
  key: "k", source: "esteira", title: "t", detail: null, project_id: P, project_name: "Herança 7", episode: null,
  since: "2026-10-09T12:00:00Z", requested_by: null, decider: "pessoa", decider_label: "Pessoa (Coletex)",
  open: "esteira", open_label: "Esteira do episódio", count: null, ...patch,
});
const box: PendingDecisions = {
  today: "2026-10-09", total: 4, by_decider: { revisor: 1, pessoa: 2, pessoa_ou_agente: 1 }, notes: [],
  items: [
    item({ key: "a", title: "Esteira: Aprovação dos quadros A", decider: "revisor", decider_label: "Revisor (Claude ou Coletex)", requested_by: "Esteira (GeminiOMP)" }),
    item({ key: "b", source: "agenda", title: "Vaga de amanhã, 10/10 às 11:00, ainda não agendada", open: "publicacao", open_label: "Publicação do projeto", episode: "Ep. 7 · A Herança" }),
    item({ key: "c", source: "trocar_pessoa", title: "Trocar a pessoa: executar o simulado (sem custo)", decider: "pessoa_ou_agente", decider_label: "Pessoa ou agente (simulado, sem custo)", open: "influencer", open_label: "Influencer · Trocar a pessoa" }),
    item({ key: "d", source: "laboratorio", title: "41 fichas do Laboratório propostas, não revisadas", project_id: null, project_name: null, open: "laboratorio", open_label: "Laboratório · Acervo", count: 41 }),
  ],
};
afterEach(() => vi.restoreAllMocks());

it("cada item abre a tela da decisão e o filtro separa quem decide", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(box);
  renderApp(<InboxPage />);
  const user = userEvent.setup();
  const rows = await screen.findAllByTestId("inbox-item");
  const hrefs = rows.map((row) => within(row).getByRole("link", { name: /Abrir/ }).getAttribute("href"));
  expect(hrefs).toEqual([`#/projeto/${P}/esteira`, `#/projeto/${P}/publicacao`, `#/projeto/${P}/influencer`, "#/laboratorio?aba=acervo"]);
  expect(rows[1]).toHaveTextContent("Ep. 7 · A Herança");
  expect(rows[0]).toHaveTextContent("Revisor (Claude ou Coletex)");

  await user.click(screen.getByRole("button", { name: /Pessoa 2/ }));
  expect(screen.getAllByTestId("inbox-item")).toHaveLength(2);
  expect(screen.queryByText("Esteira: Aprovação dos quadros A")).not.toBeInTheDocument();
  expect(screen.queryByText(/executar o simulado/)).not.toBeInTheDocument();
});

it("caixa vazia diz que nada espera decisão; a rota tem endereço próprio", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue({ ...box, total: 0, by_decider: {}, items: [] });
  renderApp(<InboxPage />);
  expect(await screen.findByText("Nada esperando decisão")).toBeInTheDocument();
  expect(parseHash("#/para-aprovar")).toEqual({ page: "inbox" });
});
