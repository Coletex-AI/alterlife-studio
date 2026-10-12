import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { PendingDecisions, PendingItem } from "../src/api/caixa";
import { api } from "../src/api/client";
import type { DecisionResult } from "../src/api/types";
import { InboxPage } from "../src/pages/inbox/InboxPage";
import { answerDialog, renderApp } from "./render";

const observed = new Map<Element, IntersectionObserverCallback>();
beforeEach(() => {
  vi.stubGlobal("IntersectionObserver", class {
    constructor(private callback: IntersectionObserverCallback) {}
    observe(element: Element) { observed.set(element, this.callback); }
    disconnect() { for (const [element, callback] of observed) if (callback === this.callback) observed.delete(element); }
  });
});
afterEach(() => { vi.unstubAllGlobals(); observed.clear(); });
const reference = (id: string, revision = 1): PendingItem => ({
  key: `ref:${id}`, source: "biblioteca", title: `Imagem de Jonny ${id}`, detail: id, project_id: "p", project_name: "Projeto",
  episode: null, since: null, requested_by: null, decider: "pessoa", decider_label: "Pessoa", open: "biblioteca", open_label: "Biblioteca",
  count: null, entity_id: "jonny", entity_name: "Jonny", thumbnail_asset_id: id,
  action: { kind: "biblioteca", subject_type: "library_reference", subject_id: id, revision }, waits_for: [], blockers: [],
});
const box = (items: PendingItem[]): PendingDecisions => ({ today: "2026-10-12", total: items.length, by_decider: { pessoa: items.length }, items, notes: [], decided_today: [] });
function present(card: HTMLElement, loaded = true, ratio = 1) {
  if (loaded) for (const img of card.querySelectorAll("img")) {
    Object.defineProperties(img, { complete: { configurable: true, value: true }, naturalWidth: { configurable: true, value: 200 } });
    fireEvent.load(img);
  }
  act(() => { observed.get(card)?.([{ target: card, isIntersecting: true, intersectionRatio: ratio, boundingClientRect: card.getBoundingClientRect(), intersectionRect: card.getBoundingClientRect(), rootBounds: null, time: 0 }], {} as IntersectionObserver); });
}

it("não libera lote para imagem não carregada nem item nunca apresentado", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(box([reference("frente"), reference("costas")]));
  renderApp(<InboxPage />);
  const cards = await screen.findAllByTestId("inbox-item");
  const checkbox = screen.getByRole("checkbox", { name: /Conferi/ });
  const approve = screen.getByRole("button", { name: "Aprovar as 2" });
  present(cards[0]!);
  expect(checkbox).toBeDisabled();
  present(cards[1]!, false);
  expect(checkbox).toBeDisabled();
  present(cards[1]!, false, 0.1);
  present(cards[1]!, true, 0.1);
  expect(checkbox).toBeDisabled();
  present(cards[1]!);
  expect(checkbox).toBeEnabled();
  expect(approve).toBeDisabled();
  await userEvent.click(checkbox);
  expect(approve).toBeEnabled();
});

it("aprova snapshot conferido, mostra motivo por falha e não inclui item recebido durante lote", async () => {
  const refs = [reference("frente"), reference("perfil"), reference("costas")];
  let current = box(refs);
  vi.spyOn(api, "pendingDecisions").mockImplementation(async () => current);
  vi.spyOn(api, "decide").mockImplementation(async body => {
    if (body.subject_id === "perfil") throw new Error("A imagem está na revisão 2.");
    current = box([...current.items.filter(item => item.action?.subject_id !== body.subject_id), ...(body.subject_id === "frente" ? [reference("close-novo")] : [])]);
    return {} as DecisionResult;
  });
  renderApp(<InboxPage />);
  const cards = await screen.findAllByTestId("inbox-item");
  cards.forEach(card => present(card));
  await userEvent.click(screen.getByRole("checkbox", { name: /Conferi/ }));
  await userEvent.click(screen.getByRole("button", { name: "Aprovar as 3" }));
  await waitFor(() => expect(screen.getAllByTestId("inbox-item").map(card => card.querySelector("strong")?.textContent)).toEqual(["Imagem de Jonny perfil", "Imagem de Jonny close-novo"]));
  expect(within(screen.getAllByTestId("inbox-item")[0]!).getByRole("alert")).toHaveTextContent("A imagem está na revisão 2.");
  expect(within(screen.getAllByTestId("inbox-item")[1]!).queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Aprovar as 2" })).toBeDisabled();
});

it("atualização com nova revisão invalida a confirmação humana anterior", async () => {
  let current = box([reference("frente"), reference("costas")]);
  vi.spyOn(api, "pendingDecisions").mockImplementation(async () => current);
  renderApp(<InboxPage />);
  (await screen.findAllByTestId("inbox-item")).forEach(card => present(card));
  await userEvent.click(screen.getByRole("checkbox", { name: /Conferi/ }));
  current = box([reference("frente", 2), reference("costas")]);
  await userEvent.click(screen.getByRole("button", { name: "Atualizar" }));
  await waitFor(() => expect(screen.getByRole("checkbox", { name: /Conferi/ })).toBeDisabled());
  screen.getAllByTestId("inbox-item").forEach(card => present(card));
  expect(screen.getByRole("checkbox", { name: /Conferi/ })).not.toBeChecked();
  expect(screen.getByRole("button", { name: "Aprovar as 2" })).toBeDisabled();
});

it("atalhos A/R atuam no item focado, R pede confirmação e não dispara dentro de formulário", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(box([reference("frente"), reference("costas")]));
  const decide = vi.spyOn(api, "decide").mockResolvedValue({} as DecisionResult);
  renderApp(<InboxPage />);
  const cards = await screen.findAllByTestId("inbox-item");
  const user = userEvent.setup();
  cards[0]!.focus();
  await user.keyboard("r");
  expect(screen.getByRole("dialog")).toBeVisible();
  await answerDialog(user, "Cancelar");
  expect(decide).not.toHaveBeenCalled();
  cards[1]!.focus();
  await user.keyboard("a");
  await waitFor(() => expect(decide).toHaveBeenCalledWith(expect.objectContaining({ subject_id: "costas", decision: "approved" })));
  const input = screen.getByRole("checkbox", { name: /Conferi/ });
  fireEvent.keyDown(input, { key: "a" });
  expect(decide).toHaveBeenCalledTimes(1);
});
