// T40-R1: vídeo de movimento por link (o vTower baixa no servidor) e corte 9:16 centrado para vídeo que não é vertical.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { MotionView } from "../src/api/types";
import { MotionBank } from "../src/pages/influencer/MotionBank";
import { renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const motion = (extra: Partial<MotionView> = {}): MotionView => ({
  id: "m-1", project_id: P, title: "Dança larga", kind: "danca", kind_label: "dança", original_name: "d.mp4",
  original_sha256: "f".repeat(64), original_bytes: 10, duration_us: 6_000_000, width: 1920, height: 1080, fps: "30",
  has_audio: true, origin: "Link: https://www.youtube.com/watch?v=x", performer: "Canal", rights: "third_party",
  rights_label: "referência de terceiro", rights_note: "", keep_audio: false, trim_start_us: 0, trim_end_us: 6_000_000,
  checks: { full_body: null, single_person: null, no_cuts: null }, notes: "", derived: null,
  compat: { trim_duration_us: 6_000_000, duration_ok: true, aspect_label: "16:9", aspect_ok: false, blockers: ["O vídeo é 16:9: precisa ser vertical 9:16."], warnings: [], usable: false },
  revision: 1, created_at: "2026-10-10T10:00:00Z", updated_at: "2026-10-10T10:00:00Z", ...extra,
}); // prettier-ignore

beforeEach(() => vi.restoreAllMocks());

it("colar link: só liga com o link, manda o link e o tipo e recarrega o banco; erro do vTower aparece", async () => {
  const reload = vi.fn(async () => {});
  const imported = vi.spyOn(api, "importInfluencerMotionLink")
    .mockRejectedValueOnce(new Error("A plataforma pediu login mesmo com os cookies do vTower"))
    .mockResolvedValueOnce(motion({ title: "Dança viral" }));
  renderApp(<MotionBank projectId={P} motions={[]} reload={reload} />);
  const user = userEvent.setup();
  const go = screen.getByTestId("motion-link-go");
  expect(go).toBeDisabled();
  expect(screen.getByText(/Cole o link para liberar o botão/)).toBeInTheDocument();
  await user.type(screen.getByTestId("motion-link-url"), " https://www.tiktok.com/@a/video/1 ");
  await user.click(go);
  expect(await screen.findByRole("alert")).toHaveTextContent("cookies do vTower");
  expect(reload).not.toHaveBeenCalled();
  await user.click(go);
  await waitFor(() => expect(reload).toHaveBeenCalledTimes(1));
  expect(imported).toHaveBeenLastCalledWith(P, { url: "https://www.tiktok.com/@a/video/1", title: "", kind: "danca" });
});

it("vídeo deitado oferece o corte 9:16 pelo centro (cópia nova); vertical não oferece", async () => {
  const reload = vi.fn(async () => {});
  const crop = vi.spyOn(api, "cropInfluencerMotionVertical").mockResolvedValue(motion({ id: "m-2", title: "Dança larga (9:16)" }));
  renderApp(<MotionBank projectId={P} motions={[motion(), motion({ id: "m-3", width: 1080, height: 1920, compat: { ...motion().compat, aspect_ok: true, aspect_label: "9:16" } })]} reload={reload} />);
  const user = userEvent.setup();
  const wide = screen.getByTestId("motion-m-1");
  expect(within(wide).getByText(/o corte cria uma cópia vertical; o original fica/)).toBeInTheDocument();
  expect(within(screen.getByTestId("motion-m-3")).queryByRole("button", { name: /Cortar em 9:16/ })).not.toBeInTheDocument();
  await user.click(within(wide).getByRole("button", { name: "Cortar em 9:16 (centro)" }));
  await waitFor(() => expect(reload).toHaveBeenCalled());
  expect(crop).toHaveBeenCalledWith("m-1");
});
