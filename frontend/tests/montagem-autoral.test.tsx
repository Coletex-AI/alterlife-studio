// Fase 2, Tarefa 9: a Montagem na obra autoral (áudio dos próprios clipes, decisões por bloco, emendas novas, MP4
// final com progresso e conferência, histórico com os rótulos de validade) e, de controle, a do projeto com vídeo.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type {
  AssemblyOutput,
  JobView,
  TimelineClip,
  TimelineView,
} from "../src/api/types";
import { useResource } from "../src/lib/useResource";
import { AssemblySection } from "../src/pages/production/AssemblySection";
import { PROJECT } from "./fixtures3";
import { answerDialog, renderStudio } from "./render";

const AUTORAL = "Áudio dos vídeos gerados (obra autoral, sem vídeo original)";
const SHA = "a".repeat(64);
const SNAP = "c".repeat(64);

function Harness() {
  const timeline = useResource(
    () => api.getTimeline(PROJECT),
    `${PROJECT}:timeline`,
  );
  return <AssemblySection projectId={PROJECT} timeline={timeline} />;
}

function clip(
  position: number,
  extra: Partial<TimelineClip> = {},
): TimelineClip {
  return {
    block_id: `b${position}`,
    block_position: position,
    block_revision: 1,
    block_title: `Cena ${position}`,
    timeline_start_us: (position - 1) * 3_000_000,
    timeline_end_us: position * 3_000_000,
    status: "ready",
    status_label: "pronto",
    result_id: `r${position}`,
    result_name: `cena-${position}.mp4`,
    result_sha256: "d".repeat(64),
    media_kind: "video",
    clip_duration_us: 3_000_000,
    source_in_us: 0,
    source_out_us: 3_000_000,
    fill_us: 0,
    trimmed_us: 0,
    has_generated_audio: true,
    audio_policy: "preserve",
    audio_policy_label: "áudio aprovado do vídeo",
    audio_policy_is_default: true,
    speech_segment_ids: [],
    sound_status: "som_ate",
    sound_label: "som detectado até 1,8 s (energia; não reconhece fala)",
    sound_end_us: 1_800_000,
    fill_mode: null,
    review_mode: "concluido",
    decisions: [],
    ...extra,
  };
}

function output(extra: Partial<AssemblyOutput>): AssemblyOutput {
  return {
    id: "o1",
    project_id: PROJECT,
    kind: "preview",
    complete: true,
    label: "prévia",
    timeline_sha256: SHA,
    speech_sha256: null,
    current: true,
    file_name: "previa.mp4",
    sha256: "e".repeat(64),
    size_bytes: 1000,
    job_id: "j0",
    measured: {},
    actor: "Claude Code — agente (ensaio técnico)",
    created_at: "2026-10-05T12:00:00Z",
    ...extra,
  };
}

function autoral(extra: Partial<TimelineView> = {}): TimelineView {
  return {
    project_id: PROJECT,
    duration_us: 6_000_000,
    audio_source: {
      kind: "generated",
      label: AUTORAL,
      duration_us: 6_000_000,
      has_audio: null,
      policy: "áudio aprovado de cada clipe",
    },
    clips: [
      clip(1),
      clip(2, {
        status: "short",
        status_label: "mais curto que o bloco",
        clip_duration_us: 2_000_000,
        source_out_us: 2_000_000,
        fill_us: 1_000_000,
        sound_status: "continuo",
        sound_label:
          "som contínuo (música, ruído ou tom): não dá para separar fala de fundo",
        sound_end_us: null,
      }),
    ],
    issues: [
      {
        kind: "filled",
        severity: "conflict",
        block_id: "b2",
        block_position: 2,
        message:
          "Bloco 02: falta 1 s de imagem. Escolha congelar o último quadro ou deixar preto.",
        options: [],
      },
      {
        kind: "speech_unmeasured",
        severity: "warning",
        block_id: "b2",
        block_position: 2,
        message: "Bloco 02: som contínuo; confira se a fala cabe.",
        options: [],
      },
    ],
    complete: false,
    label: "prévia incompleta",
    speech: { total: 1, approved: 1 },
    final_blockers: ["Bloco 02: falta 1 s de imagem."],
    timeline_sha256: SHA,
    speech_items: [],
    speech_sha256: "b".repeat(64),
    outputs: [],
    final: null,
    origin_kind: "autoral",
    script_revision: 2,
    new_junctions: [],
    snapshots: { adaptation: SNAP },
    default_audio_mode: "adaptation",
    ...extra,
  };
}

function pronta(extra: Partial<TimelineView> = {}): TimelineView {
  return autoral({
    clips: [
      clip(1),
      clip(2, {
        status: "short",
        status_label: "mais curto que o bloco",
        source_out_us: 2_000_000,
        fill_us: 1_000_000,
        fill_mode: "freeze",
      }),
    ],
    issues: [],
    complete: true,
    label: "completa",
    final_blockers: [],
    ...extra,
  });
}

function video(extra: Partial<TimelineView> = {}): TimelineView {
  return {
    project_id: PROJECT,
    duration_us: 6_000_000,
    audio_source: {
      media_id: "m1",
      file_name: "original.mp4",
      duration_us: 6_000_000,
      has_audio: true,
      policy: "áudio original inteiro",
    },
    clips: [
      clip(1, {
        audio_policy: "mute",
        sound_status: null,
        sound_label: null,
        sound_end_us: null,
        review_mode: null,
      }),
      clip(2, {
        audio_policy: "mute",
        sound_status: null,
        sound_label: null,
        sound_end_us: null,
        review_mode: null,
      }),
    ],
    issues: [],
    complete: true,
    label: "completa",
    speech: { total: 2, approved: 2 },
    final_blockers: [],
    timeline_sha256: SHA,
    speech_items: [],
    speech_sha256: "b".repeat(64),
    outputs: [],
    final: null,
    origin_kind: "video",
    snapshots: { original: SNAP, adaptation: "f".repeat(64) },
    default_audio_mode: "original",
    ...extra,
  };
}

function row(position: number): HTMLElement {
  return screen.getAllByTestId("assembly-row")[position - 1]!;
}

function job(extra: Partial<JobView> = {}): JobView {
  return {
    id: "jf",
    kind: "render_final",
    project_id: PROJECT,
    idempotency_key: "k",
    params: {},
    status: "running",
    attempt: 1,
    progress: 0.42,
    step: "render",
    step_label: "Montar o MP4 final (720p, FFmpeg)",
    message: "Montando o MP4 final (720p)… 42%",
    cancel_requested: false,
    needs_confirmation: false,
    outputs: {},
    created_at: "2026-10-05T12:00:00Z",
    updated_at: "2026-10-05T12:00:00Z",
    steps: [],
    ...extra,
  } as JobView;
}

describe("Montagem da obra autoral", () => {
  it("mostra a origem “áudio dos vídeos gerados” e não oferece somar ao original", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(autoral());
    renderStudio(<Harness />);
    expect(await screen.findByTestId("assembly-summary")).toHaveTextContent(
      AUTORAL,
    );
    expect(screen.getByTestId("assembly-summary")).not.toHaveTextContent(
      "de áudio original",
    );
    const select = within(row(1)).getByRole("combobox", {
      name: /Áudio do clip do bloco 1/,
    });
    const options = within(select)
      .getAllByRole("option")
      .map((o) => o.textContent);
    expect(options.join(" | ")).not.toMatch(/Somar ao original/);
    expect(options).toEqual(["Usar o áudio do clipe", "Mudo"]);
    expect(
      within(screen.getByTestId("preview-options")).queryByText(
        "Original inteiro (padrão)",
      ),
    ).toBeNull();
    expect(screen.getByTestId("preview-options")).toHaveTextContent(
      "Áudio dos próprios clipes",
    );
  });

  it("decisão por bloco: congelar ou preto, e “o som depois de X não é fala” com nota obrigatória", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(autoral());
    const decide = vi
      .spyOn(api, "decideTimelineBlock")
      .mockResolvedValue(autoral());
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await screen.findByTestId("assembly-summary");
    const block = within(row(2));
    await user.click(
      block.getByRole("button", { name: "Congelar o último quadro" }),
    );
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith(PROJECT, "b2", {
        kind: "fill_freeze",
        expected_timeline_sha256: SHA,
      }),
    );
    expect(
      block.getByRole("button", { name: "Deixar preto" }),
    ).toBeInTheDocument();

    await user.type(
      block.getByRole("textbox", { name: /O som depois de \(s\)/ }),
      "1,5",
    );
    const send = block.getByRole("button", {
      name: "Registrar: o som depois de X não é fala",
    });
    expect(send).toBeDisabled(); // sem nota não envia
    await user.type(
      block.getByRole("textbox", { name: /Nota da decisão do bloco 2/ }),
      "Depois de 1,5 s é só a trilha.",
    );
    expect(send).toBeEnabled();
    await user.click(send);
    await waitFor(() =>
      expect(decide).toHaveBeenLastCalledWith(PROJECT, "b2", {
        kind: "not_speech_after",
        value_us: 1_500_000,
        note: "Depois de 1,5 s é só a trilha.",
        expected_timeline_sha256: SHA,
      }),
    );
  });

  it("medição contínua ou não medida mostra o limite da energia e pede conferência", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      autoral({
        clips: [
          clip(1, {
            sound_status: "nao_medido",
            sound_label: "não deu para medir: sem FFmpeg",
          }),
          autoral().clips[1]!,
        ],
      }),
    );
    renderStudio(<Harness />);
    await screen.findByTestId("assembly-summary");
    for (const position of [1, 2]) {
      const r = within(row(position));
      expect(r.getByTestId("sound-limit")).toHaveTextContent(
        "a medição por energia não separa fala de fundo: confira",
      );
      expect(
        r.getByRole("button", { name: "Conferido: a fala cabe" }),
      ).toBeDisabled(); // pede nota
    }
    expect(within(row(2)).getByTestId("sound-label")).toHaveTextContent(
      "som contínuo (música, ruído ou tom)",
    );
  });

  it("marcar final lista as emendas novas e só envia com a confirmação", async () => {
    const junction = {
      key: "c02>c01",
      before_block_id: "b2",
      after_block_id: "b1",
      before_position: 1,
      after_position: 2,
      message: "Emenda nova: a cena 02 agora vem antes da cena 01.",
    };
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      pronta({ new_junctions: [junction] }),
    );
    const finalize = vi
      .spyOn(api, "finalizeAssembly")
      .mockResolvedValue(
        output({ kind: "final", final_kind: "marcacao_nova" }),
      );
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await user.click(
      await screen.findByRole("button", { name: "Marcar como final" }),
    );
    const panel = await screen.findByTestId("final-junctions");
    expect(panel).toHaveTextContent(
      "Emenda nova: a cena 02 agora vem antes da cena 01.",
    );
    const confirmButton = within(panel).getByRole("button", {
      name: "Confirmar e marcar como final",
    });
    expect(confirmButton).toBeDisabled();
    await user.click(
      within(panel).getByRole("checkbox", { name: /Vi as emendas novas/ }),
    );
    await user.click(confirmButton);
    await waitFor(() =>
      expect(finalize).toHaveBeenCalledWith(PROJECT, SHA, {
        acknowledged_junctions: ["c02>c01"],
        audio_mode: "adaptation",
      }),
    );
  });

  it("exportar MP4 final só com final atual; progresso; conferência; baixar a entrega atual", async () => {
    const final = output({
      id: "f1",
      kind: "final",
      final_kind: "marcacao_nova",
      current: true,
      label: "montagem final",
      file_name: null,
      snapshot_sha256: SNAP,
    });
    const mp4 = output({
      id: "m1",
      kind: "final_mp4",
      final_kind: "mp4",
      label: "MP4 final (720p)",
      file_name: "mp4-final-720p-cccccccccccc.mp4",
      snapshot_sha256: SNAP,
      checks: {
        ok: true,
        problems: [],
        width: 720,
        height: 1280,
        fps: "30/1",
        faststart: true,
      },
      provisional_blocks: [2],
    });
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      pronta({ final, outputs: [mp4, final] }),
    );
    const start = vi
      .spyOn(api, "startFinalExport")
      .mockResolvedValue({ job_id: "jf", reused: false });
    vi.spyOn(api, "getJob").mockResolvedValue(job());
    const user = userEvent.setup();
    renderStudio(<Harness />);
    const delivery = await screen.findByTestId("final-mp4");
    expect(delivery).toHaveTextContent("conferido: 720×1280, 30 fps");
    expect(delivery).toHaveTextContent("uso provisório: bloco(s) 02");
    expect(
      within(delivery).getByRole("link", { name: /Baixar MP4 final/ }),
    ).toHaveAttribute("href", "/api/assembly-outputs/m1/file?download=true");
    await user.click(
      screen.getByRole("button", { name: "Exportar MP4 final (720p)" }),
    );
    await waitFor(() =>
      expect(start).toHaveBeenCalledWith(PROJECT, SNAP, "adaptation"),
    );
    const bar = await screen.findByRole("progressbar");
    await waitFor(() => expect(bar).toHaveAttribute("aria-valuenow", "42"));
  });

  it("sem final atual não oferece exportar", async () => {
    const final = output({
      id: "f1",
      kind: "final",
      final_kind: "marcacao_nova",
      current: false,
      label: "montagem final · desatualizada",
      file_name: null,
    });
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      pronta({ final, outputs: [final] }),
    );
    renderStudio(<Harness />);
    expect(await screen.findByTestId("final-mp4-blocked")).toHaveTextContent(
      "A montagem mudou depois da marcação de final",
    );
    expect(
      screen.queryByRole("button", { name: "Exportar MP4 final (720p)" }),
    ).toBeNull();
  });

  it("histórico com os rótulos atual, desatualizada, mudou durante a montagem, marcação anterior e prévia incompleta", async () => {
    const outputs = [
      output({
        id: "h1",
        kind: "final_mp4",
        label: "MP4 final (720p)",
        current: true,
      }),
      output({
        id: "h2",
        kind: "final_mp4",
        label: "MP4 final (720p) · desatualizada",
        current: false,
      }),
      output({
        id: "h3",
        kind: "final_mp4",
        label: "MP4 final (720p) · mudou durante a montagem",
        current: false,
        changed_during_render: true,
      }),
      output({
        id: "h4",
        kind: "final",
        label: "montagem final (marcação anterior à conferência completa)",
        final_kind: "marcacao_antiga",
        file_name: null,
      }),
      output({
        id: "h5",
        kind: "preview",
        label: "prévia incompleta",
        complete: false,
        current: false,
      }),
    ];
    vi.spyOn(api, "getTimeline").mockResolvedValue(pronta({ outputs }));
    renderStudio(<Harness />);
    const history = await screen.findByTestId("assembly-history");
    const items = within(history).getAllByRole("listitem");
    expect(items).toHaveLength(5);
    expect(items[0]).toHaveTextContent("MP4 final (720p)");
    expect(items[0]).toHaveTextContent("atual");
    expect(items[1]).toHaveTextContent("desatualizada");
    expect(items[2]).toHaveTextContent("mudou durante a montagem");
    expect(items[3]).toHaveTextContent(
      "marcação anterior à conferência completa",
    );
    expect(items[4]).toHaveTextContent("prévia incompleta");
  });

  it("decisão histórica mostra o motivo (clipe, duração, medição ou cena mudou) e pede decisão nova", async () => {
    const old = {
      id: "d1",
      block_id: "b2",
      kind: "fill_freeze" as const,
      label: "congelar o último quadro",
      value_us: null,
      note: null,
      actor: "Claude Code — agente (ensaio técnico)",
      actor_kind: "agent",
      created_at: "2026-10-05T11:00:00Z",
      superseded_at: null,
      valid: false,
      invalid_reason: "a duração do bloco mudou",
    };
    const base = autoral();
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      autoral({
        clips: [base.clips[0]!, { ...base.clips[1]!, decisions: [old] }],
      }),
    );
    renderStudio(<Harness />);
    await screen.findByTestId("assembly-summary");
    const history = within(row(2)).getByTestId("block-decisions");
    expect(history).toHaveTextContent("congelar o último quadro");
    expect(history).toHaveTextContent(
      "deixou de valer: a duração do bloco mudou",
    );
    expect(history).toHaveTextContent("decida de novo");
    expect(history).toHaveTextContent("agente");
  });

  it("medição mostra “som detectado até X s (energia; não reconhece fala)” e “trilha muda” separados", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      autoral({
        clips: [
          clip(1),
          clip(2, {
            sound_status: "muda",
            sound_label: "trilha muda (sem som audível)",
            sound_end_us: null,
          }),
        ],
        issues: [],
        final_blockers: [],
      }),
    );
    renderStudio(<Harness />);
    await screen.findByTestId("assembly-summary");
    expect(within(row(1)).getByTestId("sound-label")).toHaveTextContent(
      "som detectado até 1,8 s (energia; não reconhece fala)",
    );
    expect(within(row(2)).getByTestId("sound-label")).toHaveTextContent(
      "trilha muda",
    );
    expect(within(row(2)).getByTestId("sound-label")).not.toHaveTextContent(
      "som detectado",
    );
    // Som medido que cabe na cena: a decisão sobre a fala fica recolhida (ensaio: não poluir os blocos sem pendência).
    const details = within(row(1)).getByText("Decisão sobre a fala (só se precisar)").closest("details")!;
    expect(details.open).toBe(false);
    // A autoria já diz “agente”: não repete “(agente)”.
    expect(row(1).textContent).not.toMatch(/\(agente\)/);
  });

  it("pedido recusado por montagem mudada explica e oferece pedir de novo, sem arquivo", async () => {
    const final = output({
      id: "f1",
      kind: "final",
      final_kind: "marcacao_nova",
      current: true,
      label: "montagem final",
      file_name: null,
    });
    const load = vi
      .spyOn(api, "getTimeline")
      .mockResolvedValue(pronta({ final, outputs: [final] }));
    vi.spyOn(api, "startFinalExport").mockRejectedValue(
      new ApiError(
        422,
        "stale_snapshot",
        "A montagem mudou desde que você a viu: confira e marque como final de novo antes de exportar.",
      ),
    );
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await user.click(
      await screen.findByRole("button", { name: "Exportar MP4 final (720p)" }),
    );
    const refused = await screen.findByTestId("final-mp4-refused");
    expect(refused).toHaveTextContent("A montagem mudou");
    expect(refused).toHaveTextContent("Nenhum arquivo foi gerado");
    const calls = load.mock.calls.length;
    await user.click(
      within(refused).getByRole("button", {
        name: "Recarregar e pedir de novo",
      }),
    );
    await waitFor(() => expect(load.mock.calls.length).toBeGreaterThan(calls));
  });
});

describe("Montagem do projeto com vídeo", () => {
  it("com marcação anterior, exportar mostra “marque como final de novo” em vez do botão", async () => {
    const legacy = output({
      id: "f0",
      kind: "final",
      final_kind: "marcacao_antiga",
      current: true,
      label: "montagem final (marcação anterior à conferência completa)",
      file_name: null,
    });
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      video({ final: legacy, outputs: [legacy] }),
    );
    renderStudio(<Harness />);
    expect(await screen.findByTestId("final-mp4-blocked")).toHaveTextContent(
      "marque como final de novo",
    );
    expect(
      screen.queryByRole("button", { name: "Exportar MP4 final (720p)" }),
    ).toBeNull();
    expect(
      screen.getByRole("button", { name: "Marcar como final" }),
    ).toBeEnabled();
  });

  it("projeto com vídeo: a montagem de hoje sem mudança", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(video());
    const finalize = vi
      .spyOn(api, "finalizeAssembly")
      .mockResolvedValue(
        output({ kind: "final", final_kind: "marcacao_nova" }),
      );
    const user = userEvent.setup();
    renderStudio(<Harness />);
    expect(await screen.findByTestId("assembly-summary")).toHaveTextContent(
      "de áudio original (original.mp4)",
    );
    expect(
      within(screen.getByTestId("preview-options")).getByRole("option", {
        name: "Original inteiro (padrão)",
      }),
    ).toBeInTheDocument();
    const select = within(row(1)).getByRole("combobox", {
      name: /Áudio do clip do bloco 1/,
    });
    expect(
      within(select).getByRole("option", {
        name: "Somar ao original (risco de dupla voz)",
      }),
    ).toBeInTheDocument();
    expect(within(row(1)).queryByTestId("block-decisions")).toBeNull();
    expect(within(row(1)).queryByTestId("sound-label")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Marcar como final" }));
    await answerDialog(user, "Marcar como final");
    await waitFor(() =>
      expect(finalize).toHaveBeenCalledWith(PROJECT, SHA, {}),
    );
  });
});
