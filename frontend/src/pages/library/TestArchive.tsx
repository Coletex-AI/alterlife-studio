import { Archive, RotateCcw } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import { useConfirm, useToast } from "../../components/feedback";
import { Button, Callout, Section } from "../../components/ui";
import { announcePendingTotal } from "../../lib/pendingCount";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

export function TestArchive({ projectId, onChanged }: { projectId?: string; onChanged?: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  return <section aria-label="Limpeza reversível da Biblioteca">
    <Button icon={Archive} aria-expanded={open} onClick={() => setOpen(!open)}>Arquivar itens de teste</Button>
    {open && <ArchiveList projectId={projectId} onChanged={onChanged} />}
  </section>;
}

function ArchiveList({ projectId, onChanged }: { projectId?: string; onChanged?: () => Promise<void> }) {
  const resource = useResource(() => api.testArchive(projectId), `test-archive:${projectId ?? "all"}`);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const notify = useToast();
  const confirm = useConfirm();
  const candidates = resource.data?.candidates ?? [];
  const chosen = candidates.filter(item => selected.has(item.entity_id));

  async function propose() {
    setBusy(true);
    try {
      await api.proposeTestArchive(chosen.map(({ entity_id, revision }) => ({ entity_id, revision })));
      announcePendingTotal((await api.pendingDecisions()).total);
      notify("Proposta enviada para Para aprovar. Nenhum item foi arquivado ainda.");
      setSelected(new Set());
      await resource.reload();
    } catch (failure) { notify(errorMessage(failure), "error"); }
    finally { setBusy(false); }
  }

  async function restore(id: string, name: string) {
    if (!await confirm({ title: `Restaurar ${name}?`, body: "O item volta à Biblioteca com as mesmas imagens, revisões e decisões.", confirmLabel: "Restaurar" })) return;
    setBusy(true);
    try {
      await api.restoreTestArchive(id);
      await resource.reload();
      await onChanged?.();
      notify(`${name} restaurado na Biblioteca.`);
    } catch (failure) { notify(errorMessage(failure), "error"); }
    finally { setBusy(false); }
  }

  return <Section icon={Archive} title="Candidatos de ensaio e teste" hint={projectId ? "Somente neste projeto." : "Em todos os projetos."}>
    <p>Nomes como Juca, teste ou ensaio são só indícios. Itens com uso em cenas, episódios, roteiros, adaptações, cópias ou ficha de influencer ficam fora. Confira a lista: só a pessoa confirma em Para aprovar. Nada é apagado.</p>
    {resource.error ? <Callout tone="error" role="alert"><p>{errorMessage(resource.error)}</p></Callout> : null}
    <Button size="sm" disabled={busy || resource.loading} onClick={() => void resource.reload()}>Listar novamente</Button>
    {!resource.data ? <p role="status">Lendo candidatos…</p> : <>
      {candidates.length === 0 ? <p>Nenhum candidato sem uso encontrado.</p> : <ul>{candidates.map(item => <li key={item.entity_id}>
        <label><input type="checkbox" disabled={busy} checked={selected.has(item.entity_id)} onChange={event => {
          const next = new Set(selected);
          if (event.target.checked) next.add(item.entity_id); else next.delete(item.entity_id);
          setSelected(next);
        }} /> {item.name} · {item.project_name}</label>
        <p className="muted small">{item.reason} Revisão {item.revision}.</p>
      </li>)}</ul>}
      <Button disabled={busy || chosen.length === 0} onClick={() => void propose()}>Propor arquivamento ({chosen.length})</Button>{" "}
      <NavLink to={paths.inbox} className="btn btn--secondary">Para aprovar</NavLink>
      <h3>Arquivados ({resource.data.archived.length})</h3>
      {resource.data.archived.length === 0 ? <p>Nenhum item arquivado por esta ação.</p> : <ul>{resource.data.archived.map(item => <li key={item.id}>
        {item.name} · {item.project_name}{" "}<Button size="sm" icon={RotateCcw} disabled={busy} onClick={() => void restore(item.id, item.name)}>Restaurar {item.name}</Button>
      </li>)}</ul>}
    </>}
  </Section>;
}
