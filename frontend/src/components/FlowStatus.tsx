// Indicador fixo da conexão com o Flow, no topo do Estúdio: extensão conectada ou não, projeto do Flow aberto e a fila
// do projeto (em andamento, pausada…). Sempre leva à página global Flow. Só lê; não envia nada.
import { LINK_ROLE_LABELS } from "../api/types";
import { NavLink, paths } from "../navigation";
import { queueActiveItem, queueOpen, type FlowStatus } from "../lib/useFlowStatus";
import { cx } from "./ui";

export function FlowStatusIndicator({ projectId, status }: { projectId?: string | null; status: FlowStatus }) {
  const { bridge, run, online } = status;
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
  // Cada navegador vinculado (Edge e Chrome podem estar juntos): papel, conta e o que está fazendo agora.
  const perLink = (bridge?.links ?? [])
    .map((link) =>
      [
        `${link.label}${link.browser ? ` (${link.browser})` : ""}`,
        LINK_ROLE_LABELS[link.role ?? "both"],
        link.conta_flow ? `Flow conta ${link.conta_flow.indice}` : null,
        link.conta_gemini != null ? `Gemini conta ${link.conta_gemini}` : null,
        link.online ? link.activity ?? "parado" : "desconectado",
      ]
        .filter(Boolean)
        .join(", "),
    );
  const title = [
    online ? `Extensão AlterLife Flow conectada${online.extension_version ? ` (v${online.extension_version})` : ""}` : connection,
    ...perLink,
    project,
    run?.human_wait,
    queue ?? (projectId ? "nenhuma fila aberta neste projeto" : null),
    "Clique para abrir conexão, contas e filas na página Flow.",
  ]
    .filter(Boolean)
    .join(" · ");
  const busy = (bridge?.links ?? []).filter((link) => link.online && link.activity).length;
  const body = (
    <>
      <span className={cx("flow-status__dot", `flow-status__dot--${state}`)} aria-hidden="true" />
      <span>
        {run?.human_wait ? "Flow · ação necessária" : online ? "Flow conectado" : "Flow desconectado"}
        {busy > 0 ? ` · ${busy} ${busy === 1 ? "navegador trabalhando" : "navegadores trabalhando"}` : ""}
      </span>
    </>
  );
  return (
    <NavLink to={paths.flow} className={cx("flow-status", run?.human_wait && "flow-status--human-wait")} title={title}>
      <span data-testid="flow-status" className="flow-status__inner" aria-label={title}>
        {body}
      </span>
    </NavLink>
  );
}
