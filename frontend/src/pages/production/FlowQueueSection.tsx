// Complemento da etapa 5 na página Produção: imagens geradas no Flow pela extensão AlterLife Flow (adaptada da ELTON
// FLOW 1.5.3), em fila sequencial. O estúdio confere cenas e referências, cria a fila e só a pessoa inicia (cada envio
// gasta créditos). Quem fala com o Flow é a extensão, na sessão já aberta no navegador. O que volta entra "a revisar".
import { Link2, ListOrdered, Pause, Play, PlugZap, Search, Square, Unlink } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type {
  BridgeStatus,
  FlowInspection,
  PairingCode,
  PlaywrightStatus,
  PreflightItem,
  QueueItem,
  QueueItemAction,
  QueueReference,
  QueueRun,
  QueueTransport,
  Workspace,
} from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { Button, Callout, Section, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/time";

const POLL_MS = 3000;
const ACTIVE: QueueRun["status"][] = ["ready", "running", "paused"];
const TRANSPORT_LABEL: Record<QueueTransport, string> = {
  extension: "Extensão AlterLife Flow",
  cdp: "Chrome por CDP (Playwright)",
};
const ITEM_ACTION_LABEL: Record<QueueItemAction, string> = {
  verify: "Procurar de novo (não gasta)",
  retry: "Nova tentativa (gasta créditos)",
  skip: "Pular",
};

function pad(n: number | null | undefined): string {
  return n == null ? "??" : String(n).padStart(2, "0");
}

interface Props {
  projectId: string;
  workspace: Workspace;
  onResults: () => void;
}

export function FlowQueueSection({ projectId, workspace, onResults }: Props) {
  const notify = useToast();
  const confirm = useConfirm();
  const [bridge, setBridge] = useState<BridgeStatus | null>(null);
  const [run, setRun] = useState<QueueRun | null>(null);
  const [code, setCode] = useState<PairingCode | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [preflight, setPreflight] = useState<PreflightItem[] | null>(null);
  const [maxAttempts, setMaxAttempts] = useState(2);
  const [busy, setBusy] = useState(false);
  const [composing, setComposing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const resultCount = useRef<number | null>(null);
  const [pwStatus, setPwStatus] = useState<PlaywrightStatus | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [status, current, pw] = await Promise.all([api.bridgeStatus(), api.currentQueue(projectId), api.playwrightStatus().catch(() => null)]);
      setBridge(status);
      setRun(current);
      setPwStatus(pw);
      // Chegou imagem nova da fila: atualiza "Resultados gerados".
      const arrived = current?.items.flatMap((i) => i.attempts.flatMap((a) => a.result_ids)).length ?? 0;
      if (resultCount.current !== null && arrived !== resultCount.current) onResults();
      resultCount.current = arrived;
    } catch {
      // A próxima rodada tenta de novo; erros de ação aparecem nas próprias ações.
    }
  }, [projectId, onResults]);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [refresh]);

  async function act(action: () => Promise<unknown>, done?: string) {
    setBusy(true);
    setError(null);
    try {
      const answer = await action();
      if (answer && typeof answer === "object" && "items" in (answer as object)) setRun(answer as QueueRun);
      if (done) notify(done, "success");
      await refresh();
    } catch (failure) {
      setError(failure instanceof ApiError && failure.isConflict ? "A fila mudou enquanto você olhava. Confira de novo." : errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function check() {
    await act(async () => setPreflight(await api.queuePreflight(projectId, selected)));
  }

  async function start(current: QueueRun, transport: QueueTransport, flowProject: string) {
    const items = current.items.filter((i) => i.state === "waiting" || i.state === "retry").length;
    const ok = await confirm({
      title: "Iniciar a fila no Flow?",
      body: (
        <>
          <p>
            {TRANSPORT_LABEL[transport]} vai enviar {items} cena(s), uma de cada vez, no projeto do Flow{" "}
            <span className="mono">{flowProject}</span>. <strong>Cada envio gasta créditos da sua conta.</strong>
          </p>
          <p>Nenhum outro projeto ou forma de envio recebe pedidos desta fila. Você pode pausar a qualquer momento. O que já foi enviado não é reenviado sozinho.</p>
        </>
      ),
      confirmLabel: "Iniciar e gastar créditos",
      tone: "danger",
    });
    if (ok)
      await act(
        () => api.queueAction(current.id, current.revision, "start", true, { transport, flow_project: flowProject }),
        "Fila iniciada.",
      );
  }

  const active = run && ACTIVE.includes(run.status) ? run : null;
  // Fila concluída ou parada continua visível (estados e tentativas) até a pessoa pedir uma fila nova.
  const shown = active ?? (run && !composing ? run : null);
  const blocks = workspace.blocks;
  const readyToCreate = preflight && preflight.length > 0 && preflight.every((p) => p.ok);
  const links = bridge?.links ?? [];

  return (
    <Section
      icon={ListOrdered}
      title="Imagens automáticas no Flow (extensão)"
      hint="A extensão AlterLife Flow envia as cenas aprovadas e traz as imagens geradas. Ela só se vincula depois que você autoriza aqui, e só envia após você clicar em Iniciar."
    >
      <div className="queue-bridge" data-testid="bridge-status">
        <span className={cx("badge", bridge?.available ? "badge--approved" : "badge--draft")}>
          {bridge?.available ? "Extensão disponível" : links.length ? "Extensão indisponível" : "Extensão não vinculada"}
        </span>
        {bridge?.available && (
          <span className={cx("badge", bridge.flow_open ? "badge--approved" : "badge--needs_review")}>
            {bridge.flow_open ? "Flow aberto" : "Flow não aberto"}
          </span>
        )}
        {links.map((link) => (
          <span key={link.id} className="small muted">
            {link.label}
            {link.extension_version ? ` v${link.extension_version}` : ""} ·{" "}
            {link.last_seen_at ? `último sinal ${formatDateTime(link.last_seen_at)}` : "ainda sem sinal"}{" "}
            <Button
              size="sm"
              variant="ghost"
              icon={Unlink}
              disabled={busy}
              onClick={() => void act(() => api.bridgeRevoke(link.id), "Vínculo removido.")}
            >
              Desvincular
            </Button>
          </span>
        ))}
        <Button size="sm" icon={Link2} disabled={busy} onClick={() => void act(async () => setCode(await api.bridgePairingCode()))}>
          Vincular extensão
        </Button>
      </div>
      {(bridge?.requests ?? []).map((pedido) => (
        <Callout key={pedido.id} tone="warning" title="Uma extensão pediu vínculo com o estúdio" testId="bridge-request">
          <p>
            Só autorize se foi você que clicou em <strong>Conectar ao Estúdio</strong> no painel da AlterLife Flow e se o
            painel mostra o código <strong className="mono queue-code">{pedido.check_code}</strong>.
          </p>
          <p className="small">
            {pedido.label} · ID da extensão <span className="mono">{pedido.extension_id}</span> (confira em
            chrome://extensions) · pedido vale até {formatDateTime(pedido.expires_at)}.
          </p>
          <div className="queue-bridge">
            <Button size="sm" icon={Link2} disabled={busy} onClick={() => void act(() => api.bridgeApprove(pedido.id), "Extensão autorizada.")}>
              Autorizar esta extensão
            </Button>
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void act(() => api.bridgeDeny(pedido.id), "Pedido recusado.")}>
              Recusar
            </Button>
          </div>
        </Callout>
      ))}
      {code && (
        <Callout tone="info" title="Vínculo por código">
          <p>
            Digite o código <strong className="mono queue-code">{code.code}</strong> no painel da extensão (Configurações
            manuais). Vale uma vez, até {formatDateTime(code.expires_at)}. Outra forma: clique em Conectar ao Estúdio na
            extensão e autorize o pedido que aparecer aqui.
          </p>
        </Callout>
      )}

      <FlowInspections />

      {/* ── Playwright CDP (sem extensão) ────────────────────────── */}
      <div className="queue-bridge" style={{ marginTop: "0.75rem", paddingTop: "0.75rem", borderTop: "1px solid var(--border-subtle, #e5e7eb)" }}>
        <span className="small" style={{ fontWeight: 600 }}>
          <PlugZap size={14} style={{ verticalAlign: "text-bottom", marginRight: 4 }} />
          Flow via Playwright (sem extensão)
        </span>
        {pwStatus ? (
          <>
            <span className={cx("badge", pwStatus.chrome_available ? "badge--approved" : "badge--draft")}>
              {pwStatus.chrome_available ? "Chrome conectado" : "Chrome não encontrado"}
            </span>
            {pwStatus.chrome_available && (
              <span className={cx("badge", pwStatus.flow_open ? "badge--approved" : "badge--needs_review")}>
                {pwStatus.flow_open ? `Flow aberto${pwStatus.project_id ? ` (${pwStatus.project_id.slice(0, 8)}…)` : ""}` : "Flow não aberto"}
              </span>
            )}
            <span className={cx("badge", pwStatus.worker_running ? "badge--approved" : "badge--draft")}>
              {pwStatus.worker_running ? "Worker ativo" : "Worker parado"}
            </span>
            {!pwStatus.worker_running && (
              <Button size="sm" icon={Play} disabled={busy || !pwStatus.chrome_available}
                onClick={() => void act(() => api.playwrightStart().then((s) => { setPwStatus(s); return s; }), "Worker Playwright iniciado.")}
              >
                Iniciar worker
              </Button>
            )}
            {pwStatus.worker_running && (
              <Button size="sm" icon={Square} variant="ghost" disabled={busy}
                onClick={() => void act(async () => { await api.playwrightStop(); setPwStatus({ ...pwStatus, worker_running: false }); }, "Worker Playwright parado.")}
              >
                Parar
              </Button>
            )}
            {!pwStatus.chrome_available && (
              <p className="small muted" style={{ marginTop: 4 }}>{pwStatus.how_to_enable}</p>
            )}
            {pwStatus.error && <p className="small" style={{ color: "var(--text-danger, #dc2626)", marginTop: 4 }}>{pwStatus.error}</p>}
          </>
        ) : (
          <span className="badge badge--draft">verificando…</span>
        )}
      </div>

      {shown ? (
        <QueueRunView
          run={shown}
          busy={busy}
          bridge={bridge}
          pwStatus={pwStatus}
          onStart={(transport, flowProject) => void start(shown, transport, flowProject)}
          onNew={() => setComposing(true)}
          act={act}
        />
      ) : (
        <>
          <fieldset className="queue-blocks">
            <legend className="field__label">Cenas para a fila (prompt aprovado)</legend>
            {blocks.map((block) => (
              <label key={block.id} className="check">
                <input
                  type="checkbox"
                  checked={selected.includes(block.id)}
                  onChange={(e) => {
                    setPreflight(null);
                    setSelected((s) => (e.target.checked ? [...s, block.id] : s.filter((id) => id !== block.id)));
                  }}
                />
                Bloco {pad(block.position)} · {block.title}
              </label>
            ))}
          </fieldset>
          <div className="button-row">
            <Button icon={Search} disabled={busy || selected.length === 0} onClick={() => void check()}>
              Conferir referências
            </Button>
          </div>
          {preflight && (
            <ul className="queue-items">
              {preflight.map((item) => (
                <li key={item.block_id} className="card queue-item" data-testid="preflight-item">
                  <div className="queue-item__head">
                    <strong>
                      Bloco {pad(item.block_position)} · {item.block_title}
                    </strong>
                    <span className={cx("badge", item.ok ? "badge--approved" : "badge--rejected")}>{item.ok ? "pode ir" : "bloqueado"}</span>
                    {item.prompt_revision != null && <span className="small muted">prompt revisão {item.prompt_revision}</span>}
                  </div>
                  <References refs={item.references} />
                  {item.problems.length > 0 && (
                    <ul className="small queue-problems">
                      {item.problems.map((p) => (
                        <li key={p}>{p}</li>
                      ))}
                    </ul>
                  )}
                  {item.warnings.map((w) => (
                    <p key={w} className="small muted">
                      {w}
                    </p>
                  ))}
                </li>
              ))}
            </ul>
          )}
          {preflight && (
            <div className="button-row queue-create">
              <label className="field field--inline">
                <span className="field__label">Tentativas por cena</span>
                <select value={maxAttempts} onChange={(e) => setMaxAttempts(Number(e.target.value))}>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </label>
              <Button
                variant="primary"
                icon={ListOrdered}
                disabled={busy || !readyToCreate}
                onClick={() =>
                  void act(async () => {
                    const created = await api.createQueue(projectId, selected, maxAttempts);
                    setPreflight(null);
                    setSelected([]);
                    setComposing(false);
                    return created;
                  }, "Fila criada. Nada foi enviado ainda.")
                }
              >
                Criar fila (não envia)
              </Button>
              {!readyToCreate && <span className="small muted">Resolva os itens bloqueados ou tire-os da seleção.</span>}
            </div>
          )}
        </>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
    </Section>
  );
}

/** Inspeções da tela do Flow mandadas pela extensão (só leitura): onde ficaram salvas e o que foi visto. */
function FlowInspections() {
  const [items, setItems] = useState<FlowInspection[] | null>(null);
  const load = useCallback(() => {
    api.flowInspections().then(setItems).catch(() => setItems([]));
  }, []);
  useEffect(() => {
    load();
    const timer = window.setInterval(load, 15000);
    return () => window.clearInterval(timer);
  }, [load]);
  return (
    <div className="queue-inspections small" data-testid="flow-inspections">
      <p>
        <strong>Inspeções da tela do Flow (só leitura)</strong>{" "}
        <span className="muted">
          — no painel da extensão, “Inspecionar a tela do Flow (não envia)”. Nada é clicado, digitado ou enviado.
        </span>{" "}
        <Button size="sm" variant="ghost" onClick={load}>
          Atualizar
        </Button>
      </p>
      {!items || items.length === 0 ? (
        <p className="muted">Nenhuma inspeção recebida.</p>
      ) : (
        <>
          <p className="muted">
            Salvas em <span className="mono">{items[0]!.folder}</span>
          </p>
          <ul>
            {items.slice(0, 5).map((i) => (
              <li key={i.id} data-testid="flow-inspection">
                <span className="mono">inspecao-{i.id}.json</span>
                {i.capture ? " + captura" : " (sem captura)"} · {formatDateTime(i.received_at)}
                {i.page ? <> · <span className="mono">{i.page}</span></> : null} ·{" "}
                {Object.entries(i.counts)
                  .map(([k, v]) => `${v} ${k.replace(/_/g, " ")}`)
                  .join(", ")}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function References({ refs }: { refs: QueueReference[] }) {
  if (!refs.length) return <p className="small muted">Sem referências de imagem.</p>;
  return (
    <ul className="queue-refs">
      {refs.map((ref) => (
        <li key={`${ref.reference_id}:${ref.index}`} className={cx("queue-ref", !ref.file_ok && "queue-ref--bad")}>
          {ref.file_ok ? (
            <img src={urls.asset(ref.asset_id)} alt={`Referência de ${ref.entity_name}`} loading="lazy" />
          ) : (
            <span className="queue-ref__missing">sem arquivo</span>
          )}
          <span className="small">
            <strong>{ref.entity_name}</strong>
            {ref.variant_name ? ` (${ref.variant_name})` : ""} · {ref.role_label}
          </span>
          {ref.problem && <span className="small queue-problems">{ref.problem}</span>}
        </li>
      ))}
    </ul>
  );
}

interface RunProps {
  run: QueueRun;
  busy: boolean;
  bridge: BridgeStatus | null;
  pwStatus: PlaywrightStatus | null;
  onStart: (transport: QueueTransport, flowProject: string) => void;
  onNew: () => void;
  act: (action: () => Promise<unknown>, done?: string) => Promise<void>;
}

/** Projetos do Flow que cada forma de envio vê agora (nunca a "primeira aba": a pessoa escolhe). */
function projectsFor(transport: QueueTransport, bridge: BridgeStatus | null, pwStatus: PlaywrightStatus | null): string[] {
  if (transport === "cdp") return pwStatus?.open_projects ?? [];
  const seen = (bridge?.links ?? []).filter((l) => l.online && l.role !== "gemini" && l.flow_project).map((l) => l.flow_project as string);
  return [...new Set(seen)];
}

function QueueRunView({ run, busy, bridge, pwStatus, onStart, onNew, act }: RunProps) {
  const confirm = useConfirm();
  const open = ACTIVE.includes(run.status);
  const [transport, setTransport] = useState<QueueTransport | "">(run.transport ?? "");
  const [flowProject, setFlowProject] = useState<string>(run.flow_project ?? "");
  const options = transport ? projectsFor(transport, bridge, pwStatus) : [];
  if (flowProject && !options.includes(flowProject)) options.unshift(flowProject);
  const canStart = transport !== "" && flowProject !== "";

  async function itemAction(item: QueueItem, action: QueueItemAction) {
    if (action === "retry") {
      const ok = await confirm({
        title: `Nova tentativa para ${item.file_prefix}?`,
        body: <p>A tentativa anterior continua guardada. A nova só é enviada quando a fila estiver em andamento e gasta créditos.</p>,
        confirmLabel: "Pedir nova tentativa",
      });
      if (!ok) return;
    }
    await act(() => api.queueItemAction(run.id, item.id, run.revision, action));
  }

  return (
    <div className="queue-run" data-testid="queue-run">
      <div className="queue-item__head">
        <strong className="mono">{run.export_code}</strong>
        <span className={cx("badge", run.status === "running" ? "badge--approved" : "badge--needs_review")} data-testid="queue-status">
          {run.status_label}
        </span>
        <span className="small muted">até {run.max_attempts} tentativa(s) por cena</span>
      </div>
      {run.pause_reason && (
        <Callout tone="warning">
          <p>{run.pause_reason}</p>
        </Callout>
      )}
      {!open && (
        <div className="button-row">
          <Button icon={ListOrdered} onClick={onNew}>
            Nova fila
          </Button>
          {run.status === "done" && <span className="small muted">As imagens estão em “Resultados gerados”, esperando a sua revisão.</span>}
        </div>
      )}
      {open && (
        <div className="button-row">
          {run.status !== "running" && (
            <>
              <label className="field field--inline">
                <span className="field__label">Quem envia</span>
                <select
                  value={transport}
                  onChange={(e) => {
                    setTransport(e.target.value as QueueTransport | "");
                    setFlowProject("");
                  }}
                >
                  <option value="">Escolha…</option>
                  <option value="extension">{TRANSPORT_LABEL.extension}</option>
                  <option value="cdp">{TRANSPORT_LABEL.cdp}</option>
                </select>
              </label>
              <label className="field field--inline">
                <span className="field__label">Projeto do Flow</span>
                <select value={flowProject} disabled={!transport} onChange={(e) => setFlowProject(e.target.value)}>
                  <option value="">{transport && options.length === 0 ? "Nenhum projeto aberto" : "Escolha…"}</option>
                  {options.map((id) => (
                    <option key={id} value={id}>
                      {id}
                    </option>
                  ))}
                </select>
              </label>
              <Button
                variant="primary"
                icon={Play}
                disabled={busy || !canStart}
                onClick={() => transport && onStart(transport, flowProject)}
              >
                {run.status === "ready" ? "Iniciar" : "Continuar"}
              </Button>
            </>
          )}
          {run.status === "running" && run.transport && run.flow_project && (
            <span className="small" data-testid="queue-target">
              {TRANSPORT_LABEL[run.transport]} · projeto do Flow <span className="mono">{run.flow_project}</span>
            </span>
          )}
          {run.status === "running" && (
            <Button icon={Pause} disabled={busy} onClick={() => void act(() => api.queueAction(run.id, run.revision, "pause"), "Fila pausada.")}>
              Pausar
            </Button>
          )}
          <Button variant="ghost" icon={Square} disabled={busy} onClick={() => void act(() => api.queueAction(run.id, run.revision, "stop"), "Fila parada.")}>
            Parar
          </Button>
          <span className="small muted">
            <PlugZap aria-hidden="true" size={14} /> Só envia quem foi escolhido, com o projeto do Flow escolhido aberto (extensão: escuta da fila ligada; CDP: worker iniciado).
          </span>
        </div>
      )}
      <ul className="queue-items">
        {run.items.map((item) => {
          const last = item.attempts[item.attempts.length - 1];
          return (
            <li key={item.id} className="card queue-item" data-testid="queue-item">
              <div className="queue-item__head">
                <code>{item.file_prefix}</code>
                <span>
                  Bloco {pad(item.block_position)} · {item.block_title}
                </span>
                <span className="badge badge--needs_review" data-testid="queue-item-label">
                  {item.label}
                </span>
                <span className="small muted">prompt revisão {item.prompt_revision}</span>
              </div>
              <References refs={item.references} />
              {item.blocked_reason && <p className="small queue-problems">{item.blocked_reason}</p>}
              {item.attempts.length > 0 && (
                <ol className="small queue-attempts">
                  {item.attempts.map((a) => (
                    <li key={a.id}>
                      <code>{a.file_stem}</code> · {a.state_label}
                      {a.may_have_spent ? " · enviado ao Flow" : " · nada enviado"}
                      {a.result_ids.length ? ` · ${a.result_ids.length} imagem(ns) para revisar` : ""}
                      {a.message ? ` · ${a.message}` : ""}
                    </li>
                  ))}
                </ol>
              )}
              {last?.state === "needs_choice" && <p className="small">As imagens estão em “Resultados gerados”, em “Sem item”: escolha o bloco de cada uma.</p>}
              {item.actions.length > 0 && (
                <div className="button-row">
                  {item.actions.map((action) => (
                    <Button
                      key={action}
                      size="sm"
                      variant={action === "retry" ? "secondary" : "ghost"}
                      disabled={busy}
                      onClick={() => void itemAction(item, action)}
                    >
                      {ITEM_ACTION_LABEL[action]}
                    </Button>
                  ))}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
