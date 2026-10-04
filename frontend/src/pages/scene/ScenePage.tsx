// Tela da cena: UMA cena por vez, para entender e fazer andar sem procurar em várias páginas. Primeiro, o próximo passo
// (com as escolhas que ele pede) e o roteiro de produção que vai para a geração; ao lado, quem aparece, com a aparência
// usada nesta cena e a imagem que vai para cada um (e por quê). Abaixo, falas e o vídeo. A leitura do original, as
// evidências, os recibos e os detalhes técnicos ficam recolhidos.
// Nada aqui é um cadastro novo: os dados vêm da Esteira, da História, da Biblioteca e dos Prompts, e cada ação usa o
// mesmo serviço (execução da Esteira só com esta cena, decisão por aparência, importação, revisão, política de áudio).
import { ArrowLeft, ArrowRight, BookOpenText, ExternalLink, FileText, ImageOff, Play, Send, SquarePlay } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type {
  AudioPolicy,
  BlockPromptEntry,
  CastMember,
  EntityView,
  FlowExport,
  FlowExportMode,
  FrameSlot,
  GenerationResult,
  ImageResult,
  NarrativeBlockEntry,
  NarrativeClaim,
  PipelineRunResult,
  PipelineScene,
  PipelineView,
  PromptView,
  TimelineClip,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { RequirementsFields, toRequirements, type RequirementsDraft } from "../../components/ResultStages";
import { StatusBadge } from "../../components/ReviewStatus";
import { Button, Callout, cx } from "../../components/ui";
import { formatRange, formatSeconds } from "../../lib/time";
import { queueOpen, useFlowStatus } from "../../lib/useFlowStatus";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { ResultCard } from "../production/FlowSection";
import { AppearanceDecisions, ChoiceBox, ImageAttempt, PRODUCTION, ResultImport, STATUS, ready, type Answers } from "../pipeline/shared";

const pad = (n: number) => String(n).padStart(2, "0");
const KIND: Record<string, string> = { character: "Personagem", setting: "Cenário", prop: "Objeto" };
const BASIS: Record<NarrativeClaim["basis"], string> = { observado: "visto", dito: "dito", inferido: "inferido", proposto: "proposto" };

/** A imagem que vai à geração para este item NESTA cena, e por quê (sem decidir nada: só lê o que já está decidido). */
function imageFor(member: CastMember, scene: PipelineScene, data: PipelineView, results: ImageResult[]) {
  const key = member.variant_id ? `${member.entity_id}:${member.variant_id}` : member.entity_id;
  const usable = member.references.filter((r) => r.state !== "rejected");
  const own = usable.filter((r) => (r.variant_id ?? null) === (member.variant_id ?? null));
  const principal = member.variant_id ? usable.filter((r) => !r.variant_id) : [];
  const decision = (data.appearance_decisions ?? []).find((d) => d.key === key) ?? null;
  const pending = scene.choices.find((c) => c.kind === "referencia" && c.key === key) ?? null;
  const ref = own.find((r) => r.state === "approved") ?? own[0] ?? principal.find((r) => r.state === "approved") ?? principal[0] ?? null;
  const attempt = ref ? results.find((r) => r.reference_id === ref.id) : undefined;
  let role: string;
  let tone: "ok" | "warn" | "muted" = "ok";
  if (own.length) {
    role = own[0]!.state === "approved" ? "imagem desta aparência" : "imagem desta aparência, ainda não aprovada";
    if (own[0]!.state !== "approved") tone = "warn";
  } else if (principal.length && decision) {
    role = { apoio: "imagem principal só como apoio de identidade (rosto, cores, acabamento)", remover: "imagem principal retirada: vai só pelo texto", preparar: "aguarda a imagem certa desta aparência (o vídeo espera)" }[decision.decision];
    tone = decision.decision === "apoio" ? "ok" : "warn";
  } else if (principal.length && pending) {
    role = "só há a imagem principal: decida o uso no próximo passo";
    tone = "warn";
  } else if (principal.length) {
    role =
      principal[0]!.state === "approved"
        ? "só há a imagem principal (outra aparência)"
        : "só há a imagem principal (outra aparência), ainda não aprovada; aprovada, decide-se o uso nesta aparência";
    tone = "warn";
  } else if (usable.length) {
    role = usable[0]!.state === "approved" ? "imagem do item" : "imagem do item, ainda não aprovada";
    if (usable[0]!.state !== "approved") tone = "warn";
  } else {
    role = "sem imagem — vai só pelo texto (referência ausente)";
    tone = "muted";
  }
  const provisional = attempt && attempt.stages.review.status === "provisorio";
  return { key, ref: own.length || decision?.decision !== "remover" ? ref : null, role, tone, decision, pending, provisional, attempt };
}

function Claim({ label, claim }: { label: string; claim?: NarrativeClaim | null }) {
  if (!claim) return null;
  return (
    <>
      <dt>{label}</dt>
      <dd>
        {claim.text} <span className="muted small">({BASIS[claim.basis]})</span>
      </dd>
    </>
  );
}

/** Para onde levar a pessoa quando a cena não tem ação executável agora (o motivo vem da Esteira). */
function targetFor(scene: PipelineScene): { label: string; anchor: string } | null {
  const stage = (k: string) => scene.stages.find((s) => s.key === k);
  if (stage("leitura")?.status !== "ok") return null;
  const production = stage("producao");
  const images = stage("imagens");
  // A imagem que trava (ex.: tentativa reprovada na verificação técnica) vem antes do vídeo: é o que o bloqueio diz.
  if (images && images.status !== "ok" && images.blocking !== false) return { label: "Ver as imagens desta cena", anchor: "cena-elenco" };
  if (scene.production === "video_em_revisao") return { label: "Revisar o vídeo desta cena", anchor: "cena-video" };
  if (scene.production === "video_provisorio") return { label: "Concluir a revisão audiovisual do vídeo", anchor: "cena-video" };
  if (production?.summary.startsWith("Aguarda a imagem certa")) return { label: "Importar e revisar a imagem que falta", anchor: "cena-elenco" };
  if (scene.production === "pacote_pronto") return { label: "Baixar o pacote e importar o vídeo gerado", anchor: "cena-video" };
  if (images && images.status !== "ok") return { label: "Ver as imagens desta cena", anchor: "cena-elenco" };
  return null;
}

/** Pacote único do trecho: as cenas vizinhas, sem interrupção, que também estão prontas para exportar (ou já têm pacote
 * atual, ou esperam a imagem certa) podem ir no mesmo pacote — como no lote da Esteira. */
function packMates(scenes: PipelineScene[], index: number): PipelineScene[] {
  const fits = (s: PipelineScene | undefined) =>
    !!s &&
    s.stages[0]?.status === "ok" &&
    (s.next?.kind === "exportar" ? !s.next.needs_choice : !s.next && (s.production === "pacote_pronto" || !!s.stages.find((st) => st.key === "producao")?.summary.startsWith("Aguarda a imagem certa")));
  const out: PipelineScene[] = [];
  for (let i = index - 1; fits(scenes[i]); i--) out.unshift(scenes[i]!);
  for (let i = index + 1; fits(scenes[i]); i++) out.push(scenes[i]!);
  return out;
}

const FRAMES: { which: FrameSlot; title: string; hint: string }[] = [
  { which: "inicio", title: "Quadro inicial", hint: "a referência principal do vídeo (Elementos) e o Início em Frames" },
  { which: "fim", title: "Quadro final", hint: "opcional — só para vídeo em Frames" },
];

/**
 * Vídeo em Elementos (padrão desde 04/10/2026): o quadro inicial aprovado vai sempre, como referência principal; aqui
 * se marcam as imagens do elenco que vão JUNTO. A conta mostra o total contra o confirmado do modelo; passar dele não
 * retira nada sozinho — a pessoa desmarca. Mudar a escolha cria uma revisão nova do roteiro.
 */
function VideoReferences({
  prompt,
  confirmed,
  model,
  onChanged,
}: {
  prompt: PromptView;
  confirmed: number | null;
  model: string;
  onChanged: () => void;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const chosen = prompt.dependencies.video_reference_ids ?? [];
  const images = prompt.dependencies.cast.flatMap((c) => c.references.map((r) => ({ cast: c, ref: r })));
  const total = 1 + chosen.length;
  const over = confirmed != null && total > confirmed;
  const problems = prompt.video_reference_problems ?? [];

  async function toggle(id: string, on: boolean) {
    setBusy(true);
    setError(null);
    try {
      const next = on ? [...chosen, id] : chosen.filter((x) => x !== id);
      await api.setVideoReferences(prompt.id, prompt.revision, next);
      notify("Imagens do vídeo atualizadas: revisão nova do roteiro (aprove de novo).", "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="small scene-video-refs" data-testid="scene-video-refs">
      <strong>Imagens que vão no vídeo (Elementos)</strong>
      <span className="muted"> — o quadro inicial aprovado vai sempre, como referência principal; marque as do elenco que também vão.</span>
      <p className={over ? "pipeline-warn" : "muted"} data-testid="scene-video-refs-count">
        {total} de {confirmed ?? "?"} no {model} (o quadro inicial conta)
        {over ? " — passou do confirmado: desmarque até caber (nada é retirado sozinho)" : ""}
      </p>
      {problems.length > 0 && (
        <ul className="pipeline-warn" data-testid="scene-video-refs-problems">
          {problems.map((p) => (
            <li key={p}>{p} Revise a escolha.</li>
          ))}
        </ul>
      )}
      {images.length === 0 ? (
        <p className="muted">O elenco desta cena não tem imagens na Biblioteca: vai só o quadro inicial.</p>
      ) : (
        <ul>
          {images.map(({ cast, ref }) => (
            <li key={ref.reference_id}>
              <label className="check">
                <input type="checkbox" disabled={busy} checked={chosen.includes(ref.reference_id)}
                  onChange={(e) => void toggle(ref.reference_id, e.target.checked)} />{" "}
                {cast.entity_name}
                {cast.variant_name ? ` (${cast.variant_name})` : ""}
                {ref.caption ? ` — ${ref.caption}` : ""}
              </label>
            </li>
          ))}
        </ul>
      )}
      <p className="muted">Mudar a escolha cria uma revisão nova do roteiro (aprove de novo antes de montar o pacote de vídeo).</p>
      {error && <p className="field-error">{error}</p>}
    </div>
  );
}

/** O pacote atual (não substituído) desta cena e o item dela, sem estar desatualizado. */
function currentPack(exports: FlowExport[], blockId: string, kind: "image" | "video", frame: FrameSlot | null) {
  for (const pack of [...exports].reverse()) {
    if (pack.media_kind !== kind || pack.superseded_by || (pack.frame ?? null) !== frame) continue;
    const item = pack.items.find((i) => i.block_id === blockId && !i.stale_reason);
    if (item) return { pack, item };
  }
  return null;
}

/**
 * Quadro inicial (e final) da cena: imagem parada montada do roteiro de produção aprovado (o instante de “Começa:”, quem
 * aparece, o cenário, o enquadramento), com as imagens do elenco como apoio. É um pacote de IMAGEM da cena (grátis no
 * Flow); o resultado volta aqui para revisar e, aprovado, vai ao vídeo em Frames. Não entra na montagem.
 */
function SceneFrames({
  projectId,
  blockId,
  exports,
  results,
  exportMode,
  onChanged,
}: {
  projectId: string;
  blockId: string;
  exports: FlowExport[];
  results: GenerationResult[];
  exportMode: FlowExportMode | null;
  onChanged: () => void;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState<FrameSlot | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function build(which: FrameSlot) {
    setBusy(which);
    setError(null);
    try {
      const pack = await api.createFlowExport(projectId, { media_kind: "image", block_ids: [blockId], frame: which, ...(exportMode ? { mode: exportMode } : {}) });
      notify(`Pacote ${pack.code} montado (${which === "inicio" ? "quadro inicial" : "quadro final"}). Nada foi enviado.`, "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="card scene-frames" id="cena-quadro" data-testid="scene-frames" aria-labelledby="cena-quadro-titulo">
      <h2 id="cena-quadro-titulo">Quadro inicial da cena</h2>
      <p className="small muted">
        Uma imagem parada do começo da cena, montada do roteiro de produção (o que acontece no início, quem aparece, o cenário e o enquadramento),
        com as imagens do elenco como apoio. Imagem não gasta créditos no Flow. Aprovado aqui, o quadro inicial é a referência principal do vídeo
        (Elementos, o padrão) — e o Início, se o vídeo for em Frames.
      </p>
      {FRAMES.map(({ which, title, hint }) => {
        const current = currentPack(exports, blockId, "image", which);
        const mine = results.filter((r) => r.block_id === blockId && r.frame === which).reverse();
        const approved = mine.find((r) => r.status === "approved");
        if (which === "fim" && !current && mine.length === 0)
          return (
            <p key={which} className="small">
              {title} ({hint}).{" "}
              <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void build(which)}>
                Montar o pacote do quadro final
              </Button>
            </p>
          );
        return (
          <div key={which} className="scene-frame" data-testid={`scene-frame-${which}`}>
            <h3>
              {title} <span className="muted small">— {hint}</span>
            </h3>
            <p className="small">
              {approved ? (
                <strong>
                  {approved.stages?.review.status === "provisorio" ? "Aprovado para uso provisório" : "Aprovado"}: {approved.original_name ?? "imagem"}.
                </strong>
              ) : mine.length ? (
                "A revisar abaixo."
              ) : (
                "Ainda não gerado."
              )}{" "}
              {current ? (
                <>
                  Pacote <span className="mono">{current.pack.code}</span>, item {current.item.code}.{" "}
                  <NavLink className="btn btn--secondary btn--sm" to={paths.queue(projectId, { packId: current.pack.id, itemCodes: [current.item.code] })}>
                    <Send aria-hidden="true" size={14} /> Gerar {title.toLowerCase()} no Flow
                  </NavLink>{" "}
                  <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void build(which)}>
                    Montar de novo
                  </Button>
                </>
              ) : (
                <Button size="sm" variant="secondary" disabled={busy !== null} onClick={() => void build(which)}>
                  Montar o pacote do {title.toLowerCase()}
                </Button>
              )}
            </p>
            {current && (current.item.reference_warnings?.length ?? 0) > 0 && (
              <ul className="small pipeline-warn">
                {current.item.reference_warnings!.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            )}
            {current && (
              <details className="small">
                <summary>Texto do pacote (vai ao Flow sem mudança)</summary>
                <pre className="prompt-text" data-testid={`scene-frame-text-${which}`}>{current.item.text}</pre>
              </details>
            )}
            {mine.length > 0 && (
              <ul className="result-list">
                {mine.map((r) => (
                  <ResultCard key={`${r.id}:${r.revision}`} result={r} exports={exports} onChanged={onChanged} compact />
                ))}
              </ul>
            )}
          </div>
        );
      })}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}

function scrollTo(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

export function ScenePage({ projectId, blockId }: { projectId: string; blockId?: string }) {
  const notify = useToast();
  const [version, setVersion] = useState(0);
  const reload = () => setVersion((v) => v + 1);
  const ws = useResource(() => api.getProject(projectId), `${projectId}:cena-ws:${version}`);
  const pipeline = useResource(() => api.pipeline(projectId), `${projectId}:cena-esteira:${version}`);
  const board = useResource(() => api.promptsBoard(projectId), `${projectId}:cena-prompts:${version}`);
  const narrative = useResource(() => api.narrative(projectId), `${projectId}:cena-leitura:${version}`);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:cena-biblioteca:${version}`);
  const results = useResource(() => api.listResults(projectId), `${projectId}:cena-resultados:${version}`);
  const exports = useResource(() => api.listFlowExports(projectId), `${projectId}:cena-pacotes:${version}`);
  const timeline = useResource(() => api.getTimeline(projectId).catch(() => null), `${projectId}:cena-montagem:${version}`);
  const assetExports = useResource(() => api.listAssetExports(projectId).catch(() => []), `${projectId}:cena-pacotes-imagem:${version}`);
  const capabilities = useResource(() => api.flowCapabilities().catch(() => []), "flow-capabilities");
  const flow = useFlowStatus(projectId);
  const [answers, setAnswers] = useState<Answers>({});
  const [requirements, setRequirements] = useState<RequirementsDraft>({ width: "", height: "", maxSeconds: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<PipelineRunResult | null>(null);
  const [leftOut, setLeftOut] = useState<Set<string>>(new Set());
  const data = pipeline.data;

  const scene = useMemo(() => {
    if (!data) return null;
    const withReading = data.scenes.find((s) => s.stages[0]?.status === "ok");
    return data.scenes.find((s) => s.block_id === blockId) ?? withReading ?? data.scenes[0] ?? null;
  }, [data, blockId]);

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
  const imageResults = data.image_results ?? [];
  // Quadros (início/fim) ficam na seção própria: não são o vídeo da cena nem entram na montagem.
  const sceneVideos: GenerationResult[] = (results.data ?? []).filter((r) => r.block_id === scene.block_id && !r.frame).reverse();
  const startFrame = (results.data ?? []).find((r) => r.block_id === scene.block_id && r.frame === "inicio" && r.status === "approved");
  const videoPack = currentPack(exports.data ?? [], scene.block_id, "video", null);
  const omni = (capabilities.data ?? []).find((c) => c.key === "video-omni") ?? null;
  const clip: TimelineClip | undefined = timeline.data?.clips.find((c) => c.block_id === scene.block_id);
  const hasReading = scene.stages[0]?.status === "ok";
  const given = answers[scene.block_id] ?? {};
  const canRun = !!scene.next && ready(scene, answers);
  const target = scene.next ? null : targetFor(scene);
  const exporting = scene.next?.kind === "exportar" || scene.next?.kind === "exportar_imagens";
  const castIds = (entry?.cast ?? []).map((m) => m.entity_id);
  const mates = scene.next?.kind === "exportar" ? packMates(data.scenes, index) : [];
  const together = mates.filter((s) => !leftOut.has(s.block_id));

  async function runNext() {
    if (!scene?.next) return;
    setBusy(true);
    setError(null);
    try {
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
      setOutcome(out);
      notify(out.message, out.steps.every((s) => s.ok) ? "success" : "info");
      setAnswers((current) => ({ ...current, [scene.block_id]: {} }));
      reload();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function setAudio(policy: AudioPolicy | "default") {
    try {
      await api.setTimelineAudio(projectId, scene!.block_id, policy);
      reload();
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  const go = (id: string) => (window.location.hash = paths.scene(projectId, id));

  return (
    <div className="page scene-page">
      <ProjectCrumbs projectId={projectId} name={ws.data.project.name} page="Cena" />
      <header className="page-header scene-page__header">
        <div>
          <p className="eyebrow">
            Cena {pad(scene.position)} de {pad(data.scenes.length)} · <span className="mono">{formatRange(scene.start_us, scene.end_us)}</span>
          </p>
          <h1 data-testid="scene-title">{scene.production_title ?? scene.title}</h1>
          {scene.production_title && scene.production_title !== scene.title && (
            <p className="small muted" data-testid="scene-original-title">
              Título original (leitura): {scene.title}
            </p>
          )}
          <ol className="pipeline-stages scene-page__stages" aria-label="Etapas da cena">
            {scene.stages.map((s) => (
              <li key={s.key} className={cx("pipeline-stage", `pipeline-stage--${s.status}`)} data-status={s.status} title={`${s.label}: ${s.summary}`}>
                <span className="pipeline-stage__label">{s.label}</span>
                <span className="pipeline-stage__status small">{STATUS[s.status]}</span>
              </li>
            ))}
          </ol>
        </div>
        <nav className="button-row small scene-page__nav" aria-label="Outras cenas">
          <Button size="sm" variant="ghost" icon={ArrowLeft} disabled={!previous} onClick={() => previous && go(previous.block_id)}>
            Cena anterior
          </Button>
          <label className="field field--inline">
            <span className="sr-only">Ir para a cena</span>
            <select aria-label="Ir para a cena" value={scene.block_id} onChange={(e) => go(e.target.value)}>
              {data.scenes.map((s) => (
                <option key={s.block_id} value={s.block_id}>
                  {pad(s.position)} · {s.production_title ?? s.title}
                  {s.stages[0]?.status === "ok" ? "" : " (sem leitura)"}
                </option>
              ))}
            </select>
          </label>
          <Button size="sm" variant="ghost" icon={ArrowRight} disabled={!following} onClick={() => following && go(following.block_id)}>
            Próxima cena
          </Button>
        </nav>
      </header>
      <ProjectNav projectId={projectId} area="cena" blockId={scene.block_id} />

      {/* 1. O próximo passo (uma ação principal) */}
      <section className="card scene-next" data-testid="scene-next" aria-labelledby="cena-proximo">
        <h2 id="cena-proximo">
          <SquarePlay aria-hidden="true" size={18} /> Próximo passo
        </h2>
        {!hasReading ? (
          <div data-testid="scene-no-reading">
            <p>
              <strong>Esta cena ainda não tem leitura aceita</strong>, então não tem roteiro de produção: o estúdio não inventa a cena.
            </p>
            <p className="small muted">{scene.blocker}</p>
            <NavLink to={paths.story(projectId)} className="btn btn--secondary btn--sm">
              <BookOpenText aria-hidden="true" size={14} /> Ler ou aceitar a leitura na História
            </NavLink>
          </div>
        ) : scene.next ? (
          <>
            <p className="scene-next__action" data-testid="scene-next-action">
              <strong>{scene.next.label}</strong>
            </p>
            {scene.next.summary.length > 0 && (
              <ul className="small">
                {scene.next.summary.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            )}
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
            <div className="button-row">
              <Button variant="primary" icon={Play} disabled={busy || !canRun} onClick={() => void runNext()}>
                {scene.next.label}
              </Button>
              {scene.next.needs_choice && !canRun && <span className="small pipeline-warn">Responda acima para continuar.</span>}
              <span className="small muted">
                Mesma execução da Esteira, {together.length ? "com esta cena e as marcadas acima" : "só com esta cena"}; fica registrada com quem executou.
              </span>
            </div>
          </>
        ) : (
          <>
            <p data-testid="scene-blocker">
              <strong>{scene.blocker ?? "Nada a fazer nesta cena agora."}</strong>
            </p>
            {target && (
              <Button variant="primary" onClick={() => scrollTo(target.anchor)}>
                {target.label}
              </Button>
            )}
          </>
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

      <div className="scene-page__grid">
        {/* 2. Roteiro de produção (o que vai para a geração) e, recolhida, a leitura do original */}
        <section className="card scene-script" data-testid="scene-script" aria-labelledby="cena-roteiro">
          <h2 id="cena-roteiro">Roteiro de produção</h2>
          {prompt ? (
            <>
              <p className="small" data-testid="scene-script-source">
                <strong>É este texto que vai para a geração</strong> — prompt da cena, revisão {prompt.revision} <StatusBadge state={prompt.review.state} compact />
                {prompt.review.state === "stale" && <span className="pipeline-warn"> · usa versões antigas: o próximo passo atualiza</span>}
              </p>
              <div className="scene-script__action" data-testid="scene-script-action">
                {prompt.fields.action || <em className="muted">Ação ainda a definir.</em>}
              </div>
              <dl className="scene-script__facts small">
                {prompt.fields.camera && (
                  <>
                    <dt>Câmera</dt>
                    <dd>{prompt.fields.camera}</dd>
                  </>
                )}
                <dt>Duração planejada</dt>
                <dd className="mono">{formatSeconds(prompt.fields.planned_duration_us)} s</dd>
              </dl>
              <h3 className="scene-sub">Falas (pt-BR) — vão para a geração</h3>
              {prompt.fields.dialogue ? (
                <p className="scene-script__dialogue" data-testid="scene-dialogue">
                  {prompt.fields.dialogue}
                </p>
              ) : (
                <p className="muted small">Sem falas nesta cena.</p>
              )}
              <details className="scene-fold" data-testid="scene-final-text">
                <summary>
                  <FileText aria-hidden="true" size={14} /> Texto completo que vai para o pacote (revisão {prompt.revision})
                </summary>
                <pre className="prompt-text">{prompt.text}</pre>
              </details>
              <p className="small">
                <NavLink to={paths.prompts(projectId, scene.block_id)}>Editar o texto, ver versões e histórico (Prompts)</NavLink>
              </p>
            </>
          ) : hasReading ? (
            <p className="muted" data-testid="scene-script-empty">
              Ainda não há roteiro de produção desta cena. O próximo passo cria o texto a partir da leitura aceita (ação e falas) e das fichas.
            </p>
          ) : (
            <p className="muted">Sem leitura, não há roteiro de produção.</p>
          )}
          {reading?.reading && (
            <details className="scene-fold scene-original" data-testid="scene-original">
              <summary>
                <BookOpenText aria-hidden="true" size={14} /> Leitura do original — referência, <strong>não vai para a geração</strong>
              </summary>
              <p className="small muted">
                O que o agente leu no vídeo original{ws.data.project.derived_from_project_id ? " (com os nomes do original)" : ""}. O roteiro de produção acima é
                o que vale para gerar.
              </p>
              <dl className="small">
                <Claim label="Onde" claim={reading.reading.setting} />
                <Claim label="O que acontece" claim={reading.reading.action} />
                <Claim label="Começa" claim={reading.reading.initial_state} />
                <Claim label="Termina" claim={reading.reading.final_state} />
                <Claim label="Por que a cena existe" claim={reading.reading.narrative_function} />
              </dl>
              {reading.reading.characters.length > 0 && (
                <ul className="small">
                  {reading.reading.characters.map((c) => (
                    <li key={c.name}>
                      <strong>{c.name}</strong>
                      {c.appearance_label ? ` (${c.appearance_label})` : ""}
                      {c.emotion ? ` — ${c.emotion.text}` : ""}
                    </li>
                  ))}
                </ul>
              )}
              <p className="small">
                <NavLink to={paths.story(projectId)}>Evidências e versões da leitura (História)</NavLink>
              </p>
            </details>
          )}
        </section>

        {/* 3. Elenco e referências desta cena */}
        <section className="card scene-cast" id="cena-elenco" data-testid="scene-cast" aria-labelledby="cena-elenco-titulo">
          <h2 id="cena-elenco-titulo">Quem aparece e as imagens desta cena</h2>
          {(entry?.cast ?? []).length === 0 ? (
            <p className="muted small">Ninguém da Biblioteca ligado a esta cena ainda.</p>
          ) : (
            <ul className="scene-cast__list">
              {entry!.cast.map((member) => {
                const entity = entities.get(member.entity_id);
                const variant = entity?.variants.find((v) => v.id === member.variant_id);
                const look = imageFor(member, scene, data, imageResults);
                // Tentativas desta aparência e da imagem principal (que vai como apoio): as mesmas que a aprovação em conjunto considera.
                const attempts = imageResults.filter((r) => r.entity_id === member.entity_id && [null, member.variant_id ?? null].includes(r.variant_id ?? null));
                const openAttempts = attempts.filter((r) => ["pendente", "provisorio"].includes(r.stages.review.status));
                // Fila do Flow: o item deste membro na fila mais recente, e o pacote atual que o leva (para “Gerar no Flow”).
                const sameLook = (x: { entity_id?: string | null; variant_id?: string | null }) =>
                  x.entity_id === member.entity_id && (x.variant_id ?? null) === (member.variant_id ?? null);
                const queued = flow.run?.items.find(sameLook) ?? null;
                const queuedLast = queued?.attempts[queued.attempts.length - 1];
                const inQueue = !!queued && queueOpen(flow.run) && !["finished", "skipped", "blocked"].includes(queued.state);
                const packItem = (assetExports.data ?? [])
                  .filter((pack) => !pack.superseded_by)
                  .flatMap((pack) => pack.items.filter((i) => sameLook(i) && !i.stale_reason).map((i) => ({ pack, item: i })))[0];
                const needsImage = look.tone !== "ok";
                return (
                  <li key={member.entity_id} className="scene-member" data-testid="scene-member" data-name={member.name}>
                    <div className="scene-member__image">
                      {look.ref ? (
                        <img src={urls.asset(look.ref.asset_id)} alt={`Imagem de ${member.name}`} loading="lazy" />
                      ) : (
                        <span className="frames__missing">
                          <ImageOff aria-hidden="true" size={16} /> sem imagem
                        </span>
                      )}
                    </div>
                    <div className="scene-member__body">
                      <p>
                        <span className="muted small">{KIND[member.kind] ?? "Item"}</span> <strong>{member.name}</strong>
                        {member.entity_state !== "approved" && <StatusBadge state={member.entity_state} compact />}
                      </p>
                      <p className="small" data-testid="scene-member-look">
                        {variant ? (
                          <>
                            Aparência nesta cena: <strong>{variant.name}</strong> — {variant.variant_spec || <em>sem descrição</em>}
                          </>
                        ) : (
                          <>Aparência principal{entity?.style_spec ? `: ${entity.style_spec}` : ""}</>
                        )}
                      </p>
                      <p className={cx("small", look.tone === "warn" && "pipeline-warn", look.tone === "muted" && "muted")} data-testid="scene-member-image">
                        Imagem que vai à geração: {look.role}
                        {look.provisional && <strong> · uso provisório (revisão audiovisual não concluída)</strong>}
                      </p>
                      {openAttempts.length > 0 && (
                        <p className="small" data-testid="scene-member-to-review">
                          <span className="badge badge--needs_review">
                            {openAttempts.length} {openAttempts.length === 1 ? "variação" : "variações"} para revisar
                          </span>{" "}
                          <span className="muted">em “Imagens importadas”, abaixo</span>
                        </p>
                      )}
                      {inQueue && (
                        <p className="small" data-testid="scene-member-queue">
                          <Send aria-hidden="true" size={13} /> Na fila do Flow ({flow.run!.status_label}): <strong>{queuedLast?.state_label ?? queued!.status_label}</strong>
                          {queuedLast?.message ? <span className="muted"> — {queuedLast.message}</span> : null}{" "}
                          <NavLink to={paths.queue(projectId)}>ver a fila</NavLink>
                        </p>
                      )}
                      {needsImage && !inQueue && openAttempts.length === 0 && (
                        <p className="small" data-testid="scene-member-generate">
                          {packItem ? (
                            <NavLink
                              to={paths.queue(projectId, { packId: packItem.pack.id, itemCodes: [packItem.item.code] })}
                              className="btn btn--secondary btn--sm"
                              title={`Abre a Fila do Flow com ${packItem.item.file_prefix} escolhido. Criar a fila não envia nada.`}
                            >
                              <Send aria-hidden="true" size={14} /> Gerar no Flow
                            </NavLink>
                          ) : (
                            <NavLink to={paths.library(projectId)}>Montar o pacote de imagens na Biblioteca para gerar no Flow</NavLink>
                          )}
                        </p>
                      )}
                      {look.decision && (
                        <AppearanceDecisions projectId={projectId} items={[look.decision]} onChanged={reload} inline />
                      )}
                      {attempts.length > 0 && (
                        <details className="scene-fold" open={openAttempts.length > 0 || undefined} data-testid="scene-member-attempts">
                          <summary>
                            Imagens importadas{member.variant_id ? " (desta aparência e da principal)" : ""} ({attempts.length})
                            {openAttempts.length > 0 ? ` — ${openAttempts.length} para revisar ou concluir` : ""}
                          </summary>
                          <ul className="pipeline-attempts">
                            {attempts.map((r) => (
                              <ImageAttempt key={r.id} result={r} onChanged={reload} compact />
                            ))}
                          </ul>
                        </details>
                      )}
                      <details className="scene-fold small">
                        <summary>Quem é (identidade, igual em todas as aparências)</summary>
                        <p>{entity?.identity_spec || <em className="muted">sem descrição</em>}</p>
                      </details>
                      <NavLink to={paths.libraryItem(projectId, member.entity_id, variant ? "aparencia" : "quem", scene.block_id)} className="small">
                        Ficha completa na Biblioteca <ExternalLink aria-hidden="true" size={11} />
                      </NavLink>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
          <div className="scene-import" data-testid="scene-import">
            <ResultImport projectId={projectId} data={data} onChanged={reload} label="Importar imagem, vídeo ou recibo desta cena" only={{ blockId: scene.block_id, entityIds: castIds }} />
          </div>
        </section>
      </div>

      {/* 4. Quadro inicial (e final): imagem parada que vai ao vídeo em Frames */}
      <SceneFrames
        projectId={projectId}
        blockId={scene.block_id}
        exports={exports.data ?? []}
        results={results.data ?? []}
        exportMode={(data.export_defaults.mode as FlowExportMode | null) ?? null}
        onChanged={reload}
      />

      {/* 5. Vídeo desta cena: pacote, resultados (três estados) e montagem */}
      <section className="card scene-video" id="cena-video" data-testid="scene-video" aria-labelledby="cena-video-titulo">
        <h2 id="cena-video-titulo">Vídeo desta cena</h2>
        <p className="small" data-testid="scene-production">
          <strong>{PRODUCTION[scene.production]}</strong>
          {scene.package && (
            <>
              {" "}
              · pacote <span className="mono">{scene.package.code}</span>, item {scene.package.item_code}{" "}
              <a className="btn btn--ghost btn--sm" href={urls.flowPackage(scene.package.export_id)} download>
                Baixar o pacote
              </a>
            </>
          )}
        </p>
        <p className="small" data-testid="scene-video-flow">
          {!startFrame ? (
            <span className="muted">Vídeo no Flow (Elementos): aprove antes o quadro inicial, acima — ele é a referência principal do vídeo.</span>
          ) : !videoPack ? (
            <span className="muted">Quadro inicial aprovado. Falta o pacote de vídeo atual desta cena (o próximo passo, no topo).</span>
          ) : (
            <>
              Quadro inicial aprovado · pacote de vídeo <span className="mono">{videoPack.pack.code}</span>.{" "}
              <NavLink className="btn btn--secondary btn--sm" to={paths.queue(projectId, { packId: videoPack.pack.id, itemCodes: [videoPack.item.code] })}>
                <Send aria-hidden="true" size={14} /> Gerar vídeo no Flow ({videoPack.pack.video_mode ?? "modo não registrado"})
              </NavLink>{" "}
              <span className="muted">Na fila: modelo e duração, com o custo da tabela antes de criar.</span>
            </>
          )}
        </p>
        {startFrame && prompt && (
          <VideoReferences prompt={prompt} confirmed={omni?.confirmed_references ?? null} model={omni?.flow_label ?? "Omni 1.1 Flash"} onChanged={reload} />
        )}
        {videoPack && (
          <details className="small" data-testid="scene-video-package">
            <summary>Texto do pacote de vídeo (vai ao Flow sem mudança)</summary>
            {(videoPack.item.pinned_frames ?? []).map((pin) => (
              <p key={pin.role} className="muted" data-testid="scene-video-pinned">
                Quadro {pin.role === "inicio" ? "inicial" : "final"} fixado: pacote {pin.export_code}/{pin.item_code} · {pin.review ?? pin.decision}
                {pin.decided_by ? ` por ${pin.decided_by}` : ""}
              </p>
            ))}
            {(videoPack.item.text_changes ?? []).length > 0 && (
              <ul className="muted" data-testid="scene-video-text-changes">
                {videoPack.item.text_changes!.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            )}
            <pre className="prompt-text" data-testid="scene-video-text">{videoPack.item.text}</pre>
          </details>
        )}
        {sceneVideos.length === 0 ? (
          <p className="muted small">Nenhum vídeo importado para esta cena. Importe acima (o nome com o prefixo do item, ou escolha o item).</p>
        ) : (
          <ul className="result-list">
            {sceneVideos.map((r) => (
              <ResultCard key={r.id} result={r} exports={exports.data ?? []} onChanged={reload} compact />
            ))}
          </ul>
        )}
        {clip?.has_generated_audio && (
          <div className="small scene-audio" data-testid="scene-audio">
            <label className="field field--inline">
              <span>Áudio na montagem</span>
              <select aria-label="Áudio desta cena na montagem" value={clip.audio_policy} onChange={(e) => void setAudio(e.target.value as AudioPolicy)}>
                <option value="preserve">Preservar o áudio aprovado (no lugar do original)</option>
                <option value="mute">Mudo (fica o áudio original)</option>
                <option value="generated">Somar ao original (risco de dupla voz)</option>
              </select>
            </label>
            <span className="muted">
              {" "}
              {clip.audio_policy_is_default ? "padrão" : "escolha"}: {clip.audio_policy_reason}
              {clip.audio_origin && ` · origem: ${clip.audio_origin} · tratamento: ${clip.audio_treatment ?? "desconhecido"}`}
            </span>
          </div>
        )}
      </section>

      <details className="card small scene-fold" data-testid="scene-details">
        <summary>Detalhes técnicos da cena (etapas da Esteira)</summary>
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
      </details>
    </div>
  );
}
