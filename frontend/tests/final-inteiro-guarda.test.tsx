// C12-R1 (revisão Codex de fe11455): guarda da confirmação do final do projeto inteiro (AssemblySection). Com o diálogo
// “Marcar como final” aberto, trocar o projeto ou a linha do tempo, chegar um bloqueio, ou mudar as emendas confirmadas
// não pode enviar `finalizeAssembly` com o que foi visto antes; a confirmação atual faz uma única chamada. Falha
// herdada de cbfb790 (não do fe11455); o painel do trecho (F2-20) já tem a guarda aceita e não é tocado aqui.
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssemblyOutput, TimelineClip, TimelineView } from "../src/api/types";
import type { Resource } from "../src/lib/useResource";
import { AssemblySection } from "../src/pages/production/AssemblySection";
import { PROJECT } from "./fixtures3";
import { renderStudio } from "./render";

const SHA = "a".repeat(64);
const OUTRO_SHA = "9".repeat(64);
const OUTRO_PROJETO = "projeto-b";

function clip(extra: Partial<TimelineClip> = {}): TimelineClip {
  return {
    block_id: "b1",
    block_position: 1,
    block_revision: 1,
    block_title: "Cena 1",
    timeline_start_us: 0,
    timeline_end_us: 6_000_000,
    status: "ready",
    status_label: "pronto",
    result_id: "r1",
    result_name: "cena-1.mp4",
    result_sha256: "d".repeat(64),
    media_kind: "video",
    clip_duration_us: 6_016_000,
    source_in_us: 0,
    source_out_us: 6_000_000,
    fill_us: 0,
    trimmed_us: 0,
    has_generated_audio: true,
    audio_policy: "preserve",
    audio_policy_label: "áudio aprovado do próprio clipe",
    audio_policy_is_default: true,
    speech_segment_ids: [],
    sound_status: "som_ate",
    sound_label: "som detectado até 4,8 s (energia; não reconhece fala)",
    sound_end_us: 4_800_000,
    fill_mode: null,
    review_mode: "concluido",
    decisions: [],
    planned_start_us: 0,
    planned_duration_us: 6_000_000,
    montage_duration_us: 6_000_000,
    gain_db: 0,
    gain_applied: false,
    edit: null,
    edits: [],
    edit_limits: { frame_rate: 30, max_out_us: 6_000_000, default_out_us: 6_000_000, min_frames: 15, gain_min_db: -24, gain_max_db: 12 },
    ...extra,
  };
}

function timeline(extra: Partial<TimelineView> = {}): TimelineView {
  return {
    project_id: PROJECT, duration_us: 6_000_000, planned_duration_us: 6_000_000,
    audio_source: { kind: "generated", label: "Áudio dos vídeos gerados (obra autoral, sem vídeo original)", duration_us: 6_000_000, has_audio: null, policy: "x" },
    clips: [clip()], issues: [], complete: true, label: "completa", speech: { total: 0, approved: 0 }, final_blockers: [],
    timeline_sha256: SHA, speech_items: [], speech_sha256: "b".repeat(64), outputs: [], final: null, origin_kind: "autoral",
    script_revision: 1, new_junctions: [], snapshots: { adaptation: "c".repeat(64) }, default_audio_mode: "adaptation",
    ...extra,
  };
}


function video(extra: Partial<TimelineView> = {}): TimelineView {
  return timeline({
    origin_kind: "video",
    default_audio_mode: "original",
    audio_source: { media_id: "m1", file_name: "original.mp4", duration_us: 6_000_000, has_audio: true, policy: "x" },
    snapshots: { original: "c".repeat(64), adaptation: "d".repeat(64) },
    clips: [clip({ audio_policy: "mute", audio_policy_label: "mudo" } as Partial<TimelineClip>)],
    ...extra,
  });
}

const JUNCAO = {
  key: "c02>c01",
  before_block_id: "b2",
  after_block_id: "b1",
  before_position: 1,
  after_position: 2,
  message: "Emenda nova: a cena 02 agora vem antes da cena 01.",
};
const OUTRA_JUNCAO = { ...JUNCAO, key: "c03>c01", message: "Emenda nova: a cena 03 agora vem antes da cena 01." };
const FALAS = "Falas: 3 de 4 aprovadas.";

/** O que a página mostra agora (projeto + linha do tempo); o teste troca com o diálogo aberto. */
let show: (projectId: string, data: TimelineView) => void = () => undefined;
function Controlled({ projectId, data }: { projectId: string; data: TimelineView }) {
  const [now, setNow] = useState({ projectId, data });
  show = (p, d) => setNow({ projectId: p, data: d });
  const resource: Resource<TimelineView> = {
    data: now.data,
    error: null,
    loading: false,
    reload: async () => undefined,
    confirmed: true,
  };
  return <AssemblySection projectId={now.projectId} timeline={resource} />;
}

function finalOutput(): AssemblyOutput {
  return {
    id: "f1",
    project_id: PROJECT,
    kind: "final",
    complete: true,
    label: "montagem final",
    timeline_sha256: SHA,
    speech_sha256: null,
    current: true,
    file_name: null,
    sha256: null,
    size_bytes: null,
    job_id: null,
    measured: {},
    actor: "teste",
    actor_kind: "agent",
    created_at: "2026-10-07T10:00:00Z",
    snapshot_sha256: "c".repeat(64),
    final_kind: "marcacao_nova",
  };
}

/** Chama o onClick do React diretamente (cliques antes do próximo render; o disabled ainda não vale). */
function callHandler(el: HTMLElement) {
  const key = Object.keys(el).find((k) => k.startsWith("__reactProps$"))!;
  (el as unknown as Record<string, { onClick: () => void }>)[key]!.onClick();
}

async function abrirDialogo(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("button", { name: "Marcar como final" }));
  return screen.findByRole("dialog");
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("final do projeto inteiro: confirmação presa ao que está na tela (C12-R1)", () => {
  it("linha do tempo mudou com o diálogo aberto: nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<Controlled projectId={PROJECT} data={video()} />);
    const dialog = await abrirDialogo(user);
    act(() => show(PROJECT, video({ timeline_sha256: OUTRO_SHA })));
    await user.click(within(dialog).getByRole("button", { name: "Marcar como final" }));
    expect(await screen.findByText(/mudou durante a confirmação/)).toBeInTheDocument();
    expect(finalize).not.toHaveBeenCalled();
  });

  it("projeto trocado com o diálogo aberto: nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<Controlled projectId={PROJECT} data={video()} />);
    const dialog = await abrirDialogo(user);
    act(() => show(OUTRO_PROJETO, video({ project_id: OUTRO_PROJETO })));
    await user.click(within(dialog).getByRole("button", { name: "Marcar como final" }));
    expect(await screen.findByText(/mudou durante a confirmação/)).toBeInTheDocument();
    expect(finalize).not.toHaveBeenCalled();
  });

  it("bloqueio chegou durante a confirmação: nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<Controlled projectId={PROJECT} data={video()} />);
    const dialog = await abrirDialogo(user);
    act(() =>
      show(PROJECT, video({ final_blockers: [FALAS], final_blockers_by_mode: { original: [FALAS], adaptation: [FALAS] } })),
    );
    await user.click(within(dialog).getByRole("button", { name: "Marcar como final" }));
    expect(await screen.findByText(/nada foi marcado/)).toBeInTheDocument();
    expect(finalize).not.toHaveBeenCalled();
  });

  it("confirmação atual: uma única chamada, e um segundo pedido em voo não envia de novo", async () => {
    let resolve: (o: AssemblyOutput) => void = () => undefined;
    const finalize = vi
      .spyOn(api, "finalizeAssembly")
      .mockImplementation(() => new Promise<AssemblyOutput>((r) => (resolve = r)));
    const user = userEvent.setup();
    renderStudio(<Controlled projectId={PROJECT} data={video()} />);
    const dialog = await abrirDialogo(user);
    await user.click(within(dialog).getByRole("button", { name: "Marcar como final" }));
    await waitFor(() => expect(finalize).toHaveBeenCalledTimes(1));
    expect(finalize).toHaveBeenCalledWith(PROJECT, SHA, {});
    callHandler(screen.getByRole("button", { name: "Marcar como final" }));
    await act(async () => {
      resolve(finalOutput());
    });
    expect(finalize).toHaveBeenCalledTimes(1);
  });
});

describe("“Confirmar e marcar como final” com emendas (C12-R1)", () => {
  it("emendas mudaram depois do “Vi as emendas”: a confirmação anterior não vale e nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<Controlled projectId={PROJECT} data={timeline({ new_junctions: [JUNCAO] })} />);
    await user.click(await screen.findByRole("button", { name: "Marcar como final" }));
    const panel = await screen.findByTestId("final-junctions");
    await user.click(within(panel).getByRole("checkbox", { name: /Vi as emendas novas/ }));
    act(() => show(PROJECT, timeline({ new_junctions: [OUTRA_JUNCAO], timeline_sha256: OUTRO_SHA })));
    const button = within(screen.getByTestId("final-junctions")).getByRole("button", {
      name: "Confirmar e marcar como final",
    });
    expect(button).toBeDisabled();
    await act(async () => {
      callHandler(button);
    });
    expect(finalize).not.toHaveBeenCalled();
  });

  it("emendas confirmadas e iguais: uma única chamada com o ack exato, mesmo com dois cliques", async () => {
    let resolve: (o: AssemblyOutput) => void = () => undefined;
    const finalize = vi
      .spyOn(api, "finalizeAssembly")
      .mockImplementation(() => new Promise<AssemblyOutput>((r) => (resolve = r)));
    const user = userEvent.setup();
    renderStudio(<Controlled projectId={PROJECT} data={timeline({ new_junctions: [JUNCAO] })} />);
    await user.click(await screen.findByRole("button", { name: "Marcar como final" }));
    const panel = await screen.findByTestId("final-junctions");
    await user.click(within(panel).getByRole("checkbox", { name: /Vi as emendas novas/ }));
    const button = within(panel).getByRole("button", { name: "Confirmar e marcar como final" });
    act(() => {
      callHandler(button);
      callHandler(button);
    });
    await waitFor(() => expect(finalize).toHaveBeenCalledTimes(1));
    expect(finalize).toHaveBeenCalledWith(PROJECT, SHA, { acknowledged_junctions: ["c02>c01"], audio_mode: "adaptation" });
    await act(async () => {
      resolve(finalOutput());
    });
    expect(finalize).toHaveBeenCalledTimes(1);
  });
});
