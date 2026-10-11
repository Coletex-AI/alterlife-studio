// F2-20 (revisão Codex, P2): a conferência do final de um trecho vale só para a escolha atual — projeto, blocos, modo
// de áudio e silêncio. Enquanto a conferência nova não chega (ou falha), nada é marcado nem exportado com a velha; uma
// confirmação aberta para uma escolha não grava outra; nota e silêncio não passam de um trecho para outro.
// Base: revisao-f220-codex-2026-10-07/frontend/tests/conferencia-trecho.test.tsx (dois casos), mais modo, silêncio
// e resposta atrasada.
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { PreviewAudioMode, SegmentFinalCheck, SegmentFinalRequest, SpeechItem } from "../src/api/types";
import { SegmentFinalPanel } from "../src/pages/production/SegmentFinalPanel";
import { answerDialog, renderApp } from "./render";

const SHA = "a".repeat(64);
const CRUZA: SpeechItem = { id: "s9", number: 9, revision: 1, start_us: 2_000_000, end_us: 4_000_000, text: "Então era verdade.", text_sha256: "f".repeat(64) };

function checked(body: SegmentFinalRequest, extra: Partial<SegmentFinalCheck> = {}): SegmentFinalCheck {
  const id = body.block_ids[0]!;
  return {
    ok: true,
    block_ids: body.block_ids,
    block_positions: [id === "b1" ? 1 : 2],
    start_us: 0,
    end_us: 3_000_000,
    duration_us: 3_000_000,
    audio_start_us: 0,
    pre_roll_us: 0,
    recovery: null,
    recovered_speech: [],
    audio_mode: body.audio_mode,
    tail_silence_from_us: body.tail_silence_from_us ?? null,
    suggested_tail_silence_from_us: null,
    speech: { total: 0, approved: 0 },
    silenced_speech: [],
    crossing_start: [],
    crossing_end: [],
    blockers: [],
    codes: [],
    snapshot_sha256: SHA,
    timeline_sha256: SHA,
    final: null,
    mp4: null,
    ...extra,
  };
}

/** Os dois trechos têm fala atravessando o fim (sugestão 2 s); com o silêncio pedido, a conferência libera. */
function withCrossing(body: SegmentFinalRequest): SegmentFinalCheck {
  return body.tail_silence_from_us != null
    ? checked(body, { silenced_speech: [CRUZA] })
    : checked(body, { ok: false, suggested_tail_silence_from_us: 2_000_000, crossing_end: [CRUZA], blockers: ["A fala continua depois do fim."], codes: ["speech_cut_end"] });
}

function Harness() {
  const [id, setId] = useState("b1");
  const [mode, setMode] = useState<PreviewAudioMode>("original");
  const [locked, setLocked] = useState(false);
  return (
    <>
      <button onClick={() => setId("b2")}>Escolher bloco 02</button>
      <button onClick={() => setMode("adaptation")}>Modo adaptação</button>
      <button onClick={() => setLocked(true)}>Travar</button>
      <button onClick={() => setLocked(false)}>Destravar</button>
      <SegmentFinalPanel projectId="sintetico" blockIds={[id]} audioMode={mode} timelineSha256={SHA} outputsKey="" disabled={locked} onChanged={() => {}} />
    </>
  );
}

describe("Conferência de trecho acompanha a escolha atual", () => {
  it("troca de trecho bloqueia marcação até a conferência nova chegar", async () => {
    let release!: (v: SegmentFinalCheck) => void;
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => (b.block_ids[0] === "b1" ? checked(b) : new Promise((r) => (release = r))));
    const user = userEvent.setup();
    renderApp(<Harness />);
    expect(await screen.findByRole("button", { name: "Marcar trecho como final" })).toBeEnabled();
    await user.click(screen.getByRole("button", { name: "Escolher bloco 02" }));
    await waitFor(() => expect(release).toBeTypeOf("function"));
    expect(screen.queryByRole("button", { name: "Marcar trecho como final" })?.hasAttribute("disabled") ?? true).toBe(true);
  });

  it("troca de modo bloqueia marcação até a conferência nova chegar", async () => {
    let release!: (v: SegmentFinalCheck) => void;
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => (b.audio_mode === "original" ? checked(b) : new Promise((r) => (release = r))));
    const user = userEvent.setup();
    renderApp(<Harness />);
    expect(await screen.findByRole("button", { name: "Marcar trecho como final" })).toBeEnabled();
    await user.click(screen.getByRole("button", { name: "Modo adaptação" }));
    await waitFor(() => expect(release).toBeTypeOf("function"));
    expect(screen.queryByRole("button", { name: "Marcar trecho como final" })?.hasAttribute("disabled") ?? true).toBe(true);
  });

  it("troca de trecho durante confirmação não grava a seleção anterior", async () => {
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => checked(b));
    const finalize = vi.spyOn(api, "finalizeSegment").mockResolvedValue({} as never);
    const user = userEvent.setup();
    renderApp(<Harness />);
    await user.click(await screen.findByRole("button", { name: "Marcar trecho como final" }));
    await screen.findByRole("dialog");
    await user.click(screen.getByRole("button", { name: "Escolher bloco 02" }));
    await waitFor(() => expect(api.checkSegmentFinal).toHaveBeenLastCalledWith("sintetico", { block_ids: ["b2"], audio_mode: "original" }));
    await answerDialog(user, "Marcar trecho como final");
    expect(finalize).not.toHaveBeenCalled();
    expect(await screen.findByTestId("segment-final-action-error")).toHaveTextContent("mudou durante a confirmação");
  });

  it("desmarcar o silêncio durante a confirmação não grava o silêncio", async () => {
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => withCrossing(b));
    const finalize = vi.spyOn(api, "finalizeSegment").mockResolvedValue({} as never);
    const user = userEvent.setup();
    renderApp(<Harness />);
    const silence = await screen.findByRole("checkbox", { name: /Silenciar o áudio original/ });
    await user.click(silence);
    await user.type(await screen.findByRole("textbox", { name: /Motivo/ }), "fora deste trecho");
    await user.click(await screen.findByRole("button", { name: "Marcar trecho como final" }));
    await screen.findByRole("dialog");
    await user.click(screen.getByRole("checkbox", { name: /Silenciar o áudio original/ }));
    await answerDialog(user, "Marcar trecho como final");
    expect(finalize).not.toHaveBeenCalled();
  });

  it("resposta atrasada da escolha anterior não substitui a da escolha atual", async () => {
    let releaseOld!: (v: SegmentFinalCheck) => void;
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => (b.block_ids[0] === "b1" ? new Promise((r) => (releaseOld = r)) : checked(b)));
    const finalize = vi.spyOn(api, "finalizeSegment").mockResolvedValue({} as never);
    const user = userEvent.setup();
    renderApp(<Harness />);
    await waitFor(() => expect(releaseOld).toBeTypeOf("function"));
    await user.click(screen.getByRole("button", { name: "Escolher bloco 02" }));
    expect(await screen.findByText(/bloco 02 ·/)).toBeInTheDocument();
    releaseOld(checked({ block_ids: ["b1"], audio_mode: "original" }));
    await user.click(await screen.findByRole("button", { name: "Marcar trecho como final" }));
    await answerDialog(user, "Marcar trecho como final");
    await waitFor(() => expect(finalize).toHaveBeenCalledTimes(1));
    expect(finalize.mock.calls[0]![1].block_ids).toEqual(["b2"]);
    expect(screen.queryByText(/bloco 01 ·/)).toBeNull();
  });

  it("silêncio e motivo de um trecho não passam para outro", async () => {
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => withCrossing(b));
    const user = userEvent.setup();
    renderApp(<Harness />);
    await user.click(await screen.findByRole("checkbox", { name: /Silenciar o áudio original/ }));
    await user.type(await screen.findByRole("textbox", { name: /Motivo/ }), "motivo do bloco 01");
    await user.click(screen.getByRole("button", { name: "Escolher bloco 02" }));
    await waitFor(() => expect(api.checkSegmentFinal).toHaveBeenLastCalledWith("sintetico", { block_ids: ["b2"], audio_mode: "original" }));
    expect(await screen.findByRole("checkbox", { name: /Silenciar o áudio original/ })).not.toBeChecked();
    expect(screen.queryByRole("textbox", { name: /Motivo/ })).toBeNull();
  });

  it("conferência que falha não deixa marcar e oferece conferir de novo", async () => {
    const check = vi.spyOn(api, "checkSegmentFinal").mockRejectedValueOnce(new Error("rede caiu")).mockImplementation(async (_p, b) => checked(b));
    const user = userEvent.setup();
    renderApp(<Harness />);
    expect(await screen.findByTestId("segment-final-error")).toHaveTextContent("rede caiu");
    expect(screen.queryByRole("button", { name: "Marcar trecho como final" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Conferir de novo" }));
    expect(await screen.findByRole("button", { name: "Marcar trecho como final" })).toBeEnabled();
    expect(check).toHaveBeenCalledTimes(2);
  });

  // Revisão Codex F220C-P2-R1 (revisao-f220c-codex-2026-10-07/frontend/tests/trava-confirmacao-codex.test.tsx).
  it("trava que chegou com o diálogo aberto impede gravar", async () => {
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => checked(b));
    const finalize = vi.spyOn(api, "finalizeSegment").mockResolvedValue({} as never);
    const user = userEvent.setup();
    renderApp(<Harness />);
    const button = await screen.findByRole("button", { name: "Marcar trecho como final" });
    await waitFor(() => expect(button).toBeEnabled());
    await user.click(button);
    await screen.findByRole("dialog");
    await user.click(screen.getByRole("button", { name: "Travar" }));
    expect(button).toBeDisabled();
    await answerDialog(user, "Marcar trecho como final");
    expect(finalize).not.toHaveBeenCalled();
    expect(await screen.findByTestId("segment-final-action-error")).toHaveTextContent("outra ação em andamento");
  });

  it("trava que passou antes de confirmar não impede a escolha confirmada", async () => {
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, b) => checked(b));
    const finalize = vi.spyOn(api, "finalizeSegment").mockResolvedValue({} as never);
    const user = userEvent.setup();
    renderApp(<Harness />);
    const button = await screen.findByRole("button", { name: "Marcar trecho como final" });
    await waitFor(() => expect(button).toBeEnabled());
    await user.click(button);
    await screen.findByRole("dialog");
    await user.click(screen.getByRole("button", { name: "Travar" }));
    await user.click(screen.getByRole("button", { name: "Destravar" }));
    await answerDialog(user, "Marcar trecho como final");
    await waitFor(() => expect(finalize).toHaveBeenCalledTimes(1));
    expect(finalize.mock.calls[0]![1]).toMatchObject({ block_ids: ["b1"], audio_mode: "original", expected_timeline_sha256: SHA });
  });
});
