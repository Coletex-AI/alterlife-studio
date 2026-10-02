// Textos e cálculos da página Análise, separados da tela para serem testados.
import type { AnalysisBoundaryView, AnalysisRunView, BlockView, BoundaryEvidence, ComparisonReport, VerifiedBoundaries, VerifiedSpeech } from "../api/types";
import { formatSeconds } from "./time";

export const METHOD_LABELS: Record<string, string> = {
  visual_change: "Mudança visual",
  speech_gap: "Intervalo entre falas",
  pause: "Pausa no áudio",
  regular_split: "Divisão regular (sem pista)",
};

export const POINT_LABELS: Record<string, string> = {
  speech_crosses_boundary: "Fala atravessa o limite",
  ambiguous_transition: "Transição gradual",
  no_visual_cue: "Limite sem pista",
  low_frame_quality: "Frame pouco representativo",
  sound_without_speech: "Som sem fala transcrita",
  doubtful_speech: "Fala duvidosa",
  words_unaligned: "Palavras sem tempo",
  transcription_unavailable: "Sem transcrição",
};

const s = (us: unknown) => `${formatSeconds(Number(us))} s`;

/** Uma evidência de limite em português. */
export function describeEvidence(e: BoundaryEvidence): string {
  switch (e.kind) {
    case "visual_change": {
      const [a, b] = (e.window_us as [number, number]) ?? [0, 0];
      return e.transition === "gradual"
        ? `transição gradual de ${formatSeconds(a)} a ${s(b)}`
        : `corte visual em ${s(e.time_us)}`;
    }
    case "moved_out_of_speech":
      return `levado ${s(Math.abs(Number(e.shift_us)))} ${Number(e.shift_us) >= 0 ? "para depois" : "para antes"} (${String(e.to)}), para não cortar uma fala`;
    case "crosses_speech": {
      const [a, b] = (e.speech_us as [number, number]) ?? [0, 0];
      return `a fala de ${formatSeconds(a)} a ${s(b)} atravessa este limite`;
    }
    case "speech_gap": {
      const [a, b] = (e.gap_us as [number, number]) ?? [0, 0];
      return `intervalo entre falas (${formatSeconds(a)}–${s(b)})`;
    }
    case "pause": {
      const [a, b] = (e.pause_us as [number, number]) ?? [0, 0];
      return `pausa no áudio (${formatSeconds(a)}–${s(b)})`;
    }
    case "regular_split":
      return "divisão regular, sem pista visual nem pausa";
    default:
      return String(e.kind);
  }
}

export function describeBoundary(boundary: AnalysisBoundaryView): string {
  return boundary.evidence.map(describeEvidence).join("; ");
}

/** Bloco do projeto que contém o instante (para "Ir ao trecho"). */
export function blockAt(blocks: BlockView[], timeUs: number): BlockView | undefined {
  return blocks.find((b) => b.source_start_us <= timeUs && timeUs < b.source_end_us) ?? blocks[blocks.length - 1];
}

export function megabytes(bytes: number | null | undefined): string | null {
  if (!bytes) return null;
  const mb = bytes / (1024 * 1024);
  if (mb < 1) return "menos de 1 MB";
  return mb >= 1024 ? `${(mb / 1024).toFixed(1).replace(".", ",")} GB` : `${Math.round(mb)} MB`;
}

/** Como as falas desta análise foram obtidas, em uma frase. */
export function speechSummary(run: AnalysisRunView): string {
  const speech = run.speech;
  if (!speech.available) return speech.reason ? `Sem falas desta análise: ${speech.reason}` : "Sem falas desta análise.";
  const method = speech.method ?? {};
  if (speech.profile === "keep") return "Falas atuais do projeto mantidas (nada foi transcrito de novo).";
  const source = method.model_source === "configuração do TVideo" ? " (configuração do TVideo)" : "";
  const parts = [
    `${String(method.tool ?? "TVideo")}${method.model ? ` · Whisper ${String(method.model)}${source}` : " · modelo escolhido pela ferramenta (não informado)"}`,
    speech.language ? `idioma ${speech.language} (${speech.language_source ?? "detectado"})` : null,
    speech.elapsed_s !== undefined ? `${String(speech.elapsed_s.toFixed(1)).replace(".", ",")} s` : null,
    megabytes(speech.peak_memory_bytes) ? `pico de memória ${megabytes(speech.peak_memory_bytes)}` : null,
    speech.words_available ? "com tempo por palavra" : speech.words_unavailable_reason ? "sem tempo por palavra (a ferramenta não oferece)" : "sem tempo por palavra",
  ];
  return parts.filter(Boolean).join(" · ");
}

/** A comparação das falas em frases completas: o que foi comparado, o que a diferença mede e o desvio de tempo. */
export function speechComparisonText(speech: ComparisonReport["speech"]): string[] {
  if (!speech.compared) return [speech.reason ?? "As falas não foram comparadas."];
  const method = speech.method ?? {};
  const model = method.model ? ` · Whisper ${String(method.model)}${method.model_source === "configuração do TVideo" ? " (configuração do TVideo)" : ""}` : "";
  const against = speech.reference_human ? "as falas aprovadas por você" : "as falas atuais do projeto (nem todas aprovadas)";
  const rate = n1((speech.word_difference_rate ?? 0) * 100);
  const lines = [
    `Transcrição desta análise (${String(method.tool ?? "ferramenta")}${model}) comparada com ${against}.`,
    `${speech.word_difference ?? 0} palavra(s) de diferença — trocadas, a mais ou a menos — para ${speech.reference_words ?? 0} palavras da referência (${rate}%).`,
  ];
  const matched = speech.matched_segments ?? 0;
  const total = speech.reference_segments;
  if (matched === 0 || speech.median_start_delta_us == null || speech.median_end_delta_us == null) {
    lines.push("Nenhuma fala da referência tem uma fala desta análise no mesmo intervalo: o desvio de tempo não foi medido.");
  } else {
    lines.push(
      `${matched}${total !== undefined ? ` de ${total}` : ""} falas da referência têm uma fala desta análise no mesmo intervalo; nelas, a mediana da diferença é ${formatSeconds(speech.median_start_delta_us)} s no início e ${formatSeconds(speech.median_end_delta_us)} s no fim.`,
    );
  }
  return lines;
}

function n1(value: number): string {
  return value.toFixed(1).replace(".", ",");
}

/** Resumo de uma frase da comparação dos limites. */
export function boundarySummary(report: ComparisonReport): string {
  const b = report.boundaries;
  if (b.reference_count === 0) return "O projeto tem um bloco só: não há limite para comparar.";
  const median = b.median_abs_delta_us !== null ? `; mediana da distância ${formatSeconds(b.median_abs_delta_us)} s` : "";
  return `${b.within_500ms} de ${b.reference_count} limites da referência têm um limite sugerido a até 0,5 s (${b.within_1s} a até 1 s)${median}. Foram sugeridos ${b.proposed_count} limites.`;
}

/** Precisão conferida nas falas: só as aprovadas; sem aprovação, diz que não foi verificada. */
export function verifiedSpeechText(v: VerifiedSpeech): string {
  if (!v.verified) return v.reason;
  const rate = n1(v.word_difference_rate * 100);
  const times =
    v.median_start_delta_us != null && v.median_end_delta_us != null
      ? ` Desvio mediano: ${formatSeconds(v.median_start_delta_us)} s no início e ${formatSeconds(v.median_end_delta_us)} s no fim.`
      : "";
  const missing = v.segments_without_analysis > 0 ? ` ${v.segments_without_analysis} sem fala correspondente na análise.` : "";
  return `nas ${v.approved_segments} fala(s) aprovada(s), ${v.word_difference} palavra(s) de diferença para ${v.reference_words} (${rate}%).${missing}${times}`;
}

/** Precisão conferida nos limites: só as bordas dos blocos aprovados. */
export function verifiedBoundariesText(v: VerifiedBoundaries): string {
  if (!v.verified) return `Precisão conferida: ${v.reason}`;
  const median = v.median_abs_delta_us !== null ? `; mediana ${formatSeconds(v.median_abs_delta_us)} s` : "";
  return `Precisão conferida: ${v.within_500ms} de ${v.edges} bordas dos ${v.approved_blocks} bloco(s) aprovado(s) têm um limite sugerido a até 0,5 s${median}.`;
}
