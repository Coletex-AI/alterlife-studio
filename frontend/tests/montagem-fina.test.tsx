// Montagem fina, Tarefa 9: painel de corte e volume por cena (obra autoral). O painel mostra o que o servidor confere
// e só deixa salvar a proposta conferida agora (MF-P1); voltar ao padrão tem caminho próprio (MF-P2); a validade das
// saídas (MF-P3/MF-P3-C) aparece com o motivo. Projeto com vídeo não tem o painel.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type { AssemblyOutput, ClipEdit, ClipEditCheck, TimelineClip, TimelineView } from "../src/api/types";
import { useResource } from "../src/lib/useResource";
import { AssemblySection } from "../src/pages/production/AssemblySection";
import { ClipEditPanel } from "../src/pages/production/ClipEditPanel";
import { PROJECT } from "./fixtures3";
import { renderStudio } from "./render";

const SHA = "a".repeat(64);
const AGENTE = "Claude Code — agente (ensaio técnico)";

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

function edicao(extra: Partial<ClipEdit> = {}): ClipEdit {
  return {
    id: "e1",
    block_id: "b1",
    action: "set",
    in_frame: 12,
    out_frame: 141,
    source_in_us: 400_000,
    source_out_us: 4_700_000,
    gain_db: -3,
    note: "ouvi: a fala acaba antes",
    acknowledged_risks: [],
    actor: "Coletex",
    actor_kind: "human",
    created_at: "2026-10-06T12:00:00Z",
    superseded_at: null,
    applied: true,
    not_applied_reason: null,
    result_id: "r1",
    result_revision: 1,
    ...extra,
  };
}

function conferencia(extra: Partial<ClipEditCheck> = {}): ClipEditCheck {
  return {
    ok: true,
    proposal_sha256: "p".repeat(64),
    timeline_sha256: SHA,
    base_edit_id: null,
    problems: [],
    codes: [],
    in_frame: 12,
    out_frame: 141,
    source_in_us: 400_000,
    source_out_us: 4_700_000,
    planned_duration_us: 6_000_000,
    source_duration_us: 6_016_000,
    montage_duration_us: 4_300_000,
    removed_head_us: 400_000,
    removed_tail_us: 1_300_000,
    gain_tenths_db: 0,
    gain_max_by_peak_db: 12,
    peak_dbfs: -20,
    source_above_ceiling: false,
    risks: [],
    notices: ["Ações e reações não são medidas: assista à cena na prévia antes de gravar."],
    ...extra,
  };
}

const FALA = { key: "fala:l2", kind: "speech_planned" as const, message: "A fala “Vai dar certo.” termina em 4,90 s; a saída em 4,70 s corta 0,20 s do fim dela." };

function painel(props: Partial<Parameters<typeof ClipEditPanel>[0]> = {}) {
  const onSaved = vi.fn();
  const view = render(<ClipEditPanel projectId={PROJECT} clip={clip()} timelineSha256={SHA} onSaved={onSaved} {...props} />);
  return { onSaved, ...view };
}

async function digitar(user: ReturnType<typeof userEvent.setup>, label: RegExp, value: string) {
  const input = screen.getByLabelText(label);
  await user.clear(input);
  await user.type(input, value);
}

const salvar = () => screen.getByRole("button", { name: "Salvar o ajuste" });

describe("Painel de corte e volume (montagem fina)", () => {
  it("mostra planejada, clipe e montada em cada cena autoral", async () => {
    const t = timeline({ clips: [clip({ montage_duration_us: 4_300_000, source_in_us: 400_000, source_out_us: 4_700_000, edit: edicao(), gain_db: -3, gain_applied: true })] });
    vi.spyOn(api, "getTimeline").mockResolvedValue(t);
    renderStudio(<Harness />);
    const durations = await screen.findByTestId("clip-durations");
    expect(durations).toHaveTextContent("planejada 6,0 s · clipe 6,0 s · montada 4,3 s");
    expect(durations).toHaveTextContent("volume -3 dB");
    expect(durations).not.toHaveTextContent("sem efeito");
  });

  it("marcar entrada e saída arredonda ao quadro e mostra o trecho", async () => {
    const check = vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia());
    const user = userEvent.setup();
    painel();
    await digitar(user, /Entrada \(s\)/, "0,41");
    await digitar(user, /Saída \(s\)/, "4,7");
    await waitFor(() => expect(check).toHaveBeenLastCalledWith(PROJECT, "b1", { gain_db: 0, source_in_us: 410_000, source_out_us: 4_700_000 }));
    expect(await screen.findByTestId("clip-edit-range")).toHaveTextContent("quadros 12–141");
    expect(screen.getByTestId("clip-edit-durations")).toHaveTextContent("Montada 4,30 s");
    await digitar(user, /Entrada \(s\)/, "0,40");
    await user.click(screen.getByRole("button", { name: /Entrada \+1 quadro/ }));
    expect(screen.getByLabelText(/Entrada \(s\)/)).toHaveValue("0,43");
  });

  it("riscos exigem confirmação e nota antes de salvar", async () => {
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia({ risks: [FALA] }));
    const edit = vi.spyOn(api, "editTimelineClip").mockResolvedValue(timeline());
    const user = userEvent.setup();
    painel();
    await digitar(user, /Saída \(s\)/, "4,7");
    const risks = await screen.findByTestId("clip-edit-risks");
    expect(salvar()).toBeDisabled();
    await user.click(within(risks).getByRole("checkbox"));
    expect(salvar()).toBeDisabled(); // falta a nota
    await user.type(screen.getByLabelText(/Nota do ajuste/), "ouvi: termina em 4,6 s");
    expect(salvar()).toBeEnabled();
    await user.click(salvar());
    await waitFor(() =>
      expect(edit).toHaveBeenCalledWith(PROJECT, "b1", expect.objectContaining({
        action: "set", source_out_us: 4_700_000, acknowledged_risks: ["fala:l2"], note: "ouvi: termina em 4,6 s",
        expected_timeline_sha256: SHA, base_edit_id: null, expected_proposal_sha256: "p".repeat(64),
      })),
    );
  });

  it("ganho acima do teto pelo pico medido desabilita salvar e explica o limite da medição", async () => {
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(
      conferencia({ ok: false, proposal_sha256: null, codes: ["gain_clips"], gain_max_by_peak_db: 4.5, peak_dbfs: -5.9,
        problems: ["Ganho acima do limite pelo pico medido (+4,5 dB; pico de amostra -5,9 dBFS). O limite não mede o pico entre amostras nem garante ausência de saturação depois da codificação."] }),
    );
    const user = userEvent.setup();
    painel();
    await user.selectOptions(screen.getByLabelText(/Volume do clipe/), "6");
    expect(await screen.findByTestId("clip-edit-problems")).toHaveTextContent("nem garante ausência de saturação");
    expect(screen.getByTestId("gain-limit")).toHaveTextContent("Limite pelo pico medido: +4,5 dB (pico de amostra; não garante");
    expect(salvar()).toBeDisabled();
  });

  it("fonte acima do teto mostra aviso e aceita 0 dB e atenuação", async () => {
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(
      conferencia({ source_above_ceiling: true, peak_dbfs: -0.2, gain_max_by_peak_db: -1,
        notices: ["A fonte já passa do limite pelo pico medido (pico de amostra -0,2 dBFS); o corte não aumenta o volume e o estúdio não corrige: considere atenuar."] }),
    );
    const user = userEvent.setup();
    painel();
    await user.selectOptions(screen.getByLabelText(/Volume do clipe/), "-6");
    expect(await screen.findByTestId("clip-edit-notices")).toHaveTextContent("já passa do limite pelo pico medido");
    expect(salvar()).toBeEnabled();
  });

  it("resposta da conferência A chegando depois da proposta B é descartada", async () => {
    const pending: Array<(value: ClipEditCheck) => void> = [];
    vi.spyOn(api, "checkClipEdit").mockImplementation(() => new Promise((resolve) => pending.push(resolve)));
    const edit = vi.spyOn(api, "editTimelineClip").mockResolvedValue(timeline());
    const user = userEvent.setup();
    painel();
    await digitar(user, /Saída \(s\)/, "4,7");
    await waitFor(() => expect(pending).toHaveLength(1));
    await digitar(user, /Saída \(s\)/, "4,6");
    await waitFor(() => expect(pending).toHaveLength(2));
    pending[1]!(conferencia({ out_frame: 138, source_out_us: 4_600_000, proposal_sha256: "b".repeat(64) }));
    expect(await screen.findByTestId("clip-edit-range")).toHaveTextContent("quadros 12–138");
    pending[0]!(conferencia({ proposal_sha256: "a".repeat(64) })); // atrasada: é de A
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.getByTestId("clip-edit-range")).toHaveTextContent("quadros 12–138");
    await user.click(salvar());
    await waitFor(() => expect(edit).toHaveBeenCalledWith(PROJECT, "b1", expect.objectContaining({ expected_proposal_sha256: "b".repeat(64), source_out_us: 4_600_000 })));
  });

  it("mudar o corte depois de confirmar limpa as confirmações e mantém a nota como rascunho", async () => {
    vi.spyOn(api, "checkClipEdit").mockImplementation(async (_p, _b, proposal) =>
      conferencia({ risks: [FALA], proposal_sha256: proposal.source_out_us === 4_700_000 ? "a".repeat(64) : "b".repeat(64) }),
    );
    const user = userEvent.setup();
    painel();
    await digitar(user, /Saída \(s\)/, "4,7");
    await user.click(within(await screen.findByTestId("clip-edit-risks")).getByRole("checkbox"));
    await user.type(screen.getByLabelText(/Nota do ajuste/), "ouvi");
    expect(salvar()).toBeEnabled();
    await digitar(user, /Saída \(s\)/, "4,6"); // a mesma chave de fala, outro corte
    const risks = await screen.findByTestId("clip-edit-risks");
    expect(within(risks).getByRole("checkbox")).not.toBeChecked();
    expect(screen.getByLabelText(/Nota do ajuste/)).toHaveValue("ouvi");
    expect(salvar()).toBeDisabled();
    await digitar(user, /Saída \(s\)/, "4,7"); // voltar ao valor de antes também pede confirmar de novo
    expect(within(await screen.findByTestId("clip-edit-risks")).getByRole("checkbox")).not.toBeChecked();
  });

  it("linha do tempo nova com outro resultado ou ajuste-base com o painel aberto invalida a conferência", async () => {
    const check = vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia({ risks: [FALA] }));
    const user = userEvent.setup();
    const { rerender, onSaved } = painel();
    await digitar(user, /Saída \(s\)/, "4,7");
    await user.click(within(await screen.findByTestId("clip-edit-risks")).getByRole("checkbox"));
    await user.type(screen.getByLabelText(/Nota do ajuste/), "ouvi");
    expect(salvar()).toBeEnabled();
    const calls = check.mock.calls.length;
    rerender(<ClipEditPanel projectId={PROJECT} clip={clip({ result_id: "r2", result_sha256: "e".repeat(64) })} timelineSha256={"f".repeat(64)} onSaved={onSaved} />);
    expect(salvar()).toBeDisabled();
    await waitFor(() => expect(check.mock.calls.length).toBeGreaterThan(calls));
    expect(within(await screen.findByTestId("clip-edit-risks")).getByRole("checkbox")).not.toBeChecked();
    rerender(<ClipEditPanel projectId={PROJECT} clip={clip({ result_id: "r2", result_sha256: "e".repeat(64), edits: [edicao({ applied: false })] })} timelineSha256={"f".repeat(64)} onSaved={onSaved} />);
    expect(salvar()).toBeDisabled(); // ajuste-base novo
  });

  it("sem mudanças a confirmação continua e salvar envia o proposal_sha256 da conferência", async () => {
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia({ risks: [FALA] }));
    const edit = vi.spyOn(api, "editTimelineClip").mockResolvedValue(timeline());
    const user = userEvent.setup();
    const { onSaved } = painel();
    await digitar(user, /Saída \(s\)/, "4,7");
    await user.click(within(await screen.findByTestId("clip-edit-risks")).getByRole("checkbox"));
    await user.type(screen.getByLabelText(/Nota do ajuste/), "ouvi");
    await new Promise((r) => setTimeout(r, 350));
    expect(within(screen.getByTestId("clip-edit-risks")).getByRole("checkbox")).toBeChecked();
    await user.click(salvar());
    await waitFor(() => expect(edit).toHaveBeenCalledWith(PROJECT, "b1", expect.objectContaining({ expected_proposal_sha256: "p".repeat(64) })));
    expect(onSaved).toHaveBeenCalled();
  });

  it("voltar ao padrão funciona com o vídeo indisponível e envia restore com o ajuste visto", async () => {
    const edit = vi.spyOn(api, "editTimelineClip").mockResolvedValue(timeline());
    const check = vi.spyOn(api, "checkClipEdit");
    const user = userEvent.setup();
    painel({ clip: clip({ status: "missing", status_label: "sem resultado aprovado", edit_limits: {}, edit: null, edits: [edicao({ applied: false, not_applied_reason: "a cena não tem vídeo aprovado utilizável" })] }) });
    expect(screen.queryByLabelText(/Saída \(s\)/)).toBeNull();
    await user.click(screen.getByRole("button", { name: "Voltar ao padrão" }));
    await waitFor(() => expect(edit).toHaveBeenCalledWith(PROJECT, "b1", { action: "restore", gain_db: 0, expected_timeline_sha256: SHA, base_edit_id: "e1" }));
    expect(check).not.toHaveBeenCalled();
  });

  it("ajuste não aplicado aparece com o motivo e usar estes valores carrega o painel", async () => {
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia());
    const user = userEvent.setup();
    painel({ clip: clip({ edits: [edicao({ applied: false, not_applied_reason: "era de outro vídeo" })] }) });
    const history = screen.getByTestId("clip-edit-history");
    expect(history).toHaveTextContent("não aplicado: era de outro vídeo");
    await user.click(within(history).getByRole("button", { name: "Usar estes valores" }));
    expect(screen.getByLabelText(/Entrada \(s\)/)).toHaveValue("0,40");
    expect(screen.getByLabelText(/Saída \(s\)/)).toHaveValue("4,70");
    expect(screen.getByLabelText(/Volume do clipe/)).toHaveValue("-3");
  });

  it("conflito 409 recarrega sem gravar e avisa", async () => {
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia());
    vi.spyOn(api, "editTimelineClip").mockRejectedValue(new ApiError(409, "revision_conflict", "A montagem mudou."));
    const user = userEvent.setup();
    const { onSaved } = painel();
    await digitar(user, /Saída \(s\)/, "4,7");
    await waitFor(() => expect(salvar()).toBeEnabled());
    await user.click(salvar());
    expect(await screen.findByRole("alert")).toHaveTextContent("A montagem mudou em outra janela. Nada foi gravado");
    expect(onSaved).toHaveBeenCalled();
  });

  it("agente aparece como autor no histórico", () => {
    painel({ clip: clip({ edit: edicao({ actor: "Agente de teste", actor_kind: "agent" }), edits: [edicao({ actor: "Agente de teste", actor_kind: "agent" })] }) });
    expect(screen.getByTestId("clip-edit-history")).toHaveTextContent("Agente de teste (agente)");
  });
});

// ---------------------------------------------------------------- na seção Montagem

function Harness() {
  const t = useResource(() => api.getTimeline(PROJECT), `${PROJECT}:timeline`);
  return <AssemblySection projectId={PROJECT} timeline={t} />;
}

function saida(extra: Partial<AssemblyOutput>): AssemblyOutput {
  return {
    id: "o1", project_id: PROJECT, kind: "final", complete: true, label: "montagem final", timeline_sha256: SHA,
    speech_sha256: null, current: true, file_name: null, sha256: null, size_bytes: null, job_id: null, measured: {},
    actor: AGENTE, actor_kind: "agent", created_at: "2026-10-06T10:00:00Z", snapshot_sha256: "c".repeat(64),
    final_kind: "marcacao_nova", ...extra,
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

describe("Montagem fina na seção Montagem", () => {
  it("abre o painel pela linha da cena autoral", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline());
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await user.click(await screen.findByRole("button", { name: "Ajustar corte e volume" }));
    // A-3 (ensaio em 390 px): o painel abre depois da tabela, em largura total, nunca dentro da tabela que rola de lado
    expect(screen.getByTestId("clip-edit-panel").closest("table")).toBeNull();
    expect(screen.getByTestId("clip-edit-box")).toHaveTextContent("Corte e volume · cena 01");
  });

  it("projeto com vídeo não mostra o painel", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      timeline({ origin_kind: "video", audio_source: { media_id: "m", file_name: "o.mp4", duration_us: 6_000_000, has_audio: true, policy: "x" },
        clips: [clip({ planned_duration_us: null, edit_limits: {}, audio_policy: "mute" })], default_audio_mode: "original" }),
    );
    renderStudio(<Harness />);
    await screen.findByTestId("assembly-summary");
    expect(screen.queryByRole("button", { name: "Ajustar corte e volume" })).toBeNull();
  });

  it("marcação anterior que voltou a valer aparece com a data", async () => {
    const antiga = saida({ id: "m-a", created_at: "2026-10-06T10:00:00Z" });
    const nova = saida({ id: "m-b", current: false, created_at: "2026-10-06T11:00:00Z", label: "montagem final · desatualizada" });
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline({ outputs: [nova, antiga], final: antiga }));
    renderStudio(<Harness />);
    expect(await screen.findByTestId("final-revived")).toHaveTextContent("voltou a valer: a montagem de agora é a mesma");
  });

  it("saída com arquivo alterado ou ilegível aparece com o motivo e sem oferecer o arquivo como atual", async () => {
    const mp4 = saida({ id: "mp4", kind: "final_mp4", final_kind: "mp4", current: false, file_state: "alterado", label: "MP4 final (720p) · arquivo alterado", file_name: "a.mp4", sha256: "e".repeat(64), size_bytes: 10 });
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline({ outputs: [mp4] }));
    renderStudio(<Harness />);
    expect(await screen.findByTestId("final-mp4-file")).toHaveTextContent("Arquivo alterado");
    expect(screen.queryByRole("link", { name: /Baixar MP4 final/ })).toBeNull();
    expect(screen.getByTestId("final-mp4")).toHaveTextContent("arquivo alterado");
  });
});

// ---------------------------------------------------------------- MF-I2 (revisão 1d6a68b): trocar de cena com o painel aberto

describe("Trocar de cena com o painel aberto (MF-I2)", () => {
  function duas(b2: Partial<TimelineClip> = {}) {
    return timeline({
      clips: [
        clip({ edit: edicao(), edits: [edicao()], gain_db: -3, gain_applied: true }),
        clip({ block_id: "b2", block_position: 2, block_title: "Cena 2", result_id: "r2", timeline_start_us: 4_300_000, ...b2 }),
      ],
    });
  }

  it("A → B com ajuste: carrega os valores de B, não os de A", async () => {
    const b2 = edicao({ id: "e2", block_id: "b2", in_frame: 30, out_frame: 120, source_in_us: 1_000_000, source_out_us: 4_000_000, gain_db: -6 });
    vi.spyOn(api, "getTimeline").mockResolvedValue(duas({ edit: b2, edits: [b2], gain_db: -6, gain_applied: true }));
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia());
    const user = userEvent.setup();
    renderStudio(<Harness />);
    const buttons = await screen.findAllByRole("button", { name: "Ajustar corte e volume" });
    await user.click(buttons[0]!);
    expect(screen.getByLabelText(/Entrada \(s\)/)).toHaveValue("0,40");
    await user.click(screen.getAllByRole("button", { name: /Ajustar corte e volume|abertos abaixo/ })[1]!);
    expect(screen.getByTestId("clip-edit-box")).toHaveTextContent("cena 02");
    expect(screen.getByLabelText(/Entrada \(s\)/)).toHaveValue("1,00");
    expect(screen.getByLabelText(/Saída \(s\)/)).toHaveValue("4,00");
    expect(screen.getByLabelText(/Volume do clipe/)).toHaveValue("-6");
  });

  it("A → B sem ajuste: campos no padrão de B e sem a nota de A; nada de A é enviado para B", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(duas());
    const check = vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia());
    const edit = vi.spyOn(api, "editTimelineClip").mockResolvedValue(timeline());
    const user = userEvent.setup();
    renderStudio(<Harness />);
    const buttons = await screen.findAllByRole("button", { name: "Ajustar corte e volume" });
    await user.click(buttons[0]!);
    await user.type(screen.getByLabelText(/Nota do ajuste/), "Conferi a cena A");
    await user.click(screen.getAllByRole("button", { name: /Ajustar corte e volume|abertos abaixo/ })[1]!);
    expect(screen.getByLabelText(/Entrada \(s\)/)).toHaveValue("");
    expect(screen.getByLabelText(/Saída \(s\)/)).toHaveValue("");
    expect(screen.getByLabelText(/Volume do clipe/)).toHaveValue("0");
    expect(screen.getByLabelText(/Nota do ajuste/)).toHaveValue("");
    await new Promise((r) => setTimeout(r, 400));
    expect(check.mock.calls.filter(([, block]) => block === "b2")).toEqual([]); // B no padrão: nada a conferir
    expect(edit).not.toHaveBeenCalled();
  });

  it("fechar e reabrir a mesma cena recomeça do que está gravado", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(duas());
    vi.spyOn(api, "checkClipEdit").mockResolvedValue(conferencia());
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await user.click((await screen.findAllByRole("button", { name: "Ajustar corte e volume" }))[0]!);
    await digitar(user, /Saída \(s\)/, "3,0");
    await user.type(screen.getByLabelText(/Nota do ajuste/), "rascunho");
    await user.click(screen.getByRole("button", { name: "Fechar corte e volume" }));
    await user.click((await screen.findAllByRole("button", { name: "Ajustar corte e volume" }))[0]!);
    expect(screen.getByLabelText(/Saída \(s\)/)).toHaveValue("4,70");
    expect(screen.getByLabelText(/Nota do ajuste/)).toHaveValue("");
  });

  it("resposta atrasada da conferência de A não aparece no painel de B", async () => {
    const pending: Array<(value: ClipEditCheck) => void> = [];
    vi.spyOn(api, "getTimeline").mockResolvedValue(duas());
    vi.spyOn(api, "checkClipEdit").mockImplementation(() => new Promise((resolve) => pending.push(resolve)));
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await user.click((await screen.findAllByRole("button", { name: "Ajustar corte e volume" }))[0]!);
    await digitar(user, /Saída \(s\)/, "4,6");
    await waitFor(() => expect(pending.length).toBeGreaterThan(0));
    await user.click(screen.getAllByRole("button", { name: /Ajustar corte e volume|abertos abaixo/ })[1]!);
    pending.forEach((resolve) => resolve(conferencia({ risks: [FALA], out_frame: 138 })));
    await new Promise((r) => setTimeout(r, 50));
    expect(screen.getByTestId("clip-edit-box")).toHaveTextContent("cena 02");
    expect(screen.queryByTestId("clip-edit-range")).toBeNull();
    expect(screen.queryByTestId("clip-edit-risks")).toBeNull();
    expect(salvar()).toBeDisabled();
  });
});
