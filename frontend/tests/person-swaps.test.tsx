import { screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { InfluencerPostView, MotionView } from "../src/api/types";
import { PersonSwaps } from "../src/pages/influencer/PersonSwaps";
import { renderApp } from "./render";

afterEach(() => vi.restoreAllMocks());
it("vídeo só pesquisa e corte menor que 4 s não são oferecidos no pedido avançado", async () => {
  vi.spyOn(api, "personSwaps").mockResolvedValue({
    config: { ceiling_cents: 1000, rate_480: "0.318", rate_720: "0.681", price_confirmed: false, flow_ceiling_credits: 60, flow_chunk_credits: 20, flow_price_confirmed: false },
    reserved_cents: 0, reserved_credits: 0, engines: [], requests: [],
  });
  const post = (id: string, motion_id: string) => ({ id, motion_id, route: "guided_motion", title: id } as InfluencerPostView);
  const motion = (id: string, rights: string, seconds: number) => ({ id, rights, trim_start_us: 0, trim_end_us: seconds * 1e6 } as MotionView);
  renderApp(<PersonSwaps projectId="project" posts={[post("pesquisa", "research"), post("curto", "short"), post("válido", "own"), post("terceiro", "third")]}
    motions={[motion("research", "research_only", 6), motion("short", "own", 3.9), motion("own", "own", 4), motion("third", "third_party", 6)]} influencers={[]} reloadPosts={async () => {}} />);
  const selector = await screen.findByRole("combobox", { name: "Post e vídeo do banco de movimentos" });
  expect(within(selector).queryByRole("option", { name: /pesquisa/ })).not.toBeInTheDocument();
  expect(within(selector).queryByRole("option", { name: /curto/ })).not.toBeInTheDocument();
  expect(within(selector).getByRole("option", { name: /válido/ })).toBeInTheDocument();
  expect(within(selector).getByRole("option", { name: "terceiro ·" })).toBeInTheDocument();
});
