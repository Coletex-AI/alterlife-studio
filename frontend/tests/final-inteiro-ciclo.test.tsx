// C12-R1-L1 (revisão Codex de 6f53e89): ciclo de vida da confirmação do final do projeto inteiro. O callback do diálogo
// vive no ConfirmProvider (fora da página): se a AssemblySection desmonta (troca de projeto pela key, como no App;
// saída da seção sem workspace) ou a leitura atual deixa de estar confirmada (sem dados, erro com valor antigo, stale),
// a confirmação antiga perde validade e nada é enviado — e não volta a valer sozinha quando a leitura se recupera.
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode, useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssemblyOutput, TimelineClip, TimelineView } from "../src/api/types";
import type { Resource } from "../src/lib/useResource";
import { AssemblySection } from "../src/pages/production/AssemblySection";
import { PROJECT } from "./fixtures3";
import { renderStudio } from "./render";

const SHA = "a".repeat(64);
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

function recurso(data: TimelineView | null, extra: Partial<Resource<TimelineView>> = {}): Resource<TimelineView> {
  return { data, error: null, loading: false, reload: async () => undefined, confirmed: true, stale: false, ...extra };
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

/** Como o App: a página da Produção é remontada pela key do projeto; o ConfirmProvider fica fora (renderStudio). */
let trocar: (projectId: string) => void = () => undefined;
function PorKey() {
  const [pid, setPid] = useState(PROJECT);
  trocar = setPid;
  return <AssemblySection key={pid} projectId={pid} timeline={recurso(video({ project_id: pid }))} />;
}

/** Como a ProductionPage sem workspace: a seção sai da tela e pode voltar. */
let mostrar: (visivel: boolean) => void = () => undefined;
function Saida() {
  const [visivel, setVisivel] = useState(true);
  mostrar = setVisivel;
  return visivel ? <AssemblySection projectId={PROJECT} timeline={recurso(video())} /> : null;
}

/** O mesmo componente, com o recurso da linha do tempo trocado (erro, sem dados, recuperação). */
let usar: (r: Resource<TimelineView>) => void = () => undefined;
function ComRecurso() {
  const [r, setR] = useState<Resource<TimelineView>>(recurso(video()));
  usar = setR;
  return <AssemblySection projectId={PROJECT} timeline={r} />;
}

async function abrirDialogo(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole("button", { name: "Marcar como final" }));
  return screen.findByRole("dialog");
}

async function confirmar(user: ReturnType<typeof userEvent.setup>, dialog: HTMLElement) {
  await user.click(within(dialog).getByRole("button", { name: "Marcar como final" }));
  await act(async () => undefined);
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("final do projeto inteiro: confirmação perde validade com a tela (C12-R1-L1)", () => {
  it("projeto trocado como no App (remontagem pela key, provider mantido): nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<PorKey />);
    const dialog = await abrirDialogo(user);
    act(() => trocar(OUTRO_PROJETO));
    await confirmar(user, dialog);
    expect(finalize).not.toHaveBeenCalled();
  });

  it("a seção saiu da tela com o diálogo aberto: nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<Saida />);
    const dialog = await abrirDialogo(user);
    act(() => mostrar(false));
    await confirmar(user, dialog);
    expect(finalize).not.toHaveBeenCalled();
  });

  it("erro com o valor antigo visível (confirmed=false), mesmo recuperando depois: nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<ComRecurso />);
    const dialog = await abrirDialogo(user);
    act(() => usar(recurso(video(), { error: new Error("rede"), confirmed: false })));
    act(() => usar(recurso(video()))); // a leitura recuperou: a confirmação antiga não volta a valer sozinha
    await confirmar(user, dialog);
    expect(finalize).not.toHaveBeenCalled();
    expect(await screen.findByText(/nada foi marcado/)).toBeInTheDocument();
  });

  it("valor antigo marcado stale: nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<ComRecurso />);
    const dialog = await abrirDialogo(user);
    act(() => usar(recurso(video(), { stale: true, confirmed: false })));
    await confirmar(user, dialog);
    expect(finalize).not.toHaveBeenCalled();
  });

  it("carregando sem dados: nada é enviado", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<ComRecurso />);
    const dialog = await abrirDialogo(user);
    act(() => usar(recurso(null, { loading: true, confirmed: false })));
    await confirmar(user, dialog);
    expect(finalize).not.toHaveBeenCalled();
  });

  it("recurso atual e confirmado: uma única chamada", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(<ComRecurso />);
    const dialog = await abrirDialogo(user);
    await confirmar(user, dialog);
    await waitFor(() => expect(finalize).toHaveBeenCalledTimes(1));
    expect(finalize).toHaveBeenCalledWith(PROJECT, SHA, {});
  });

  it("StrictMode (efeitos montados duas vezes): recurso atual e confirmado continua marcando, uma única chamada", async () => {
    const finalize = vi.spyOn(api, "finalizeAssembly").mockResolvedValue(finalOutput());
    const user = userEvent.setup();
    renderStudio(
      <StrictMode>
        <ComRecurso />
      </StrictMode>,
    );
    const dialog = await abrirDialogo(user);
    await confirmar(user, dialog);
    await waitFor(() => expect(finalize).toHaveBeenCalledTimes(1));
  });
});
