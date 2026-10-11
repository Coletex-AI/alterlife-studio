// Área de Trabalho da Cena (protótipo Antigravity rev. 4, aprovado em 04/10/2026): UMA cena por vez, com a aparência,
// a organização e a hierarquia do protótipo — cabeçalho com a troca de cena, a faixa do modo do próximo pacote de vídeo,
// o próximo passo real da Esteira e duas colunas: à esquerda o roteiro (decupagem, atuação, falas), à direita elenco e
// referências, mídias de produção (Quadro A, Quadro B, vídeo) e os textos integrais com os pacotes.
// Nada aqui é cadastro novo: os dados vêm da Esteira, da História, da Biblioteca, dos Prompts e das filas, e cada ação
// usa o mesmo serviço de antes (execução da Esteira só com esta cena, decisão por aparência, importação, revisão de
// resultado, política de áudio). Nenhum botão envia ao Flow: “Gerar no Flow” abre a Fila, onde só “Iniciar” envia.
import { History, Play, SquarePlay } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { BlockPromptEntry, EntityView, NarrativeBlockEntry, PipelineRunResult, TimelineClip, VideoMode } from "../../api/types";
import { useToast } from "../../components/feedback";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { RequirementsFields, toRequirements, type RequirementsDraft } from "../../components/ResultStages";
import { Callout, cx } from "../../components/ui";
import { formatRange } from "../../lib/time";
import { useFlowStatus } from "../../lib/useFlowStatus";
import { gate } from "../../lib/afterFirst";
import { MutationGuardContext, MutationRefused, type MutationDep, type MutationGuard } from "../../lib/mutationGuard";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useNavigation } from "../../navigation";
import { ChoiceBox, PRODUCTION, STATUS, pad, ready, type Answers } from "../pipeline/shared";
import { PRODUCTION_TONE, flowOf } from "../script/sceneInfo";
import { RevisionsDialog } from "./RevisionsDialog";
import { SceneCastCard } from "./SceneCastCard";
import { SceneMediaCard } from "./SceneMediaCard";
import { SceneScriptColumn } from "./SceneScriptColumn";
import { currentPack, packMates, targetFor } from "./sceneLogic";

/** Modo do PRÓXIMO pacote de vídeo desta cena (L3): Elementos é o padrão; Frames quando a pessoa quiser controlar
 * início e fim. Fica guardado na sessão por cena; pacotes e aprovações anteriores não mudam. */
function useNextVideoMode(projectId: string, blockId: string | null): [VideoMode, (mode: VideoMode) => void] {
  const key = blockId ? `alterlife:modo-video:${projectId}:${blockId}` : null;
  const read = (): VideoMode => (key && sessionStorage.getItem(key) === "Frames" ? "Frames" : "Elementos");
  const [mode, setMode] = useState<VideoMode>(read);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => setMode(read()), [key]);
  return [
    mode,
    (next) => {
      setMode(next);
      if (key) sessionStorage.setItem(key, next);
    },
  ];
}

function scrollTo(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

export function ScenePage({ projectId, blockId }: { projectId: string; blockId?: string }) {
  const notify = useToast();
  const { navigate } = useNavigation();
  const [version, setVersion] = useState(0);
  // Revisão pedida (P64): muda de forma síncrona no reload, antes do render seguinte; a trava a compara com a última
  // revisão em que os cinco principais estavam confirmados.
  const requested = useRef(0);
  const reload = () => {
    requested.current += 1;
    setVersion((v) => v + 1);
  };
  // A Esteira e o essencial para abrir a cena primeiro; resultados, pacotes, montagem e ocorrências do Flow depois que
  // a Esteira termina (em paralelo, os pedidos disputam a CPU do servidor: ver lib/afterFirst). O card de mídias
  // espera os dados dele, para nunca mostrar “não gerado” antes de saber.
  const first = useMemo(() => gate(), [projectId, version]);
  // Identidade = projeto; a versão é só revisão: na recarga depois de uma ação a página continua com os dados de antes,
  // marcados como desatualizados, em vez de voltar a “Carregando…” (P64). As falhas dos auxiliares ficam registradas no
  // recurso (antes viravam “vazio” num .catch): a leitura usa o valor de reserva, mas a mutação que depende deles trava.
  const ws = useResource(() => api.getProject(projectId), `${projectId}:cena-ws:${version}`, projectId);
  const pipeline = useResource(() => api.pipeline(projectId).finally(first.open), `${projectId}:cena-esteira:${version}`, projectId);
  const board = useResource(() => api.promptsBoard(projectId), `${projectId}:cena-prompts:${version}`, projectId);
  const narrative = useResource(() => api.narrative(projectId), `${projectId}:cena-leitura:${version}`, projectId);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:cena-biblioteca:${version}`, projectId);
  const results = useResource(() => first.wait.then(() => api.listResults(projectId)), `${projectId}:cena-resultados:${version}`, projectId);
  const exports = useResource(() => first.wait.then(() => api.listFlowExports(projectId)), `${projectId}:cena-pacotes:${version}`, projectId);
  const timeline = useResource(() => first.wait.then(() => api.getTimeline(projectId)), `${projectId}:cena-montagem:${version}`, projectId);
  const assetExports = useResource(() => first.wait.then(() => api.listAssetExports(projectId)), `${projectId}:cena-pacotes-imagem:${version}`, projectId);
  const occurrences = useResource(() => first.wait.then(() => api.flowOccurrences(projectId)), `${projectId}:cena-flow:${version}`, projectId);
  const capabilities = useResource(() => api.flowCapabilities(), "flow-capabilities", "global");
  const flow = useFlowStatus(projectId);
  const [answers, setAnswers] = useState<Answers>({});
  const [requirements, setRequirements] = useState<RequirementsDraft>({ width: "", height: "", maxSeconds: "" });
  const [busy, setBusy] = useState(false);
  // Resultado e erro da execução ficam ligados à cena em que a ação foi pedida e só aparecem nela.
  const [errorAt, setError] = useState<{ blockId: string; message: string } | null>(null);
  const [outcomeAt, setOutcome] = useState<{ blockId: string; value: PipelineRunResult } | null>(null);
  const [leftOut, setLeftOut] = useState<Set<string>>(new Set());
  const [history, setHistory] = useState(false);
  const data = pipeline.data;
  const principals = [ws, pipeline, board, narrative, library];
  const principalsConfirmed = principals.every((r) => r.confirmed);
  const depsConfirmed: Record<MutationDep, boolean> = {
    results: results.confirmed,
    exports: exports.confirmed,
    timeline: timeline.confirmed,
    capabilities: capabilities.confirmed,
  };
  // Trava comum (F215-P1): fonte de verdade num ref, consultada antes do disparo; o estado só serve ao render.
  const lockRef = useRef<{ token: number; kind: string; blockId: string | null } | null>(null);
  const tokens = useRef(0);
  const [lock, setLock] = useState<{ token: number; kind: string; blockId: string | null } | null>(null);
  const confirmedVersion = useRef(-1);
  if (principalsConfirmed) confirmedVersion.current = requested.current === version ? version : confirmedVersion.current;
  const depsRef = useRef(depsConfirmed);
  depsRef.current = depsConfirmed;
  const reloadedByGuard = useRef(false);
  const guard: MutationGuard = {
    blocked: (deps) => !!lock || !principalsConfirmed || deps.some((d) => !depsConfirmed[d]),
    run: async (kind, blockId, deps, fn) => {
      if (lockRef.current) throw new MutationRefused("Aguarde a ação em curso terminar.");
      if (confirmedVersion.current !== requested.current || deps.some((d) => !depsRef.current[d]))
        throw new MutationRefused("Atualizando os dados da cena: aguarde e tente de novo.");
      const token = ++tokens.current;
      lockRef.current = { token, kind, blockId };
      setLock(lockRef.current);
      reloadedByGuard.current = false;
      try {
        return await fn();
      } finally {
        // Liberar e pedir a revisão nova no mesmo bloco síncrono, também na falha (pode ter aplicado parte no servidor):
        // não existe render com a trava livre e a revisão antiga confirmada. Conclusão antiga (outro token) não libera.
        if (lockRef.current?.token === token) {
          lockRef.current = null;
          setLock(null);
          reloadedByGuard.current = true;
          reload();
        }
      }
    },
  };
  // Os filhos avisam `onChanged` depois de uma ação: se a trava já pediu a revisão nova, não pede de novo.
  const afterChange = () => {
    if (reloadedByGuard.current) {
      reloadedByGuard.current = false;
      return;
    }
    reload();
  };
  // “Tentar de novo”: só os recursos não confirmados, na mesma revisão (sem nova versão).
  const retry = () => {
    for (const r of [...principals, results, exports, timeline, assetExports, occurrences, capabilities]) if (!r.confirmed) void r.reload();
  };

  const scene = useMemo(() => {
    if (!data) return null;
    const withReading = data.scenes.find((s) => s.stages[0]?.status === "ok");
    return data.scenes.find((s) => s.block_id === blockId) ?? withReading ?? data.scenes[0] ?? null;
  }, [data, blockId]);
  const [mode, setMode] = useNextVideoMode(projectId, scene?.block_id ?? null);
  // F2-34: de onde a cena continua (último quadro do vídeo anterior), quem continua dela e a corrente. Falha na leitura
  // = sem corrente mostrada (nada depende dela para decidir).
  const sceneId = scene?.block_id ?? null;
  const continuation = useResource(
    () => (sceneId ? first.wait.then(() => api.sceneContinuation(projectId, sceneId)) : Promise.resolve(null)),
    `${projectId}:cena-continuacao:${sceneId}:${version}`,
    projectId,
  );

  // Trocar de cena (sem recarregar os dados do projeto): o resultado e o erro da execução anterior são de outra cena.
  useEffect(() => {
    setOutcome(null);
    setError(null);
    setLeftOut(new Set());
    setHistory(false);
  }, [blockId]);

  // Sugestões (ex.: Estilo já aprovado; “preparar” quando a imagem certa já pode sair) começam preenchidas.
  useEffect(() => {
    if (!scene) return;
    setAnswers((current) => {
      const mine = { ...(current[scene.block_id] ?? {}) };
      for (const c of scene.choices) if (c.suggestion && !mine[c.key]) mine[c.key] = { value: c.suggestion, note: "" };
      return { ...current, [scene.block_id]: mine };
    });
  }, [scene]);

  if (!ws.data || !data || !board.data || !narrative.data || !library.data) {
    const failure = ws.error ?? pipeline.error ?? board.error ?? narrative.error ?? library.error;
    return (
      <div className="page" role="status">
        {failure ? (
          <Callout tone="error" title="Não foi possível abrir a cena." role="alert">
            <p>{errorMessage(failure)}</p>
            <button type="button" className="ws-btn ws-btn--outline" onClick={retry}>
              Tentar de novo
            </button>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  if (!scene) {
    return (
      <div className="page">
        <p className="muted">Este projeto ainda não tem cenas.</p>
      </div>
    );
  }

  const index = data.scenes.findIndex((s) => s.block_id === scene.block_id);
  const previous = data.scenes[index - 1];
  const following = data.scenes[index + 1];
  const entry: BlockPromptEntry | undefined = board.data.entries.find((e) => e.block_id === scene.block_id);
  const prompt = entry?.prompt ?? null;
  const reading: NarrativeBlockEntry | undefined = narrative.data.blocks.find((b) => b.block_id === scene.block_id);
  const entities = new Map<string, EntityView>(library.data.entities.map((e) => [e.id, e]));
  const allResults = results.data ?? [];
  const allExports = exports.data ?? [];
  const startApproved = allResults.some((r) => r.block_id === scene.block_id && r.frame === "inicio" && r.status === "approved");
  const videoPack = currentPack(allExports, scene.block_id, "video", null);
  const omni = (capabilities.data ?? []).find((c) => c.key === "video-omni") ?? null;
  const clip: TimelineClip | undefined = timeline.data?.clips.find((c) => c.block_id === scene.block_id);
  const sceneFlow = flowOf(occurrences.data, scene.block_id);
  const hasReading = scene.stages[0]?.status === "ok";
  // Obra autoral: a primeira etapa é o roteiro autoral aprovado, não uma leitura (a cena travada volta ao Roteiro).
  const authored = ws.data?.project.origin_kind === "autoral";
  const given = answers[scene.block_id] ?? {};
  const canRun = !!scene.next && ready(scene, answers);
  const target = scene.next ? null : targetFor(scene);
  const exporting = scene.next?.kind === "exportar" || scene.next?.kind === "exportar_imagens";
  const castIds = (entry?.cast ?? []).map((m) => m.entity_id);
  const mates = scene.next?.kind === "exportar" ? packMates(data.scenes, index) : [];
  const together = mates.filter((s) => !leftOut.has(s.block_id));
  const title = scene.production_title ?? scene.title;
  const nextTone = !hasReading ? "danger" : scene.next ? "" : scene.production === "video_validado" ? "success" : "warning";
  const outcome = outcomeAt?.blockId === scene.block_id ? outcomeAt.value : null;
  const error = errorAt?.blockId === scene.block_id ? errorAt.message : null;
  const principalFailure = principals.find((r) => r.error)?.error ?? null;
  const updating = principals.some((r) => r.stale);

  async function runNext() {
    if (!scene?.next) return;
    const origin = scene.block_id;
    setBusy(true);
    setError(null);
    try {
      await guard.run("runPipeline", origin, [], () => runPipelineNow(origin));
    } catch (failure) {
      setError({ blockId: origin, message: errorMessage(failure) });
    } finally {
      setBusy(false);
    }
  }

  async function runPipelineNow(origin: string) {
    if (!scene?.next) return;
    // Exportar: as vizinhas marcadas que também estão no passo de exportar entram no mesmo lote; as que já têm pacote
    // atual (ou esperam a imagem certa) vão como trecho, como no lote da Esteira.
    const runIds = [scene.block_id, ...together.filter((s) => s.next?.kind === "exportar").map((s) => s.block_id)];
    const trecho = data!.scenes.filter((s) => s.block_id === scene.block_id || together.includes(s)).map((s) => s.block_id);
    const out = await api.runPipeline(projectId, {
      block_ids: runIds,
      expected: Object.fromEntries(runIds.map((id) => [id, data!.scenes.find((s) => s.block_id === id)!.next!.kind])),
      choices: scene.choices
        .filter((c) => given[c.key]?.value.trim() && (scene.next!.kind === "aplicar_biblioteca") === (c.kind === "biblioteca"))
        .map((c) => ({ block_id: scene.block_id, kind: c.kind, key: c.key, value: given[c.key]!.value, note: given[c.key]!.note || null })),
      export_model: data!.export_defaults.model ?? null,
      export_mode: (data!.export_defaults.mode as "reconstruction" | "adaptation" | null) ?? null,
      export_together: true,
      trecho_ids: trecho,
      ...(exporting ? { export_requirements: toRequirements(requirements, scene.next.kind === "exportar") } : {}),
    });
    setOutcome({ blockId: origin, value: out });
    notify(out.message, out.steps.every((s) => s.ok) ? "success" : "info");
    setAnswers((current) => ({ ...current, [origin]: {} }));
  }

  const go = (id: string) => void navigate(paths.scene(projectId, id));

  return (
    <MutationGuardContext.Provider value={guard}>
    <div className="page ws scene-page" data-voice-project={projectId} data-voice-block={scene.block_id}>
      <ProjectCrumbs projectId={projectId} authored={authored} name={ws.data.project.name} page="Roteiro" pageTo={paths.script(projectId)} current={`Cena ${pad(scene.position)}`} />
      <header className="ws-header">
        <div style={{ minWidth: 0 }}>
          <p className="ws-header__eyebrow">
            <span>{ws.data.project.name}</span> &gt; <NavLink to={paths.script(projectId)}>Visão Geral do Roteiro</NavLink> &gt; Área da Cena · Cena {pad(scene.position)} de{" "}
            {pad(data.scenes.length)} · <span className="mono">{formatRange(scene.start_us, scene.end_us)}</span>
          </p>
          <h1 className="ws-header__title" data-testid="scene-title">
            Cena {pad(scene.position)} · {title}
          </h1>
          {scene.production_title && scene.production_title !== scene.title && (
            <p className="ws-header__original" data-testid="scene-original-title">
              Título original (leitura): {scene.title}
            </p>
          )}
          {continuation.data?.chain && (
            <p className="ws-header__original" data-testid="scene-chain">
              Corrente: {continuation.data.chain.label}
            </p>
          )}
        </div>
        <nav className="ws-switcher" aria-label="Outras cenas">
          <button type="button" className="ws-btn ws-btn--outline" disabled={!previous} onClick={() => previous && go(previous.block_id)}>
            ← Cena anterior
          </button>
          <select aria-label="Ir para a cena" value={scene.block_id} onChange={(e) => go(e.target.value)}>
            {data.scenes.map((s) => (
              <option key={s.block_id} value={s.block_id}>
                {pad(s.position)} · {s.production_title ?? s.title}
                {s.stages[0]?.status === "ok" ? "" : authored ? " (travada no roteiro autoral)" : " (sem leitura)"}
              </option>
            ))}
          </select>
          <button type="button" className="ws-btn ws-btn--outline" disabled={!following} onClick={() => following && go(following.block_id)}>
            Próxima cena →
          </button>
        </nav>
      </header>
      <ProjectNav projectId={projectId} area="cena" authored={authored} blockId={scene.block_id} />
      {principalFailure ? (
        <Callout tone="warning" testId="scene-stale-error" title="Dados desatualizados: não foi possível atualizar a cena." role="alert">
          <p>{errorMessage(principalFailure)} O que aparece é a revisão anterior; as ações ficam indisponíveis até atualizar.</p>
          <button type="button" className="ws-btn ws-btn--outline" onClick={retry}>
            Tentar de novo
          </button>
        </Callout>
      ) : (
        updating && (
          <p className="ws-meta-note" role="status" data-testid="scene-updating">
            Atualizando…
          </p>
        )
      )}

      {/* Faixa do modo do próximo pacote de vídeo desta cena */}
      <div className="ws-mode" data-testid="scene-mode">
        <div className="ws-mode__text">
          <span className={cx("ws-badge", mode === "Frames" ? "ws-badge--warn" : "ws-badge--purple")} style={{ marginRight: 6 }}>
            {mode === "Frames" ? "Próximo pacote: Frames (opcional)" : "Próximo pacote: Elementos (padrão)"}
          </span>
          {mode === "Frames"
            ? "Interpolação entre dois quadros-chave: exige o Quadro A (Início) e o Quadro B (Fim) aprovados. As imagens extras do elenco não vão (a escolha fica guardada)."
            : "O Quadro A aprovado é a referência visual principal (composição, cenário, luz, roupas e identidade), com movimento natural conforme o roteiro. O Quadro B é dispensável neste modo."}
        </div>
        <div className="ws-mode__side">
          <span>
            Pacote de vídeo atual:{" "}
            <strong data-testid="scene-mode-current">
              {videoPack ? `${videoPack.pack.code} em ${videoPack.pack.video_mode ?? "modo não registrado"}${videoPack.pack.video_mode_origin && videoPack.pack.video_mode_origin !== "pacote" ? ` (pela ${videoPack.pack.video_mode_origin})` : ""}` : "nenhum"}
            </strong>
          </span>
          <div className="ws-toggle" role="group" aria-label="Modo do próximo pacote de vídeo desta cena" title="Vale só para o próximo pacote de vídeo desta cena; pacotes e aprovações anteriores não mudam.">
            <span className="ws-toggle__label">Próximo pacote:</span>
            <button type="button" aria-pressed={mode === "Elementos"} onClick={() => setMode("Elementos")}>
              Elementos (padrão)
            </button>
            <button type="button" aria-pressed={mode === "Frames"} onClick={() => setMode("Frames")}>
              Frames (opcional)
            </button>
          </div>
        </div>
      </div>

      {/* O próximo passo real da Esteira (uma ação principal). Ocorrências antigas do Flow não entram aqui. */}
      <section className={cx("ws-next", nextTone && `ws-next--${nextTone}`)} data-testid="scene-next" aria-labelledby="cena-proximo">
        <div className="ws-next__row">
          <div className="ws-next__content">
            <h2 className="ws-next__title" id="cena-proximo">
              <SquarePlay aria-hidden="true" size={16} /> Próximo passo{" "}
              <span className={cx("ws-badge", `ws-badge--${PRODUCTION_TONE[scene.production]}`)}>{PRODUCTION[scene.production]}</span>
            </h2>
            {!hasReading ? (
              <div className="ws-next__desc" data-testid="scene-no-reading">
                {authored ? (
                  <p>
                    <strong>A cena depende do roteiro autoral aprovado</strong>: resolva no Roteiro autoral; o estúdio não renova nem aprova
                    sozinho.
                  </p>
                ) : (
                  <p>
                    <strong>Esta cena ainda não tem leitura aceita</strong>, então não tem roteiro de produção: o estúdio não inventa a cena.
                  </p>
                )}
                <p>{scene.blocker}</p>
              </div>
            ) : scene.next ? (
              <div className="ws-next__desc">
                <p className="ws-next__action" data-testid="scene-next-action">
                  <strong>{scene.next.label}</strong>
                </p>
                {scene.next.summary.length > 0 && (
                  <ul>
                    {scene.next.summary.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                )}
                {scene.next.kind === "exportar" && mode === "Frames" && (
                  <p className="pipeline-warn" data-testid="scene-next-mode-note">
                    O passo da Esteira monta o pacote de vídeo em Elementos (como o lote). Para Frames, use “Montar o pacote de vídeo (Frames)” em Mídias.
                  </p>
                )}
              </div>
            ) : (
              <div className="ws-next__desc">
                <p data-testid="scene-blocker">
                  <strong>{scene.blocker ?? "Nada a fazer nesta cena agora."}</strong>
                </p>
              </div>
            )}
          </div>
          <div className="ws-next__actions">
            {prompt && (
              <button type="button" className="ws-btn ws-btn--outline" onClick={() => setHistory(true)}>
                <History aria-hidden="true" size={13} /> Histórico de versões
              </button>
            )}
            {!hasReading && authored ? (
              <NavLink to={paths.script(projectId)} className="ws-btn ws-btn--primary">
                Abrir o Roteiro autoral
              </NavLink>
            ) : !hasReading ? (
              <NavLink to={paths.story(projectId)} className="ws-btn ws-btn--primary">
                Ler ou aceitar a leitura na História
              </NavLink>
            ) : scene.next ? (
              <button type="button" className="ws-btn ws-btn--primary" disabled={busy || !canRun || guard.blocked([])} onClick={() => void runNext()}>
                <Play aria-hidden="true" size={13} /> {scene.next.label}
              </button>
            ) : (
              target && (
                <button type="button" className="ws-btn ws-btn--primary" onClick={() => scrollTo(target.anchor)}>
                  {target.label}
                </button>
              )
            )}
          </div>
        </div>
        {hasReading && scene.next && (scene.choices.length > 0 || mates.length > 0 || exporting) && (
          <div className="ws-next__extra">
            {scene.choices.map((c) => (
              <ChoiceBox
                key={c.key}
                scene={scene}
                choice={c}
                answer={given[c.key]}
                onChange={(value, note) => setAnswers((current) => ({ ...current, [scene.block_id]: { ...(current[scene.block_id] ?? {}), [c.key]: { value, note } } }))}
              />
            ))}
            {mates.length > 0 && (
              <fieldset className="small scene-next__mates" data-testid="scene-pack-mates">
                <legend>Levar no mesmo pacote (pacote único do trecho)</legend>
                {mates.map((s) => (
                  <label key={s.block_id} className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={!leftOut.has(s.block_id)}
                      onChange={(e) =>
                        setLeftOut((current) => {
                          const next = new Set(current);
                          if (e.target.checked) next.delete(s.block_id);
                          else next.add(s.block_id);
                          return next;
                        })
                      }
                    />{" "}
                    Cena {pad(s.position)} — {s.production_title ?? s.title}{" "}
                    <span className="muted">
                      ({s.next?.kind === "exportar" ? "pronta para exportar" : s.production === "pacote_pronto" ? "já tem pacote atual: vai junto no pacote novo" : "espera a imagem certa: vai como fora do pacote, com o motivo"})
                    </span>
                  </label>
                ))}
              </fieldset>
            )}
            {exporting && <RequirementsFields value={requirements} onChange={setRequirements} video={scene.next.kind === "exportar"} />}
          </div>
        )}
        {hasReading && scene.next && (
          <p className="ws-meta-note" style={{ marginTop: 8 }}>
            {scene.next.needs_choice && !canRun && <span className="pipeline-warn">Responda acima para continuar. </span>}
            Mesma execução da Esteira, {together.length ? "com esta cena e as marcadas acima" : "só com esta cena"}; fica registrada com quem executou.
          </p>
        )}
        {outcome && (
          <Callout tone={outcome.steps.every((s) => s.ok) ? "success" : "warning"} testId="scene-run-result" title={outcome.message}>
            <ul className="small">
              {outcome.steps.map((s) => (
                <li key={s.kind}>
                  {s.ok ? "✓" : "✗"} {s.message}
                </li>
              ))}
              {outcome.skipped.map((s) => (
                <li key={s}>De fora: {s}</li>
              ))}
            </ul>
          </Callout>
        )}
        {error && <p className="field-error">{error}</p>}
      </section>

      <div className="ws-grid">
        <SceneScriptColumn
          projectId={projectId}
          prompt={prompt}
          reading={reading}
          hasReading={hasReading}
          derived={!!ws.data.project.derived_from_project_id}
          blockId={scene.block_id}
          range={scene}
        />
        <div>
          <SceneCastCard
            projectId={projectId}
            scene={scene}
            data={data}
            entry={entry}
            prompt={prompt}
            entities={entities}
            flow={flow}
            assetExports={assetExports.data}
            mode={mode}
            startApproved={startApproved}
            confirmed={omni?.confirmed_references ?? null}
            model={omni?.flow_label ?? "Omni 1.1 Flash"}
            modelKey={omni?.key ?? "video-omni"}
            onChanged={afterChange}
          />
          {!results.data || !exports.data ? (
            <section className="ws-card" data-testid="scene-media-loading" role="status">
              {results.error || exports.error ? (
                <Callout tone="error" title="Não foi possível carregar as mídias e os pacotes desta cena.">
                  <p>{errorMessage(results.error ?? exports.error)}</p>
                </Callout>
              ) : (
                <p className="ws-hint">Carregando as mídias de produção e os pacotes desta cena…</p>
              )}
            </section>
          ) : (
          <SceneMediaCard
            projectId={projectId}
            scene={scene}
            data={data}
            prompt={prompt}
            exports={allExports}
            results={allResults}
            flow={sceneFlow}
            mode={mode}
            clip={clip}
            castIds={castIds}
            onChanged={afterChange}
            continuation={continuation.data ?? null}
            authored={authored}
          />
          )}
          <details className="ws-fold" data-testid="scene-details">
            <summary>
              <span>Detalhes técnicos da cena (etapas da Esteira)</span>
            </summary>
            <div className="ws-fold__content">
              <dl className="pipeline-detail">
                {scene.stages.map((s) => (
                  <div key={s.key}>
                    <dt>
                      {s.label} · {STATUS[s.status]}
                    </dt>
                    <dd>
                      {s.summary}
                      {s.details.length > 0 && (
                        <ul>
                          {s.details.map((d) => (
                            <li key={d}>{d}</li>
                          ))}
                        </ul>
                      )}
                      {s.warnings.length > 0 && (
                        <ul className="pipeline-warn">
                          {s.warnings.map((w) => (
                            <li key={w}>{w}</li>
                          ))}
                        </ul>
                      )}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          </details>
        </div>
      </div>
      {history && prompt && (
        <RevisionsDialog promptId={prompt.id} revision={prompt.revision} title={`Cena ${pad(scene.position)} · ${title}`} blockId={scene.block_id} exports={allExports} onClose={() => setHistory(false)} />
      )}
    </div>
    </MutationGuardContext.Provider>
  );
}
