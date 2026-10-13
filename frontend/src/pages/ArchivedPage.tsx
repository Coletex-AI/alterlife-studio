// T67: tudo o que a pessoa arquivou, de todos os tipos, num lugar só. Restaurar devolve o item às listas.
import { useState } from "react";
import { Archive, RefreshCw, RotateCcw } from "lucide-react";
import { api, errorMessage, type ArchivedItem } from "../api/client";
import { useToast } from "../components/feedback";
import { Button, Callout, EmptyState } from "../components/ui";
import { useResource } from "../lib/useResource";

function when(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
}

export function ArchivedPage() {
  const resource = useResource(api.archived, "arquivados");
  const notify = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const items = resource.data ?? [];
  const groups = new Map<string, ArchivedItem[]>();
  for (const item of items) groups.set(item.kind_label, [...(groups.get(item.kind_label) ?? []), item]);

  async function restore(item: ArchivedItem) {
    setBusy(`${item.kind}:${item.item_id}`);
    try {
      await api.restoreItem(item.kind, item.item_id);
      notify(`“${item.label}” voltou para a lista de ${item.kind_label.toLocaleLowerCase("pt-BR")}.`, "success");
      await resource.reload();
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>Arquivados</h1>
          <p className="page-header__lead">O que você arquivou saiu das listas e de Para aprovar. Nada foi apagado: Restaurar devolve.</p>
        </div>
      </header>
      {resource.error && !resource.data ? (
        <Callout tone="error" title="Não foi possível carregar os arquivados." role="alert">
          <p>{errorMessage(resource.error)}</p>
          <Button size="sm" icon={RefreshCw} onClick={() => void resource.reload()}>Tentar de novo</Button>
        </Callout>
      ) : resource.loading && !resource.data ? (
        <p className="muted" role="status">Carregando…</p>
      ) : items.length === 0 ? (
        <EmptyState icon={Archive} title="Nada arquivado.">
          <p>Para tirar algo das listas, use “Arquivar” no próprio item: projeto, influencer, vídeo de referência, pedido de vídeo, post, rascunho de publicação, pedido de ficha ou voz.</p>
        </EmptyState>
      ) : (
        [...groups.entries()].map(([label, group]) => (
          <section key={label} className="project-group" aria-label={label}>
            <h2>{label} <span className="project-group__count">{group.length}</span></h2>
            <ul className="archived-list">
              {group.map(item => (
                <li key={`${item.kind}:${item.item_id}`} className="archived-list__item">
                  <span>
                    <strong>{item.label}</strong>
                    <span className="muted"> · arquivado por {item.archived_by} em {when(item.archived_at)}</span>
                  </span>
                  <Button size="sm" icon={RotateCcw} disabled={busy === `${item.kind}:${item.item_id}`}
                    aria-label={`Restaurar ${item.label}`} onClick={() => void restore(item)}>
                    Restaurar
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}
