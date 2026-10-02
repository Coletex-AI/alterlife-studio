// Complemento da etapa 5 na página Produção: imagens geradas no Flow pela extensão AlterLife Flow (adaptada da ELTON
// FLOW 1.5.3), em fila sequencial. O estúdio confere cenas e referências, cria a fila e só a pessoa inicia (cada envio
// gasta créditos). Quem fala com o Flow é a extensão, na sessão já aberta no navegador. O que volta entra "a revisar".
import { Link2, ListOrdered, Pause, Play, PlugZap, Search, Square, Unlink } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type { BridgeStatus, PairingCode, PreflightItem, QueueItem, QueueItemAction, QueueReference, QueueRun, Workspace } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { Button, Callout, Section, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/time";

const POLL_MS = 3000;
const ACTIVE: QueueRun["status"][] = ["ready", "running", "paused"];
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

  const refresh = useCallback(async () => {
    try {
      const [status, current] = await Promise.all([api.bridgeStatus(), api.currentQueue(projectId)]);
      setBridge(status);
      setRun(current);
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

  async function start(current: QueueRun) {
    const items = current.items.filter((i) => i.state === "waiting" || i.state === "retry").length;
    const ok = await confirm({
      title: "Iniciar a fila no Flow?",
      body: (
        <>
          <p>
            A extensão vai enviar {items} cena(s), uma de cada vez, no projeto do Flow aberto no navegador.{" "}
            <strong>Cada envio gasta créditos da sua conta.</strong>
          </p>
          <p>Você pode pausar a qualquer momento. O que já foi enviado não é reenviado sozinho.</p>
        </>
      ),
      confirmLabel: "Iniciar e gastar créditos",
      tone: "danger",
    });
    if (ok) await act(() => api.queueAction(current.id, current.revision, "start", true), "Fila iniciada.");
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
      hint="A extensão AlterLife Flow envia as cenas aprovadas com as referências e traz as imagens para você revisar. Só envia depois de você clicar em Iniciar."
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
              onClick={() => void act(() => api.bridgeRevoke(link.id), "Vínculo removido. A extensão precisa de um código novo.")}
            >
              Desvincular
            </Button>
          </span>
        ))}
        <Button size="sm" icon={Link2} disabled={busy} onClick={() => void act(async () => setCode(await api.bridgePairingCode()))}>
          Vincular extensão
        </Button>
      </div>
      {code && (
        <Callout tone="info" title="Código para a extensão">
          <p>
            Abra o painel da extensão AlterLife Flow, informe o endereço deste estúdio e digite <strong className="mono queue-code">{code.code}</strong>. Vale
            uma vez, até {formatDateTime(code.expires_at)}.
          </p>
        </Callout>
      )}

      {shown ? (
        <QueueRunView run={shown} busy={busy} onStart={() => void start(shown)} onNew={() => setComposing(true)} act={act} />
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
  onStart: () => void;
  onNew: () => void;
  act: (action: () => Promise<unknown>, done?: string) => Promise<void>;
}

function QueueRunView({ run, busy, onStart, onNew, act }: RunProps) {
  const confirm = useConfirm();
  const open = ACTIVE.includes(run.status);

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
            <Button variant="primary" icon={Play} disabled={busy} onClick={onStart}>
              {run.status === "ready" ? "Iniciar" : "Continuar"}
            </Button>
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
            <PlugZap aria-hidden="true" size={14} /> A extensão precisa estar com “Conectar à fila do estúdio” ligado e o projeto do Flow aberto.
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
