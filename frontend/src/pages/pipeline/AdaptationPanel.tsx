// Elenco da adaptação (Esteira de um projeto derivado): uma decisão por papel da leitura — manter, item deste projeto,
// trazer de outro projeto (cópia com origem), ficha nova ou tirar da cena —, o mapeamento das aparências, os traços
// essenciais do original com o equivalente e o glossário de termos. Aplicar às cenas é a ação "Aplicar a adaptação" do
// lote da Esteira (a leitura não muda).
import { Plus, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AdaptationRole, CatalogItem, RoleDecision, RoleDecisionBody } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button } from "../../components/ui";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";

const KIND = { character: "Personagem", setting: "Cenário", prop: "Objeto" } as const;
const DECISIONS: { value: RoleDecision; label: string }[] = [
  { value: "keep", label: "Manter (ficha do projeto de origem)" },
  { value: "project", label: "Usar item deste projeto" },
  { value: "other_project", label: "Trazer de outro projeto (cópia com origem)" },
  { value: "new", label: "Criar ficha nova" },
  { value: "omit", label: "Tirar da cena" },
];
const pad = (n: number) => String(n).padStart(2, "0");
type Look = { choice: string; name: string; spec: string };

function RoleForm({
  projectId,
  role,
  catalog,
  local,
  onDone,
}: {
  projectId: string;
  role: AdaptationRole;
  catalog: CatalogItem[];
  local: { id: string; name: string; kind: string; variants: { id: string; name: string }[] }[];
  onDone: () => Promise<void>;
}) {
  const notify = useToast();
  const [decision, setDecision] = useState<RoleDecision | null>(role.decision ?? null);
  const [source, setSource] = useState("");
  const [entity, setEntity] = useState(role.decision === "project" ? (role.entity_id ?? "") : "");
  const [name, setName] = useState("");
  const [newEntity, setNewEntity] = useState({ name: "", identity_spec: "", style_spec: "" });
  const [looks, setLooks] = useState<Record<string, Look>>(() =>
    Object.fromEntries(role.appearances.map((a) => [a.original_label, { choice: a.variant_id ? `v:${a.variant_id}` : "", name: "", spec: "" }])),
  );
  const [traits, setTraits] = useState(role.traits.length ? role.traits : [{ original: "", equivalent: "" }]);
  const [rationale, setRationale] = useState(role.rationale);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sameKind = catalog.filter((c) => c.kind === role.kind);
  const target = decision === "project" ? local.find((e) => e.id === entity) : undefined;
  const sourceItem = sameKind.find((c) => c.entity_id === source);
  const variantOptions: { value: string; label: string }[] =
    decision === "project" && target
      ? target.variants.map((v) => ({ value: `v:${v.id}`, label: `Aparência “${v.name}”` }))
      : decision === "other_project" && sourceItem
        ? sourceItem.variants.map((v) => ({ value: `n:${v}`, label: `Aparência “${v}” da cópia` }))
        : decision === "keep" || (decision === "project" && role.entity_id)
          ? role.entity_variants.map((v) => ({ value: `v:${v.id}`, label: `Aparência “${v.name}”` }))
          : [];

  async function save() {
    if (!decision) return;
    setBusy(true);
    setError(null);
    const body: RoleDecisionBody = {
      role_key: role.role_key,
      decision,
      source_entity_id: decision === "other_project" ? source || null : null,
      entity_id: decision === "project" ? entity || null : null,
      name: decision === "other_project" || decision === "keep" ? name.trim() || null : null,
      new: decision === "new" ? newEntity : null,
      appearances:
        decision === "omit"
          ? []
          : role.appearances.map((a) => {
              const look = looks[a.original_label] ?? { choice: "principal", name: "", spec: "" };
              if (look.choice === "nova") return { original_label: a.original_label, variant_id: null, new_variant: { name: look.name.trim(), variant_spec: look.spec.trim() } };
              if (look.choice.startsWith("n:")) return { original_label: a.original_label, variant_id: null, new_variant: { name: look.choice.slice(2), variant_spec: "" } };
              if (look.choice.startsWith("v:")) return { original_label: a.original_label, variant_id: look.choice.slice(2), new_variant: null };
              return { original_label: a.original_label, variant_id: null, new_variant: null };
            }),
      traits: traits.filter((t) => t.original.trim() && t.equivalent.trim()).map((t) => ({ original: t.original.trim(), equivalent: t.equivalent.trim() })),
      rationale: rationale.trim(),
    };
    try {
      await api.decideRole(projectId, body);
      notify(`Papel “${role.original_name}” decidido. Aplique às cenas pelo lote da Esteira.`, "success");
      await onDone();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="adaptation-form">
      <fieldset className="pipeline-choice__options">
        <legend className="small">Decisão</legend>
        {DECISIONS.map((d) => (
          <label key={d.value} className="check small">
            <input type="radio" name={`decisao-${role.role_key}`} checked={decision === d.value} onChange={() => setDecision(d.value)} /> {d.label}
          </label>
        ))}
      </fieldset>
      {decision === "other_project" && (
        <label className="field small">
          <span>Item de outro projeto</span>
          <select aria-label="Item de outro projeto" value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">Escolha…</option>
            {sameKind.map((c) => (
              <option key={c.entity_id} value={c.entity_id}>
                {c.project_name} — {c.name} ({c.images} imagem(ns) aprovada(s){c.variants.length ? `; aparências: ${c.variants.join(", ")}` : ""})
              </option>
            ))}
          </select>
          {sourceItem && <span className="muted">{sourceItem.identity_spec.slice(0, 220)}</span>}
        </label>
      )}
      {decision === "project" && (
        <label className="field small">
          <span>Item deste projeto</span>
          <select aria-label="Item deste projeto" value={entity} onChange={(e) => setEntity(e.target.value)}>
            <option value="">Escolha…</option>
            {local.filter((e) => e.kind === role.kind).map((e) => (
              <option key={e.id} value={e.id}>
                {e.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {(decision === "other_project" || decision === "keep") && (
        <label className="field small">
          <span>Nome neste projeto (opcional; a cópia é independente)</span>
          <input aria-label="Nome neste projeto" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
      )}
      {decision === "new" && (
        <div className="adaptation-form__new">
          <label className="field small">
            <span>Nome da ficha nova</span>
            <input aria-label="Nome da ficha nova" value={newEntity.name} onChange={(e) => setNewEntity({ ...newEntity, name: e.target.value })} />
          </label>
          <label className="field small">
            <span>Identidade (o que não muda entre as cenas)</span>
            <textarea aria-label="Identidade da ficha nova" rows={3} value={newEntity.identity_spec} onChange={(e) => setNewEntity({ ...newEntity, identity_spec: e.target.value })} />
          </label>
          <label className="field small">
            <span>Aparência principal (roupa, estilo)</span>
            <textarea aria-label="Aparência principal da ficha nova" rows={2} value={newEntity.style_spec} onChange={(e) => setNewEntity({ ...newEntity, style_spec: e.target.value })} />
          </label>
        </div>
      )}
      {decision && decision !== "omit" && role.appearances.length > 0 && (
        <div className="adaptation-form__looks">
          <p className="small">
            <strong>Aparências</strong> (como cada aparência da leitura fica na adaptação)
          </p>
          {role.appearances.map((a) => {
            const look = looks[a.original_label] ?? { choice: "", name: "", spec: "" };
            const label = a.original_label || "sem rótulo";
            const set = (patch: Partial<Look>) => setLooks({ ...looks, [a.original_label]: { ...look, ...patch } });
            return (
              <div key={a.original_label} className="adaptation-form__look small">
                <label className="field">
                  <span>
                    “{label}” — {a.scenes.length === 1 ? "cena" : "cenas"} {a.scenes.map(pad).join(", ")}
                  </span>
                  <select aria-label={`Aparência para “${label}”`} value={look.choice} onChange={(e) => set({ choice: e.target.value })}>
                    <option value="">Escolha…</option>
                    <option value="principal">Aparência principal do item</option>
                    {variantOptions.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                    <option value="nova">Nova aparência…</option>
                  </select>
                </label>
                {look.choice === "nova" && (
                  <>
                    <input aria-label={`Nome da aparência nova para “${label}”`} placeholder="Nome" value={look.name} onChange={(e) => set({ name: e.target.value })} />
                    <textarea aria-label={`O que muda em “${label}”`} rows={2} placeholder="O que muda (idade, roupa…)" value={look.spec} onChange={(e) => set({ spec: e.target.value })} />
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
      {decision && (
        <div className="adaptation-form__traits small">
          <p>
            <strong>Traços essenciais</strong> — o que no original sustenta a história e o equivalente na adaptação
          </p>
          {traits.map((t, i) => (
            <div key={i} className="adaptation-form__trait">
              <input aria-label={`Traço do original ${i + 1}`} placeholder="No original" value={t.original} onChange={(e) => setTraits(traits.map((x, j) => (j === i ? { ...x, original: e.target.value } : x)))} />
              <input aria-label={`Equivalente na adaptação ${i + 1}`} placeholder="Na adaptação" value={t.equivalent} onChange={(e) => setTraits(traits.map((x, j) => (j === i ? { ...x, equivalent: e.target.value } : x)))} />
              <Button size="sm" variant="ghost" icon={Trash2} aria-label={`Tirar traço ${i + 1}`} onClick={() => setTraits(traits.filter((_, j) => j !== i))}>
                {""}
              </Button>
            </div>
          ))}
          <Button size="sm" variant="ghost" icon={Plus} onClick={() => setTraits([...traits, { original: "", equivalent: "" }])}>
            Outro traço
          </Button>
          <label className="field">
            <span>Por que esta escolha</span>
            <textarea aria-label="Por que esta escolha" rows={2} value={rationale} onChange={(e) => setRationale(e.target.value)} />
          </label>
        </div>
      )}
      <div className="button-row">
        <Button variant="primary" size="sm" icon={Save} disabled={busy || !decision} onClick={() => void save()}>
          Gravar decisão
        </Button>
      </div>
      {error && <p className="field-error">{error}</p>}
    </div>
  );
}

function RoleCard({ projectId, role, catalog, local, onDone }: { projectId: string; role: AdaptationRole; catalog: CatalogItem[]; local: Parameters<typeof RoleForm>[0]["local"]; onDone: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="card adaptation-role" data-testid="adaptation-role">
      <div className="pipeline-scene__head">
        <span className="small muted">{KIND[role.kind]}</span>
        <strong>{role.original_name}</strong>
        <span className="mono small muted">
          {role.scenes.length === 1 ? "cena" : "cenas"} {role.scenes.map(pad).join(", ")}
        </span>
        <span className={role.decision ? "small" : "small pipeline-warn"}>{role.decision ? `→ ${role.decision_label}` : "sem decisão"}</span>
      </div>
      {role.context && <p className="small muted">Na história: {role.context}</p>}
      {role.decision && (
        <div className="small" data-testid="adaptation-role-decision">
          {role.entity_name && (
            <p>
              Item: <strong>{role.entity_name}</strong>
              {role.entity_state ? ` (${role.entity_state === "approved" ? "aprovado" : "em revisão"})` : ""}
              {role.origin && (
                <span className="muted">
                  {" "}
                  — cópia de “{role.origin.source_entity_name}”, projeto “{role.origin.source_project_name}”, revisão {role.origin.source_entity_revision}
                </span>
              )}
            </p>
          )}
          {role.appearances.length > 0 && role.decision !== "omit" && (
            <p>Aparências: {role.appearances.map((a) => `“${a.original_label || "sem rótulo"}” → ${a.variant_name ? `“${a.variant_name}”` : "principal"}`).join(" · ")}</p>
          )}
          {role.traits.length > 0 && <p>Traços: {role.traits.map((t) => `${t.original} → ${t.equivalent}`).join(" · ")}</p>}
          {role.rationale && <p className="muted">Por quê: {role.rationale}</p>}
          <p className="muted">
            Decidido por {role.actor} ({role.actor_kind === "agent" ? "agente" : "usuário"}){role.updated_at ? ` em ${formatDateTime(role.updated_at)}` : ""} · revisão {role.revision}
          </p>
        </div>
      )}
      <details className="small">
        <summary>O que a leitura diz deste papel</summary>
        <ul>
          {role.what_reading_says.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      </details>
      {open ? (
        <RoleForm projectId={projectId} role={role} catalog={catalog} local={local} onDone={async () => { setOpen(false); await onDone(); }} />
      ) : (
        <Button size="sm" variant={role.decision ? "ghost" : "secondary"} onClick={() => setOpen(true)}>
          {role.decision ? "Rever decisão" : "Decidir"}
        </Button>
      )}
    </li>
  );
}

function Glossary({ projectId, entries, onDone }: { projectId: string; entries: { original: string; replacement: string; note: string }[]; onDone: () => Promise<void> }) {
  const notify = useToast();
  const [rows, setRows] = useState(entries.length ? entries : [{ original: "", replacement: "", note: "" }]);
  const [error, setError] = useState<string | null>(null);
  async function save() {
    setError(null);
    try {
      await api.setGlossary(projectId, rows.filter((r) => r.original.trim()).map((r) => ({ original: r.original.trim(), replacement: r.replacement.trim(), note: r.note.trim() })));
      notify("Glossário gravado. Proponha os prompts de novo pela leitura para usar.", "success");
      await onDone();
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }
  return (
    <details className="card small adaptation-glossary" data-testid="adaptation-glossary">
      <summary>Glossário da adaptação ({entries.length} termo(s)) — termo do original → equivalente; vazio = só vigiar</summary>
      <p className="muted">Vale para o texto que vem da leitura (ação, objetos, falas). O que sobrar do original no texto de geração vira dúvida no prompt.</p>
      {rows.map((r, i) => (
        <div key={i} className="adaptation-form__trait">
          <input aria-label={`Termo do original ${i + 1}`} value={r.original} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, original: e.target.value } : x)))} placeholder="No original" />
          <input aria-label={`Equivalente ${i + 1}`} value={r.replacement} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, replacement: e.target.value } : x)))} placeholder="Na adaptação (vazio = vigiar)" />
          <input aria-label={`Nota ${i + 1}`} value={r.note} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, note: e.target.value } : x)))} placeholder="Nota" />
          <Button size="sm" variant="ghost" icon={Trash2} aria-label={`Tirar termo ${i + 1}`} onClick={() => setRows(rows.filter((_, j) => j !== i))}>
            {""}
          </Button>
        </div>
      ))}
      <div className="button-row">
        <Button size="sm" variant="ghost" icon={Plus} onClick={() => setRows([...rows, { original: "", replacement: "", note: "" }])}>
          Outro termo
        </Button>
        <Button size="sm" variant="primary" icon={Save} onClick={() => void save()}>
          Gravar glossário
        </Button>
      </div>
      {error && <p className="field-error">{error}</p>}
    </details>
  );
}

export function AdaptationPanel({ projectId, onChanged }: { projectId: string; onChanged: () => Promise<void> }) {
  const [version, setVersion] = useState(0);
  const view = useResource(() => api.adaptationRoles(projectId), `${projectId}:adaptacao:${version}`);
  const catalog = useResource(() => api.libraryCatalog(projectId), `${projectId}:catalogo`);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:biblioteca-adaptacao:${version}`);
  if (!view.data) return null;
  const local = (library.data?.entities ?? []).map((e) => ({ id: e.id, name: e.name, kind: e.kind, variants: e.variants.map((v) => ({ id: v.id, name: v.name })) }));
  async function done() {
    setVersion((v) => v + 1);
    await onChanged();
  }
  return (
    <section className="card adaptation-panel" aria-labelledby="adaptation-title" data-testid="adaptation-panel">
      <h2 id="adaptation-title">Elenco da adaptação</h2>
      <p className="small muted">
        Uma decisão por papel vale para todas as cenas. A trama, as ações, as emoções e a função de cada papel vêm da leitura; o que no original sustenta a
        história (ex.: uma diferença essencial entre personagens) ganha um equivalente nos traços e no glossário. {view.data.decided} decidido(s),{" "}
        {view.data.undecided} sem decisão.
      </p>
      <ul className="pipeline-scenes">
        {view.data.roles.map((r) => (
          <RoleCard key={r.role_key} projectId={projectId} role={r} catalog={catalog.data ?? []} local={local} onDone={done} />
        ))}
      </ul>
      <Glossary key={`${version}:${view.data.glossary.length}`} projectId={projectId} entries={view.data.glossary} onDone={done} />
    </section>
  );
}
