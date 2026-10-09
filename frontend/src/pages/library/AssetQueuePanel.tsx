// Biblioteca: fila no Flow a partir de um pacote de imagens, no MODO DIRETO do Flow (caixa da grade, Agente desligado),
// pela extensão AlterLife Flow no Edge. Criar não envia. Antes de iniciar, a extensão LÊ a caixa (modo, modelo,
// formato, quantidade, Agente e o custo indicado) e a leitura aparece aqui; só “Iniciar” (com a leitura conferindo, a
// confirmação de gasto e o projeto do Flow) deixa a extensão enviar, um item por vez. Nada é alterado no Flow:
// diferente do esperado → a fila não inicia ou pausa. Os resultados viram tentativas do item, “a revisar” na tela da
// cena, com editor, arquivo, SHA-256 e tempos registrados.
// Três origens, o mesmo caminho: pacote de imagens da Biblioteca; QUADROS das cenas (imagem parada do início ou do fim,
// grátis); VÍDEO das cenas (pago), no modo registrado NO PACOTE (Elementos, o padrão: o quadro inicial aprovado como
// referência principal; Frames: o inicial e o final fixados como Início e Fim), 720p, x1, com o modelo e a duração
// escolhidos aqui e o custo da tabela mostrado antes e conferido com o rótulo do Flow.
// Reuso (04/10/2026): imagens que já estão no projeto do Flow são reusadas pelo id do anexo; a que não for localizada
// pausa o item, sem subir nada, com as saídas (procurar de novo, escolher no Flow, cópia nova autorizada, pular).
// Vez global (F2-29): com outra fila ativa (de qualquer projeto), “Pedir a vez” põe esta fila aguardando, na ordem de
// chegada; na vez, só a leitura feita na hora decide o início. “Tirar da espera” não envia nada.
import { ListOrdered, LogOut, Pause, Play, Square } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type {
  AssetAttemptView,
  AssetExportView,
  AssetRunItemView,
  AssetRunView,
  BridgeStatus,
  FlowCapability,
  FlowExport,
  FlowMedia,
  FlowSeen,
  FlowTurnOverview,
  FlowSettings,
  QueueSource,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, cx } from "../../components/ui";
import { who } from "../../components/FlowTurnPanel";
import { formatSeconds, US_PER_SECOND } from "../../lib/time";

const ASPECTS: FlowSettings["aspect"][] = ["9:16", "3:4", "1:1", "4:3", "16:9"];
const MODELS = ["Nano Banana Pro", "Nano Banana 2", "Nano Banana 2 Lite"];
const ACTIONS = {
  retry: "Nova tentativa (gasta crédito)",
  verify: "Procurar de novo (não gasta)",
  skip: "Pular",
  not_sent: "Nada foi enviado (confirmo)",
  sent_by_hand: "Foi enviado à mão (procurar o resultado)",
  search_again: "Procurar de novo no Flow",
  manual_pick: "Escolher no Flow (incluo à mão; o id é conferido)",
  allow_copy: "Subir uma cópia nova (autorizo, uma vez)",
  search_result: "Procurar o resultado deste envio (só procura; não reenvia nem gasta)",
} as const;
const HOW = { reusada: "reusada (id conferido)", enviada: "enviada (primeira vez ou cópia autorizada)", escolha_manual: "incluída à mão (id conferido)" } as const;
const NOT_LOCATED = {
  limite: "5 candidatas conferidas, nenhuma com o id desta imagem",
  sem_titulo: "sem título conhecido para buscar",
  sem_candidata: "a busca não trouxe nenhuma imagem",
  nenhuma_confere: "as candidatas da busca não tinham o id desta imagem",
  falha_de_leitura: "o seletor ou o anexo não deu para ler, ou a caixa não pôde ser refeita",
  escolha_manual_errada: "a imagem incluída à mão não é desta versão",
  escolha_manual_sem_inclusao: "ninguém incluiu a imagem à mão em 5 minutos",
} as Record<string, string>;
const MODE_ORIGIN = {
  pacote: "do pacote",
  fila: "das filas que usaram o pacote",
  filas_divergentes: "modo não registrado: filas em modos diferentes",
  sem_registro: "modo não registrado (pacote anterior a 04/10/2026)",
} as const;
const AGAIN = "Tentar de novo (nada foi gasto)";
const PROBLEM = ["error", "failed", "uncertain", "abandoned", "not_accepted"];
const TIMINGS = { clique: "clique", aceitacao: "aceito", primeiro_resultado: "1º bloco novo", fim: "conferido", download: "baixado" } as const;

const SOURCES: Record<QueueSource, string> = {
  asset: "Pacote de imagens da Biblioteca",
  scene_image: "Quadros das cenas (imagem, grátis)",
  scene_video: "Vídeo das cenas (pago)",
};
const FRAME_LABELS = { inicio: "Quadro inicial", fim: "Quadro final" } as const;
const IMAGE_DEFAULT: FlowSettings = { aspect: "9:16", count: 1, model: "Nano Banana Pro" };

/** Modelo pelo que importa (letras e números): “Veo 3.1 Lite” = “veo31lite”. */
const modelKey = (m: string | null | undefined) => (m ?? "").toLowerCase().replace(/[^a-z0-9]/g, "");

/** Os modelos de vídeo com durações e custo conhecidos (tabela do estúdio). */
export const videoModels = (caps: FlowCapability[]) =>
  caps.filter((c) => c.operation === "video" && c.flow_label && (c.durations_s?.length ?? 0) > 0);

/** Custo pela tabela (720p, x1) do modelo e da duração; null = fora da tabela. */
export function tableCost(caps: FlowCapability[], model: string, duration: number | null | undefined): number | null {
  const cap = videoModels(caps).find((c) => modelKey(c.flow_label) === modelKey(model));
  if (!cap || duration == null) return null;
  return cap.costs_720p?.[String(duration)] ?? null;
}

/** O que se espera na caixa, em uma linha. */
export function describeExpected(e: FlowSettings): string {
  if (e.mode === "Vídeo")
    return `Vídeo (${e.video_mode ?? "modo do pacote"}), ${e.model}, ${e.aspect}, ${e.resolution ?? "720p"}, ${e.duration_s ?? "?"} s, x1 · ${e.cost_credits ?? "?"} créditos por envio pela tabela`;
  return `Imagem, ${e.model}, ${e.aspect}, x${e.count} · grátis`;
}

/** A duração planejada da cena cabe no clipe? Nada é cortado nem acelerado sozinho: só o que fazer na montagem. */
export function durationFit(plannedUs: number | null | undefined, clipS: number | null | undefined): string | null {
  if (!plannedUs || !clipS) return null;
  const gap = clipS * US_PER_SECOND - plannedUs;
  if (gap >= 0) return `cena ${formatSeconds(plannedUs)} s · clipe ${clipS} s: cabe (sobram ${formatSeconds(gap)} s, cortar na montagem)`;
  return `cena ${formatSeconds(plannedUs)} s · clipe ${clipS} s: faltam ${formatSeconds(-gap)} s — completar na montagem (segurar o último quadro ou desacelerar) ou dividir a cena`;
}

/** O que a leitura da caixa difere do esperado (só para mostrar; quem decide é o estúdio). */
export function seenDifferences(expected: FlowSettings, seen: FlowSeen | null): string[] {
  if (!seen) return [];
  if (seen.agent_on) return ["o Agente está ligado (desligue na caixa)"];
  const s = seen.settings;
  if (!s) return ["não deu para ler as configurações"];
  const out: string[] = [];
  const video = expected.mode === "Vídeo";
  if ((s.mode ?? "Imagem") !== (expected.mode ?? "Imagem")) out.push(`modo ${s.mode ?? "?"}`);
  if (video && expected.video_mode && s.video_mode !== expected.video_mode)
    out.push(`${s.video_mode ?? "Frames/Elementos ?"} (esperado ${expected.video_mode})`);
  if (s.aspect !== expected.aspect) out.push(`formato ${s.aspect ?? "?"}`);
  if (s.count !== expected.count) out.push(`quantidade x${s.count ?? "?"}`);
  if (modelKey(s.model) !== modelKey(expected.model)) out.push(`modelo ${s.model ?? "?"}`);
  if (video && s.resolution !== "720p") out.push(`resolução ${s.resolution ?? "?"} (vídeo é sempre 720p)`);
  if (video && s.duration_s !== expected.duration_s) out.push(`duração ${s.duration_s ?? "?"} s`);
  if (video && expected.cost_credits != null && seen.cost_credits !== expected.cost_credits)
    out.push(`custo ${seen.cost_credits ?? "?"} crédito(s) (pela tabela: ${expected.cost_credits})`);
  if (!video && seen.cost_credits) out.push(`custo ${seen.cost_credits} crédito(s) (imagem é grátis)`);
  return out;
}

/** Um pacote como a fila precisa: itens com código, prefixo, rótulo e o motivo de não poder ir. */
type PackItem = {
  code: string; file_prefix: string; label: string; stale_reason?: string | null; block_id?: string; planned_duration_us?: number;
  /** Vídeo: quadros fixados no pacote (pacote anterior a 04/10/2026 não tem e não abre fila nova). */
  pinned?: number;
}; // prettier-ignore
type Pack = {
  id: string; code: string; label: string; items: PackItem[];
  video_mode?: FlowExport["video_mode"]; video_mode_origin?: FlowExport["video_mode_origin"];
}; // prettier-ignore

export function packsFor(source: QueueSource, exports: AssetExportView[], sceneExports: FlowExport[]): Pack[] {
  if (source === "asset")
    return exports
      .filter((x) => !x.superseded_by)
      .map((x) => ({ id: x.id, code: x.code, label: `${x.code} · ${x.items.length} item(ns)`, items: x.items }));
  const kind = source === "scene_video" ? "video" : "image";
  return sceneExports
    .filter((x) => x.media_kind === kind && !x.superseded_by)
    .map((x) => ({
      id: x.id,
      code: x.code,
      label: `${x.code} · ${x.frame ? FRAME_LABELS[x.frame] : kind === "video" ? `vídeo em ${x.video_mode ?? "modo não registrado"}` : "imagem da cena"} · ${x.items.length} cena(s)`,
      video_mode: x.video_mode,
      video_mode_origin: x.video_mode_origin,
      items: x.items.map((i) => ({
        pinned: i.pinned_frames?.length ?? 0,
        code: i.code,
        file_prefix: i.file_prefix,
        label: `Cena ${String(i.block_position).padStart(2, "0")} — ${i.block_title}`,
        stale_reason: i.stale_reason,
        block_id: i.block_id,
        planned_duration_us: i.planned_duration_us,
      })),
    }));
}

/** De que origem é um pacote (para abrir já escolhido por “Gerar no Flow”). */
function sourceOf(id: string, exports: AssetExportView[], sceneExports: FlowExport[]): QueueSource | null {
  if (exports.some((x) => x.id === id)) return "asset";
  const scene = sceneExports.find((x) => x.id === id);
  return scene ? (scene.media_kind === "video" ? "scene_video" : "scene_image") : null;
}

const clock = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleTimeString("pt-BR") : null);
const delivered = (run: AssetRunView | null) =>
  run ? run.items.flatMap((i) => i.attempts.flatMap((a) => a.results.filter((r) => r.file_name))).length : 0;

/** Rótulo da ação no item: refazer o que parou antes do envio não gasta crédito. */
const actionLabel = (action: keyof typeof ACTIONS, last: AssetAttemptView | undefined) =>
  action === "retry" && last && !last.may_have_spent ? AGAIN : ACTIONS[action];

/** As mídias do mesmo conteúdo já no projeto do Flow (original e cópias), com a preferida e a troca registrada. */
function FlowMediaGroup({ projectId, sha256 }: { projectId: string; sha256: string }) {
  const notify = useToast();
  const [media, setMedia] = useState<FlowMedia[] | null>(null);
  const load = useCallback(() => void api.listFlowMedia(projectId, sha256).then(setMedia).catch(() => setMedia([])), [projectId, sha256]);
  return (
    <details className="small" onToggle={(e) => (e.currentTarget.open && media === null ? load() : undefined)}>
      <summary>Mídias desta imagem no Flow</summary>
      {media === null ? (
        <span className="muted">Carregando…</span>
      ) : media.length === 0 ? (
        <span className="muted">Nenhuma registrada.</span>
      ) : (
        <ul data-testid="asset-queue-flow-media">
          {media.map((m) => (
            <li key={m.id}>
              <span className="mono">{m.file_id.slice(0, 8)}</span> · {m.origin === "gerada" ? "original gerada no Flow" : "cópia enviada"}
              {m.flow_title ? ` · “${m.flow_title}”` : ""}
              {m.preferred ? (
                <strong> · preferida</strong>
              ) : (
                <Button size="sm" variant="ghost"
                  onClick={() => void api.setFlowMediaPreferred(m.id).then(() => { notify("Mídia preferida trocada (registrado).", "success"); load(); })}>
                  Tornar preferida
                </Button>
              )}
              {m.preference_reason && m.preferred ? <span className="muted"> ({m.preference_reason})</span> : null}
            </li>
          ))}
        </ul>
      )}
    </details>
  );
}

function AttemptDetails({ attempt, projectId }: { attempt: AssetAttemptView; projectId: string }) {
  const times = Object.entries(TIMINGS).filter(([k]) => attempt.timings?.[k]);
  return (
    <>
      {attempt.conta_flow && <p className="small">Conta do Flow {attempt.conta_flow.indice}{attempt.conta_flow.email_mascarado ? ` · ${attempt.conta_flow.email_mascarado}` : ""}</p>}
      {attempt.attached?.length > 0 && (
        <div className="small" data-testid="asset-queue-attached">
          Anexos:
          <ul>
            {attempt.attached.map((a, n) => (
              <li key={`${a.index ?? n}`}>
                {a.name ?? "?"} — {a.como ? HOW[a.como] : (a.metodo ?? "?")}
                {a.file_id ? <> · id <span className="mono">{a.file_id.slice(0, 8)}</span></> : null}
                {a.sha256 ? <FlowMediaGroup projectId={projectId} sha256={a.sha256} /> : null}
              </li>
            ))}
          </ul>
        </div>
      )}
      {attempt.results.length > 0 && (
        <ul className="small" data-testid="asset-queue-results">
          {attempt.results.map((r, n) => (
            <li key={r.file_id ?? n}>
              {r.file_name ?? "a baixar"}
              {r.width ? ` · ${r.mime ?? ""} ${r.width}×${r.height}` : ""} · editor <span className="mono">{(r.edit_id ?? "?").slice(0, 8)}</span> · arquivo{" "}
              <span className="mono">{(r.file_id ?? "?").slice(0, 8)}</span>
              {r.sha256 ? (
                <>
                  {" "}
                  · SHA-256 <span className="mono">{r.sha256.slice(0, 12)}…</span>
                </>
              ) : null}{" "}
              · histórico {r.history_check ?? "?"}
              {r.contract && <div data-testid="asset-queue-contract">Contrato do arquivo: {r.contract}</div>}
            </li>
          ))}
        </ul>
      )}
      {times.length > 0 && (
        <div className="muted small" data-testid="asset-queue-timings">
          Tempos: {times.map(([k, label]) => `${label} ${clock(attempt.timings[k])}`).join(" · ")}
        </div>
      )}
    </>
  );
}

/** Imagem conhecida não localizada nesta busca: o motivo, os termos e as candidatas; as saídas (nada sobe sozinho). */
function NotLocatedBox({
  item,
  busy,
  onAction,
}: {
  item: AssetRunItemView;
  busy: boolean;
  onAction: (action: "search_again" | "manual_pick" | "allow_copy" | "skip", term?: string) => void;
}) {
  const [term, setTerm] = useState("");
  const miss = item.recovery!.not_located!;
  return (
    <Callout tone="warning" title={`Não localizada nesta busca: ${miss.entity_name ?? `imagem ${miss.index + 1}`}`}>
      <p className="small" data-testid="asset-queue-not-located">
        {NOT_LOCATED[miss.reason] ?? miss.reason}. Termos: {miss.terms.length ? miss.terms.join(", ") : "—"}. Nada foi enviado e a imagem não foi dada como perdida.
      </p>
      {miss.candidates.length > 0 && (
        <p className="small muted">Candidatas conferidas: {miss.candidates.map((c) => `${c.title ?? "?"} (${(c.file_id ?? "sem id").slice(0, 8)})`).join("; ")}</p>
      )}
      <div className="button-row small">
        <input aria-label="Termo de busca no Flow" placeholder="Título no Flow (opcional)" value={term} onChange={(e) => setTerm(e.target.value)} />
        <Button size="sm" variant="secondary" disabled={busy} onClick={() => onAction("search_again", term.trim() || undefined)}>
          {ACTIONS.search_again}
        </Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAction("manual_pick")}>{ACTIONS.manual_pick}</Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAction("allow_copy")}>{ACTIONS.allow_copy}</Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAction("skip")}>{ACTIONS.skip}</Button>
      </div>
    </Callout>
  );
}

export function AssetQueuePanel({
  projectId,
  exports,
  onChanged,
  initialExportId,
  initialCodes,
  sceneExports,
  capabilities = [],
}: {
  projectId: string;
  exports: AssetExportView[];
  onChanged: () => void;
  /** “Gerar no Flow”: pacote e itens já escolhidos (os desatualizados ficam de fora). */
  initialExportId?: string;
  initialCodes?: string[];
  /** Pacotes das cenas (quadros e vídeo); sem eles, só a Biblioteca. */
  sceneExports?: FlowExport[];
  /** Tabela de modelos do Flow (durações e custo do vídeo). */
  capabilities?: FlowCapability[];
  /** (Anterior a 04/10/2026; hoje o pacote de vídeo fixa os quadros e diz sozinho o que pode ir.) */
  framesReady?: Set<string>;
}) {
  const notify = useToast();
  const [run, setRun] = useState<AssetRunView | null>(null);
  const [bridge, setBridge] = useState<BridgeStatus | null>(null);
  const [source, setSource] = useState<QueueSource>("asset");
  const [exportId, setExportId] = useState("");
  const [codes, setCodes] = useState<Set<string>>(new Set());
  const [preset, setPreset] = useState(false);
  const [expected, setExpected] = useState<FlowSettings>(IMAGE_DEFAULT);
  const models = videoModels(capabilities);
  const videoDefault = (): FlowSettings => {
    const omni = models.find((m) => modelKey(m.flow_label) === "omni11flash") ?? models[0];
    const durations = omni?.durations_s ?? [];
    return { mode: "Vídeo", video_mode: null, aspect: "9:16", count: 1, model: omni?.flow_label ?? "", resolution: "720p", duration_s: durations[durations.length - 1] ?? null };
  };
  const chooseSource = (next: QueueSource) => {
    setSource(next);
    setExportId("");
    setCodes(new Set());
    setExpected(next === "scene_video" ? videoDefault() : IMAGE_DEFAULT);
  };
  // Vídeo: o pacote fixa os quadros aprovados (04/10/2026). Pacote anterior, sem versões fixadas, não abre fila nova.
  const frameBlocked = (item: PackItem) => source === "scene_video" && !item.pinned;
  const blockedReason = (item: PackItem) =>
    item.stale_reason || (frameBlocked(item) ? "pacote anterior sem versões fixadas dos quadros: monte um pacote novo na tela da cena" : null);
  useEffect(() => {
    // Abre com o pacote e os itens de “Gerar no Flow” assim que os pacotes chegam (uma vez).
    if (preset || !initialExportId) return;
    const from = sourceOf(initialExportId, exports, sceneExports ?? []);
    if (!from || (from === "scene_video" && models.length === 0)) return;
    const pack = packsFor(from, exports, sceneExports ?? []).find((x) => x.id === initialExportId);
    if (!pack) return;
    setSource(from);
    if (from === "scene_video") setExpected(videoDefault());
    const usable = pack.items.filter((i) => !i.stale_reason && (!initialCodes || initialCodes.includes(i.code)));
    setExportId(pack.id);
    setCodes(new Set(usable.map((i) => i.code)));
    setPreset(true);
  }, [exports, sceneExports, capabilities, initialExportId, initialCodes, preset]);
  const [maxAttempts, setMaxAttempts] = useState(1);
  const [spend, setSpend] = useState(false);
  const [allowCopy, setAllowCopy] = useState(false);
  const [turn, setTurn] = useState<FlowTurnOverview | null>(null);
  const [project, setProject] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [current, status, global] = await Promise.all([
        api.assetQueueCurrent(projectId),
        api.bridgeStatus().catch(() => null),
        api.flowTurn().catch(() => null),
      ]);
      setRun((before) => {
        if (before && current && delivered(before) !== delivered(current)) onChanged();
        return current;
      });
      setBridge(status);
      setTurn(global);
    } catch {
      /* a próxima volta tenta de novo */
    }
  }, [projectId, onChanged]);
  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const open = run && ["ready", "queued", "turn", "running", "paused"].includes(run.status);
  const waitingTurn = run?.status === "queued" || run?.status === "turn";
  const usable = packsFor(source, exports, sceneExports ?? []);
  const pack = usable.find((x) => x.id === exportId) ?? null;
  const isVideo = expected.mode === "Vídeo";
  const videoModel = models.find((m) => modelKey(m.flow_label) === modelKey(expected.model)) ?? null;
  const cost = isVideo ? tableCost(capabilities, expected.model, expected.duration_s) : 0;
  const chosen = pack ? pack.items.filter((i) => codes.has(i.code) && !blockedReason(i)) : [];
  const projects = Array.from(new Set((bridge?.links ?? []).filter((l) => l.online && l.flow_project).map((l) => l.flow_project as string)));
  const seen = run?.flow_seen ?? null;
  const differs = run ? seenDifferences(run.expected, seen) : [];
  // Outra fila (de qualquer projeto) ativa ou à frente: iniciar vira pedir a vez (a leitura desta fila virá na vez).
  const ahead = run && turn ? [turn.active, ...turn.waiting].filter((e) => e && e.run_id !== run.id) : [];
  const othersActive = ahead.length > 0;

  async function act(work: () => Promise<AssetRunView>, done: string | ((run: AssetRunView) => string)) {
    setBusy(true);
    setError(null);
    try {
      const next = await work();
      setRun(next);
      notify(typeof done === "string" ? done : done(next), "success");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card asset-queue" data-testid="asset-queue" aria-labelledby="asset-queue-title">
      <h3 id="asset-queue-title">
        <ListOrdered aria-hidden="true" size={16} /> Fila no Flow a partir de um pacote
      </h3>
      <p className="small muted">
        Pela extensão AlterLife Flow no Edge, no modo direto do Flow (Agente desligado), um item por vez: confere a caixa (só lê), anexa as imagens de
        apoio, cola o texto do item, avisa o estúdio e clica uma vez em “Iniciar geração”. Os resultados voltam como tentativas do item, a revisar na tela
        da cena. Criar não envia; nada anda sem você iniciar.
      </p>

      {run && (
        <div className="asset-queue__run" data-testid="asset-queue-run">
          <p>
            Pacote <span className="mono">{run.export_code}</span>
            {run.source && run.source !== "asset" ? ` (${run.source_label})` : ""} · <strong>{run.status_label}</strong> · esperado no Flow:{" "}
            {describeExpected(run.expected)} · até {run.max_attempts} envio(s) por item
            {run.flow_project ? <> · projeto do Flow <span className="mono">{run.flow_project.slice(0, 8)}…</span></> : null}
          </p>
          {run.pause_reason && (
            <Callout tone="warning" title={run.pause_reason}>
              {run.items
                .map((i) => ({ item: i, last: i.attempts[i.attempts.length - 1] }))
                .filter(({ last }) => last && PROBLEM.includes(last.state) && last.message)
                .map(({ item, last }) => (
                  <p key={item.id} className="small" data-testid="asset-queue-problem">
                    <span className="mono">{item.item_code}</span> ({last!.state_label}): {last!.message}
                  </p>
                ))}
            </Callout>
          )}
          {waitingTurn && run.turn && (
            <Callout
              tone="info"
              testId="asset-queue-turn"
              title={
                run.status === "queued"
                  ? `Aguardando a vez: posição ${run.turn.position ?? "?"} de ${run.turn.waiting_total ?? "?"} (todos os projetos)`
                  : "Na vez: a extensão lê a caixa do Flow (sem enviar)"
              }
            >
              <p className="small">
                Pedida por <strong>{who(run.turn)}</strong> às {clock(run.turn.requested_at)}, com a confirmação de gasto
                {run.turn.flow_project ? <> · projeto do Flow escolhido <span className="mono">{run.turn.flow_project.slice(0, 8)}…</span></> : null}
                {run.turn.allow_copy
                  ? " · se o Flow estiver em outro projeto na vez, segue nele e sobe de novo as imagens que faltarem."
                  : " · se o Flow estiver em outro projeto na vez (conta ou projeto trocado), a fila pausa com o motivo."}
              </p>
              <p className="small muted">
                {run.status === "queued"
                  ? "Quando a fila ativa terminar (concluída, parada ou pausada por falha), esta recebe a vez sozinha. Leitura feita antes da espera não vale."
                  : "Só esta leitura, feita na vez, decide: confere → começa; diferente → pausa com o motivo, sem enviar nada."}
              </p>
            </Callout>
          )}
          {open && run.status !== "running" && run.status !== "queued" && (
            <div className="small" data-testid="asset-queue-seen">
              {seen ? (
                <>
                  Lido no Flow (sem enviar) às {clock(run.flow_seen_at)}: {seen.settings?.mode ?? "?"}
                  {seen.settings?.mode === "Vídeo" ? ` (${seen.settings.video_mode ?? "?"})` : ""}, <strong>{seen.settings?.model ?? "?"}</strong>,{" "}
                  {seen.settings?.aspect ?? "?"}
                  {seen.settings?.mode === "Vídeo" ? `, ${seen.settings.resolution ?? "?"}, ${seen.settings.duration_s ?? "?"} s` : ""}, x{seen.settings?.count ?? "?"}, Agente {seen.agent_on ? "ligado" : seen.agent_on === false ? "desligado" : "?"} ·
                  custo indicado: <strong>{seen.cost_text ?? "não indicado"}</strong> por envio
                  {seen.flow_project ? <> · projeto <span className="mono">{seen.flow_project.slice(0, 8)}…</span></> : null}
                  {seen.conta_flow && <> · conta {seen.conta_flow.indice}{seen.conta_flow.email_mascarado ? ` (${seen.conta_flow.email_mascarado})` : ""}</>}
                  {seen.message ? <div className="muted">{seen.message}</div> : null}
                  {differs.length > 0 && <div className="pipeline-warn">Não confere: {differs.join("; ")}. Ajuste no Flow e espere a nova leitura.</div>}
                </>
              ) : (
                <span className="muted">Esperando a extensão ler a caixa do Flow (abra o projeto no Flow com a escuta da fila ligada).</span>
              )}
            </div>
          )}
          <ul className="small">
            {run.items.map((item) => {
              const last = item.attempts[item.attempts.length - 1];
              return (
                <li key={item.id} data-testid="asset-queue-item">
                  <span className="mono">{item.file_prefix}</span> · {item.label} · <strong>{item.status_label}</strong>
                  {item.blocked_reason && <span className="pipeline-warn"> — {item.blocked_reason}</span>}
                  {last?.message && (
                    <div className={PROBLEM.includes(last.state) ? "field-error" : "muted"} data-testid="asset-queue-item-message">
                      {last.message}
                    </div>
                  )}
                  {last && <AttemptDetails attempt={last} projectId={projectId} />}
                  {item.recovery?.not_located ? (
                    <NotLocatedBox item={item} busy={busy}
                      onAction={(action, term) =>
                        void act(
                          () => api.assetQueueItemAction(run.id, item.id, {
                            action, expected_revision: run.revision, index: item.recovery?.not_located?.index, ...(term ? { term } : {}),
                          }),
                          action === "skip" ? "Item pulado." : `${ACTIONS[action]}: o item volta para a fila. Clique em Iniciar.`,
                        )
                      } />
                  ) : (
                    item.actions.map((a) => (
                      <Button key={a} size="sm" variant="ghost" disabled={busy}
                        onClick={() =>
                          void act(
                            () => api.assetQueueItemAction(run.id, item.id, { action: a, expected_revision: run.revision }),
                            a === "retry" && last && !last.may_have_spent ? "O item volta para a fila. Clique em Iniciar." : ACTIONS[a],
                          )
                        }>
                        {actionLabel(a, last)}
                      </Button>
                    ))
                  )}
                </li>
              );
            })}
          </ul>
          {open && (
            <div className="button-row">
              {(run.status === "ready" || run.status === "paused") && (
                <>
                  <label className="field field--inline small">
                    <span>Projeto do Flow</span>
                    <select aria-label="Projeto do Flow" value={project} onChange={(e) => setProject(e.target.value)}>
                      <option value="">{projects.length ? "Escolha…" : "Abra o projeto no Flow com a extensão ligada"}</option>
                      {projects.map((p) => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </select>
                  </label>
                  <label className="check small">
                    <input type="checkbox" checked={spend} onChange={(e) => setSpend(e.target.checked)} /> A fila pode gastar créditos do Flow (cada envio gera
                    {run.expected.mode === "Vídeo" ? ` um vídeo: ${run.expected.cost_credits ?? "?"} créditos pela tabela` : ""}
                    {seen?.cost_text ? `; o Flow indica ${seen.cost_text}` : ""})
                  </label>
                  <label className="check small">
                    <input type="checkbox" checked={allowCopy} onChange={(e) => setAllowCopy(e.target.checked)} /> Se na vez o Flow estiver em outro
                    projeto (conta ou projeto trocado), seguir no projeto aberto e subir de novo as imagens que faltarem lá
                  </label>
                  <Button icon={Play} variant="primary" disabled={busy || !spend || !project || (!othersActive && !!seen && differs.length > 0)}
                    onClick={() =>
                      void act(
                        () => api.assetQueueAction(run.id, {
                          action: "start", expected_revision: run.revision, confirm_spend: true, flow_project: project, ...(allowCopy ? { allow_copy: true } : {}),
                        }),
                        (next) =>
                          next.status === "queued"
                            ? `Aguardando a vez (posição ${next.turn?.position ?? "?"}). Nada foi enviado; ela começa sozinha na vez dela.`
                            : next.status === "turn"
                              ? "Na vez: a extensão lê a caixa do Flow (sem enviar)."
                              : "Fila iniciada.",
                      )
                    }>
                    {othersActive ? "Pedir a vez" : "Iniciar"}
                  </Button>
                  {othersActive && (
                    <p className="small muted" data-testid="asset-queue-ahead">
                      Outra fila do Flow está ativa ou à frente ({ahead.map((e) => `${e!.project_name}: pacote ${e!.export_code}`).join("; ")}). Esta aguarda a vez,
                      na ordem de chegada; a leitura da caixa que vale é a feita na vez.
                    </p>
                  )}
                </>
              )}
              {waitingTurn && (
                <Button icon={LogOut} disabled={busy} onClick={() => void act(() => api.assetQueueAction(run.id, { action: "leave", expected_revision: run.revision }), "Saiu da espera (nada foi enviado).")}>
                  Tirar da espera
                </Button>
              )}
              {run.status === "running" && (
                <Button icon={Pause} disabled={busy} onClick={() => void act(() => api.assetQueueAction(run.id, { action: "pause", expected_revision: run.revision }), "Fila pausada.")}>
                  Pausar
                </Button>
              )}
              <Button icon={Square} variant="ghost" disabled={busy} onClick={() => void act(() => api.assetQueueAction(run.id, { action: "stop", expected_revision: run.revision }), "Fila parada.")}>
                Parar
              </Button>
            </div>
          )}
        </div>
      )}

      {!open && (
        <div className="asset-queue__new" data-testid="asset-queue-new">
          {sceneExports && (
            <label className="field field--inline small">
              <span>Origem</span>
              <select aria-label="Origem da fila" value={source} onChange={(e) => chooseSource(e.target.value as QueueSource)}>
                {(Object.keys(SOURCES) as QueueSource[]).map((k) => (
                  <option key={k} value={k}>{SOURCES[k]}</option>
                ))}
              </select>
            </label>
          )}
          <label className="field field--inline small">
            <span>Pacote</span>
            <select aria-label="Pacote da fila" value={exportId} onChange={(e) => { setExportId(e.target.value); setCodes(new Set()); }}>
              <option value="">{usable.length ? "Escolha…" : source === "asset" ? "Nenhum pacote" : "Nenhum pacote desta origem (exporte na tela da cena)"}</option>
              {usable.map((x) => (
                <option key={x.id} value={x.id}>{x.label}</option>
              ))}
            </select>
          </label>
          {pack && (
            <ul className="small">
              {pack.items.map((i) => {
                const blocked = blockedReason(i);
                const fit = isVideo ? durationFit(i.planned_duration_us, expected.duration_s) : null;
                return (
                  <li key={i.code}>
                    <label className={cx("check", blocked && "muted")}>
                      <input type="checkbox" disabled={!!blocked} checked={codes.has(i.code) && !blocked}
                        onChange={(e) => setCodes((now) => { const next = new Set(now); if (e.target.checked) next.add(i.code); else next.delete(i.code); return next; })} />{" "}
                      <span className="mono">{i.file_prefix}</span> · {i.label}
                      {blocked && <span className="pipeline-warn"> — {blocked}</span>}
                    </label>
                    {fit && <div className="muted" data-testid="asset-queue-fit">{fit}</div>}
                  </li>
                );
              })}
            </ul>
          )}
          {isVideo ? (
            <div className="button-row small" data-testid="asset-queue-video">
              {pack && (
                <span data-testid="asset-queue-video-mode">
                  {pack.video_mode ? (
                    <>
                      Vídeo em <strong>{pack.video_mode}</strong> ({MODE_ORIGIN[pack.video_mode_origin ?? "pacote"]})
                      {pack.video_mode === "Elementos" ? " — o quadro inicial aprovado é a 1ª imagem" : " — Início e Fim fixados no pacote"}
                    </>
                  ) : (
                    <span className="pipeline-warn">{MODE_ORIGIN[pack.video_mode_origin ?? "sem_registro"]} — monte um pacote novo</span>
                  )}
                </span>
              )}
              <label className="field field--inline">
                <span>Modelo de vídeo</span>
                <select aria-label="Modelo de vídeo" value={expected.model}
                  onChange={(e) => {
                    const m = models.find((c) => c.flow_label === e.target.value);
                    const durations = m?.durations_s ?? [];
                    setExpected({ ...expected, model: e.target.value, duration_s: durations.includes(expected.duration_s ?? -1) ? expected.duration_s : (durations[durations.length - 1] ?? null) });
                  }}>
                  {models.map((m) => <option key={m.key} value={m.flow_label!}>{m.flow_label}</option>)}
                </select>
              </label>
              <label className="field field--inline">
                <span>Duração</span>
                <select aria-label="Duração do vídeo" value={expected.duration_s ?? ""} onChange={(e) => setExpected({ ...expected, duration_s: Number(e.target.value) })}>
                  {(videoModel?.durations_s ?? []).map((d) => (
                    <option key={d} value={d}>{d} s · {tableCost(capabilities, expected.model, d) ?? "?"} créditos</option>
                  ))}
                </select>
              </label>
              <label className="field field--inline">
                <span>Formato</span>
                <select aria-label="Formato do vídeo" value={expected.aspect} onChange={(e) => setExpected({ ...expected, aspect: e.target.value as FlowSettings["aspect"] })}>
                  <option value="9:16">9:16</option>
                  <option value="16:9">16:9</option>
                </select>
              </label>
              <span>720p · x1</span>
              <label className="field field--inline">
                <span>Envios por item</span>
                <select aria-label="Envios por item" value={maxAttempts} onChange={(e) => setMaxAttempts(Number(e.target.value))}>
                  {[1, 2, 3].map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              </label>
              <p className="small" data-testid="asset-queue-cost">
                Custo pela tabela: <strong>{cost ?? "?"} créditos</strong> por envio
                {chosen.length > 0 && cost != null ? <> · {chosen.length} cena(s) marcada(s), 1 envio cada: <strong>{cost * chosen.length} créditos</strong></> : null}
                {maxAttempts > 1 ? ` (cada envio a mais custa de novo)` : ""}. O rótulo do Flow (“A geração vai usar N créditos”) é conferido antes de iniciar e
                antes de cada envio; diferente → a fila pausa sem enviar.
              </p>
            </div>
          ) : (
            <div className="button-row small">
              <label className="field field--inline">
                <span>Modelo esperado</span>
                <select aria-label="Modelo esperado" value={expected.model} onChange={(e) => setExpected({ ...expected, model: e.target.value })}>
                  {MODELS.map((m) => <option key={m}>{m}</option>)}
                </select>
              </label>
              <label className="field field--inline">
                <span>Formato esperado</span>
                <select aria-label="Formato esperado" value={expected.aspect} onChange={(e) => setExpected({ ...expected, aspect: e.target.value as FlowSettings["aspect"] })}>
                  {ASPECTS.map((a) => <option key={a}>{a}</option>)}
                </select>
              </label>
              <label className="field field--inline">
                <span>Quantidade esperada</span>
                <select aria-label="Quantidade esperada" value={expected.count} onChange={(e) => setExpected({ ...expected, count: Number(e.target.value) })}>
                  {[1, 2, 3, 4].map((n) => <option key={n} value={n}>x{n}</option>)}
                </select>
              </label>
              <label className="field field--inline">
                <span>Envios por item</span>
                <select aria-label="Envios por item" value={maxAttempts} onChange={(e) => setMaxAttempts(Number(e.target.value))}>
                  {[1, 2, 3].map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              </label>
            </div>
          )}
          <Button variant="secondary" disabled={busy || !pack || chosen.length === 0 || (isVideo && (cost == null || !pack?.video_mode))}
            onClick={() =>
              void act(
                () =>
                  api.assetQueueCreate(projectId, {
                    export_id: exportId,
                    item_codes: chosen.map((i) => i.code),
                    max_attempts: maxAttempts,
                    expected: isVideo ? { ...expected, video_mode: pack?.video_mode ?? null } : expected,
                    ...(source !== "asset" ? { source } : {}),
                  }),
                "Fila criada. Nada foi enviado.",
              )
            }>
            Criar fila ({chosen.length}) — não envia
          </Button>
        </div>
      )}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}
