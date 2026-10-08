// Retorno da geração externa: os três estados de um resultado importado (imagem ou vídeo), separados.
// 1. Recebido: o arquivo, a ligação ao pacote/item e à revisão, o que o pacote PEDIU (só sugestão) e o RECIBO do que
//    foi informado sobre a execução real (desconhecido é aceito e aparece como desconhecido).
// 2. Verificação técnica: contra o que aquela tarefa pediu; obrigatória bloqueia (com o motivo), recomendada é ressalva.
// 3. Revisão audiovisual: quem decidiu (usuário ou agente) e os critérios; não avaliado fica pendente.
import { useState, type ReactNode } from "react";
import type { AudioOrigin, AudioTreatment, CriteriaBody, Criterion, ReceiptBody, ResultStages, TaskRequirements } from "../api/types";
import { formatDateTime } from "../lib/time";
import { Button, cx } from "./ui";

export const AUDIO_ORIGINS: Record<AudioOrigin, string> = {
  desconhecida: "Desconhecida",
  modelo: "Gerado pelo modelo de vídeo",
  tts_externo: "Voz sintetizada fora (TTS)",
  voz_gravada: "Voz gravada",
  audio_original: "Áudio do vídeo original",
  sem_audio: "Sem áudio",
};
export const AUDIO_TREATMENTS: Record<AudioTreatment, string> = {
  desconhecido: "Desconhecido",
  nativo: "Nativo do vídeo",
  lip_sync: "Lip-sync aplicado",
  sobreposto: "Apenas sobreposto (sem lip-sync)",
};
const LEVEL: Record<string, string> = { obrigatoria: "obrigatória", recomendada: "recomendada", informativa: "informativa" };
const CHECK: Record<string, string> = { ok: "ok", falhou: "falhou", nao_conferida: "não conferida", informativa: "—" };
const CRITERION: Record<Criterion["status"], string> = { nao_avaliado: "Não avaliado", ok: "OK", ressalva: "Ressalva" };
const secs = (us?: number | null) => (us == null ? "—" : `${(us / 1_000_000).toFixed(2).replace(".", ",")} s`);
const unknown = (value: unknown) => (value == null || value === "" ? <em className="muted">desconhecido</em> : String(value));

function ReceiptForm({
  stages,
  mediaKind,
  busy,
  onSave,
  onCancel,
}: {
  stages: ResultStages;
  mediaKind: "image" | "video";
  busy: boolean;
  onSave: (body: ReceiptBody) => void;
  onCancel: () => void;
}) {
  const current = stages.received.receipt;
  const requested = stages.received.requested;
  const [attempt, setAttempt] = useState(current?.attempt != null ? String(current.attempt) : "");
  const [executor, setExecutor] = useState(current?.executor ?? "");
  const [model, setModel] = useState(current?.model ?? "");
  const [workflow, setWorkflow] = useState(current?.workflow ?? "");
  const [refs, setRefs] = useState<NonNullable<ReceiptBody["references"]>>(current?.references ?? "desconhecidas");
  const [used, setUsed] = useState<string[]>(current?.references_used ?? []);
  const [other, setOther] = useState(current?.other_references ?? "");
  const [origin, setOrigin] = useState<AudioOrigin>(current?.audio_origin ?? "desconhecida");
  const [treatment, setTreatment] = useState<AudioTreatment>(current?.audio_treatment ?? "desconhecido");
  const [note, setNote] = useState(current?.note ?? "");
  const files = (requested?.references ?? []).map((r) => r.file).filter((f): f is string => !!f);

  function submit() {
    onSave({
      attempt: attempt.trim() ? Number(attempt) : null,
      executor: executor.trim() || null,
      model: model.trim() || null,
      workflow: workflow.trim() || null,
      references: refs,
      references_used: refs === "informadas" ? used : [],
      other_references: refs === "informadas" ? other : "",
      ...(mediaKind === "video" ? { audio_origin: origin, audio_treatment: treatment } : {}),
      note,
    });
  }

  return (
    <fieldset className="result-receipt-form" data-testid="receipt-form">
      <legend>Recibo da execução real (deixe vazio o que não se sabe: fica “desconhecido”)</legend>
      <label className="field small">
        <span>Tentativa</span>
        <input type="number" min={1} aria-label="Tentativa" value={attempt} onChange={(e) => setAttempt(e.target.value)} placeholder="desconhecida" />
      </label>
      {stages.received.name_attempt != null && !attempt && (
        <Button size="sm" variant="ghost" onClick={() => setAttempt(String(stages.received.name_attempt))}>
          Usar a do nome do arquivo ({stages.received.name_attempt})
        </Button>
      )}
      <label className="field small">
        <span>Executor</span>
        <input aria-label="Executor" value={executor} onChange={(e) => setExecutor(e.target.value)} placeholder="desconhecido (ex.: Antigravity, transferência manual)" />
      </label>
      <label className="field small">
        <span>Modelo efetivamente usado</span>
        <input aria-label="Modelo efetivamente usado" value={model} onChange={(e) => setModel(e.target.value)} placeholder="desconhecido" />
      </label>
      {requested?.model_suggestion && !model && (
        <Button size="sm" variant="ghost" onClick={() => setModel(requested.model_suggestion!)}>
          Foi o previsto? Usar “{requested.model_suggestion}”
        </Button>
      )}
      <label className="field small">
        <span>Workflow/configuração efetiva</span>
        <input aria-label="Workflow efetivo" value={workflow} onChange={(e) => setWorkflow(e.target.value)} placeholder="desconhecido" />
      </label>
      <div className="small" role="radiogroup" aria-label="Referências usadas">
        <span>Referências usadas: </span>
        {(["desconhecidas", "nenhuma", "informadas"] as const).map((v) => (
          <label key={v} className="check">
            <input type="radio" name={`refs-${stages.received.sha256}`} checked={refs === v} onChange={() => setRefs(v)} />{" "}
            {v === "desconhecidas" ? "Desconhecidas" : v === "nenhuma" ? "Nenhuma" : "Informar quais"}
          </label>
        ))}
      </div>
      {refs === "informadas" && (
        <div className="small">
          {files.map((f) => (
            <label key={f} className="check">
              <input
                type="checkbox"
                checked={used.includes(f)}
                onChange={(e) => setUsed(e.target.checked ? [...used, f] : used.filter((x) => x !== f))}
                aria-label={`Usada: ${f}`}
              />{" "}
              <span className="mono">{f}</span>
            </label>
          ))}
          <label className="field small">
            <span>Outras referências usadas</span>
            <input aria-label="Outras referências usadas" value={other} onChange={(e) => setOther(e.target.value)} />
          </label>
        </div>
      )}
      {mediaKind === "video" && (
        <>
          <label className="field small">
            <span>Origem da voz/áudio</span>
            <select aria-label="Origem da voz/áudio" value={origin} onChange={(e) => setOrigin(e.target.value as AudioOrigin)}>
              {Object.entries(AUDIO_ORIGINS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label className="field small">
            <span>Tratamento do áudio</span>
            <select aria-label="Tratamento do áudio" value={treatment} onChange={(e) => setTreatment(e.target.value as AudioTreatment)}>
              {Object.entries(AUDIO_TREATMENTS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
        </>
      )}
      <label className="field small">
        <span>Nota</span>
        <input aria-label="Nota do recibo" value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      <div className="button-row">
        <Button size="sm" variant="primary" disabled={busy} onClick={submit}>
          Gravar recibo (não aprova)
        </Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={onCancel}>
          Cancelar
        </Button>
      </div>
    </fieldset>
  );
}

/** Na forma compacta (tela da cena), o que é detalhe fica recolhido atrás de uma linha de resumo. */
function Fold({ open, summary, children }: { open: boolean; summary: string; children: ReactNode }) {
  if (open) return <>{children}</>;
  return (
    <details className="result-stages__fold">
      <summary>{summary}</summary>
      {children}
    </details>
  );
}

export function ResultStagesPanel({
  stages,
  mediaKind,
  busy,
  onReceipt,
  criteria,
  onCriteria,
  compact = false,
}: {
  stages: ResultStages;
  mediaKind: "image" | "video";
  busy: boolean;
  onReceipt?: (body: ReceiptBody) => Promise<boolean>;
  criteria?: CriteriaBody;
  onCriteria?: (next: CriteriaBody) => void;
  /** Recebido e verificação técnica recolhidos atrás de uma linha de resumo. */
  compact?: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const { received, technical, review } = stages;
  const r = received.receipt;
  const q = received.requested;
  return (
    <div className="result-stages small" data-testid="result-stages">
      <Fold open={!compact} summary={`Recebido: ${received.file_name ?? "arquivo"} · ${received.link_label} · recibo ${r ? "informado" : "não informado"}`}>
      <section data-testid="stage-received">
        <h4>1. Recebido</h4>
        <p>
          <span className="mono">{received.file_name ?? "sem nome"}</span> · {received.link_label}
          {received.width && received.height ? ` · ${received.width}×${received.height}` : ""}
          {mediaKind === "video" && received.duration_us != null ? ` · ${secs(received.duration_us)}` : ""}
        </p>
        {q && (
          <p className="muted" data-testid="requested">
            Pedido pelo pacote (sugestão, não confirma o uso): {q.package} {q.item} · {q.target} · {q.revision}
            {q.aspect_ratio ? ` · proporção ${q.aspect_ratio}` : ""}
            {q.duration_us != null ? ` · duração ${secs(q.duration_us)}` : ""}
            {q.model_suggestion ? ` · modelo previsto ${q.model_suggestion}` : ""}
            {q.requirements
              ? ` · exige ${[q.requirements.width ? `${q.requirements.width}×${q.requirements.height}` : null, q.requirements.max_duration_s ? `até ${String(q.requirements.max_duration_s).replace(".", ",")} s` : null].filter(Boolean).join(", ")}`
              : " · sem exigência de resolução ou duração máxima"}
            {q.references.length > 0 ? ` · referências pedidas: ${q.references.map((x) => x.file ?? x.role).join(", ")}` : " · sem referência pedida"}
          </p>
        )}
        {r ? (
          <dl className="result-stages__receipt" data-testid="receipt">
            <dt>Informado</dt>
            <dd>
              {r.source === "json" ? "recibo em JSON" : "formulário"} · {r.informed_by} ({r.informed_kind === "agent" ? "agente" : "usuário"}), {formatDateTime(r.at)}
            </dd>
            <dt>Tentativa</dt>
            <dd>{unknown(r.attempt)}</dd>
            <dt>Executor</dt>
            <dd>{unknown(r.executor)}</dd>
            <dt>Modelo/workflow efetivo</dt>
            <dd>
              {unknown(r.model)} · {unknown(r.workflow)}
            </dd>
            <dt>Referências usadas</dt>
            <dd>
              {r.references === "informadas"
                ? [...(r.references_used ?? []), ...(r.other_references ? [r.other_references] : [])].join(", ")
                : r.references === "nenhuma"
                  ? "nenhuma"
                  : unknown(null)}
            </dd>
            {mediaKind === "video" && (
              <>
                <dt>Áudio</dt>
                <dd>
                  origem: {AUDIO_ORIGINS[r.audio_origin ?? "desconhecida"]} · tratamento: {AUDIO_TREATMENTS[r.audio_treatment ?? "desconhecido"]}
                </dd>
              </>
            )}
            {r.note && (
              <>
                <dt>Nota</dt>
                <dd>{r.note}</dd>
              </>
            )}
          </dl>
        ) : (
          <p className="pipeline-warn">Recibo da execução não informado: tentativa, executor, modelo, referências usadas{mediaKind === "video" ? " e áudio" : ""} desconhecidos.</p>
        )}
        {r && received.unknown.length > 0 && <p className="muted">Desconhecido: {received.unknown.join(", ")}.</p>}
        {onReceipt &&
          (editing ? (
            <ReceiptForm
              stages={stages}
              mediaKind={mediaKind}
              busy={busy}
              onCancel={() => setEditing(false)}
              onSave={(body) => void onReceipt(body).then((ok) => ok && setEditing(false))}
            />
          ) : (
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => setEditing(true)}>
              {r ? "Corrigir recibo" : "Informar recibo"}
            </Button>
          ))}
      </section>
      </Fold>
      <Fold open={!compact} summary={`Verificação técnica: ${technical.status_label}${technical.blocking.length ? ` — ${technical.blocking.join("; ")}` : ""}`}>
      <section data-testid="stage-technical">
        <h4>2. Verificação técnica</h4>
        <p className={cx(technical.status === "bloqueada" ? "result-card__warn" : technical.status === "ok" ? "" : "pipeline-warn")}>{technical.status_label}</p>
        <ul>
          {technical.checks.map((c) => (
            <li key={c.key} className={cx(c.status === "falhou" && c.level === "obrigatoria" && "result-card__warn")}>
              {c.label} ({LEVEL[c.level]}): {c.status === "informativa" ? c.detail : `${CHECK[c.status]} — ${c.detail}`}
            </li>
          ))}
        </ul>
      </section>
      </Fold>
      <section data-testid="stage-review">
        <h4>3. Revisão audiovisual</h4>
        <p>{review.status_label}</p>
        {review.status !== "pendente" && review.pending.length > 0 && <p className="pipeline-warn">Critérios não avaliados (pendentes): {review.pending.join(", ")}.</p>}
        {review.caveats.length > 0 && <p className="pipeline-warn">Ressalvas: {review.caveats.join("; ")}.</p>}
        {onCriteria ? (
          <ul className="result-stages__criteria">
            {review.criteria.map((c) => {
              const value = criteria?.[c.key] ?? { status: "nao_avaliado" as const, note: "" };
              return (
                <li key={c.key}>
                  <label className="field field--inline">
                    <span>{c.label}</span>
                    <select
                      aria-label={`Critério: ${c.label}`}
                      value={value.status}
                      onChange={(e) => onCriteria({ ...(criteria ?? {}), [c.key]: { ...value, status: e.target.value as Criterion["status"] } })}
                    >
                      {Object.entries(CRITERION).map(([k, v]) => (
                        <option key={k} value={k}>
                          {v}
                        </option>
                      ))}
                    </select>
                  </label>
                  {value.status === "ressalva" && (
                    <input
                      aria-label={`Nota da ressalva: ${c.label}`}
                      placeholder="o que foi visto (obrigatório na ressalva)"
                      value={value.note ?? ""}
                      onChange={(e) => onCriteria({ ...(criteria ?? {}), [c.key]: { ...value, note: e.target.value } })}
                    />
                  )}
                </li>
              );
            })}
          </ul>
        ) : review.status === "provisorio" ? (
          // Uso provisório: os critérios ficam recolhidos; “Concluir a revisão” (no cartão) abre a avaliação.
          <details className="result-stages__fold" data-testid="review-criteria-folded">
            <summary>
              Critérios: {review.criteria.length - review.pending.length} de {review.criteria.length} avaliados
            </summary>
            <ul className="result-stages__criteria">
              {review.criteria.map((c) => (
                <li key={c.key}>
                  {c.label}: {CRITERION[c.status]}
                  {c.note ? ` — ${c.note}` : ""}
                </li>
              ))}
            </ul>
          </details>
        ) : (
          review.status !== "pendente" && (
            <ul className="result-stages__criteria">
              {review.criteria.map((c) => (
                <li key={c.key}>
                  {c.label}: {CRITERION[c.status]}
                  {c.note ? ` — ${c.note}` : ""}
                </li>
              ))}
            </ul>
          )
        )}
      </section>
    </div>
  );
}

/** Resultado em uso provisório: a ação de concluir a revisão fica à vista; os critérios só abrem ao clicar. */
export function ConcludeReview({ busy, onOpen }: { busy: boolean; onOpen: () => void }) {
  return (
    <div className="button-row" data-testid="conclude-review">
      <Button size="sm" variant="primary" disabled={busy} onClick={onOpen}>
        Concluir a revisão
      </Button>
      <span className="small muted">Avaliar os critérios e aprovar (revisão concluída), ou rejeitar.</span>
    </div>
  );
}

/** Opções da decisão: critérios só quando algum foi marcado (o resto fica “não avaliado” no servidor). */
export function withCriteria<T extends object>(criteria: CriteriaBody, extra?: T): (T & { criteria?: CriteriaBody }) | undefined {
  const marked = Object.fromEntries(Object.entries(criteria).filter(([, v]) => v.status !== "nao_avaliado"));
  if (Object.keys(marked).length === 0) return extra;
  return { ...(extra ?? ({} as T)), criteria: marked };
}

/** Decisão da revisão audiovisual: aprovar só com a revisão concluída (todos os critérios avaliados); uso provisório
 * com nota (entra no uso, mas não conta como validado); rejeitar. Quem decide (usuário ou agente) é registrado. */
export function ReviewDecision({
  stages,
  criteria,
  busy,
  onDecide,
  noun = "",
  approvalBlock,
}: {
  stages: ResultStages;
  criteria: CriteriaBody;
  busy: boolean;
  onDecide: (decision: "approved" | "provisional" | "rejected", note: string) => void;
  noun?: string;
  /** Motivo que impede aprovar e o uso provisório (ex.: conferência de identidade incompleta); rejeitar continua. */
  approvalBlock?: string;
}) {
  const [note, setNote] = useState("");
  const blocked = stages.technical.status === "bloqueada" || Boolean(approvalBlock);
  const missing = stages.review.criteria.filter((c) => (criteria[c.key]?.status ?? "nao_avaliado") === "nao_avaliado").map((c) => c.label);
  const reason = stages.technical.status === "bloqueada" ? `Bloqueado: ${stages.technical.blocking.join("; ")}` : approvalBlock;
  return (
    <div className="result-decision" data-testid="review-decision">
      <label className="field small">
        <span>Nota da decisão (obrigatória no uso provisório)</span>
        <input aria-label={`Nota da decisão${noun ? `: ${noun}` : ""}`} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      <div className="button-row">
        <Button
          size="sm"
          variant="primary"
          disabled={busy || blocked || missing.length > 0}
          title={reason ?? (missing.length ? `Avalie antes: ${missing.join(", ")}` : undefined)}
          onClick={() => onDecide("approved", note)}
        >
          Aprovar (revisão concluída)
        </Button>
        <Button size="sm" variant="secondary" disabled={busy || blocked || !note.trim()} title={reason} onClick={() => onDecide("provisional", note)}>
          Autorizar uso provisório
        </Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => onDecide("rejected", note)}>
          Rejeitar
        </Button>
      </div>
      {approvalBlock && stages.technical.status !== "bloqueada" && (
        <p className="small result-card__warn" data-testid="review-approval-block">
          {approvalBlock}
        </p>
      )}
      {missing.length > 0 && !blocked && (
        <p className="small muted" data-testid="review-missing">
          Para aprovar como revisão concluída, avalie: {missing.join(", ")}. Sem isso, só uso provisório (com nota), que não conta como validado.
        </p>
      )}
    </div>
  );
}

/** Exigências do arquivo na tarefa (opcionais): resolução exata e, no vídeo, duração máxima. Vazio = nada exigido. */
export type RequirementsDraft = { width: string; height: string; maxSeconds: string };

export function RequirementsFields({ value, onChange, video = true }: { value: RequirementsDraft; onChange: (v: RequirementsDraft) => void; video?: boolean }) {
  return (
    <fieldset className="radio-row small" data-testid="task-requirements">
      <legend className="field__label">Exigências do arquivo nesta tarefa (opcional; só se o executor as tem)</legend>
      <label className="field field--inline">
        <span>Largura</span>
        <input aria-label="Largura exigida" inputMode="numeric" value={value.width} onChange={(e) => onChange({ ...value, width: e.target.value })} placeholder="ex.: 720" size={6} />
      </label>
      <label className="field field--inline">
        <span>Altura</span>
        <input aria-label="Altura exigida" inputMode="numeric" value={value.height} onChange={(e) => onChange({ ...value, height: e.target.value })} placeholder="ex.: 1280" size={6} />
      </label>
      {video && (
        <label className="field field--inline">
          <span>Duração máxima (s)</span>
          <input aria-label="Duração máxima exigida (s)" inputMode="decimal" value={value.maxSeconds} onChange={(e) => onChange({ ...value, maxSeconds: e.target.value })} placeholder="ex.: 10" size={5} />
        </label>
      )}
    </fieldset>
  );
}

export function toRequirements(draft: RequirementsDraft, video = true): TaskRequirements | null {
  const width = draft.width.trim() ? Number(draft.width) : null;
  const height = draft.height.trim() ? Number(draft.height) : null;
  const max = video && draft.maxSeconds.trim() ? Number(draft.maxSeconds.replace(",", ".")) : null;
  if (width == null && height == null && max == null) return null;
  return { width, height, max_duration_s: max };
}
