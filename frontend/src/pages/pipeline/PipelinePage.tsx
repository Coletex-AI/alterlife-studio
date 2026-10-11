// Esteira por cena: História → Biblioteca → Prompts → Produção numa visão só. Cada cena mostra o estado de cada etapa,
// o bloqueio concreto e a próxima ação; as escolhas que faltam ficam na própria cena; o lote executa a próxima ação das
// cenas marcadas pelos mecanismos de sempre (títulos, Biblioteca, proposta pela leitura, aceite, atualização, decisões,
// revisão em conjunto, exportação), com o resumo antes. "Pacote pronto para gerar" não é "vídeo gerado e validado".
import { Download, GitFork, ListChecks, Play } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type {
  FlowCapability,
  PipelineRunResult,
  PipelineScene,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { RequirementsFields, toRequirements, type RequirementsDraft } from "../../components/ResultStages";
import { AppearanceDecisions, ChoiceBox, ImageAttempt, PRODUCTION, ResultImport, STATUS, answerLabel, areaLink, pad, ready, type Answers } from "./shared";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Button, Callout, cx } from "../../components/ui";
import { CurrentWork } from "../../components/CurrentWork";
import { pendingStage, sceneReady } from "../../lib/pipelineFocus";
import { goTo } from "../prompts/guide";
import { formatDateTime, formatRange } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { AdaptationPanel } from "./AdaptationPanel";
import { TimingPanel } from "./TimingPanel";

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
        <NavLink to={paths.scene(projectId, scene.block_id)} className="btn btn--secondary btn--sm pipeline-scene__open">
          Abrir a cena
        </NavLink>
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

export function PipelinePage({ projectId, initialPanel }: { projectId: string; initialPanel?: "tempo" }) {
  const notify = useToast();
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:esteira-ws`);
  const [version, setVersion] = useState(0);
  const pipeline = useResource(() => api.pipeline(projectId), `${projectId}:esteira:${version}`);
  const runs = useResource(() => api.pipelineRuns(projectId), `${projectId}:esteira-runs:${version}`);
  const [answers, setAnswers] = useState<Answers>({});
  const [unselected, setUnselected] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PipelineRunResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [caps, setCaps] = useState<FlowCapability[] | null>(null);
  const [model, setModel] = useState<string | null>(null);
  const [mode, setMode] = useState<"reconstruction" | "adaptation" | null>(null);
  const [together, setTogether] = useState(true);
  const [requirements, setRequirements] = useState<RequirementsDraft>({ width: "", height: "", maxSeconds: "" });
  const [deriving, setDeriving] = useState<string | null>(null);
  const data = pipeline.data;
  useEffect(() => {
    if (initialPanel !== "tempo" || !data || !workspace.data) return;
    const frame = requestAnimationFrame(() => document.getElementById("pipeline-timing")?.scrollIntoView({ block: "start" }));
    return () => cancelAnimationFrame(frame);
  }, [initialPanel, data, workspace.data]);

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
          <Callout tone="error" title="Não foi possível abrir o progresso por cena." role="alert">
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
  // Obra autoral: não há leitura a aceitar; a cena travada na origem (fonte alterada) aparece com o motivo.
  const authored = project.origin_kind === "autoral";
  const completed = data.scenes.filter(sceneReady);
  const pending = data.scenes.filter((scene) => !sceneReady(scene));
  const stageGroups = new Map<string, { label: string; scenes: PipelineScene[] }>();
  for (const scene of pending) {
    const stage = pendingStage(scene);
    const key = stage?.key ?? "producao";
    let group = stageGroups.get(key);
    if (!group) {
      group = { label: stage?.label ?? "Produção", scenes: [] };
      stageGroups.set(key, group);
    }
    group.scenes.push(scene);
  }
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

  const renderScene = (scene: PipelineScene) => (
    <SceneCard
      key={scene.block_id}
      projectId={projectId}
      scene={scene}
      selected={!unselected.has(scene.block_id)}
      onSelect={(on) => setUnselected((current) => {
        const next = new Set(current);
        if (on) next.delete(scene.block_id);
        else next.add(scene.block_id);
        return next;
      })}
      answers={answers}
      onAnswer={(key, value, note) => answer(scene.block_id, key, value, note)}
    />
  );

  return (
    <div className="page pipeline-page">
      <ProjectCrumbs projectId={projectId} authored={authored} name={workspace.data.project.name} page="Progresso por cena" />
      <header className="page-header">
        <div>
          <h1>Progresso por cena</h1>
          <p className="page-header__lead">
            {authored ? "Cada cena do roteiro autoral aprovado ao pacote para o Flow" : "Cada cena da leitura aceita ao pacote para o Flow"}: o estado de cada
            etapa, o que trava agora e a próxima ação. O lote executa só o que já tem decisão, pelos mecanismos de sempre, e mostra antes o que vai aplicar.
            Nada é gerado aqui.
          </p>
        </div>
        <p className="library-summary mono" data-testid="pipeline-counts">
          {read.length} de {data.scenes.length} {authored ? "cenas em dia com o roteiro autoral aprovado" : "cenas com leitura"} · {count("pacote_pronto")}{" "}
          pacote(s) pronto(s) para gerar · {count("video_validado")} vídeo(s) validado(s) · {data.scenes.filter((s) => s.next).length} com próxima ação
        </p>
      </header>
      <ProjectNav projectId={projectId} area="esteira" authored={authored} />
      <CurrentWork projectId={projectId} pipeline={data} error={pipeline.error} afterScenes={
        <NavLink to={paths.production(projectId)} className="btn btn--primary">Conferir montagem</NavLink>
      } />
      <nav className="work-anchors" aria-label="Etapas do episódio">
        {[...stageGroups].map(([key, group]) => <Button key={key} size="sm" onClick={() => goTo(`pipeline-stage-${key}`)}>
          {group.label} · {group.scenes.length}
        </Button>)}
        <Button size="sm" onClick={() => goTo("pipeline-batch")}>Lote</Button>
        <Button size="sm" onClick={() => goTo("pipeline-images")}>Imagens e importação</Button>
        <Button size="sm" onClick={() => goTo("pipeline-history")}>Histórico</Button>
        <Button size="sm" onClick={() => goTo("pipeline-timing")}>Tempo por etapa</Button>
      </nav>
      <div id="pipeline-timing"><TimingPanel projectId={projectId} version={version} /></div>

      <details className="card work-fold">
        <summary>Origem e adaptação</summary>
      {project.derived_from_project_id ? (
        <p className="small card" data-testid="pipeline-derived">
          <GitFork aria-hidden="true" size={15} /> Adaptação derivada de “{project.derived_from_name ?? "projeto de origem"}”: mídia e frames por vínculo, leitura copiada; o
          projeto de origem não muda. <NavLink to={paths.pipeline(project.derived_from_project_id)}>abrir a origem</NavLink>
        </p>
      ) : authored ? null : (
        // Obra autoral não é origem de adaptação (o backend recusa com project_is_authored): sem o controle.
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
      </details>

      <section id="pipeline-batch" className="card pipeline-batch" data-testid="pipeline-batch" aria-labelledby="pipeline-batch-title">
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

      {[...stageGroups].map(([key, group]) => <section key={key} id={`pipeline-stage-${key}`} className="pipeline-stage-group" aria-label={group.label}>
        <h2>{group.label} · {group.scenes.length} cena(s) com pendências</h2>
        <ol className="pipeline-scenes">{group.scenes.map(renderScene)}</ol>
      </section>)}
      {completed.length > 0 && <details className="card work-fold" data-testid="pipeline-completed">
        <summary>{completed.length} cenas prontas</summary>
        <ol className="pipeline-scenes">{completed.map(renderScene)}</ol>
      </details>}

      <details className="card work-fold" id="pipeline-images">
        <summary>Imagens, decisões e importação de resultados</summary>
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
            o vídeo, na tela da cena (“Abrir a cena”) ou em Produção.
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
          <ResultImport projectId={projectId} data={data} onChanged={() => setVersion((v) => v + 1)} />
        </section>
      )}
      </details>

      <details className="card work-fold" id="pipeline-history">
        <summary>Execuções anteriores</summary>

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
      </details>
    </div>
  );
}
