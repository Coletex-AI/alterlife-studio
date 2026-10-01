// Biblioteca da adaptação (etapa 2): personagens, cenários e objetos, com variantes, imagens de referência
// carregadas pelo usuário e os blocos em que aparecem. Tudo nasce em rascunho e só vale com aprovação humana
// da revisão exata. Frames do vídeo original continuam no storyboard: são observação, não material da adaptação.
import {
  Box,
  ChevronDown,
  ImagePlus,
  Layers,
  Library as LibraryIcon,
  Link2,
  MapPin,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
  User,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../api/client";
import type {
  EntityKind,
  EntityPatch,
  EntityView,
  ReferenceView,
  ReviewState,
  SuggestionView,
  VariantView,
  Workspace,
} from "../api/types";
import { useConfirm, useToast } from "../components/feedback";
import { RevisionHistory } from "../components/RevisionHistory";
import { ReviewCard, ReviewMeter, StatusBadge } from "../components/ReviewStatus";
import { Button, Callout, cx, EmptyState, Kbd, Section } from "../components/ui";
import { useDirtySet, useReportDirty, type MarkDirty } from "../lib/dirty";
import { ENTITY_KIND_ORDER, ENTITY_KINDS, LIBRARY_CHANGE_KINDS } from "../lib/labels";
import { formatRange } from "../lib/time";
import { useResource } from "../lib/useResource";

const pad = (n: number) => String(n).padStart(2, "0");
const KIND_ICONS: Record<EntityKind, LucideIcon> = { character: User, setting: MapPin, prop: Box };
const MAX_IMAGE_BYTES = 25 * 1024 * 1024;
const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];

export function entityLabel(entity: { kind: EntityKind; name: string }): string {
  return `${ENTITY_KINDS[entity.kind].label} “${entity.name}”`;
}

/** Itens, variantes e imagens que ainda pedem decisão humana. */
function pendingParts(entity: EntityView): number {
  const states: ReviewState[] = [
    entity.review.state,
    ...entity.variants.map((v) => v.review.state),
    ...entity.references.map((r) => r.review.state),
  ];
  return states.filter((state) => state !== "approved").length;
}

function checkImage(file: File): string | null {
  if (!IMAGE_TYPES.includes(file.type)) return `“${file.name}” não é PNG, JPEG nem WebP.`;
  if (file.size > MAX_IMAGE_BYTES) return `“${file.name}” tem mais de 25 MB. Reduza o tamanho e envie de novo.`;
  return null;
}

// ------------------------------------------------------------------ tela

interface Props {
  workspace: Workspace;
  onDirtyChange: (dirty: boolean) => void;
  /** Avisa o estúdio de que algo mudou (recarrega contadores). */
  onChanged: () => Promise<void> | void;
}

export function Library({ workspace, onDirtyChange, onChanged }: Props) {
  const projectId = workspace.project.id;
  const library = useResource(() => api.getLibrary(projectId), projectId);
  const confirm = useConfirm();
  const { dirty, mark, reset } = useDirtySet(onDirtyChange);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const entities = library.data?.entities ?? [];
  const selected = entities.find((e) => e.id === selectedId) ?? null;

  useEffect(() => {
    if (!library.data || creating) return;
    if (!selectedId || !library.data.entities.some((e) => e.id === selectedId)) {
      setSelectedId(library.data.entities[0]?.id ?? null);
    }
  }, [library.data, selectedId, creating]);

  async function leaveCurrent(): Promise<boolean> {
    if (!dirty) return true;
    const ok = await confirm({
      title: "Descartar alterações não salvas?",
      body: "O item aberto tem alterações que ainda não foram salvas. Se continuar, elas serão perdidas.",
      confirmLabel: "Descartar e continuar",
      cancelLabel: "Continuar editando",
      tone: "danger",
    });
    if (ok) reset();
    return ok;
  }

  async function select(entityId: string) {
    if (entityId === selectedId && !creating) return;
    if (!(await leaveCurrent())) return;
    setCreating(false);
    setSelectedId(entityId);
  }

  async function startCreating() {
    if (!(await leaveCurrent())) return;
    setCreating(true);
  }

  async function changed(selectId?: string) {
    await library.reload();
    if (selectId) {
      setCreating(false);
      setSelectedId(selectId);
    }
    await onChanged();
  }

  if (library.loading && !library.data) return <p role="status">Carregando biblioteca…</p>;
  if (!library.data) {
    return (
      <Callout tone="error" title="Não foi possível carregar a biblioteca." role="alert">
        <p>{errorMessage(library.error)}</p>
        <Button size="sm" icon={RefreshCw} onClick={() => void library.reload()}>
          Tentar de novo
        </Button>
      </Callout>
    );
  }

  const counts = library.data.counts;
  return (
    <div className="library">
      <div className="aggregate" aria-label="Biblioteca: situação da revisão">
        <div className="aggregate__title">
          <strong>Biblioteca</strong>
          <span className="aggregate__rev mono">{entities.length} itens</span>
        </div>
        <ReviewMeter counts={counts} total={entities.length} itemLabel="itens" />
        <div className="aggregate__actions">
          <Button size="sm" variant="primary" icon={Plus} onClick={() => void startCreating()}>
            Novo item
          </Button>
        </div>
      </div>

      {library.data.suggestions_available && <SuggestionsPanel projectId={projectId} onApplied={(id) => changed(id)} />}

      {entities.length === 0 && !creating ? (
        <EmptyState
          icon={LibraryIcon}
          title="Biblioteca vazia."
          actions={
            <Button variant="primary" icon={Plus} onClick={() => setCreating(true)}>
              Criar o primeiro item
            </Button>
          }
        >
          <p>
            Cadastre os personagens, cenários e objetos da adaptação: a identidade (o que não pode mudar), o estilo, as
            variantes (outro figurino, outra forma) e as imagens de referência. Depois ligue cada item aos blocos em que
            aparece.
          </p>
        </EmptyState>
      ) : (
        <div className="studio-split">
          <EntityList entities={entities} selectedId={creating ? null : selected?.id ?? null} onSelect={(id) => void select(id)} />
          {creating ? (
            <NewEntityPanel
              projectId={projectId}
              mark={mark}
              onCancel={() => {
                reset();
                setCreating(false);
              }}
              onCreated={(id) => changed(id)}
            />
          ) : selected ? (
            <EntityPanel key={selected.id} entity={selected} workspace={workspace} mark={mark} onChanged={changed} />
          ) : (
            <p className="muted">Selecione um item.</p>
          )}
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ lista

function EntityList({ entities, selectedId, onSelect }: { entities: EntityView[]; selectedId: string | null; onSelect: (id: string) => void }) {
  const order = entities.map((e) => e.id);

  function move(event: KeyboardEvent<HTMLDivElement>) {
    const index = order.indexOf(selectedId ?? "");
    let next = index;
    if (event.key === "ArrowDown") next = Math.min(order.length - 1, index + 1);
    else if (event.key === "ArrowUp") next = Math.max(0, index - 1);
    else return;
    event.preventDefault();
    const id = order[next];
    if (id && id !== selectedId) {
      onSelect(id);
      window.requestAnimationFrame(() => document.getElementById(`entity-${id}`)?.focus());
    }
  }

  return (
    <div className="entity-list" role="listbox" aria-label="Itens da biblioteca" onKeyDown={move}>
      {ENTITY_KIND_ORDER.map((kind) => {
        const group = entities.filter((e) => e.kind === kind);
        if (group.length === 0) return null;
        const Icon = KIND_ICONS[kind];
        return (
          <div key={kind} role="group" aria-label={ENTITY_KINDS[kind].plural} className="entity-list__group">
            <p className="entity-list__heading" aria-hidden="true">
              <Icon size={13} strokeWidth={2.25} />
              {ENTITY_KINDS[kind].plural}
            </p>
            {group.map((entity) => {
              const selected = entity.id === selectedId;
              const pending = pendingParts(entity);
              const cover = entity.references.find((r) => r.asset.availability === "available");
              return (
                <div
                  key={entity.id}
                  id={`entity-${entity.id}`}
                  role="option"
                  aria-selected={selected}
                  tabIndex={selected || (!selectedId && entity.id === entities[0]?.id) ? 0 : -1}
                  className={cx("entity-item", `entity-item--${entity.review.state}`, selected && "is-selected")}
                  onClick={() => onSelect(entity.id)}
                  data-testid={`entity-item-${entity.name}`}
                >
                  <div className="entity-item__thumb" aria-hidden="true">
                    {cover ? <img src={urls.asset(cover.asset.id)} alt="" loading="lazy" /> : <Icon size={18} strokeWidth={1.75} />}
                  </div>
                  <div className="entity-item__body">
                    <div className="entity-item__name">{entity.name}</div>
                    <div className="entity-item__meta">
                      <StatusBadge state={entity.review.state} compact />
                      <span>
                        {entity.variants.length} var · {entity.references.length} img · {entity.blocks.length} blocos
                      </span>
                    </div>
                    {pending > 0 && entity.review.state === "approved" && (
                      <div className="entity-item__pending">{pending} parte(s) pedem revisão</div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------------ sugestões do piloto

function SuggestionsPanel({ projectId, onApplied }: { projectId: string; onApplied: (firstId?: string) => Promise<void> }) {
  const suggestions = useResource(() => api.pilotSuggestions(projectId), projectId);
  const notify = useToast();
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [linkBlocks, setLinkBlocks] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const items = (suggestions.data?.items ?? []).filter((s) => !s.already_added);

  function toggle(key: string) {
    setChosen((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  async function apply() {
    setBusy(true);
    setError(null);
    try {
      const result = await api.applySuggestions(projectId, [...chosen], linkBlocks);
      const missing = result.missing_block_labels.length
        ? ` Blocos sugeridos que não existem mais: ${result.missing_block_labels.join(", ")}.`
        : "";
      notify(`${result.created.length} sugestão(ões) acrescentada(s) como rascunho, ${result.links_created} vínculo(s) com blocos.${missing}`);
      setChosen(new Set());
      await suggestions.reload(); // o que entrou na biblioteca sai da lista
      await onApplied(result.created[0]?.id);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  if (items.length === 0) return null;
  return (
    <details className="suggestions">
      <summary>
        <Sparkles aria-hidden="true" size={16} strokeWidth={2} />
        <span>
          <strong>Sugestões do piloto:</strong> {items.length} itens descritos a partir do storyboard e dos frames
        </span>
        <ChevronDown className="suggestions__chevron" aria-hidden="true" size={16} strokeWidth={2} />
      </summary>
      <div className="suggestions__body">
        <p className="muted small">
          São rascunhos para você adaptar: nomes, aparência e blocos podem mudar. Nada é aprovado ao acrescentar.
        </p>
        <ul className="suggestions__list">
          {items.map((item: SuggestionView) => {
            const Icon = KIND_ICONS[item.kind];
            return (
              <li key={item.key}>
                <label className="suggestion">
                  <input type="checkbox" checked={chosen.has(item.key)} onChange={() => toggle(item.key)} />
                  <span className="suggestion__body">
                    <span className="suggestion__name">
                      <Icon aria-hidden="true" size={14} strokeWidth={2} />
                      {item.name} <span className="muted">· {ENTITY_KINDS[item.kind].label}</span>
                    </span>
                    <span className="suggestion__spec">{item.identity_spec}</span>
                    <span className="suggestion__meta">
                      {item.variants.length > 0 && <>Variantes: {item.variants.map((v) => v.name).join(", ")} · </>}
                      Blocos: {item.block_labels.join(", ") || "—"}
                    </span>
                  </span>
                </label>
              </li>
            );
          })}
        </ul>
        {error && (
          <Callout tone="error" role="alert">
            <p>{error}</p>
          </Callout>
        )}
        <div className="button-row">
          <label className="check">
            <input type="checkbox" checked={linkBlocks} onChange={(e) => setLinkBlocks(e.target.checked)} />
            Também ligar aos blocos sugeridos
          </label>
          <Button variant="primary" icon={Plus} disabled={busy || chosen.size === 0} onClick={() => void apply()}>
            Acrescentar {chosen.size || ""} como rascunho
          </Button>
        </div>
      </div>
    </details>
  );
}

// ------------------------------------------------------------------ novo item

function NewEntityPanel({
  projectId,
  mark,
  onCancel,
  onCreated,
}: {
  projectId: string;
  mark: MarkDirty;
  onCancel: () => void;
  onCreated: (id: string) => Promise<void>;
}) {
  const notify = useToast();
  const [kind, setKind] = useState<EntityKind>("character");
  const [name, setName] = useState("");
  const [identity, setIdentity] = useState("");
  const [style, setStyle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useReportDirty(mark, "new-entity", name.trim() !== "" || identity.trim() !== "" || style.trim() !== "");

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("Dê um nome ao item.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api.createEntity(projectId, { kind, name: name.trim(), identity_spec: identity, style_spec: style });
      notify(`${entityLabel(created)} criado em rascunho.`);
      mark("new-entity", false);
      await onCreated(created.id);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="block-panel" aria-label="Novo item da biblioteca">
      <header>
        <p className="eyebrow">Novo item · nasce em rascunho</p>
        <h2 className="block-panel__title">Cadastrar na biblioteca</h2>
      </header>
      <form onSubmit={(event) => void submit(event)} className="entity-form">
        <fieldset className="kind-choice">
          <legend className="field__label">Tipo</legend>
          {ENTITY_KIND_ORDER.map((option) => {
            const Icon = KIND_ICONS[option];
            return (
              <label key={option} className={cx("kind-choice__option", kind === option && "is-checked")}>
                <input type="radio" name="kind" value={option} checked={kind === option} onChange={() => setKind(option)} />
                <Icon aria-hidden="true" size={16} strokeWidth={2} />
                {ENTITY_KINDS[option].label}
              </label>
            );
          })}
        </fieldset>
        <label className="field">
          <span className="field__label">Nome</span>
          <input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} autoFocus />
        </label>
        <label className="field">
          <span className="field__label">
            Identidade <span className="field__hint">— o que define o item e não pode mudar entre os blocos</span>
          </span>
          <textarea value={identity} onChange={(e) => setIdentity(e.target.value)} rows={4} />
        </label>
        <label className="field">
          <span className="field__label">
            Estilo <span className="field__hint">— como deve parecer na adaptação</span>
          </span>
          <textarea value={style} onChange={(e) => setStyle(e.target.value)} rows={3} />
        </label>
        {error && (
          <Callout tone="error" role="alert">
            <p>{error}</p>
          </Callout>
        )}
        <div className="button-row">
          <Button type="submit" variant="primary" icon={Plus} disabled={busy}>
            Criar em rascunho
          </Button>
          <Button variant="ghost" onClick={onCancel}>
            Cancelar
          </Button>
        </div>
      </form>
    </section>
  );
}

// ------------------------------------------------------------------ item

interface EntityPanelProps {
  entity: EntityView;
  workspace: Workspace;
  mark: MarkDirty;
  onChanged: (selectId?: string) => Promise<void>;
}

function EntityPanel({ entity, workspace, mark, onChanged }: EntityPanelProps) {
  const notify = useToast();
  const confirm = useConfirm();
  const [error, setError] = useState<string | null>(null);
  const label = entityLabel(entity);
  const [formDirty, setFormDirty] = useState(false);

  async function remove() {
    const ok = await confirm({
      title: `Remover ${label} da biblioteca?`,
      body: (
        <ul className="dialog__list">
          <li>Sai da biblioteca e do elenco dos blocos; as variantes e imagens dele também saem.</li>
          <li>Prompts que usavam este item ficam com a aprovação desatualizada.</li>
          <li>O histórico guarda todas as revisões.</li>
        </ul>
      ),
      confirmLabel: "Remover item",
      tone: "danger",
    });
    if (!ok) return;
    setError(null);
    try {
      await api.deleteEntity(entity.id, entity.revision);
      notify(`${label} removido.`, "info");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  const blockers = entity.identity_spec.trim() ? [] : ["Descreva a identidade do item e salve."];
  return (
    <section className="block-panel entity-panel" aria-label={label}>
      <header className="block-panel__header">
        <div className="block-panel__heading">
          <p className="eyebrow">
            {ENTITY_KINDS[entity.kind].label} · {entity.origin === "pilot_suggestion" ? "sugestão do piloto, adaptável" : "criado no estúdio"}
          </p>
          <h2 className="block-panel__title">
            {entity.name} <span className="block-panel__rev mono">revisão {entity.revision}</span>
          </h2>
        </div>
      </header>

      <ReviewCard
        subjectType="library_entity"
        subjectId={entity.id}
        revision={entity.revision}
        review={entity.review}
        label={label}
        dirty={formDirty}
        blockers={blockers}
        onDecided={() => onChanged()}
      />
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}

      <EntityForm entity={entity} mark={mark} onDirty={setFormDirty} onSaved={() => onChanged()} />
      <VariantsSection entity={entity} mark={mark} onChanged={() => onChanged()} />
      <ReferencesSection entity={entity} projectId={workspace.project.id} onChanged={() => onChanged()} />
      <BlocksSection entity={entity} workspace={workspace} mark={mark} onChanged={() => onChanged()} />

      <RevisionHistory
        title="Histórico deste item"
        revision={entity.revision}
        load={() => api.entityRevisions(entity.id)}
        changeLabels={LIBRARY_CHANGE_KINDS}
      />
      <div className="danger-zone">
        <Button variant="ghost" icon={Trash2} onClick={() => void remove()}>
          Remover da biblioteca…
        </Button>
      </div>
    </section>
  );
}

interface EntityDraft {
  kind: EntityKind;
  name: string;
  identity_spec: string;
  style_spec: string;
  notes: string;
}

function entityDraft(entity: EntityView): EntityDraft {
  return {
    kind: entity.kind,
    name: entity.name,
    identity_spec: entity.identity_spec,
    style_spec: entity.style_spec,
    notes: entity.notes,
  };
}

function EntityForm({
  entity,
  mark,
  onDirty,
  onSaved,
}: {
  entity: EntityView;
  mark: MarkDirty;
  onDirty: (dirty: boolean) => void;
  onSaved: () => Promise<void>;
}) {
  const notify = useToast();
  const [draft, setDraft] = useState<EntityDraft>(() => entityDraft(entity));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<string | null>(null);

  useEffect(() => {
    setDraft(entityDraft(entity));
    setError(null);
    setConflict(null);
  }, [entity.id, entity.revision]);

  const original = entityDraft(entity);
  const patch: EntityPatch = {};
  for (const key of Object.keys(original) as (keyof EntityDraft)[]) {
    const value = key === "name" ? draft.name.trim() : draft[key];
    if (key === "kind" ? value !== original.kind : String(value).trim() !== String(original[key]).trim()) {
      (patch as Record<string, string>)[key] = String(value);
    }
  }
  const dirty = Object.keys(patch).length > 0;
  const nameMissing = draft.name.trim() === "";
  useReportDirty(mark, `entity-${entity.id}`, dirty);
  useEffect(() => onDirty(dirty), [dirty, onDirty]);
  const touchesPrompts = patch.identity_spec !== undefined || patch.style_spec !== undefined || patch.name !== undefined || patch.kind !== undefined;

  async function save(event?: FormEvent) {
    event?.preventDefault();
    if (!dirty || nameMissing) return;
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updateEntity(entity.id, entity.revision, patch);
      notify(`${entityLabel(saved)} salvo na revisão ${saved.revision}.`);
      await onSaved();
    } catch (failure) {
      if (failure instanceof ApiError && failure.isConflict) setConflict(failure.message);
      else setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const set = (key: keyof EntityDraft) => (value: string) => setDraft((current) => ({ ...current, [key]: value }));
  return (
    <form
      className="block-form"
      onSubmit={(event) => void save(event)}
      onKeyDown={(event) => {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
          event.preventDefault();
          void save();
        }
      }}
      aria-label="Editar item"
    >
      <Section icon={User} title="Identidade e estilo" hint="O que entra nos prompts de todos os blocos em que o item aparece.">
        <div className="field-row">
          <label className="field">
            <span className="field__label">Nome</span>
            <input value={draft.name} onChange={(e) => set("name")(e.target.value)} maxLength={120} aria-invalid={nameMissing} />
          </label>
          <label className="field field--narrow">
            <span className="field__label">Tipo</span>
            <select value={draft.kind} onChange={(e) => set("kind")(e.target.value)}>
              {ENTITY_KIND_ORDER.map((kind) => (
                <option key={kind} value={kind}>
                  {ENTITY_KINDS[kind].label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label className="field">
          <span className="field__label">
            Identidade <span className="field__hint">— forma, cores, traços que não podem mudar</span>
          </span>
          <textarea value={draft.identity_spec} onChange={(e) => set("identity_spec")(e.target.value)} rows={4} />
        </label>
        <label className="field">
          <span className="field__label">
            Estilo <span className="field__hint">— como deve parecer na adaptação</span>
          </span>
          <textarea value={draft.style_spec} onChange={(e) => set("style_spec")(e.target.value)} rows={3} />
        </label>
        <label className="field">
          <span className="field__label">
            Notas e incertezas <span className="field__hint">— não entram no prompt</span>
          </span>
          <textarea value={draft.notes} onChange={(e) => set("notes")(e.target.value)} rows={2} />
        </label>
      </Section>
      {conflict && (
        <Callout tone="error" title="Conflito de revisão." role="alert">
          <p>{conflict}</p>
          <Button size="sm" onClick={() => void onSaved()}>
            Recarregar o item (descarta o que não foi salvo)
          </Button>
        </Callout>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      <SaveBar
        dirty={dirty}
        busy={busy}
        invalid={nameMissing}
        errors={nameMissing ? ["O nome não pode ficar vazio."] : []}
        warning={touchesPrompts ? "Ao salvar, prompts que usam este item e já estavam aprovados ficam com a aprovação desatualizada." : undefined}
        onDiscard={() => setDraft(entityDraft(entity))}
      />
    </form>
  );
}

function SaveBar({
  dirty,
  busy,
  invalid = false,
  errors = [],
  warning,
  onDiscard,
  label = "Salvar",
}: {
  dirty: boolean;
  busy: boolean;
  invalid?: boolean;
  errors?: string[];
  warning?: string;
  onDiscard: () => void;
  label?: string;
}) {
  return (
    <div className={cx("savebar", dirty && "savebar--dirty")}>
      <span className="savebar__status" aria-live="polite">
        {dirty ? (
          <>
            <span className="savebar__dot" aria-hidden="true" />
            Alterações não salvas
          </>
        ) : (
          "Tudo salvo."
        )}
      </span>
      <div className="savebar__actions">
        <Button variant="ghost" disabled={busy || !dirty} onClick={onDiscard}>
          Descartar
        </Button>
        <Button type="submit" variant="primary" icon={Save} disabled={busy || !dirty || invalid}>
          {label} <Kbd>Ctrl+S</Kbd>
        </Button>
      </div>
      {dirty && warning && <p className="savebar__warning">{warning}</p>}
      {errors.length > 0 && (
        <ul className="savebar__errors">
          {errors.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ variantes

function VariantsSection({ entity, mark, onChanged }: { entity: EntityView; mark: MarkDirty; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const [name, setName] = useState("");
  const [spec, setSpec] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useReportDirty(mark, `new-variant-${entity.id}`, name.trim() !== "" || spec.trim() !== "");

  async function add(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("Dê um nome à variante (ex.: smoking, depois da transformação).");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api.addVariant(entity.id, { name: name.trim(), variant_spec: spec });
      notify(`Variante “${created.name}” criada em rascunho.`);
      setName("");
      setSpec("");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section
      icon={Layers}
      title={`Variantes (${entity.variants.length})`}
      hint="O mesmo item com outra aparência (figurino, forma, idade). A identidade continua valendo; a variante diz o que muda."
    >
      {entity.variants.length > 0 && (
        <ul className="variant-list">
          {entity.variants.map((variant) => (
            <VariantRow key={variant.id} entity={entity} variant={variant} mark={mark} onChanged={onChanged} />
          ))}
        </ul>
      )}
      <form className="variant-new" onSubmit={(event) => void add(event)} aria-label="Nova variante">
        <div className="field-row">
          <label className="field">
            <span className="field__label">Nova variante</span>
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} placeholder="ex.: de smoking" />
          </label>
          <label className="field field--grow">
            <span className="field__label">O que muda</span>
            <input value={spec} onChange={(e) => setSpec(e.target.value)} placeholder="ex.: smoking preto, gravata-borboleta" />
          </label>
          <Button type="submit" icon={Plus} disabled={busy} className="field-row__button">
            Acrescentar
          </Button>
        </div>
        {error && <p className="field-error">{error}</p>}
      </form>
    </Section>
  );
}

function VariantRow({ entity, variant, mark, onChanged }: { entity: EntityView; variant: VariantView; mark: MarkDirty; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const confirm = useConfirm();
  const [draft, setDraft] = useState({ name: variant.name, variant_spec: variant.variant_spec, notes: variant.notes });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDraft({ name: variant.name, variant_spec: variant.variant_spec, notes: variant.notes });
    setError(null);
  }, [variant.id, variant.revision]);

  const patch: Record<string, string> = {};
  if (draft.name.trim() !== variant.name) patch.name = draft.name.trim();
  if (draft.variant_spec.trim() !== variant.variant_spec.trim()) patch.variant_spec = draft.variant_spec;
  if (draft.notes.trim() !== variant.notes.trim()) patch.notes = draft.notes;
  const dirty = Object.keys(patch).length > 0;
  useReportDirty(mark, `variant-${variant.id}`, dirty);
  const label = `Variante “${variant.name}”`;
  const usedIn = entity.blocks.filter((b) => b.variant_id === variant.id).map((b) => pad(b.position));

  async function save(event?: FormEvent) {
    event?.preventDefault();
    if (!dirty || !draft.name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updateVariant(variant.id, variant.revision, patch);
      notify(`Variante “${saved.name}” salva na revisão ${saved.revision}.`);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    const ok = await confirm({
      title: `Remover a ${label.toLowerCase()}?`,
      body: "Imagens ligadas a ela e vínculos com blocos deixam de usá-la. Prompts que dependiam dela ficam com a aprovação desatualizada.",
      confirmLabel: "Remover variante",
      tone: "danger",
    });
    if (!ok) return;
    try {
      await api.deleteVariant(variant.id, variant.revision);
      notify(`${label} removida.`, "info");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  return (
    <li className={cx("variant", `variant--${variant.review.state}`)}>
      <details open={dirty || undefined}>
        <summary className="variant__summary">
          <span className="variant__name">{variant.name}</span>
          <span className="mono muted small">rev {variant.revision}</span>
          <StatusBadge state={variant.review.state} feminine />
          {usedIn.length > 0 && <span className="muted small">blocos {usedIn.join(", ")}</span>}
          <ChevronDown className="variant__chevron" aria-hidden="true" size={14} strokeWidth={2} />
        </summary>
        <form className="variant__form" onSubmit={(event) => void save(event)} aria-label={`Editar ${label.toLowerCase()}`}>
          <label className="field">
            <span className="field__label">Nome</span>
            <input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} maxLength={120} />
          </label>
          <label className="field">
            <span className="field__label">O que muda em relação à identidade</span>
            <textarea value={draft.variant_spec} onChange={(e) => setDraft({ ...draft, variant_spec: e.target.value })} rows={3} />
          </label>
          <label className="field">
            <span className="field__label">Notas</span>
            <textarea value={draft.notes} onChange={(e) => setDraft({ ...draft, notes: e.target.value })} rows={2} />
          </label>
          <div className="button-row">
            <Button type="submit" size="sm" variant="primary" icon={Save} disabled={busy || !dirty || !draft.name.trim()}>
              Salvar variante
            </Button>
            <Button size="sm" variant="ghost" disabled={!dirty} onClick={() => setDraft({ name: variant.name, variant_spec: variant.variant_spec, notes: variant.notes })}>
              Descartar
            </Button>
            <Button size="sm" variant="ghost" icon={Trash2} onClick={() => void remove()} className="button-row__end">
              Remover
            </Button>
          </div>
          {error && <p className="field-error">{error}</p>}
        </form>
        <ReviewCard
          compact
          subjectType="library_variant"
          subjectId={variant.id}
          revision={variant.revision}
          review={variant.review}
          label={label}
          feminine
          title="Revisão da variante"
          dirty={dirty}
          blockers={variant.variant_spec.trim() ? [] : ["Descreva o que muda nesta variante e salve."]}
          onDecided={onChanged}
        />
      </details>
    </li>
  );
}

// ------------------------------------------------------------------ imagens da adaptação

function ReferencesSection({ entity, projectId, onChanged }: { entity: EntityView; projectId: string; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const input = useRef<HTMLInputElement>(null);
  const inputId = useId();
  const [variantId, setVariantId] = useState("");
  const [caption, setCaption] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(files: FileList | null) {
    const list = [...(files ?? [])];
    if (list.length === 0) return;
    setBusy(true);
    setError(null);
    const problems: string[] = [];
    let attached = 0;
    for (const file of list) {
      const problem = checkImage(file);
      if (problem) {
        problems.push(problem);
        continue;
      }
      try {
        const result = await api.uploadImage(projectId, file, file.name);
        await api.attachReference(entity.id, { asset_id: result.asset.id, variant_id: variantId || null, caption });
        attached += 1;
      } catch (failure) {
        problems.push(`${file.name}: ${errorMessage(failure)}`);
      }
    }
    if (input.current) input.current.value = "";
    setBusy(false);
    if (problems.length) setError(problems.join(" "));
    if (attached > 0) {
      notify(`${attached} imagem(ns) ligada(s) a ${entity.name} em rascunho.`);
      setCaption("");
      await onChanged();
    }
  }

  return (
    <Section
      icon={ImagePlus}
      title={`Imagens da adaptação (${entity.references.length})`}
      hint="Imagens que você carrega para guiar a adaptação (PNG, JPEG ou WebP, até 25 MB). Não são frames do vídeo original: esses continuam no storyboard, só como observação."
    >
      {entity.references.length > 0 && (
        <ul className="reference-grid">
          {entity.references.map((reference) => (
            <ReferenceCard key={reference.id} entity={entity} reference={reference} projectId={projectId} onChanged={onChanged} />
          ))}
        </ul>
      )}
      <div className="reference-upload">
        <div className="field-row">
          <label className="field">
            <span className="field__label">Vale para</span>
            <select value={variantId} onChange={(e) => setVariantId(e.target.value)}>
              <option value="">O item todo</option>
              {entity.variants.map((variant) => (
                <option key={variant.id} value={variant.id}>
                  Variante “{variant.name}”
                </option>
              ))}
            </select>
          </label>
          <label className="field field--grow">
            <span className="field__label">Legenda (opcional)</span>
            <input value={caption} onChange={(e) => setCaption(e.target.value)} maxLength={500} placeholder="ex.: frente, luz suave" />
          </label>
        </div>
        <input
          ref={input}
          id={inputId}
          type="file"
          accept={IMAGE_TYPES.join(",")}
          multiple
          className="sr-only"
          onChange={(event) => void upload(event.target.files)}
          disabled={busy}
        />
        <label htmlFor={inputId} className={cx("btn", "btn--secondary", busy && "is-disabled")} aria-disabled={busy}>
          <ImagePlus aria-hidden="true" size={16} strokeWidth={2} />
          <span>{busy ? "Enviando…" : "Escolher imagens…"}</span>
        </label>
        {error && (
          <Callout tone="error" role="alert" className="callout--compact">
            <p>{error}</p>
          </Callout>
        )}
      </div>
    </Section>
  );
}

function ReferenceCard({
  entity,
  reference,
  projectId,
  onChanged,
}: {
  entity: EntityView;
  reference: ReferenceView;
  projectId: string;
  onChanged: () => Promise<void>;
}) {
  const notify = useToast();
  const confirm = useConfirm();
  const replaceId = useId();
  const [caption, setCaption] = useState(reference.caption);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setCaption(reference.caption), [reference.id, reference.revision, reference.caption]);

  const variant = entity.variants.find((v) => v.id === reference.variant_id);
  const label = `Imagem ${reference.asset.original_name ? `“${reference.asset.original_name}”` : "de referência"}`;
  const captionDirty = caption.trim() !== reference.caption.trim();

  async function update(patch: { caption?: string; variant_id?: string | null; asset_id?: string }, done: string) {
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updateReference(reference.id, reference.revision, patch);
      notify(`${done} (revisão ${saved.revision}).`);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function replace(files: FileList | null) {
    const file = files?.[0];
    if (!file) return;
    const problem = checkImage(file);
    if (problem) {
      setError(problem);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await api.uploadImage(projectId, file, file.name);
      setBusy(false);
      await update({ asset_id: result.asset.id }, "Imagem trocada");
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }

  async function detach() {
    const ok = await confirm({
      title: "Desligar esta imagem do item?",
      body: "A imagem deixa de valer para o item; prompts que a usavam ficam com a aprovação desatualizada. O histórico guarda a revisão.",
      confirmLabel: "Desligar imagem",
      tone: "danger",
    });
    if (!ok) return;
    try {
      await api.detachReference(reference.id, reference.revision);
      notify("Imagem desligada.", "info");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  const available = reference.asset.availability === "available";
  return (
    <li className={cx("reference", `reference--${reference.review.state}`)}>
      <div className="reference__image">
        {available ? (
          <img src={urls.asset(reference.asset.id)} alt={reference.caption || `Referência de ${entity.name}`} loading="lazy" />
        ) : (
          <span className="frames__missing">arquivo ausente</span>
        )}
        <span className="reference__tag">adaptação</span>
      </div>
      <div className="reference__body">
        <div className="reference__head">
          <StatusBadge state={reference.review.state} feminine compact />
          <span className="mono small">rev {reference.revision}</span>
          <span className="small muted">
            {reference.asset.width && reference.asset.height ? `${reference.asset.width}×${reference.asset.height}` : reference.asset.mime_type}
          </span>
        </div>
        <label className="field field--compact">
          <span className="sr-only">Vale para</span>
          <select
            value={reference.variant_id ?? ""}
            disabled={busy}
            onChange={(e) => void update({ variant_id: e.target.value || null }, e.target.value ? "Imagem passou para a variante" : "Imagem passou a valer para o item todo")}
          >
            <option value="">O item todo</option>
            {entity.variants.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name}
              </option>
            ))}
          </select>
        </label>
        <form
          className="reference__caption"
          onSubmit={(event) => {
            event.preventDefault();
            if (captionDirty) void update({ caption }, "Legenda salva");
          }}
        >
          <label className="field field--compact">
            <span className="sr-only">Legenda</span>
            <input value={caption} onChange={(e) => setCaption(e.target.value)} placeholder="Legenda" maxLength={500} />
          </label>
          {captionDirty && (
            <Button type="submit" size="sm" icon={Save} disabled={busy}>
              Salvar
            </Button>
          )}
        </form>
        {variant && <p className="small muted">Variante “{variant.name}”</p>}
        <div className="reference__actions">
          <input id={replaceId} type="file" accept={IMAGE_TYPES.join(",")} className="sr-only" onChange={(e) => void replace(e.target.files)} />
          <label htmlFor={replaceId} className="link-button">
            Trocar imagem
          </label>
          <button type="button" className="link-button link-button--danger" onClick={() => void detach()}>
            Desligar
          </button>
        </div>
        {error && <p className="field-error">{error}</p>}
        <ReviewCard
          compact
          subjectType="library_reference"
          subjectId={reference.id}
          revision={reference.revision}
          review={reference.review}
          label={label}
          feminine
          title="Revisão"
          dirty={captionDirty}
          blockers={available ? [] : ["O arquivo da imagem não está disponível."]}
          onDecided={onChanged}
        />
      </div>
    </li>
  );
}

// ------------------------------------------------------------------ blocos em que aparece

function BlocksSection({ entity, workspace, mark, onChanged }: { entity: EntityView; workspace: Workspace; mark: MarkDirty; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const initial = useMemo(() => new Map(entity.blocks.map((b) => [b.block_id, b.variant_id ?? ""])), [entity.blocks]);
  const [links, setLinks] = useState<Map<string, string>>(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setLinks(new Map(initial)), [initial]);

  const dirty = links.size !== initial.size || [...links].some(([id, variant]) => initial.get(id) !== variant);
  useReportDirty(mark, `blocks-${entity.id}`, dirty);

  function toggle(blockId: string) {
    setLinks((current) => {
      const next = new Map(current);
      if (next.has(blockId)) next.delete(blockId);
      else next.set(blockId, "");
      return next;
    });
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const ordered = workspace.blocks.filter((b) => links.has(b.id));
      await api.setEntityBlocks(
        entity.id,
        ordered.map((b) => ({ block_id: b.id, variant_id: links.get(b.id) || null })),
      );
      notify(`${entity.name}: aparece em ${ordered.length} bloco(s).`);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section
      icon={Link2}
      title={`Blocos em que aparece (${initial.size})`}
      hint="Ligar ou desligar não muda a revisão dos blocos do storyboard. Prompts aprovados desses blocos ficam desatualizados quando o elenco muda."
    >
      <ul className="block-links">
        {workspace.blocks.map((block) => {
          const linked = links.has(block.id);
          return (
            <li key={block.id} className={cx("block-link", linked && "is-linked")}>
              <label className="block-link__check">
                <input type="checkbox" checked={linked} onChange={() => toggle(block.id)} />
                <span className="mono">{pad(block.position)}</span>
                <span className="block-link__title">{block.title}</span>
                <span className="mono muted small">{formatRange(block.source_start_us, block.source_end_us)}</span>
              </label>
              {linked && entity.variants.length > 0 && (
                <select
                  aria-label={`Variante no bloco ${pad(block.position)}`}
                  value={links.get(block.id) ?? ""}
                  onChange={(e) => setLinks((current) => new Map(current).set(block.id, e.target.value))}
                >
                  <option value="">Sem variante (identidade base)</option>
                  {entity.variants.map((variant) => (
                    <option key={variant.id} value={variant.id}>
                      {variant.name}
                    </option>
                  ))}
                </select>
              )}
            </li>
          );
        })}
      </ul>
      {error && <p className="field-error">{error}</p>}
      <div className="button-row">
        <Button variant="primary" icon={Save} disabled={busy || !dirty} onClick={() => void save()}>
          Salvar blocos
        </Button>
        <Button variant="ghost" disabled={!dirty} onClick={() => setLinks(new Map(initial))}>
          Descartar
        </Button>
      </div>
    </Section>
  );
}
