// Esteira por cena: História → Biblioteca → Prompts → Produção numa visão só. Cada cena mostra o estado de cada etapa,
// o bloqueio concreto e a próxima ação; as escolhas que faltam ficam na própria cena; o lote executa a próxima ação das
// cenas marcadas pelos mecanismos de sempre (títulos, Biblioteca, proposta pela leitura, aceite, atualização, decisões,
// revisão em conjunto, exportação), com o resumo antes. "Pacote pronto para gerar" não é "vídeo gerado e validado".
import { ListChecks, Play } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { FlowCapability, PipelineChoice, PipelineRunResult, PipelineScene, PipelineStage } from "../../api/types";
import { useToast } from "../../components/feedback";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Button, Callout, cx } from "../../components/ui";
import { formatDateTime, formatRange } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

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
  video_validado: "Vídeo gerado e validado",
};
const pad = (n: number) => String(n).padStart(2, "0");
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
      {choice.kind === "duvida" && (
        <label className="field small">
          <span>Nota da decisão (opcional)</span>
          <input aria-label={`Nota da dúvida da cena ${pad(scene.position)}`} value={answer?.note ?? ""} onChange={(e) => onChange(answer?.value ?? "", e.target.value)} />
        </label>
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
  return (
    <li className={cx("card pipeline-scene", scene.next && "pipeline-scene--action")} data-testid="pipeline-scene">
      <div className="pipeline-scene__head">
        {scene.next ? (
          <label className="check">
            <input type="checkbox" checked={selected} onChange={(e) => onSelect(e.target.checked)} aria-label={`Cena ${pad(scene.position)} no lote`} />
          </label>
        ) : null}
        <span className="mono">Cena {pad(scene.position)}</span>
        <strong>{scene.title}</strong>
        <span className="mono muted small">{formatRange(scene.start_us, scene.end_us)}</span>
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
  const shown = showAll ? data.scenes : read;
  const groups = new Map<string, PipelineScene[]>();
  for (const s of batch) groups.set(s.next!.label, [...(groups.get(s.next!.label) ?? []), s]);
  const count = (k: PipelineScene["production"]) => data.scenes.filter((s) => s.production === k).length;

  function answer(blockId: string, key: string, value: string, note: string) {
    setAnswers((current) => ({ ...current, [blockId]: { ...(current[blockId] ?? {}), [key]: { value, note } } }));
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
