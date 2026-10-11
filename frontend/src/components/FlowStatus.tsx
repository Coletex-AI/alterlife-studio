// Indicador fixo da conexão; abre a fila do projeto ou a lista global de projetos com fila. Só lê.
import { NavLink, paths } from "../navigation";
import { queueActiveItem, queueOpen, useFlowStatus } from "../lib/useFlowStatus";
import { cx } from "./ui";

export function FlowStatusIndicator({ projectId }: { projectId?: string | null }) {
  const { bridge, run, online } = useFlowStatus(projectId);
  const linked = (bridge?.links ?? []).length > 0;
  const state = run?.human_wait ? "warn" : online ? "ok" : linked ? "warn" : "off";
  const connection = online ? "Flow conectado" : "Flow desconectado";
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
    run?.human_wait,
    queue ?? (projectId ? "nenhuma fila aberta neste projeto" : null),
    projectId ? "Clique para abrir a fila do Flow deste projeto." : "Clique para escolher um projeto com fila do Flow.",
  ]
    .filter(Boolean)
    .join(" · ");
  const body = (
    <>
      <span className={cx("flow-status__dot", `flow-status__dot--${state}`)} aria-hidden="true" />
      <span>{run?.human_wait ? "Flow · ação necessária" : connection}</span>
    </>
  );
  return (
    <NavLink to={projectId ? paths.queue(projectId) : paths.flowProjects} className={cx("flow-status", run?.human_wait && "flow-status--human-wait")} title={title}>
      <span data-testid="flow-status" className="flow-status__inner" aria-label={title}>
        {body}
      </span>
    </NavLink>
  );
}
