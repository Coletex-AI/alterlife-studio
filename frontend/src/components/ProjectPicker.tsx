import { useState } from "react";
import { api, errorMessage } from "../api/client";

export const NEW_PROJECT = "__novo_projeto__";

/** Escolha do projeto de destino com "+ Novo projeto…" no próprio lugar (Coletex, 12/10: ao aprovar o Georginho não
 *  dava para criar um projeto novo; teve de sair, criar e voltar). Cria só quando a pessoa clica em "Criar projeto". */
export function ProjectPicker({ label, value, projects, onChange, disabled, suggestedName, placeholder }: {
  label: string;
  value: string;
  projects: { id: string; name: string }[];
  onChange: (projectId: string) => void;
  disabled?: boolean;
  suggestedName?: string;
  placeholder?: string;
}) {
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState(suggestedName ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<{ id: string; name: string }[]>([]);
  const all = [...projects, ...created.filter(c => !projects.some(p => p.id === c.id))];

  async function create() {
    if (!name.trim() || busy) return;
    setBusy(true); setError("");
    try {
      const project = await api.createProject({ name: name.trim(), language: "pt-BR", aspect_ratio: "9:16" });
      setCreated(previous => [...previous, { id: project.id, name: project.name }]);
      setCreating(false);
      onChange(project.id);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return <div className="project-picker">
    <label className="field">{label}
      <select value={creating ? NEW_PROJECT : value} disabled={disabled || busy} onChange={event => {
        if (event.target.value === NEW_PROJECT) { setCreating(true); return; }
        setCreating(false); onChange(event.target.value);
      }}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {all.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        <option value={NEW_PROJECT}>+ Novo projeto…</option>
      </select>
    </label>
    {creating && <div className="project-picker__new">
      <label className="field">Nome do projeto novo
        <input value={name} maxLength={120} autoFocus disabled={busy} onChange={event => setName(event.target.value)}
          onKeyDown={event => { if (event.key === "Enter") { event.preventDefault(); void create(); } }} />
      </label>
      <button type="button" className="btn btn--sm btn--primary" disabled={busy || !name.trim()} onClick={() => void create()}>{busy ? "Criando…" : "Criar projeto"}</button>
      <button type="button" className="btn btn--sm btn--ghost" disabled={busy} onClick={() => setCreating(false)}>Cancelar</button>
      <small>Vertical 9:16, em português. Depois é só confirmar a aprovação.</small>
    </div>}
    {error && <p role="alert">{error}</p>}
  </div>;
}
