// Relatório comparativo do vídeo: junta as análises gravadas e o estado atual da revisão. Separa concordância
// (contra o conteúdo atual, aprovado ou não) de precisão conferida (só o aprovado por humano). Calculado na hora.
import { Download, FileBarChart } from "lucide-react";
import { api, errorMessage, urls } from "../../api/client";
import type { AnalysisReport, ReportRun } from "../../api/types";
import { Callout, Section } from "../../components/ui";
import { verifiedBoundariesText, verifiedSpeechText } from "../../lib/analysis";
import { formatDateTime, formatSeconds } from "../../lib/time";
import { useResource } from "../../lib/useResource";

function pct(rate: number | null | undefined): string {
  return rate == null ? "—" : `${(rate * 100).toFixed(1).replace(".", ",")}%`;
}

function secs(ms: number): string {
  return `${(ms / 1000).toFixed(1).replace(".", ",")} s`;
}

function mb(bytes: number | null): string {
  return bytes ? `${Math.round(bytes / 1_048_576)} MB` : "não medida";
}

function counts(map: Record<string, number>): string {
  const entries = Object.entries(map);
  return entries.length ? entries.map(([k, v]) => `${k}: ${v}`).join(", ") : "nenhuma";
}

export function ReportSection({ projectId, stamp }: { projectId: string; stamp: string }) {
  const report = useResource(() => api.analysisReport(projectId), `${projectId}:relatorio:${stamp}`);
  return (
    <Section
      icon={FileBarChart}
      title="Relatório comparativo deste vídeo"
      hint="Calculado agora, a partir das análises gravadas e das aprovações atuais. Nada é gravado nem aprovado."
      actions={
        <a className="btn btn--ghost btn--sm" href={urls.export(projectId, "relatorio-comparativo.md")} download>
          <Download aria-hidden="true" size={15} strokeWidth={2} /> Baixar (Markdown)
        </a>
      }
    >
      {report.data ? (
        <ReportBody report={report.data} />
      ) : report.error ? (
        <Callout tone="error" role="alert">
          <p>{errorMessage(report.error)}</p>
        </Callout>
      ) : (
        <p role="status">Montando o relatório…</p>
      )}
    </Section>
  );
}

function ReportBody({ report }: { report: AnalysisReport }) {
  const tone = report.reference.kind === "human" ? "success" : report.reference.kind === "partial" ? "info" : "warning";
  return (
    <div className="report" data-testid="analysis-report">
      <Callout
        tone={tone}
        title={report.reference.kind === "human" ? "Referência humana" : report.reference.kind === "partial" ? "Referência parcial" : "Sem referência humana"}
      >
        <p>{report.reference.label}</p>
      </Callout>
      <ul className="small muted">
        {report.notes.map((note) => (
          <li key={note}>{note}</li>
        ))}
      </ul>
      {report.runs.map((run, index) => (
        <RunReport key={run.id} run={run} index={index + 1} />
      ))}
      {report.jobs_with_problems.length > 0 && (
        <>
          <h4 className="subhead">Tarefas com falha, cancelamento, interrupção ou nova tentativa</h4>
          <ul>
            {report.jobs_with_problems.map((job) => (
              <li key={job.id}>
                {formatDateTime(job.created_at)} · {job.kind} · {job.status} · {job.attempts} tentativa(s)
                {job.error_code ? ` · ${job.error_detail ?? job.error_code}` : ""}
              </li>
            ))}
          </ul>
        </>
      )}
      <h4 className="subhead">Anotações de sons (avaliação separada das falas)</h4>
      <p data-testid="report-sounds">
        {report.sounds.total} anotação(ões): {report.sounds.human} marcada(s) à mão; {report.sounds.suggestions} sugestão(ões) da
        análise ({report.sounds.suggestions_confirmed} confirmada(s), {report.sounds.suggestions_dismissed} descartada(s),{" "}
        {report.sounds.suggestions_pending} a conferir).{" "}
        {Object.keys(report.sounds.by_kind).length > 0 && `Conferidas por tipo: ${counts(report.sounds.by_kind)}. `}
        <span className="small muted">{report.sounds.note}</span>
      </p>
      <h4 className="subhead">Limitações da integração atual e itens adiados</h4>
      <ul className="small">
        {[...report.integration_limitations, ...report.deferred].map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function RunReport({ run, index }: { run: ReportRun; index: number }) {
  const m = run.method;
  const visual = run.coverage.visual;
  const speech = run.coverage.speech;
  const agree = run.agreement.speech;
  const h = run.human_adjustments;
  const job = run.failures.job;
  return (
    <section className="report-run card" aria-label={`Análise ${index}`} data-testid="report-run">
      <h4 className="report-run__title">
        Análise {index} · {formatDateTime(run.created_at)} · {run.mode === "initial" ? "criou o conteúdo do projeto" : "proposta"}
      </h4>
      <p className="small muted">{run.context}</p>
      <dl className="summary report-run__summary">
        <div>
          <dt>Método</dt>
          <dd>
            Falas: perfil {m.profile_label ?? "—"}
            {m.tool ? ` · ${m.tool} · Whisper ${m.model ?? "da configuração do TVideo"}` : ""}
            {m.language ? ` · idioma ${m.language}` : ""}
            {m.words_available ? " · com tempos por palavra" : " · sem tempos por palavra"}. Imagens: {m.visual}.
          </dd>
        </div>
        <div>
          <dt>Tempo e recursos</dt>
          <dd>
            Passos somados {secs(run.time.total_ms)}
            {run.time.transcription_s ? ` · transcrição ${run.time.transcription_s.toFixed(1).replace(".", ",")} s` : ""} · memória de
            pico da transcrição {mb(run.resources.peak_memory_bytes)}. {run.resources.device_note}
          </dd>
        </div>
        <div>
          <dt>Cobertura</dt>
          <dd>
            Visual: {visual.blocks_with_good_frame} de {visual.project_blocks} blocos com frame nítido, bem exposto e fora de transição.
            {speech ? ` Fala: ${speech.segments} falas cobrindo ${pct(speech.ratio)} do vídeo.` : ""}
          </dd>
        </div>
        <div>
          <dt>Concordância</dt>
          <dd>
            Limites: {run.agreement.boundaries.within_500ms} de {run.agreement.boundaries.reference_count} a até 0,5 s
            {run.agreement.boundaries.median_abs_delta_us !== null ? ` (mediana ${formatSeconds(run.agreement.boundaries.median_abs_delta_us)} s)` : ""}.{" "}
            {agree.compared
              ? `Falas: ${agree.word_difference} palavra(s) de diferença para ${agree.reference_words} (${pct(agree.word_difference_rate)}).`
              : `Falas: ${agree.reason}`}{" "}
            <span className="small muted">{run.agreement.label}</span>
          </dd>
        </div>
        <div>
          <dt>Precisão conferida</dt>
          <dd data-testid="report-verified">
            <span className="small muted">{run.verified.label}</span>
            <br />
            {verifiedBoundariesText(run.verified.boundaries).replace(/^Precisão conferida: /, "Limites: ")}
            <br />
            Falas: {verifiedSpeechText(run.verified.speech)}
          </dd>
        </div>
        {h && (
          <div>
            <dt>Ajustes humanos</dt>
            <dd data-testid="report-adjustments">
              Falas: {h.segments.words_changed} palavra(s) corrigida(s) de {h.segments.analysis_words} ({pct(h.segments.words_changed_rate)}) em{" "}
              {h.segments.edited_text} fala(s); {h.segments.deleted} excluída(s); {counts(h.segments.changes)}. Blocos: {h.blocks.kept_boundaries} de{" "}
              {h.blocks.current_boundaries} limites atuais mantidos da sugestão; {counts(h.blocks.changes)}. Aprovados: {h.decisions.blocks_approved} bloco(s)
              e {h.decisions.segments_approved} fala(s).
            </dd>
          </div>
        )}
        <div>
          <dt>Falhas e limitações</dt>
          <dd>
            {job && (job.attempts > 1 || job.steps_not_done.length > 0) && (
              <>
                Tarefa com {job.attempts} tentativa(s)
                {job.steps_not_done.length > 0 ? `: ${job.steps_not_done.map((s) => `${s.label} (${s.status})`).join("; ")}` : ""}.{" "}
              </>
            )}
            {run.failures.limitations.length > 0 ? run.failures.limitations.join(" ") : "Nenhuma registrada."}
          </dd>
        </div>
      </dl>
      {run.inspection.length > 0 && (
        <ul className="inspection small">
          {run.inspection.map((item) => (
            <li key={item.id}>
              <strong>{item.title}:</strong> {item.finding}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
