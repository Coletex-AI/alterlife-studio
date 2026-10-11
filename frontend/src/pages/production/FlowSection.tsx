// Etapa 5 na página Produção: pacote para gerar no Flow (só prompts aprovados; nada é gerado) e os resultados que
// voltam, ligados ao item pelo prefixo do nome do arquivo ou pela escolha da pessoa. Só a pessoa aprova; rejeitado
// não some; resultado de um prompt que mudou depois fica desatualizado.
import { Download, FileUp, PackageOpen, Upload, X } from "lucide-react";
import { useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import { paths } from "../../navigation";
import type { CriteriaBody, FlowExport, FlowExportMode, GenerationResult, MediaKind, Workspace } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { ConcludeReview, RequirementsFields, ResultStagesPanel, ReviewDecision, toRequirements, withCriteria, type RequirementsDraft } from "../../components/ResultStages";
import { Button, Callout, Section, cx } from "../../components/ui";
import { useMutationGuard } from "../../lib/mutationGuard";
import { formatDateTime, formatSeconds } from "../../lib/time";
import { useResource, type Resource } from "../../lib/useResource";
import { IdentityCompare, identityBody, identityMissing, useIdentitySheet, type IdentityDraft } from "./IdentityCompare";
import { VideoReviewPanel } from "./VideoReviewPanel";

const REFERENCE_MODE: Record<string, string> = {
  completo: "com referências de identidade (todos os personagens)",
  parcial: "referências PARCIAIS: alguns personagens só pelo texto",
  texto: "SÓ TEXTO para os personagens (nenhuma imagem de identidade)",
  sem_personagens: "sem personagens no elenco",
};

function secs(us: number | null): string {
  return us == null ? "—" : `${formatSeconds(us, 1)} s`;
}

interface DurationPending {
  block_id: string;
  block_position: number;
  block_title: string;
  prompt_id: string;
  planned_us: number;
  scene_us: number;
}

function NavLinkToPrompts({ projectId, blockId }: { projectId: string; blockId: string }) {
  return (
    <a href={paths.prompts(projectId, blockId)} className="link-button">
      resolver em Prompts
    </a>
  );
}

export function FlowExportSection({ projectId, exports, onCreated }: { projectId: string; exports: Resource<FlowExport[]>; onCreated: () => void }) {
  const notify = useToast();
  const [kind, setKind] = useState<MediaKind>("video");
  const [model, setModel] = useState<Record<MediaKind, string>>({ video: "video-nao-informado", image: "imagem" });
  const [mode, setMode] = useState<FlowExportMode>("reconstruction");
  const [requirements, setRequirements] = useState<RequirementsDraft>({ width: "", height: "", maxSeconds: "" });
  const caps = useResource(() => api.flowCapabilities(), "flow-capabilities");
  const models = (caps.data ?? []).filter((c) => c.operation === kind);
  const current = models.find((c) => c.key === model[kind]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Duração planejada ≠ cena sem decisão: a exportação pede a estratégia de cada cena (ou resolver em Prompts).
  const [pendingDurations, setPendingDurations] = useState<DurationPending[]>([]);
  const [strategies, setStrategies] = useState<Record<string, "adaptar" | "dividir" | "">>({});
  const list = exports.data ?? [];

  async function create(confirmed?: Record<string, "adaptar" | "dividir">) {
    setBusy(true);
    setError(null);
    try {
      const created = await api.createFlowExport(projectId, {
        media_kind: kind,
        model: model[kind],
        mode,
        requirements: toRequirements(requirements, kind === "video"),
        ...(confirmed ? { duration_strategies: confirmed } : {}),
      });
      setPendingDurations([]);
      notify(`Pacote ${created.code} pronto com ${created.items.length} prompt(s) aprovado(s). Nada foi gerado.`, "success");
      onCreated();
    } catch (failure) {
      if (failure instanceof ApiError && failure.code === "duration_decision_required") {
        const blocks = (failure.details.blocks as DurationPending[]) ?? [];
        setPendingDurations(blocks);
        setStrategies(Object.fromEntries(blocks.map((b) => [b.block_id, ""])));
      } else {
        setError(errorMessage(failure));
      }
    } finally {
      setBusy(false);
    }
  }

  const allChosen = pendingDurations.length > 0 && pendingDurations.every((b) => strategies[b.block_id]);

  return (
    <Section icon={PackageOpen} title="1. Pacote para gerar no Flow" hint="Só os prompts aprovados entram. O estúdio não abre o Flow, não usa a extensão e não gasta créditos.">
      <Callout tone="info">
        <p>
          Baixe o pacote, gere cada item com a sua extensão no Flow e salve o arquivo começando pelo <strong>prefixo do item</strong>{" "}
          (ex.: <code>AL-abc123-B03_tentativa1.mp4</code>). O formato próprio da extensão ainda não foi conferido no seu computador; por
          enquanto o pacote traz um texto por prompt, as referências e um manifesto.
        </p>
      </Callout>
      <div className="button-row flow-export-form">
        <fieldset className="radio-row">
          <legend className="field__label">Gerar</legend>
          <label className="check">
            <input type="radio" name="flow-kind" checked={kind === "video"} onChange={() => setKind("video")} /> Vídeos
          </label>
          <label className="check">
            <input type="radio" name="flow-kind" checked={kind === "image"} onChange={() => setKind("image")} /> Imagens
          </label>
        </fieldset>
        {models.length > 1 && (
          <label className="field field--inline">
            <span className="field__label">Modelo no Flow</span>
            <select value={model[kind]} onChange={(event) => setModel({ ...model, [kind]: event.target.value })} data-testid="flow-model">
              {models.map((c) => (
                <option key={c.key} value={c.key}>
                  {c.label}
                </option>
              ))}
            </select>
          </label>
        )}
        <fieldset className="radio-row">
          <legend className="field__label">Modo</legend>
          <label className="check">
            <input type="radio" name="flow-mode" checked={mode === "reconstruction"} onChange={() => setMode("reconstruction")} />{" "}
            Reconstrução (refaz o original)
          </label>
          <label className="check">
            <input type="radio" name="flow-mode" checked={mode === "adaptation"} onChange={() => setMode("adaptation")} /> Adaptação
            (assets próprios)
          </label>
        </fieldset>
        <RequirementsFields value={requirements} onChange={setRequirements} video={kind === "video"} />
        <Button variant="primary" icon={PackageOpen} disabled={busy} onClick={() => void create()}>
          Montar pacote (não gasta créditos)
        </Button>
      </div>
      {pendingDurations.length > 0 && (
        <Callout tone="warning" title="Duração planejada diferente da cena: decida antes de exportar" testId="duration-decision-required">
          <p className="small">
            Nada foi exportado. Para cada cena, resolva em Prompts (usar a duração da cena) ou confirme a estratégia aqui. Nenhuma fala é cortada e nada
            é acelerado sozinho.
          </p>
          <ul className="small">
            {pendingDurations.map((b) => (
              <li key={b.block_id}>
                Cena {String(b.block_position).padStart(2, "0")} — {b.block_title}: planejada {formatSeconds(b.planned_us, 3)} s × cena {formatSeconds(b.scene_us, 3)} s{" "}
                <select
                  aria-label={`Estratégia de duração da cena ${String(b.block_position).padStart(2, "0")}`}
                  value={strategies[b.block_id] ?? ""}
                  onChange={(e) => setStrategies({ ...strategies, [b.block_id]: e.target.value as "adaptar" | "dividir" | "" })}
                >
                  <option value="">Escolha…</option>
                  <option value="adaptar">Manter: adaptar o ritmo</option>
                  <option value="dividir">Manter: dividir a cena</option>
                </select>{" "}
                <NavLinkToPrompts projectId={projectId} blockId={b.block_id} />
              </li>
            ))}
          </ul>
          <div className="button-row">
            <Button
              variant="primary"
              disabled={busy || !allChosen}
              onClick={() => void create(Object.fromEntries(Object.entries(strategies).filter(([, v]) => v)) as Record<string, "adaptar" | "dividir">)}
            >
              Confirmar as estratégias e montar
            </Button>
            <Button variant="ghost" disabled={busy} onClick={() => setPendingDurations([])}>
              Cancelar
            </Button>
          </div>
        </Callout>
      )}
      {current && (
        <p className="small muted" data-testid="flow-model-note">
          {current.label}:{" "}
          {current.max_references != null
            ? `no máximo ${current.max_references} imagens por pedido; o que passar fica listado no pacote como fora desta operação.`
            : `${current.confirmed_references} imagens já funcionaram; acima disso o pacote avisa (máximo ainda não conhecido).`}{" "}
          {current.operation === "video" &&
            (current.confirmed_clip_us
              ? `Duração confirmada: ${secs(current.confirmed_clip_us)} (${current.clip_note}); máxima: ${current.max_clip_us ? secs(current.max_clip_us) : "não conhecida"}.`
              : "Duração do clipe não confirmada para este modelo.")}{" "}
          {mode === "adaptation"
            ? "Adaptação: o pacote não leva frame nem recortes do vídeo original."
            : "Reconstrução: o frame do original vai como guia de enquadramento."}
        </p>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      {list.length === 0 ? (
        <p className="small muted">Nenhum pacote montado ainda.</p>
      ) : (
        <ul className="flow-exports">
          {list.map((item) => (
            <li key={item.id} className="card flow-export" data-testid="flow-export">
              <div className="flow-export__head">
                <strong className="mono">{item.code}</strong>
                <span className="small muted">
                  {formatDateTime(item.created_at)} · {item.media_kind === "video" ? "vídeos" : "imagens"}
                  {item.flow_model ? ` (${item.flow_model.label})` : ""} · {item.mode === "adaptation" ? "adaptação" : "reconstrução"} ·{" "}
                  {item.items.length} item(ns)
                  {item.skipped.length > 0 ? ` · ${item.skipped.length} bloco(s) de fora` : ""}
                </span>
                <a className="btn btn--ghost btn--sm" href={urls.flowPackage(item.id)} download>
                  <Download aria-hidden="true" size={15} strokeWidth={2} /> {item.superseded_by ? "Baixar mesmo assim (substituído)" : "Baixar pacote"}
                </a>
              </div>
              {item.superseded_by && (
                <p className="small flow-export__warn" data-testid="flow-export-superseded" role="note">
                  Substituído pelo pacote {item.superseded_by_code ?? "mais novo"}
                  {item.superseded_at ? ` em ${formatDateTime(item.superseded_at)}` : ""}: não use este pacote para gerar (o texto ou a cena mudaram, ou
                  tudo foi para o pacote novo). Fica só no histórico.
                </p>
              )}
              <details className="work-fold" open={!item.superseded_by}>
                <summary>{item.items.length} item(ns) do pacote</summary>
              <ul className="small flow-export__items">
                {item.items.map((i) => (
                  <li key={i.code}>
                    <code>{i.file_prefix}</code> · Bloco {String(i.block_position).padStart(2, "0")} {i.block_title} · {secs(i.planned_duration_us)} · prompt
                    revisão {i.prompt_revision} · {i.reference_versions.length} imagem(ns)
                    {i.stale_reason && <span className="flow-export__warn"> · desatualizado: {i.stale_reason}</span>}
                    {i.reference_mode && i.reference_mode !== "nao_avaliado" && (
                      <span className={i.reference_mode === "completo" ? undefined : "flow-export__warn"} data-testid="reference-mode">
                        {" "}
                        · {REFERENCE_MODE[i.reference_mode] ?? i.reference_mode}
                      </span>
                    )}
                    {(i.identity_gaps ?? []).length > 0 && (
                      <span className="flow-export__gaps">
                        {(i.identity_gaps ?? []).map((g) => (
                          <span key={g} className="flow-export__warn">
                            {" "}
                            {g}
                          </span>
                        ))}
                        <span className="flow-export__warn"> Consistência visual não validada.</span>
                      </span>
                    )}
                    {i.duration_fit && i.duration_fit.fits !== true && (
                      <span className="flow-export__duration" data-testid="duration-fit">
                        <span className="flow-export__warn"> {i.duration_fit.message}</span>
                        {!i.duration_fit.status && (
                          <span className="flow-export__option" data-testid="duration-legacy">
                            {" "}
                            (Registro anterior à distinção entre duração confirmada e máxima: os 8 s eram a duração confirmada nos testes, não o máximo do
                            modelo.)
                          </span>
                        )}
                        {i.duration_fit.options.map((o) => (
                          <span key={o} className="flow-export__option">
                            {" "}
                            Opção: {o}
                          </span>
                        ))}
                      </span>
                    )}
                    {(i.excluded_references ?? []).length > 0 && (
                      <span> · fora desta operação: {(i.excluded_references ?? []).map((r) => r.role_label ?? r.entity_name).join(", ")}</span>
                    )}
                    {(i.reference_warnings ?? []).map((w) => (
                      <span key={w} className="flow-export__warn">
                        {" "}
                        Aviso: {w}
                      </span>
                    ))}
                  </li>
                ))}
              </ul>
              {item.skipped.length > 0 && (
                <details className="small">
                  <summary>Blocos que ficaram de fora</summary>
                  <ul>
                    {item.skipped.map((s) => (
                      <li key={s.block_id}>
                        Bloco {String(s.block_position).padStart(2, "0")} {s.block_title}: {s.reason}
                      </li>
                    ))}
                  </ul>
                </details>
              )}
              </details>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

interface ResultsProps {
  projectId: string;
  workspace: Workspace;
  exports: FlowExport[];
  results: Resource<GenerationResult[]>;
  onChanged: () => void;
  completedSceneIds?: ReadonlySet<string>;
}

export function FlowResultsSection({ projectId, workspace, exports, results, onChanged, completedSceneIds }: ResultsProps) {
  const notify = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const list = results.data ?? [];

  async function upload(files: FileList | null) {
    if (!files || files.length === 0) return;
    setBusy(true);
    const problems: string[] = [];
    let created = 0;
    for (const file of Array.from(files)) {
      try {
        const answer = await api.importResult(projectId, file);
        if (answer.created) created += 1;
      } catch (failure) {
        problems.push(`${file.name}: ${errorMessage(failure)}`);
      }
    }
    setErrors(problems);
    setBusy(false);
    if (input.current) input.current.value = "";
    if (created) notify(`${created} arquivo(s) importado(s) para revisar. Nada foi aprovado.`, "success");
    onChanged();
  }

  const groups = new Map<string, GenerationResult[]>();
  for (const result of list) {
    const key = result.block_id ?? "";
    groups.set(key, [...(groups.get(key) ?? []), result]);
  }
  const blockOrder = workspace.blocks.map((b) => b.id).filter((id) => groups.has(id));
  const orphanBlocks = [...groups.keys()].filter((k) => k && !blockOrder.includes(k));
  const ordered = [...(groups.has("") ? [""] : []), ...blockOrder, ...orphanBlocks];
  const renderGroup = (key: string) => {
    const items = groups.get(key) ?? [];
    const live = items.filter((r) => r.status === "needs_review" || r.status === "approved");
    const history = items.filter((result) => result.status === "rejected" || result.status === "superseded");
    const renderResult = (result: GenerationResult) => (
      <ResultCard key={`${result.id}:${result.revision}:${result.stale}`} result={result} exports={exports} onChanged={onChanged} />
    );
    const block = workspace.blocks.find((b) => b.id === key);
    return (
      <section key={key || "sem-item"} className="result-group" aria-label={block ? `Bloco ${block.position}` : "Sem item"} data-testid="result-group">
        <h4 className="subhead">
          {key === "" ? "Sem item: escolha a qual bloco cada arquivo pertence" : block ? `Bloco ${String(block.position).padStart(2, "0")} · ${block.title}` : "Bloco que não existe mais"}
        </h4>
        {key !== "" && live.length > 1 && (
          <Callout tone="warning">
            <p>Há {live.length} arquivos para este bloco. Escolha qual aprovar; os outros podem ser rejeitados e continuam na lista.</p>
          </Callout>
        )}
        <ul className="result-list">
          {live.map(renderResult)}
        </ul>
        {history.length > 0 && <details className="work-fold result-history">
          <summary>{history.length} tentativa(s) anterior(es)</summary>
          <ul className="result-list">{history.map(renderResult)}</ul>
        </details>}
      </section>
    );
  };
  // Uma tentativa nova, desatualizada ou provisória volta à vista mesmo antes da releitura da Esteira.
  const completed = new Set(ordered.filter((key) => completedSceneIds?.has(key) && !(groups.get(key) ?? []).some((result) =>
    (result.status === "needs_review" || result.status === "approved") && (result.status === "needs_review" || result.stale || result.stages?.review.status === "provisorio"),
  )));

  return (
    <Section icon={FileUp} title="2. Resultados gerados" hint="Importe os arquivos que você gerou. Cada um espera a sua revisão; rejeitados continuam na lista.">
      <div className="button-row">
        <input
          ref={input}
          type="file"
          multiple
          accept="video/mp4,video/quicktime,video/webm,image/png,image/jpeg,image/webp"
          className="sr-only"
          id="flow-results-input"
          aria-label="Arquivos gerados para importar"
          tabIndex={-1}
          data-testid="flow-results-input"
          onChange={(e) => void upload(e.target.files)}
        />
        <Button icon={Upload} disabled={busy || exports.length === 0} onClick={() => input.current?.click()}>
          Importar arquivos gerados
        </Button>
        {exports.length === 0 && <span className="small muted">Monte um pacote antes: os arquivos são ligados aos itens dele.</span>}
      </div>
      {errors.length > 0 && (
        <Callout tone="error" role="alert" title="Alguns arquivos não foram importados">
          <ul>
            {errors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </Callout>
      )}
      {list.length === 0 ? (
        <p className="small muted">Nenhum resultado importado.</p>
      ) : (
        <>
          {ordered.filter((key) => !completed.has(key)).map(renderGroup)}
          {completed.size > 0 && <details className="work-fold" data-testid="results-completed">
            <summary>{completed.size} cenas prontas</summary>
            {[...completed].map(renderGroup)}
          </details>}
        </>
      )}
    </Section>
  );
}

export function ResultCard({ result, exports, onChanged, compact = false }: { result: GenerationResult; exports: FlowExport[]; onChanged: () => void; compact?: boolean }) {
  const notify = useToast();
  const confirm = useConfirm();
  const [busy, setBusy] = useState(false);
  const { guard, blocked } = useMutationGuard();
  const off = busy || blocked(["results", "exports"]);
  const [error, setError] = useState<string | null>(null);
  const [target, setTarget] = useState("");
  const [criteria, setCriteria] = useState<CriteriaBody>({});
  const [identity, setIdentity] = useState<IdentityDraft>({});
  const [concluding, setConcluding] = useState(false);
  // Uso provisório: o resultado está liberado, mas a revisão audiovisual não foi concluída — o selo não diz “aprovado”.
  const provisional = result.stages?.review.status === "provisorio";
  // Uso provisório: os critérios ficam recolhidos até “Concluir a revisão”.
  const reviewOpen = result.stages ? result.stages.review.status === "pendente" || (provisional && concluding) : result.status !== "approved";
  // Imagem de cena (quadro): a referência aprovada de cada personagem ao lado, e a conferência dela na decisão (F2-24).
  const sceneImage = result.media_kind === "image" && result.association !== "unassigned";
  const identitySheet = useIdentitySheet(result.id, result.revision, sceneImage);
  const deciding = Boolean(result.stages && reviewOpen && result.association !== "unassigned" && !result.stale);
  const identityLeft = identityMissing(identitySheet.sheet, identity);
  const approvalBlock = !sceneImage
    ? undefined
    : identityLeft === null
      ? identitySheet.error
        ? "Sem a folha de identidade não dá para aprovar (só rejeitar)."
        : "Carregando a folha de identidade…"
      : identitySheet.sheet?.required && identityLeft.length
        ? `Confira a identidade lado a lado (ok/falha + nota) de: ${identityLeft.join(", ")}.`
        : undefined;
  const tone = provisional || result.status === "needs_review" ? "badge--needs_review" : result.status === "approved" ? "badge--approved" : "badge--rejected";
  // Aprovar = revisão concluída (todos os critérios); uso provisório exige nota; quem decide fica registrado.
  const decide = (decision: "approved" | "provisional" | "rejected", note = "", extra?: { replace: boolean }) => {
    const checks = sceneImage ? identityBody(identitySheet.sheet, identity) : [];
    const options = withCriteria(criteria, { ...(note.trim() ? { note: note.trim() } : {}), ...(extra ?? {}), ...(checks.length ? { identity: checks } : {}) });
    return options && Object.keys(options).length
      ? api.decideResult(result.id, result.revision, decision, options)
      : api.decideResult(result.id, result.revision, decision);
  };
  const DONE = {
    approved: "Resultado aprovado: revisão audiovisual concluída.",
    provisional: "Uso provisório autorizado (revisão audiovisual não concluída; não conta como validado).",
    rejected: "Resultado rejeitado (continua na lista).",
  };

  async function run(action: () => Promise<unknown>, done: string, retry?: () => Promise<unknown>): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      await guard("decideResult", ["results", "exports"], action, result.block_id ?? null);
      notify(done, "success");
      onChanged();
      return true;
    } catch (failure) {
      if (failure instanceof ApiError && failure.code === "already_approved") {
        setBusy(false);
        const ok = await confirm({
          title: "Trocar o resultado aprovado deste bloco?",
          body: "O aprovado atual fica marcado como substituído e continua na lista.",
          confirmLabel: "Trocar",
          tone: "approve",
        });
        return ok && retry ? run(retry, `${done} O anterior foi substituído.`) : false;
      }
      setError(failure instanceof ApiError && failure.isConflict ? "Este resultado mudou em outra janela. Nada foi gravado; recarregue." : errorMessage(failure));
      setBusy(false);
      return false;
    }
  }

  return (
    <li className={cx("card result-card", `result-card--${result.status}`)} data-testid="result-card">
      <div className="result-card__media">
        {result.media_kind === "video" ? (
          <video src={urls.result(result.id)} controls preload="metadata" muted aria-label={`Vídeo ${result.original_name ?? ""}`} />
        ) : (
          <img src={urls.result(result.id)} alt={`Imagem gerada ${result.original_name ?? ""}`} loading="lazy" />
        )}
      </div>
      <div className="result-card__body">
        <div className="result-card__head">
          <span className={cx("badge", tone)} data-testid="result-badge">
            {provisional ? "uso provisório" : result.status_label}
          </span>
          <span className="small mono">{result.original_name ?? "sem nome"}</span>
        </div>
        <p className="small muted">
          {result.item_code ? `Item ${result.item_code} da exportação ${result.export_code}` : "Sem item"}
          {result.association === "chosen" ? " (escolhido por você)" : result.association === "matched" ? " (pelo nome do arquivo)" : ""}
          {result.media_kind === "video" &&
            ` · ${secs(result.duration_us)} de ${secs(result.planned_duration_us)} planejados${
              result.has_audio
                ? result.audio_default === "preserve"
                  ? " · tem áudio (preservado na montagem, no lugar do original; altere em Montagem)"
                  : " · tem áudio (fica mudo na montagem)"
                : ""
            }`}
        </p>
        {result.speech_end_us != null && (
          <p
            className={cx("small", result.planned_duration_us != null && result.speech_end_us > result.planned_duration_us ? "result-card__warn" : "muted")}
            data-testid="speech-end"
          >
            A última fala termina em {secs(result.speech_end_us)}
            {result.planned_duration_us != null && result.speech_end_us > result.planned_duration_us
              ? ` — depois dos ${secs(result.planned_duration_us)} do bloco: num corte cego a última fala seria perdida.`
              : "."}
          </p>
        )}
        {result.duration_delta_us != null && result.duration_delta_us < 0 && (
          <p className="small result-card__warn">Mais curto que o planejado em {secs(-result.duration_delta_us)}.</p>
        )}
        {result.association_note && <p className="small muted">{result.association_note}</p>}
        {result.stale && <p className="small result-card__warn">Desatualizado: {result.stale_reason}</p>}
        {result.media_check === "invalid" && (
          <p className="small result-card__warn" data-testid="result-invalid">
            Arquivo inválido: {result.media_problem ?? "não pode ser aprovado. Substitua o arquivo."}
          </p>
        )}
        {result.media_check === "unchecked" && (
          <p className="small muted">Vídeo ainda não conferido (o FFmpeg faltou); o estúdio confere de novo ao aprovar.</p>
        )}
        {result.decision_note && <p className="small">Nota: {result.decision_note}</p>}
        {result.media_kind === "video" && result.media_check !== "invalid" && <VideoReviewPanel targetId={result.id} />}
        {result.stages && (
          <ResultStagesPanel
            stages={result.stages}
            mediaKind={result.media_kind}
            busy={off}
            onReceipt={(body) => run(() => api.setResultReceipt(result.id, body), "Recibo gravado (o recibo não aprova).")}
            criteria={criteria}
            onCriteria={reviewOpen ? setCriteria : undefined}
            compact={compact}
          />
        )}
        {sceneImage && (
          <IdentityCompare sheet={identitySheet.sheet} error={identitySheet.error} draft={identity} onDraft={deciding ? setIdentity : undefined} />
        )}
        {result.association === "unassigned" && (
          <div className="button-row">
            <label className="field field--inline">
              <span className="field__label">Item</span>
              <select value={target} onChange={(e) => setTarget(e.target.value)}>
                <option value="">Escolha…</option>
                {exports.flatMap((exp) =>
                  exp.items.map((i) => (
                    <option key={`${exp.id}:${i.code}`} value={`${exp.id}:${i.code}`}>
                      {`${exp.code} · ${i.code} · ${i.block_title}`}
                    </option>
                  )),
                )}
              </select>
            </label>
            <Button
              disabled={off || !target}
              onClick={() => {
                const [exportId, code] = target.split(":");
                void run(() => api.assignResult(result.id, result.revision, exportId!, code!), "Arquivo ligado ao item.");
              }}
            >
              Ligar ao item
            </Button>
          </div>
        )}
        {provisional && !concluding && result.association !== "unassigned" && !result.stale ? (
          <ConcludeReview busy={off} onOpen={() => setConcluding(true)} />
        ) : deciding && result.stages ? (
          <ReviewDecision
            stages={result.stages}
            criteria={criteria}
            busy={off}
            noun={result.original_name ?? result.id}
            approvalBlock={approvalBlock}
            onDecide={(decision, note) =>
              void run(() => decide(decision, note), DONE[decision], () => decide(decision, note, { replace: true }))
            }
          />
        ) : (
          result.status !== "rejected" && (
            <div className="button-row">
              <Button variant="ghost" icon={X} disabled={off} onClick={() => void run(() => decide("rejected"), DONE.rejected)}>
                Rejeitar
              </Button>
            </div>
          )
        )}
        {error && <p className="field-error">{error}</p>}
      </div>
    </li>
  );
}
