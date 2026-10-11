import { Download, Upload } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, type PersonaImportResult } from "../../api/client";
import { Button, Callout } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

export function PersonaExport({ projectId, entityId, name }: { projectId: string; entityId: string; name: string }) {
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const library = useResource(() => open ? api.getLibrary(projectId) : Promise.resolve(null), `${projectId}:pacote:${open}`);
  const objects = library.data?.entities.filter((item) => item.kind === "prop") ?? [];
  async function download() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const blob = await api.personaPackage(entityId, selected);
      const url = URL.createObjectURL(blob);
      try {
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `${name.replace(/[^\p{L}\p{N}-]+/gu, "-") || "personagem"}.persona.zip`;
        anchor.click();
      } finally {
        // O navegador inicia o download antes de liberar o arquivo temporário.
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
    } catch (exc) {
      setError(errorMessage(exc));
    } finally {
      setBusy(false);
    }
  }
  return <div className="persona-package">
    <Button size="sm" icon={Download} onClick={() => setOpen(!open)} disabled={busy} aria-expanded={open}>Baixar pacote do personagem</Button>
    {open && <div className="ws-panel">
      <p>Leva o cadastro, as aparências, imagens e a ficha de influencer, se houver. Contas e caminhos do computador ficam de fora.</p>
      {library.loading && <p role="status">Carregando os objetos deste projeto…</p>}
      {!!library.error && <Callout tone="error" title="Não foi possível listar os objetos." role="alert"><p>{errorMessage(library.error)}</p><Button size="sm" onClick={() => void library.reload()}>Tentar de novo</Button></Callout>}
      {objects.length > 0 && <fieldset disabled={busy}><legend>Objetos para levar junto (opcional)</legend>
        {objects.map((item) => <label key={item.id} className="check-label"><input type="checkbox" checked={selected.includes(item.id)} onChange={(event) => setSelected((old) => event.target.checked ? [...old, item.id] : old.filter((id) => id !== item.id))} /> {item.name}</label>)}
      </fieldset>}
      {!library.loading && !library.error && objects.length === 0 && <p className="muted small">Este projeto não tem objetos para levar junto.</p>}
      {error && <Callout tone="error" title="Não foi possível baixar o pacote." role="alert"><p>{error}</p></Callout>}
      <Button size="sm" icon={Download} disabled={busy || library.loading || !!library.error} onClick={() => void download()}>{busy ? "Preparando arquivo…" : "Baixar .persona.zip"}</Button>
    </div>}
  </div>;
}

export function PersonaImport({ projectId, onImported }: { projectId: string; onImported: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PersonaImportResult | null>(null);
  async function submit() {
    if (busy) return;
    setError(null);
    setResult(null);
    if (!file) { setError("Clique em Escolher .persona.zip e selecione o pacote do personagem."); return; }
    if (file.size > 100 * 1024 * 1024) { setError("O pacote passa de 100 MB. Escolha um pacote menor."); return; }
    setBusy(true);
    try {
      const imported = await api.importPersonaPackage(projectId, file);
      setResult(imported);
      await onImported();
    } catch (exc) {
      setError(errorMessage(exc));
    } finally {
      setBusy(false);
    }
  }
  return <div className="persona-package">
    <Button icon={Upload} size="sm" disabled={busy} aria-expanded={open} onClick={() => setOpen(!open)}>Importar pacote de personagem</Button>
    {open && <div className="ws-panel">
      <p>Escolha o pacote baixado na Biblioteca ou no cartão do Influencer. Só pacote assinado por este Estúdio e importado pela pessoa pode herdar aprovações. Pelo agente ou de outra origem, tudo chega em rascunho. Importar de novo não duplica.</p>
      <label>Escolher .persona.zip <input type="file" accept=".persona.zip,.zip,application/zip" disabled={busy} onChange={(event) => { setFile(event.target.files?.[0] ?? null); setError(null); setResult(null); }} /></label>
      {error && <Callout tone="error" title="Não foi possível importar o personagem." role="alert"><p>{error}</p></Callout>}
      <Button size="sm" variant="primary" disabled={busy} onClick={() => void submit()}>{busy ? "Conferindo e importando…" : "Importar neste projeto"}</Button>
      {result && <Callout tone="success" title={result.created ? "Personagem importado" : "Personagem já importado"} role="status">
        <p>{result.message}</p><NavLink className="btn btn--secondary btn--sm" to={paths.libraryItem(projectId, result.entity_id, "conferir")}>Abrir personagem na Biblioteca</NavLink>
      </Callout>}
    </div>}
  </div>;
}
