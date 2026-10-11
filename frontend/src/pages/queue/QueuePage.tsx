// Fila do Flow: o lugar próprio da fila de imagens do projeto (antes ficava no fim da Biblioteca). A conexão com a
// extensão, a fila atual (criar, ler a caixa do Flow, iniciar, pausar, o andamento de cada item) e as filas anteriores.
// “Gerar no Flow” (no cartão do pacote e na tela da cena) abre aqui com o pacote e os itens já escolhidos: criar a fila
// continua não enviando nada, e só “Iniciar” deixa a extensão enviar.
import { useMemo, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AssetRunView } from "../../api/types";
import { FlowConnection } from "../../components/FlowConnection";
import { FlowTurnPanel } from "../../components/FlowTurnPanel";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Callout } from "../../components/ui";
import { queueOpen, useFlowStatus } from "../../lib/useFlowStatus";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { NavLink, paths } from "../../navigation";
import { AssetQueuePanel } from "../library/AssetQueuePanel";

function PastRun({ run }: { run: AssetRunView }) {
  const files = run.items.flatMap((i) => i.attempts.flatMap((a) => a.results.map((r) => r.file_name).filter(Boolean)));
  return (
    <li data-testid="queue-past-run">
      <span className="mono">{run.export_code}</span>
      {run.source && run.source !== "asset" ? ` (${run.source_label})` : ""} · {formatDateTime(run.created_at)} · <strong>{run.status_label}</strong> ·{" "}
      {run.items.map((i) => `${i.item_code} ${i.status_label}`).join("; ")}
      {files.length > 0 && <span className="muted"> · chegaram: {files.join(", ")}</span>}
    </li>
  );
}

export function QueuePage({ projectId, packId, itemCodes }: { projectId: string; packId?: string; itemCodes?: string[] }) {
  const [version, setVersion] = useState(0);
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:fila`);
  const exports = useResource(() => api.listAssetExports(projectId), `${projectId}:fila-pacotes:${version}`);
  const sceneExports = useResource(() => api.listFlowExports(projectId), `${projectId}:fila-pacotes-cenas:${version}`);
  const results = useResource(() => api.listResults(projectId), `${projectId}:fila-resultados:${version}`);
  const capabilities = useResource(() => api.flowCapabilities(), "flow-capabilities");
  const runs = useResource(() => api.assetQueueList(projectId), `${projectId}:fila-historico:${version}`);
  const status = useFlowStatus(projectId);
  // Cenas com quadro inicial aprovado: em Frames, só elas vão ao vídeo.
  const framesReady = useMemo(
    () => new Set((results.data ?? []).filter((r) => r.frame === "inicio" && r.status === "approved" && r.block_id).map((r) => r.block_id as string)),
    [results.data],
  );

  if (!workspace.data) {
    return (
      <div className="page" role="status" aria-busy={workspace.loading}>
        {workspace.error ? (
          <Callout tone="error" title="Não foi possível abrir o projeto." role="alert">
            <p>{errorMessage(workspace.error)}</p>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  const current = status.run;
  const past = (runs.data ?? []).filter((r) => r.id !== current?.id);
  const chosenPack = packId ? [...(exports.data ?? []), ...(sceneExports.data ?? [])].find((e) => e.id === packId) : null;
  return (
    <div className="page queue-page">
      <ProjectCrumbs projectId={projectId} authored={isAuthoredProject(workspace.data.project)} name={workspace.data.project.name} page="Fila do Flow" />
      <header className="page-header">
        <div>
          <h1>Fila do Flow</h1>
          <p className="page-header__lead">
            A extensão AlterLife Flow, no seu Edge, gera no Flow as imagens dos pacotes da Biblioteca, os quadros das cenas (imagem, grátis) e
            o vídeo das cenas (em Elementos, o padrão, ou em Frames, a partir do quadro inicial aprovado e fixado no pacote; pago), um item por
            vez, e traz os resultados para revisar na tela da cena. Imagens que já estão no projeto do Flow são reusadas pelo id, sem subir cópia. Criar a fila não envia nada; só <strong>Iniciar</strong>, com a confirmação de gasto, deixa a extensão enviar.
            Com outra fila ativa (de qualquer projeto), iniciar vira <strong>pedir a vez</strong>: uma fila por vez, na ordem de chegada.
          </p>
        </div>
      </header>
      <ProjectNav projectId={projectId} area="fila" authored={isAuthoredProject(workspace.data.project)} />
      <FlowConnection bridge={status.bridge} onChanged={() => void status.reload()} />
      <FlowTurnPanel projectId={projectId} onChanged={() => void status.reload()} />
      {chosenPack && queueOpen(current) && current!.export_id !== chosenPack.id && (
        <Callout tone="warning" title={`Há uma fila aberta (pacote ${current!.export_code}).`} testId="queue-open-elsewhere">
          <p className="small">
            Para gerar o pacote {chosenPack.code}, termine ou pare a fila atual antes; depois ele aparece escolhido para criar a fila.
          </p>
        </Callout>
      )}
      <AssetQueuePanel
        projectId={projectId}
        exports={exports.data ?? []}
        sceneExports={sceneExports.data ?? []}
        capabilities={capabilities.data ?? []}
        framesReady={framesReady}
        initialExportId={packId}
        initialCodes={itemCodes}
        onChanged={() => setVersion((v) => v + 1)}
      />
      {past.length > 0 && (
        <details className="card queue-history" data-testid="queue-history">
          <summary>Filas anteriores ({past.length})</summary>
          <ul className="small">
            {past.map((r) => (
              <PastRun key={r.id} run={r} />
            ))}
          </ul>
        </details>
      )}
      <p className="small muted">
        Os pacotes de imagens ficam na <NavLink to={paths.library(projectId)}>Biblioteca</NavLink>; os das cenas (quadro e vídeo) e os
        resultados, para revisar, na{" "}
        <NavLink to={paths.scene(projectId)}>tela de cada cena</NavLink>.
      </p>
    </div>
  );
}
