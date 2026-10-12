import { act, render, renderHook, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { App } from "../src/App";
import { api } from "../src/api/client";
import type { PendingDecisions } from "../src/api/caixa";
import { announcePendingCounts, usePendingCounts } from "../src/lib/pendingCount";

const P = "11111111-1111-4111-8111-111111111111";
const E = "22222222-2222-4222-8222-222222222222";
const snapshot = (total: number, pessoa?: number): PendingDecisions => ({
  today: "2026-10-12", total, by_decider: { pessoa, revisor: 2, pessoa_ou_agente: 1 }, items: [], notes: [], decided_today: [],
});

it.each([
  [`#/projeto/${P}/influencer/${E}`, "Influencers"],
  [`#/projeto/${P}/biblioteca/${E}?passo=imagens`, "Biblioteca"],
  [`#/projeto/${P}/publicacao`, "Publicação"],
  [`#/projeto/${P}/roteiro`, "Séries"],
])("a rota %s marca apenas sua área principal", async (hash, area) => {
  window.location.hash = hash;
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(snapshot(3, 0));
  vi.spyOn(api, "bridgeStatus").mockResolvedValue({ links: [], requests: [], available: true, flow_open: false });
  vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
  render(<App />);
  const nav = screen.getByRole("navigation", { name: "Principal" });
  expect(nav.querySelectorAll(':scope > a[aria-current="page"]')).toHaveLength(1);
  expect(within(nav).getByRole("link", { name: area })).toHaveAttribute("aria-current", "page");
  await waitFor(() => expect(within(nav).getByRole("link", { name: /Para aprovar/ }).querySelector("strong")).toHaveTextContent("0 suas"));
});

it("anúncio de decisão vence resposta atrasada; falha preserva ambos os números; pessoa ausente vale zero", async () => {
  const { promise, resolve: finish } = Promise.withResolvers<PendingDecisions>();
  const read = vi.spyOn(api, "pendingDecisions").mockReturnValueOnce(promise);
  const { result, rerender } = renderHook(({ route }) => usePendingCounts(route), { initialProps: { route: "series" } });
  expect(result.current).toBeNull();
  act(() => announcePendingCounts(snapshot(7, 4)));
  await act(async () => finish(snapshot(10, 8)));
  expect(result.current).toEqual({ person: 4, total: 7 });
  read.mockRejectedValueOnce(new Error("offline"));
  await act(async () => rerender({ route: "influencers" }));
  expect(result.current).toEqual({ person: 4, total: 7 });
  read.mockResolvedValueOnce(snapshot(3));
  rerender({ route: "biblioteca" });
  await waitFor(() => expect(result.current).toEqual({ person: 0, total: 3 }));
  act(() => announcePendingCounts(snapshot(0)));
  expect(result.current).toEqual({ person: 0, total: 0 });
});
