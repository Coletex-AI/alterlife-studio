// Vez global do Flow (F2-29): uma fila ativa por vez, entre todos os projetos (a extensão é uma só, numa aba só). Mostra a
// fila ativa agora e as que aguardam a vez, com a posição, o projeto e quem pediu; “Tirar da espera” não envia nada.
import { Hourglass, LogOut } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { FlowTurnEntry, FlowTurnOverview } from "../api/types";
import { formatDateTime } from "../lib/time";
import { NavLink, paths } from "../navigation";
import { useToast } from "./feedback";
import { Button, cx } from "./ui";

const POLL_MS = 5000;

export const who = (e: { requested_by?: string | null; requested_kind?: string | null }) =>
  e.requested_by ? `${e.requested_by} (${e.requested_kind === "agent" ? "agente" : "pessoa"})` : "não registrado";

function Entry({ entry, here }: { entry: FlowTurnEntry; here: boolean }) {
  return (
    <>
      {here ? <strong>este projeto</strong> : <NavLink to={paths.queue(entry.project_id)}>{entry.project_name}</NavLink>} · pacote{" "}
      <span className="mono">{entry.export_code}</span> ({entry.source_label}) · pedida por <strong>{who(entry)}</strong>
      {entry.requested_at ? ` em ${formatDateTime(entry.requested_at)}` : ""}
      {entry.flow_project ? (
        <>
          {" "}
          · projeto do Flow <span className="mono">{entry.flow_project.slice(0, 8)}…</span>
        </>
      ) : null}
      {entry.allow_copy ? " · segue no projeto aberto se o Flow mudar" : ""}
    </>
  );
}

export function FlowTurnPanel({ projectId, onChanged }: { projectId?: string; onChanged?: () => void }) {
  const notify = useToast();
  const [turn, setTurn] = useState<FlowTurnOverview | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const sequence = useRef(0);
  const reload = useCallback(async () => {
    const ticket = ++sequence.current;
    try {
      const next = await api.flowTurn();
      if (ticket !== sequence.current) return;
      setTurn(next);
      setFailed(false);
    } catch {
      if (ticket === sequence.current) setFailed(true);
    }
  }, []);
  useEffect(() => {
    void reload();
    const timer = window.setInterval(() => void reload(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [reload]);

  async function leave(entry: FlowTurnEntry) {
    setBusy(entry.run_id);
    try {
      await api.assetQueueAction(entry.run_id, { action: "leave", expected_revision: entry.revision });
      notify(`Fila do pacote ${entry.export_code} saiu da espera (nada foi enviado).`, "success");
      onChanged?.();
    } catch (failure) {
      notify(errorMessage(failure), "error");
    } finally {
      setBusy(null);
      await reload();
    }
  }

  const active = turn?.active ?? null;
  return (
    <section className="card flow-turn" data-testid="flow-turn" aria-labelledby="flow-turn-title">
      <h3 id="flow-turn-title">
        <Hourglass aria-hidden="true" size={16} /> Vez do Flow (todos os projetos)
      </h3>
      <p className="small muted">
        Uma fila ativa por vez, na ordem de chegada. Quando a ativa termina (concluída, parada ou pausada por falha), a próxima recebe a vez: a
        extensão lê a caixa do Flow sem enviar e só essa leitura decide o início.
      </p>
      {!turn ? (
        <p className="small muted" role="status">
          {failed ? "Não consegui ler a vez do Flow agora; tento de novo em instantes." : "Carregando a vez do Flow…"}
        </p>
      ) : (
        <>
          <p className="small" data-testid="flow-turn-active">
            {active ? (
              <>
                <span className={cx("badge", active.status === "running" ? "badge--approved" : "badge--needs_review")}>
                  {active.in_flight && active.status !== "running" ? "envio sem resultado confirmado" : active.status_label}
                </span>{" "}
                Ativa agora: <Entry entry={active} here={active.project_id === projectId} />
                {turn.active_note ? <span className="muted"> — {turn.active_note}</span> : null}
              </>
            ) : (
              <span className="muted">Nenhuma fila ativa agora.</span>
            )}
          </p>
          {turn.waiting.length === 0 ? (
            <p className="small muted" data-testid="flow-turn-empty">
              Ninguém aguardando a vez.
            </p>
          ) : (
            <ol className="small flow-turn__list" aria-label="Aguardando a vez">
              {turn.waiting.map((entry) => (
                <li key={entry.run_id} data-testid="flow-turn-waiting" className={cx(entry.project_id === projectId && "is-here")}>
                  <span>
                    <strong>{entry.position}º</strong> · <Entry entry={entry} here={entry.project_id === projectId} />
                  </span>
                  <Button size="sm" variant="ghost" icon={LogOut} disabled={busy !== null} onClick={() => void leave(entry)}>
                    Tirar da espera
                  </Button>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </section>
  );
}
