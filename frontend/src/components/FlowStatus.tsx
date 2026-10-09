// Indicador fixo da conexão com o Flow, no topo do Estúdio: extensão conectada ou não, projeto do Flow aberto e a fila
// do projeto (em andamento, pausada…). Dentro de um projeto, leva à página da fila. Só lê; não envia nada.
import { Link2Off, PlugZap, Send } from "lucide-react";
import { NavLink, paths } from "../navigation";
import { queueActiveItem, queueOpen, useFlowStatus } from "../lib/useFlowStatus";
import { cx } from "./ui";

export function FlowStatusIndicator({ projectId }: { projectId?: string | null }) {
  const { bridge, run, online } = useFlowStatus(projectId);
  const linked = (bridge?.links ?? []).length > 0;
  const state = run?.human_wait ? "warn" : online ? "ok" : linked ? "warn" : "off";
  const connection = online ? "Flow conectado" : linked ? "extensão desconectada" : "sem extensão vinculada";
  const project = online?.flow_project ? `projeto ${online.flow_project.slice(0, 8)}…` : online ? "nenhum projeto do Flow aberto" : null;
  const open = queueOpen(run);
  const active = open ? queueActiveItem(run) : null;
  const last = active?.attempts[active.attempts.length - 1];
  // Aguardando a vez: rótulo curto, para a posição caber no topo.
  const label = run?.status === "queued" ? `aguardando a vez${run.turn?.position ? ` · posição ${run.turn.position}` : ""}` : run?.status_label;
  const queue = open ? `fila ${label}${active ? ` · ${active.item_code} ${last?.state_label ?? ""}` : ""}` : null;
  const title = [
    online ? `Extensão AlterLife Flow conectada${online.extension_version ? ` (v${online.extension_version})` : ""}` : connection,
    project,
    online?.conta_flow ? `conta ${online.conta_flow.indice} ${online.conta_flow.email_mascarado ?? ""}` : null,
    queue ?? (projectId ? "nenhuma fila aberta neste projeto" : null),
    projectId ? "Clique para abrir a fila do Flow deste projeto." : "Abra um projeto para ver a fila dele.",
  ]
    .filter(Boolean)
    .join(" · ");
  const body = run?.human_wait ? (
    <>
      <span className="flow-status__dot flow-status__dot--warn" aria-hidden="true" />
      <span className="flow-status__text">{run.human_wait}</span>
    </>
  ) : (
    <>
      <span className={cx("flow-status__dot", `flow-status__dot--${state}`)} aria-hidden="true" />
      {state === "off" ? <Link2Off aria-hidden="true" size={14} /> : <PlugZap aria-hidden="true" size={14} />}
      <span className="flow-status__text">{connection}</span>
      {online?.conta_flow && <span className="flow-status__extra">conta {online.conta_flow.indice}{online.conta_flow.email_mascarado ? ` (${online.conta_flow.email_mascarado})` : ""}</span>}
      {project && <span className="flow-status__extra mono">{online?.flow_project ? online.flow_project.slice(0, 8) : "sem projeto"}</span>}
      {queue && (
        <span className={cx("flow-status__queue", run!.status === "running" && "is-running", run!.status === "paused" && "is-paused", (run!.status === "queued" || run!.status === "turn") && "is-waiting")}>
          <Send aria-hidden="true" size={12} /> {queue}
        </span>
      )}
    </>
  );
  return projectId ? (
    <NavLink to={paths.queue(projectId)} className={cx("flow-status", run?.human_wait && "flow-status--human-wait")} title={title}>
      <span data-testid="flow-status" className="flow-status__inner" aria-label={title}>
        {body}
      </span>
    </NavLink>
  ) : (
    <span className="flow-status" title={title} data-testid="flow-status" aria-label={title}>
      {body}
    </span>
  );
}
