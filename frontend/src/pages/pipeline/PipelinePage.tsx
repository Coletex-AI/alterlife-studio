// Esteira por cena: História → Biblioteca → Prompts → Produção numa visão só. Cada cena mostra o estado de cada etapa,
// o bloqueio concreto e a próxima ação; as escolhas que faltam ficam na própria cena; o lote executa a próxima ação das
// cenas marcadas pelos mecanismos de sempre (títulos, Biblioteca, proposta pela leitura, aceite, atualização, decisões,
// revisão em conjunto, exportação), com o resumo antes. "Pacote pronto para gerar" não é "vídeo gerado e validado".
import { Download, GitFork, ListChecks, Pencil, Play, Upload } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type {
  AppearanceChoice,
  AppearanceDecision,
  CriteriaBody,
  ImageResult,
  FlowCapability,
  PipelineChoice,
  PipelineRunResult,
  PipelineScene,
  PipelineStage,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { RequirementsFields, ResultStagesPanel, ReviewDecision, toRequirements, withCriteria, type RequirementsDraft } from "../../components/ResultStages";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Button, Callout, cx } from "../../components/ui";
import { formatDateTime, formatRange } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { AdaptationPanel } from "./AdaptationPanel";

const STATUS: Record<PipelineStage["status"], string> = {
  ok: "em dia",
  pronto: "pronto para executar",
  escolha: "falta escolher",
  bloqueado: "bloqueado",
  externo: "fora do estúdio",
  espera: "aguarda a etapa anterior",
};
const PRODUCTION: Record<PipelineScene["production"], string> = {
  sem_pacote: "Sem pacote para o Flow",
  pacote_pronto: "Pacote pronto para gerar",
  pacote_desatualizado: "Pacote antigo desatualizado (o prompt mudou depois)",
  video_em_revisao: "Vídeo gerado, aguardando revisão em Produção",
  video_provisorio: "Vídeo em uso provisório (revisão audiovisual não concluída)",
  video_validado: "Vídeo gerado e validado (revisão audiovisual concluída)",
};
const pad = (n: number) => String(n).padStart(2, "0");
type Unlinked = { file: File; kind: "image" | "video"; target: string };
type Answers = Record<string, Record<string, { value: string; note: string }>>;

function areaLink(projectId: string, area?: string | null, blockId?: string): string | null {
  if (area === "historia") return paths.story(projectId);
  if (area === "biblioteca") return paths.library(projectId);
  if (area === "prompts") return paths.prompts(projectId, blockId);
  if (area === "producao") return paths.production(projectId);
  return null;
}

/** A cena entra no lote quando a próxima ação não pede escolha, ou quando as escolhas necessárias foram feitas. */
function ready(scene: PipelineScene, answers: Answers): boolean {
  if (!scene.next) return false;
  if (!scene.next.needs_choice) return true;
  const given = answers[scene.block_id] ?? {};
  if (scene.next.kind === "aplicar_biblioteca") {
    return scene.choices.filter((c) => c.kind === "biblioteca").every((c) => given[c.key]?.value);
  }
  if (scene.next.kind === "decidir_referencias") {
    return scene.choices.filter((c) => c.kind === "referencia").every((c) => given[c.key]?.value);
  }
  return scene.choices.some((c) => c.kind !== "biblioteca" && given[c.key]?.value.trim());
}

function answerLabel(choice: PipelineChoice, value: string): string {
  return choice.options.find((o) => o.value === value)?.label ?? value;
}

function ChoiceBox({
  scene,
  choice,
  answer,
  onChange,
}: {
  scene: PipelineScene;
  choice: PipelineChoice;
  answer?: { value: string; note: string };
  onChange: (value: string, note: string) => void;
}) {
  const name = `escolha-${scene.block_id}-${choice.key}`;
  return (
    <fieldset className="pipeline-choice" data-testid="pipeline-choice">
      <legend>
        <strong>{choice.label}</strong> — {choice.question}
      </legend>
      {choice.context.length > 0 && (
        <ul className="small pipeline-choice__context">
          {choice.context.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
      )}
      {choice.options.length > 0 ? (
        <div className="pipeline-choice__options">
          {choice.options.map((o) => (
            <label key={o.value} className="check small">
              <input type="radio" name={name} checked={answer?.value === o.value} onChange={() => onChange(o.value, answer?.note ?? "")} /> {o.label}
            </label>
          ))}
        </div>
      ) : (
        <label className="field small">
          <span>{choice.suggestion ? "Valor (sugestão já preenchida; edite se precisar)" : "Valor"}</span>
          <textarea rows={2} aria-label={`${choice.label} da cena ${pad(scene.position)}`} value={answer?.value ?? ""} onChange={(e) => onChange(e.target.value, answer?.note ?? "")} />
        </label>
      )}
      {(choice.kind === "duvida" || choice.kind === "referencia") && (
        <label className="field small">
          <span>Nota da decisão (opcional)</span>
          <input
            aria-label={choice.kind === "duvida" ? `Nota da dúvida da cena ${pad(scene.position)}` : `Nota da decisão: ${choice.label}`}
            value={answer?.note ?? ""}
            onChange={(e) => onChange(answer?.value ?? "", e.target.value)}
          />
        </label>
      )}
      {choice.kind === "referencia" && (
        <p className="small muted">Uma decisão por aparência: vale para todas as cenas que a usam. Nenhuma opção valida a consistência visual.</p>
      )}
    </fieldset>
  );
}

function SceneCard({
  projectId,
  scene,
  selected,
  onSelect,
  answers,
  onAnswer,
}: {
  projectId: string;
  scene: PipelineScene;
  selected: boolean;
  onSelect: (on: boolean) => void;
  answers: Answers;
  onAnswer: (key: string, value: string, note: string) => void;
}) {
  const warnings = scene.stages.flatMap((s) => s.warnings.map((w) => `${s.label}: ${w}`));
  const isReady = ready(scene, answers);
  // Preparar referências: o que pode ser gerado agora e o que aguarda uma referência aprovada, sem abrir os detalhes.
  const images = scene.stages.find((s) => s.key === "imagens");
  return (
    <li className={cx("card pipeline-scene", scene.next && "pipeline-scene--action")} data-testid="pipeline-scene">
      <div className="pipeline-scene__head">
        {scene.stages[0]?.status === "ok" ? (
          <label className="check">
            <input type="checkbox" checked={selected} onChange={(e) => onSelect(e.target.checked)} aria-label={`Cena ${pad(scene.position)} no lote`} />
          </label>
        ) : null}
        <span className="mono">Cena {pad(scene.position)}</span>
        <strong data-testid="pipeline-scene-title" title="Título de produção: o mesmo do texto de geração e do pacote">
          {scene.production_title ?? scene.title}
        </strong>
        <span className="mono muted small">{formatRange(scene.start_us, scene.end_us)}</span>
        {scene.production_title && scene.production_title !== scene.title && (
          <span className="small muted pipeline-scene__original" data-testid="pipeline-scene-original">
            Título original (leitura): {scene.title}
          </span>
        )}
      </div>
      <ol className="pipeline-stages" aria-label="Etapas">
        {scene.stages.map((s) => (
          <li key={s.key} className={cx("pipeline-stage", `pipeline-stage--${s.status}`)} data-testid="pipeline-stage" data-status={s.status} title={`${s.label}: ${s.summary}`}>
            <span className="pipeline-stage__label">{s.label}</span>
            <span className="pipeline-stage__status small">{STATUS[s.status]}</span>
          </li>
        ))}
      </ol>
      {scene.blocker && (
        <p className="small pipeline-scene__blocker" data-testid="pipeline-blocker">
          <strong>Bloqueio:</strong> {scene.blocker}
        </p>
      )}
      {scene.next && (
        <div className="small pipeline-scene__next">
          <strong>Próxima ação:</strong> {scene.next.label}
          {scene.next.needs_choice && !isReady && <span className="pipeline-warn"> — escolha abaixo para incluir no lote</span>}
          {scene.next.summary.length > 0 && (
            <ul>
              {scene.next.summary.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {images && images.status !== "ok" && images.details.length > 0 && (
        <div className="small pipeline-scene__images" data-testid="pipeline-images">
          <strong>Imagens da cena:</strong>
          <ul>
            {images.details.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </div>
      )}
      {scene.choices.map((c) => (
        <ChoiceBox key={c.key} scene={scene} choice={c} answer={answers[scene.block_id]?.[c.key]} onChange={(value, note) => onAnswer(c.key, value, note)} />
      ))}
      <p className={cx("small pipeline-production", `pipeline-production--${scene.production}`)} data-testid="pipeline-production">
        <strong>Produção:</strong> {PRODUCTION[scene.production]}
        {scene.package && (
          <>
            {" "}
            ({scene.package.code}, {scene.package.item_code}, {scene.package.model ?? "modelo não informado"}, referências {scene.package.reference_mode})
            {scene.production === "pacote_pronto" && " — vídeo ainda não gerado"}
          </>
        )}
      </p>
      {warnings.length > 0 && (
        <ul className="small pipeline-warn pipeline-scene__warnings">
          {warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}
      <details className="small">
        <summary>Etapas em detalhe</summary>
        <dl className="pipeline-detail">
          {scene.stages.map((s) => {
            const link = areaLink(projectId, s.area, scene.block_id);
            return (
              <div key={s.key}>
                <dt>
                  {s.label} · {STATUS[s.status]}
                </dt>
                <dd>
                  {s.summary}
                  {link && (
                    <>
                      {" "}
                      <NavLink to={link}>abrir</NavLink>
                    </>
                  )}
                  {s.details.length > 0 && (
                    <ul>
                      {s.details.map((d) => (
                        <li key={d}>{d}</li>
                      ))}
                    </ul>
                  )}
                </dd>
              </div>
            );
          })}
        </dl>
      </details>
    </li>
  );
}

/** Rever a decisão sobre a imagem principal de uma aparência: a escolha atual, as cenas e o que a mudança desatualiza. */
function AppearanceDecisions({ projectId, items, onChanged }: { projectId: string; items: AppearanceDecision[]; onChanged: () => void }) {
  const notify = useToast();
  const [open, setOpen] = useState<string | null>(null);
  const [choice, setChoice] = useState<AppearanceChoice | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function start(d: AppearanceDecision) {
    setOpen(d.key);
    setChoice(null);
    setNote("");
    setError(null);
  }

  async function confirm(d: AppearanceDecision) {
    if (!choice || choice === d.decision) return;
    setBusy(true);
    setError(null);
    try {
      await api.decideAppearanceReference(projectId, { entity_id: d.entity_id, variant_id: d.variant_id, decision: choice, note: note.trim() || null });
      notify(`Decisão de “${d.variant_name}” revista: ${d.options.find((o) => o.value === choice)?.label ?? choice}. A anterior fica no histórico.`, "success");
      setOpen(null);
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card small pipeline-decisions" data-testid="pipeline-appearance-decisions" aria-labelledby="pipeline-decisions-title">
      <h2 id="pipeline-decisions-title">Imagem principal por aparência (decisões)</h2>
      <p className="muted">
        Aparências sem imagem própria: a decisão vale para todas as cenas que usam a aparência. Mudar desatualiza os prompts e os pacotes que levam a
        imagem principal; a Esteira atualiza, pede a aprovação e exporta de novo. Nada é apagado: a decisão anterior fica no histórico e o pacote antigo,
        marcado como substituído. Nenhuma opção valida a consistência visual.
      </p>
      <ul className="pipeline-decisions__list">
        {items.map((d) => (
          <li key={d.key} data-testid="appearance-decision">
            <strong>
              {d.entity_name} — aparência “{d.variant_name}”
            </strong>
            <div data-testid="appearance-decision-current">
              Escolha atual: <strong>{d.decision_label}</strong> · {d.actor} ({d.actor_kind === "agent" ? "agente" : "usuário"}), {formatDateTime(d.at)}
              {d.note && ` — “${d.note}”`}
            </div>
            <div className="muted">Imagem avaliada (aparência principal): {d.images.join(", ")}</div>
            <div data-testid="appearance-decision-scenes">Cenas que usam esta aparência: {d.scenes.length ? d.scenes.map(pad).join(", ") : "nenhuma"}</div>
            {d.history.length > 0 && (
              <details>
                <summary>Decisões anteriores ({d.history.length})</summary>
                <ul>
                  {d.history.map((h) => (
                    <li key={`${h.at}-${h.decision}`}>
                      {formatDateTime(h.at)} · {h.label} · {h.actor}
                      {h.note && ` — “${h.note}”`}
                    </li>
                  ))}
                </ul>
              </details>
            )}
            {open !== d.key ? (
              <div className="button-row">
                <Button size="sm" variant="secondary" icon={Pencil} onClick={() => start(d)}>
                  Rever decisão
                </Button>
              </div>
            ) : (
              <fieldset className="pipeline-choice" data-testid="appearance-decision-form">
                <legend>
                  Rever a decisão: {d.entity_name} — “{d.variant_name}”
                </legend>
                <div className="pipeline-choice__options">
                  {d.options.map((o) => (
                    <label key={o.value} className="check small">
                      <input type="radio" name={`rever-${d.key}`} checked={choice === o.value} onChange={() => setChoice(o.value)} /> {o.label}
                      {o.value === d.decision && <span className="muted"> (escolha atual)</span>}
                    </label>
                  ))}
                </div>
                <label className="field small">
                  <span>Nota da decisão (opcional)</span>
                  <input aria-label={`Nota da nova decisão: ${d.variant_name}`} value={note} onChange={(e) => setNote(e.target.value)} />
                </label>
                {choice && choice !== d.decision && (
                  <div data-testid="appearance-decision-preview">
                    <strong>Ao confirmar:</strong>
                    <ul>
                      <li>{d.effects[choice]}</li>
                      {d.affected.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {error && <p className="field-error">{error}</p>}
                <div className="button-row">
                  <Button size="sm" variant="primary" disabled={busy || !choice || choice === d.decision} onClick={() => void confirm(d)}>
                    Confirmar a mudança
                  </Button>
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => setOpen(null)}>
                    Cancelar
                  </Button>
                </div>
              </fieldset>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Uma tentativa de imagem gerada fora: os três estados, o recibo e a revisão audiovisual (usuário ou agente). */
function ImageAttempt({ result, onChanged }: { result: ImageResult; onChanged: () => void }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [criteria, setCriteria] = useState<CriteriaBody>({});
  const review = result.stages.review;

  async function act(action: () => Promise<unknown>, done: string): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      await action();
      notify(done, "success");
      onChanged();
      return true;
    } catch (failure) {
      setError(errorMessage(failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  function decide(decision: "approved" | "provisional" | "rejected", note: string) {
    const marked = withCriteria(criteria, {});
    return act(
      () => api.reviewAssetResult(result.id, { expected_revision: result.reference_revision!, decision, criteria: marked?.criteria, note: note.trim() || null }),
      { approved: "Imagem aprovada: revisão concluída.", provisional: "Uso provisório autorizado (revisão não concluída).", rejected: "Imagem rejeitada (continua no histórico)." }[decision],
    );
  }
  const open = review.status === "pendente" || review.status === "provisorio";

  return (
    <li className="card pipeline-attempt" data-testid="image-attempt">
      <div className="pipeline-attempt__head">
        <img src={urls.asset(result.asset_id)} alt={`Tentativa ${result.attempt ?? "sem número"}: ${result.label}`} loading="lazy" />
        <span>
          <strong>Tentativa {result.attempt ?? "(número desconhecido)"}</strong> · {formatDateTime(result.created_at)} · {review.status_label}
        </span>
      </div>
      <ResultStagesPanel
        stages={result.stages}
        mediaKind="image"
        busy={busy}
        onReceipt={(body) => act(() => api.setAssetReceipt(result.id, body), "Recibo gravado (o recibo não aprova).")}
        criteria={criteria}
        onCriteria={open ? setCriteria : undefined}
      />
      {open && result.reference_revision != null && (
        <ReviewDecision stages={result.stages} criteria={criteria} busy={busy} noun={result.label} onDecide={(decision, note) => void decide(decision, note)} />
      )}
      {result.stages.technical.status === "bloqueada" && open && (
        <p className="small result-card__warn" data-testid="attempt-blocked">
          Não aprova: {result.stages.technical.blocking.join("; ")}
        </p>
      )}
      {error && <p className="field-error">{error}</p>}
    </li>
  );
}

export function PipelinePage({ projectId }: { projectId: string }) {
  const notify = useToast();
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:esteira-ws`);
  const [version, setVersion] = useState(0);
  const pipeline = useResource(() => api.pipeline(projectId), `${projectId}:esteira:${version}`);
  const runs = useResource(() => api.pipelineRuns(projectId), `${projectId}:esteira-runs:${version}`);
  const [answers, setAnswers] = useState<Answers>({});
  const [unselected, setUnselected] = useState<Set<string>>(new Set());
  const [showAll, setShowAll] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PipelineRunResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [caps, setCaps] = useState<FlowCapability[] | null>(null);
  const [model, setModel] = useState<string | null>(null);
  const [mode, setMode] = useState<"reconstruction" | "adaptation" | null>(null);
  const [together, setTogether] = useState(true);
  const [requirements, setRequirements] = useState<RequirementsDraft>({ width: "", height: "", maxSeconds: "" });
  const [deriving, setDeriving] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [imported, setImported] = useState<string[]>([]);
  const [unlinked, setUnlinked] = useState<Unlinked[]>([]);
  const data = pipeline.data;

  // Campo com sugestão (ex.: Estilo já aprovado em outras cenas) começa preenchido; a pessoa pode editar.
  useEffect(() => {
    if (!data) return;
    setAnswers((current) => {
      const next = { ...current };
      for (const s of data.scenes) {
        for (const c of s.choices) {
          if (c.suggestion && !next[s.block_id]?.[c.key]) next[s.block_id] = { ...(next[s.block_id] ?? {}), [c.key]: { value: c.suggestion, note: "" } };
        }
      }
      return next;
    });
    setModel((m) => m ?? data.export_defaults.model ?? null);
    setMode((m) => m ?? ((data.export_defaults.mode as "reconstruction" | "adaptation" | null) ?? "reconstruction"));
  }, [data]);

  const batch = useMemo(
    () => (data ? data.scenes.filter((s) => s.next && !unselected.has(s.block_id) && ready(s, answers)) : []),
    [data, unselected, answers],
  );
  const hasExport = batch.some((s) => s.next?.kind === "exportar");
  const hasImageExport = batch.some((s) => s.next?.kind === "exportar_imagens");
  useEffect(() => {
    if (hasExport && caps === null) void api.flowCapabilities().then(setCaps, () => setCaps([]));
  }, [hasExport, caps]);

  if (!workspace.data || !data) {
    return (
      <div className="page" role="status">
        {workspace.error || pipeline.error ? (
          <Callout tone="error" title="Não foi possível abrir a esteira." role="alert">
            <p>{errorMessage(workspace.error ?? pipeline.error)}</p>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  const read = data.scenes.filter((s) => s.stages[0]?.status === "ok");
  const trecho = read.filter((s) => !unselected.has(s.block_id));
  const project = workspace.data.project;
  const shown = showAll ? data.scenes : read;
  const groups = new Map<string, PipelineScene[]>();
  for (const s of batch) groups.set(s.next!.label, [...(groups.get(s.next!.label) ?? []), s]);
  const count = (k: PipelineScene["production"]) => data.scenes.filter((s) => s.production === k).length;

  function answer(blockId: string, key: string, value: string, note: string) {
    // Imagem de outra aparência: a decisão é da aparência, então vale em todas as cenas que fazem a mesma pergunta.
    const shared = data?.scenes.some((s) => s.block_id === blockId && s.choices.some((c) => c.key === key && c.kind === "referencia"));
    const targets = shared ? (data?.scenes ?? []).filter((s) => s.choices.some((c) => c.key === key && c.kind === "referencia")).map((s) => s.block_id) : [blockId];
    setAnswers((current) => {
      const next = { ...current };
      for (const id of targets) next[id] = { ...(next[id] ?? {}), [key]: { value, note } };
      return next;
    });
  }

  async function derive() {
    if (!deriving?.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const out = await api.deriveProject(projectId, deriving.trim());
      notify(out.message, "success");
      window.location.hash = paths.pipeline(out.project_id);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function importFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setImporting(true);
    const lines: string[] = [];
    const all = Array.from(files);
    const receipts = all.filter((f) => /\.json$/i.test(f.name));
    const pending: Unlinked[] = [];
    // Primeiro a mídia (imagens e vídeos), depois os recibos em JSON, que se ligam ao arquivo pelo SHA-256.
    for (const file of all.filter((f) => !receipts.includes(f))) {
      const kind = file.type.startsWith("video/") || /\.(mp4|mov|webm)$/i.test(file.name) ? "video" : "image";
      const prefix = /AL-[0-9a-z]{6}-([RB])\d{2,3}/i.exec(file.name);
      if (!prefix) {
        pending.push({ file, kind, target: "" });
        lines.push(`… ${file.name}: sem o prefixo do item — escolha abaixo a qual item ele pertence`);
        continue;
      }
      try {
        if (prefix[1]!.toUpperCase() === "R") {
          const out = await api.importAssetResult(projectId, file);
          lines.push(`✓ ${file.name}: ${out.message}`);
        } else {
          const out = await api.importResult(projectId, file);
          const where = out.result.block_position ? ` para o bloco ${pad(out.result.block_position)}` : "";
          lines.push(`✓ ${file.name}: vídeo ${out.created ? "recebido" : "já estava no estúdio"}${where}; revisão em Produção.`);
        }
      } catch (failure) {
        lines.push(`✗ ${file.name}: ${errorMessage(failure)}`);
      }
    }
    for (const file of receipts) {
      try {
        const out = await api.applyReceiptDocument(projectId, file);
        lines.push(`✓ ${file.name}: ${out.message} O recibo não aprova.`);
      } catch (failure) {
        lines.push(`✗ ${file.name}: ${errorMessage(failure)}`);
      }
    }
    setImported(lines);
    setUnlinked((current) => [...current, ...pending]);
    setImporting(false);
    setVersion((v) => v + 1);
  }

  async function importLinked(entry: Unlinked) {
    const [first, item] = entry.target.split("|");
    try {
      if (entry.kind === "image") {
        const out = await api.importAssetResult(projectId, entry.file, undefined, { package: first!, item: item! });
        setImported((lines) => [...lines, `✓ ${entry.file.name}: ${out.message}`]);
      } else {
        const out = await api.importResult(projectId, entry.file, { exportId: first!, item: item! });
        setImported((lines) => [...lines, `✓ ${entry.file.name}: vídeo ligado à mão ao item ${out.result.item_code}; revisão em Produção.`]);
      }
      setUnlinked((current) => current.filter((u) => u !== entry));
      setVersion((v) => v + 1);
    } catch (failure) {
      setImported((lines) => [...lines, `✗ ${entry.file.name}: ${errorMessage(failure)}`]);
    }
  }

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const out = await api.runPipeline(projectId, {
        block_ids: batch.map((s) => s.block_id),
        expected: Object.fromEntries(batch.map((s) => [s.block_id, s.next!.kind])),
        choices: batch.flatMap((s) =>
          s.choices
            .filter((c) => answers[s.block_id]?.[c.key]?.value.trim() && (s.next!.kind === "aplicar_biblioteca") === (c.kind === "biblioteca"))
            .map((c) => ({ block_id: s.block_id, kind: c.kind, key: c.key, value: answers[s.block_id]![c.key]!.value, note: answers[s.block_id]![c.key]!.note || null })),
        ),
        export_model: model,
        export_mode: mode,
        ...(hasExport || hasImageExport ? { export_requirements: toRequirements(requirements, hasExport) } : {}),
        export_together: together,
        trecho_ids: trecho.map((s) => s.block_id),
      });
      setResult(out);
      setAnswers({});
      notify(out.message, out.steps.every((s) => s.ok) ? "success" : "info");
      setVersion((v) => v + 1);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page pipeline-page">
      <ProjectCrumbs projectId={projectId} name={workspace.data.project.name} page="Esteira" />
      <header className="page-header">
        <div>
          <h1>Esteira</h1>
          <p className="page-header__lead">
            Cada cena da leitura aceita ao pacote para o Flow: o estado de cada etapa, o que trava agora e a próxima ação. O lote executa só o que já
            tem decisão, pelos mecanismos de sempre, e mostra antes o que vai aplicar. Nada é gerado aqui.
          </p>
        </div>
        <p className="library-summary mono" data-testid="pipeline-counts">
          {read.length} de {data.scenes.length} cenas com leitura · {count("pacote_pronto")} pacote(s) pronto(s) para gerar · {count("video_validado")} vídeo(s)
          validado(s) · {data.scenes.filter((s) => s.next).length} com próxima ação
        </p>
      </header>
      <ProjectNav projectId={projectId} area="esteira" />

      {project.derived_from_project_id ? (
        <p className="small card" data-testid="pipeline-derived">
          <GitFork aria-hidden="true" size={15} /> Adaptação derivada de “{project.derived_from_name ?? "projeto de origem"}”: mídia e frames por vínculo, leitura copiada; o
          projeto de origem não muda. <NavLink to={paths.pipeline(project.derived_from_project_id)}>abrir a origem</NavLink>
        </p>
      ) : (
        <div className="button-row small">
          {deriving === null ? (
            <Button size="sm" variant="ghost" icon={GitFork} onClick={() => setDeriving(`${project.name} — adaptação`)}>
              Criar adaptação (projeto derivado)
            </Button>
          ) : (
            <>
              <label className="field">
                <span>Nome do projeto derivado</span>
                <input aria-label="Nome do projeto derivado" value={deriving} onChange={(e) => setDeriving(e.target.value)} />
              </label>
              <Button size="sm" variant="primary" icon={GitFork} disabled={busy} onClick={() => void derive()}>
                Criar projeto derivado
              </Button>
              <span className="muted">Mídia por vínculo (sem copiar arquivos); cenas, falas e leitura copiadas; aprovações não são herdadas.</span>
            </>
          )}
        </div>
      )}

      {data.adaptation && <AdaptationPanel projectId={projectId} onChanged={async () => setVersion((v) => v + 1)} />}

      <section className="card pipeline-batch" data-testid="pipeline-batch" aria-labelledby="pipeline-batch-title">
        <h2 id="pipeline-batch-title">
          <ListChecks aria-hidden="true" size={18} /> Próximo lote ({batch.length} cena(s))
        </h2>
        {batch.length === 0 ? (
          <p className="small muted">Nada pronto para executar agora: veja o bloqueio de cada cena (escolhas que faltam ficam na própria cena).</p>
        ) : (
          <ul className="small">
            {[...groups.entries()].map(([label, scenes]) => (
              <li key={label}>
                <strong>
                  {label} — {scenes.length === 1 ? "cena" : "cenas"} {scenes.map((s) => pad(s.position)).join(", ")}
                </strong>
                <ul>
                  {scenes.flatMap((s) => [
                    ...s.next!.summary.map((line) => <li key={`${s.block_id}:${line}`}>Cena {pad(s.position)}: {line}</li>),
                    ...s.choices
                      .filter((c) => answers[s.block_id]?.[c.key]?.value.trim())
                      .map((c) => (
                        <li key={`${s.block_id}:escolha:${c.key}`}>
                          Cena {pad(s.position)} — decisão: {c.label.replace(/ \([^)]*\)$/, "")}: {answerLabel(c, answers[s.block_id]![c.key]!.value)}
                        </li>
                      )),
                  ])}
                </ul>
              </li>
            ))}
          </ul>
        )}
        <label className="check small">
          <input type="checkbox" checked={together} onChange={(e) => setTogether(e.target.checked)} aria-label="Pacote único do trecho" /> Pacote único do trecho (
          {trecho.length} cena(s) marcadas): a exportação leva também as que já têm pacote atual; o pacote antigo fica marcado como substituído
        </label>
        {(hasExport || hasImageExport) && <RequirementsFields value={requirements} onChange={setRequirements} video={hasExport} />}
        {hasExport && (
          <div className="button-row small">
            <label className="field">
              <span>Modelo do Flow</span>
              <select value={model ?? ""} onChange={(e) => setModel(e.target.value || null)} aria-label="Modelo do Flow">
                <option value="">não informado</option>
                {(caps ?? []).filter((c) => c.operation === "video").map((c) => (
                  <option key={c.key} value={c.key}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Modo</span>
              <select value={mode ?? "reconstruction"} onChange={(e) => setMode(e.target.value as "reconstruction" | "adaptation")} aria-label="Modo do pacote">
                <option value="reconstruction">Reconstrução</option>
                <option value="adaptation">Adaptação</option>
              </select>
            </label>
            {data.export_defaults.from_export && <span className="muted">padrão do último pacote ({data.export_defaults.from_export})</span>}
          </div>
        )}
        <div className="button-row">
          <Button variant="primary" icon={Play} disabled={busy || batch.length === 0} onClick={() => void run()}>
            Executar lote ({batch.length})
          </Button>
          <span className="small muted">Uma ação por cena por vez; cada execução fica registrada com quem executou.</span>
        </div>
        {error && <p className="field-error">{error}</p>}
        {result && (
          <Callout tone={result.steps.every((s) => s.ok) ? "success" : "warning"} testId="pipeline-result" title={result.message}>
            <ul className="small">
              {result.steps.map((s) => (
                <li key={s.kind}>
                  {s.ok ? "✓" : "✗"} {s.message}
                  {s.details.length > 0 && (
                    <ul>
                      {s.details.map((d) => (
                        <li key={d}>{d}</li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
              {result.skipped.map((s) => (
                <li key={s}>De fora: {s}</li>
              ))}
            </ul>
          </Callout>
        )}
      </section>

      <div className="button-row small">
        <label className="check">
          <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} /> Mostrar também as {data.scenes.length - read.length} cenas sem
          leitura aceita
        </label>
      </div>
      <ol className="pipeline-scenes">
        {shown.map((s) => (
          <SceneCard
            key={s.block_id}
            projectId={projectId}
            scene={s}
            selected={!unselected.has(s.block_id)}
            onSelect={(on) =>
              setUnselected((current) => {
                const next = new Set(current);
                if (on) next.delete(s.block_id);
                else next.add(s.block_id);
                return next;
              })
            }
            answers={answers}
            onAnswer={(key, value, note) => answer(s.block_id, key, value, note)}
          />
        ))}
      </ol>

      {(data.appearance_decisions ?? []).length > 0 && (
        <AppearanceDecisions projectId={projectId} items={data.appearance_decisions!} onChanged={() => setVersion((v) => v + 1)} />
      )}

      {((data.image_packages ?? []).length > 0 || data.scenes.some((s) => s.package)) && (
        <section className="card small pipeline-images" data-testid="pipeline-image-packages">
          <h2>Gerar fora e importar o resultado</h2>
          <p className="muted">
            Gere cada item fora do estúdio (Flow, ou o executor externo) com os anexos na ordem do pacote e salve o arquivo começando pelo prefixo do item
            (ex.: AL-abc123-R01_tentativa1.png ou AL-abc123-B07_tentativa1.mp4). Importe aqui imagens, vídeos e, se houver, o recibo em JSON ao lado. Sem o
            prefixo, escolha o item. Cada resultado mostra o que chegou, a verificação técnica e a revisão audiovisual. A imagem é revisada aqui ou no conjunto;
            o vídeo, em Produção.
          </p>
          <ul>
            {(data.image_packages ?? []).map((x, i) => (
              <li key={x.id} data-testid="pipeline-image-package">
                <strong className="mono">{x.code}</strong> · {formatDateTime(x.created_at)}
                {x.superseded_by_code ? (
                  <span className="pipeline-warn"> · substituído pelo pacote {x.superseded_by_code} — não use para gerar</span>
                ) : i > 0 ? (
                  " · anterior"
                ) : (
                  ""
                )}{" "}
                <a className="btn btn--ghost btn--sm" href={urls.assetPackage(x.id)} download>
                  <Download aria-hidden="true" size={14} /> Baixar
                </a>
                <ul>
                  {x.items.map((it) => {
                    const attempts = (data.image_results ?? []).filter((r) => r.export_code === x.code && r.item_code === it.code);
                    return (
                      <li key={it.code}>
                        <code>{it.file_prefix}</code> · {it.label}
                        {it.stale_reason ? (
                          <span className="pipeline-warn"> — desatualizado: {it.stale_reason}</span>
                        ) : it.replaced_by ? (
                          <span className="muted"> — vai também no pacote {it.replaced_by}</span>
                        ) : null}
                        {attempts.length > 0 && (
                          <ul className="pipeline-attempts" aria-label={`Tentativas de ${it.file_prefix}`}>
                            {attempts.map((r) => (
                              <ImageAttempt key={r.id} result={r} onChanged={() => setVersion((v) => v + 1)} />
                            ))}
                          </ul>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </li>
            ))}
          </ul>
          <label className="btn btn--secondary btn--sm">
            <Upload aria-hidden="true" size={14} /> {importing ? "Importando…" : "Importar resultados (imagens, vídeos, recibos .json)"}
            <input
              type="file"
              accept="image/*,video/*,.json,application/json"
              multiple
              hidden
              aria-label="Importar resultados gerados"
              onChange={(e) => void importFiles(e.target.files)}
            />
          </label>
          {unlinked.length > 0 && (
            <ul data-testid="pipeline-unlinked">
              {unlinked.map((u, n) => {
                const options =
                  u.kind === "image"
                    ? (data.image_packages ?? [])
                        .filter((x) => !x.superseded_by_code)
                        .flatMap((x) => x.items.filter((it) => !it.stale_reason).map((it) => ({ value: `${x.code}|${it.code}`, label: `${x.code} · ${it.code} · ${it.label}` })))
                    : data.scenes
                        .filter((s) => s.package)
                        .map((s) => ({ value: `${s.package!.export_id}|${s.package!.item_code}`, label: `${s.package!.code} · ${s.package!.item_code} · Cena ${pad(s.position)} — ${s.production_title ?? s.title}` }));
                return (
                  <li key={`${u.file.name}-${n}`}>
                    <span className="mono">{u.file.name}</span> ({u.kind === "image" ? "imagem" : "vídeo"}, sem prefixo){" "}
                    <select
                      aria-label={`Item de ${u.file.name}`}
                      value={u.target}
                      onChange={(e) => setUnlinked((current) => current.map((c) => (c === u ? { ...c, target: e.target.value } : c)))}
                    >
                      <option value="">Escolha o item…</option>
                      {options.map((o) => (
                        <option key={o.value} value={o.value}>
                          {o.label}
                        </option>
                      ))}
                    </select>{" "}
                    <Button size="sm" disabled={!u.target} onClick={() => void importLinked(u)}>
                      Importar ligado a este item
                    </Button>
                  </li>
                );
              })}
            </ul>
          )}
          {imported.length > 0 && (
            <ul data-testid="pipeline-image-import">
              {imported.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      {(runs.data ?? []).length > 0 && (
        <details className="card small" data-testid="pipeline-runs">
          <summary>Execuções da esteira ({runs.data!.length})</summary>
          <ul>
            {runs.data!.map((r) => (
              <li key={r.id}>
                {formatDateTime(r.created_at)} · {r.actor} ({r.actor_kind === "agent" ? "agente" : "usuário"}):{" "}
                {r.steps.map((s) => `${s.ok ? "✓" : "✗"} ${s.message}`).join(" · ")}
                {r.skipped.length > 0 && ` · ${r.skipped.length} de fora`}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
