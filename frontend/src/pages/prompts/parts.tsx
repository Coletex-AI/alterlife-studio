// Peças da página de Prompts (etapa 2): elenco da cena, guias visuais, texto final, versões usadas, histórico e
// propostas de agente. Cada revisão guarda as versões exatas da cena, do elenco e das imagens que usou; quando algo
// muda, a aprovação fica desatualizada e o usuário decide como atualizar. Propostas entram campo a campo.
import {
  Box,
  ChevronDown,
  Clipboard,
  FileInput,
  History as HistoryIcon,
  Images,
  MapPin,
  Plus,
  Save,
  Sparkles,
  Trash2,
  TriangleAlert,
  User,
  Users,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type {
  BlockPromptEntry,
  BlockView,
  CastLink,
  CastMember,
  CastVersionRef,
  EntityKind,
  EntityView,
  PromptField,
  PromptFields,
  PromptFieldsPatch,
  PromptRevisionEntry,
  PromptView,
  ProposalView,
} from "../../api/types";
import { useToast } from "../../components/feedback";
import { StatusBadge } from "../../components/ReviewStatus";
import { Button, Callout, cx, IconButton, Section } from "../../components/ui";
import { useReportDirty, type MarkDirty } from "../../lib/dirty";
import { ENTITY_KINDS, PROMPT_CHANGE_KINDS, PROMPT_FIELD_LABELS, PROMPT_FIELDS } from "../../lib/labels";
import { formatDateTime, formatSeconds, formatSecondsInput, parseTimeToUs } from "../../lib/time";

const pad = (n: number) => String(n).padStart(2, "0");
const KIND_ICONS: Record<EntityKind, LucideIcon> = { character: User, setting: MapPin, prop: Box };
const MAX_PROPOSAL_BYTES = 2 * 1024 * 1024;

export function castVersions(cast: CastMember[]): CastVersionRef[] {
  return cast.map((m) => ({
    entity_id: m.entity_id,
    entity_revision: m.entity_revision,
    variant_id: m.variant_id ?? null,
    variant_revision: m.variant_revision ?? null,
  }));
}

export function fieldValue(fields: Partial<PromptFields>, field: PromptField): string {
  const value = fields[field];
  if (value === undefined) return "";
  if (field === "planned_duration_us") return `${formatSeconds(value as number)} s`;
  return String(value);
}

// ------------------------------------------------------------------ importar proposta

export function ProposalImport({ projectId, onImported }: { projectId: string; onImported: () => Promise<void> }) {
  const notify = useToast();
  const inputId = useId();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ message: string; errors: string[] } | null>(null);

  async function load(files: FileList | null) {
    const file = files?.[0];
    if (input.current) input.current.value = "";
    if (!file) return;
    if (file.size > MAX_PROPOSAL_BYTES) {
      setProblem({ message: `“${file.name}” tem mais de 2 MB: não parece uma proposta.`, errors: [] });
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      const result = await api.importProposal(projectId, file, file.name);
      const who = result.agent ? ` de ${result.agent}` : "";
      notify(
        result.created
          ? `Proposta${who} importada: ${result.proposals.length} prompt(s) com sugestões pendentes. Nada foi aplicado.`
          : "Este arquivo já tinha sido importado; nada mudou.",
        result.created ? "success" : "info",
      );
      await onImported();
    } catch (failure) {
      const errors = failure instanceof ApiError && Array.isArray(failure.details.errors) ? failure.details.errors.map(String) : [];
      setProblem({ message: errorMessage(failure), errors });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <input ref={input} id={inputId} type="file" accept="application/json,.json" className="sr-only" onChange={(e) => void load(e.target.files)} disabled={busy} />
      <label htmlFor={inputId} className={cx("btn", "btn--secondary", "btn--sm", busy && "is-disabled")}>
        <FileInput aria-hidden="true" size={14} strokeWidth={2} />
        <span>{busy ? "Importando…" : "Importar proposta…"}</span>
      </label>
      {problem && (
        <Callout tone="error" title="Proposta recusada: nada foi gravado." role="alert" className="aggregate__full">
          <p>{problem.message}</p>
          {problem.errors.length > 0 && (
            <ul>
              {problem.errors.slice(0, 12).map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          )}
          <Button size="sm" variant="ghost" icon={X} onClick={() => setProblem(null)}>
            Fechar
          </Button>
        </Callout>
      )}
    </>
  );
}

// ------------------------------------------------------------------ elenco do bloco

export function CastEditor({
  entry,
  entities,
  mark,
  hasPrompt,
  onChanged,
}: {
  entry: BlockPromptEntry;
  entities: EntityView[];
  mark: MarkDirty;
  hasPrompt: boolean;
  onChanged: () => Promise<void>;
}) {
  const notify = useToast();
  const initial = useMemo<CastLink[]>(() => entry.cast.map((m) => ({ entity_id: m.entity_id, variant_id: m.variant_id ?? null })), [entry.cast]);
  const [editing, setEditing] = useState(false);
  const [links, setLinks] = useState<CastLink[]>(initial);
  const [adding, setAdding] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setLinks(initial), [initial]);

  const dirty = editing && JSON.stringify(links) !== JSON.stringify(initial);
  useReportDirty(mark, `cast-${entry.block_id}`, dirty);
  const byId = new Map(entities.map((e) => [e.id, e]));
  const available = entities.filter((e) => !links.some((l) => l.entity_id === e.id));

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api.setBlockCast(entry.block_id, links);
      notify(`Quem aparece na cena ${pad(entry.position)}: ${links.length} item(ns) salvo(s).`);
      setEditing(false);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section
      icon={Users}
      title={`Quem aparece nesta cena (${entry.cast.length})`}
      hint="Personagens, cenários e objetos da biblioteca ligados a esta cena, nas versões atuais. Mudar quem aparece não muda a revisão da cena no Estúdio."
      actions={
        !editing && (
          <Button size="sm" variant="ghost" onClick={() => setEditing(true)} disabled={entities.length === 0} title={entities.length === 0 ? "A biblioteca está vazia." : undefined}>
            Editar quem aparece
          </Button>
        )
      }
    >
      {!editing ? (
        entry.cast.length === 0 ? (
          <p className="muted small">{entities.length === 0 ? "A biblioteca está vazia: cadastre itens na página Biblioteca." : "Ninguém ligado a esta cena ainda."}</p>
        ) : (
          <ul className="cast-list">
            {entry.cast.map((member) => {
              const Icon = KIND_ICONS[member.kind];
              return (
                <li key={member.entity_id} className="cast-member">
                  <Icon aria-hidden="true" size={15} strokeWidth={2} />
                  <span className="cast-member__name">
                    {member.name}
                    {member.variant_name && <span className="muted"> · {member.variant_name}</span>}
                  </span>
                  <span className="mono small muted">
                    rev {member.entity_revision}
                    {member.variant_revision ? `/${member.variant_revision}` : ""}
                  </span>
                  <StatusBadge state={member.entity_state} compact />
                  {member.variant_state && member.variant_state !== member.entity_state && <StatusBadge state={member.variant_state} feminine compact />}
                  <span className="small muted">{member.references.length} img</span>
                </li>
              );
            })}
          </ul>
        )
      ) : (
        <div className="cast-edit">
          <ul className="cast-list">
            {links.map((link, index) => {
              const entity = byId.get(link.entity_id);
              if (!entity) return null;
              const Icon = KIND_ICONS[entity.kind];
              return (
                <li key={link.entity_id} className="cast-member cast-member--edit">
                  <Icon aria-hidden="true" size={15} strokeWidth={2} />
                  <span className="cast-member__name">{entity.name}</span>
                  {entity.variants.length > 0 && (
                    <select
                      aria-label={`Variante de ${entity.name}`}
                      value={link.variant_id ?? ""}
                      onChange={(e) =>
                        setLinks((current) => current.map((l, i) => (i === index ? { ...l, variant_id: e.target.value || null } : l)))
                      }
                    >
                      <option value="">Sem variante</option>
                      {entity.variants.map((variant) => (
                        <option key={variant.id} value={variant.id}>
                          {variant.name}
                        </option>
                      ))}
                    </select>
                  )}
                  <IconButton icon={Trash2} label={`Tirar ${entity.name} desta cena`} onClick={() => setLinks((current) => current.filter((_, i) => i !== index))} />
                </li>
              );
            })}
          </ul>
          {available.length > 0 && (
            <div className="field-row">
              <label className="field">
                <span className="field__label">Acrescentar a esta cena</span>
                <select value={adding} onChange={(e) => setAdding(e.target.value)}>
                  <option value="">Escolha um item…</option>
                  {available.map((entity) => (
                    <option key={entity.id} value={entity.id}>
                      {ENTITY_KINDS[entity.kind].label}: {entity.name}
                    </option>
                  ))}
                </select>
              </label>
              <Button
                icon={Plus}
                className="field-row__button"
                disabled={!adding}
                onClick={() => {
                  setLinks((current) => [...current, { entity_id: adding, variant_id: null }]);
                  setAdding("");
                }}
              >
                Acrescentar
              </Button>
            </div>
          )}
          {hasPrompt && dirty && (
            <p className="savebar__warning">Se o prompt desta cena estiver aprovado, a aprovação fica desatualizada ao salvar.</p>
          )}
          {error && <p className="field-error">{error}</p>}
          <div className="button-row">
            <Button variant="primary" icon={Save} disabled={busy || !dirty} onClick={() => void save()}>
              Salvar quem aparece
            </Button>
            <Button
              variant="ghost"
              onClick={() => {
                setLinks(initial);
                setEditing(false);
              }}
            >
              Cancelar
            </Button>
          </div>
        </div>
      )}
    </Section>
  );
}

// ------------------------------------------------------------------ guias visuais

export function VisualGuides({ block, entry, prompt }: { block: BlockView; entry: BlockPromptEntry; prompt: PromptView | null }) {
  const frameId = prompt?.dependencies.composition_frame_id ?? block.frame_asset_ids[0] ?? null;
  const references = entry.cast.flatMap((member) => member.references.map((ref) => ({ member, ref })));
  const titleId = useId();
  return (
    <Section
      icon={Images}
      title="Guias visuais"
      labelledBy={titleId}
      hint="O frame do vídeo original é observação: serve só de guia de enquadramento. As imagens da sua adaptação são as que você carregou na Biblioteca."
    >
      <div className="guides">
        <figure className="guide-frame">
          {frameId ? <img src={urls.asset(frameId)} alt={`Frame do vídeo original na cena ${pad(entry.position)}`} loading="lazy" /> : <span className="frames__missing">sem frame</span>}
          <figcaption>
            <span className="guide-tag guide-tag--original">vídeo original</span> enquadramento
          </figcaption>
        </figure>
        {references.length === 0 ? (
          <p className="muted small guides__empty">Nenhuma imagem da adaptação para quem aparece nesta cena.</p>
        ) : (
          references.map(({ member, ref }) => (
            <figure key={ref.id} className={cx("guide-ref", ref.state !== "approved" && "is-pending")}>
              <img src={urls.asset(ref.asset_id)} alt={ref.caption || `Referência de ${member.name}`} loading="lazy" />
              <figcaption>
                <span className="guide-tag">adaptação</span> {member.name}
                {ref.caption ? ` · ${ref.caption}` : ""} <StatusBadge state={ref.state} feminine compact />
              </figcaption>
            </figure>
          ))
        )}
      </div>
    </Section>
  );
}

// ------------------------------------------------------------------ campos do prompt

export type FieldsDraft = Record<PromptField, string>;

export function draftFrom(fields: PromptFields): FieldsDraft {
  return {
    identity: fields.identity,
    style: fields.style,
    composition: fields.composition,
    action: fields.action,
    still: fields.still ?? "",
    camera: fields.camera,
    dialogue: fields.dialogue ?? "",
    continuity: fields.continuity,
    negatives: fields.negatives,
    planned_duration_us: formatSecondsInput(fields.planned_duration_us),
  };
}

export function buildPatch(fields: PromptFields, draft: FieldsDraft): { patch: PromptFieldsPatch; errors: string[] } {
  const patch: PromptFieldsPatch = {};
  const errors: string[] = [];
  for (const { id } of PROMPT_FIELDS) {
    if (id === "planned_duration_us") {
      const us = parseTimeToUs(draft.planned_duration_us);
      if (us === null || us < 100_000 || us > 600_000_000) errors.push("Duração planejada: use segundos entre 0,1 e 600.");
      else if (us !== fields.planned_duration_us) patch.planned_duration_us = us;
    } else if (draft[id].trim() !== (fields[id] ?? "").trim()) {
      patch[id] = draft[id];
    }
  }
  return { patch, errors };
}

export function PromptText({ prompt }: { prompt: PromptView }) {
  const notify = useToast();
  async function copy() {
    try {
      await navigator.clipboard.writeText(prompt.text);
      notify("Texto do prompt copiado.");
    } catch {
      notify("Não foi possível copiar automaticamente: selecione o texto e copie.", "info");
    }
  }
  async function copyImage() {
    try {
      await navigator.clipboard.writeText(prompt.image_text ?? "");
      notify("Texto para imagem copiado.");
    } catch {
      notify("Não foi possível copiar automaticamente: selecione o texto e copie.", "info");
    }
  }
  return (
    <>
      <Section
        icon={Clipboard}
        title="Texto final para vídeo"
        hint={`Montado a partir dos campos salvos (revisão ${prompt.revision}), com as falas (pt-BR). Para usar fora do estúdio.`}
        actions={
          <Button size="sm" variant="ghost" icon={Clipboard} onClick={() => void copy()}>
            Copiar
          </Button>
        }
      >
        <pre className="prompt-text" data-testid="prompt-text">
          {prompt.text}
        </pre>
      </Section>
      {prompt.image_text && (
        <Section
          icon={Clipboard}
          title="Texto final para imagem"
          hint="Sem câmera nem falas; o quadro inicial (ou a ação) descreve a imagem parada."
          actions={
            <Button size="sm" variant="ghost" icon={Clipboard} onClick={() => void copyImage()}>
              Copiar
            </Button>
          }
        >
          <pre className="prompt-text" data-testid="prompt-image-text">
            {prompt.image_text}
          </pre>
        </Section>
      )}
    </>
  );
}

export function DependencyList({ prompt }: { prompt: PromptView }) {
  const deps = prompt.dependencies;
  return (
    <details className="history">
      <summary className="history__summary">
        <span>Versões usadas nesta revisão</span>
        <ChevronDown className="history__chevron" aria-hidden="true" size={14} strokeWidth={2} />
      </summary>
      <ul className="deps">
        <li>
          Bloco {pad(deps.block_position)} “{deps.block_title}” · <span className="mono">rev {deps.block_revision}</span>
        </li>
        {deps.cast.map((cast) => (
          <li key={cast.entity_id}>
            {ENTITY_KINDS[cast.entity_kind].label} “{cast.entity_name}” · <span className="mono">rev {cast.entity_revision}</span>
            {cast.variant_name && (
              <>
                {" "}
                · variante “{cast.variant_name}” <span className="mono">rev {cast.variant_revision}</span>
              </>
            )}
            {cast.references.length > 0 && (
              <ul>
                {cast.references.map((ref) => (
                  <li key={ref.reference_id}>
                    Imagem {ref.caption ? `“${ref.caption}”` : ""} <span className="mono">rev {ref.reference_revision}</span>{" "}
                    <span className="mono muted small">sha256 {ref.sha256.slice(0, 12)}…</span>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
        {deps.cast.length === 0 && <li className="muted">Sem elenco.</li>}
      </ul>
    </details>
  );
}

export function PromptHistory({ prompt }: { prompt: PromptView }) {
  const [entries, setEntries] = useState<PromptRevisionEntry[] | null>(null);
  const [loadedFor, setLoadedFor] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setEntries(await api.promptRevisions(prompt.id));
      setLoadedFor(prompt.revision);
      setError(null);
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  return (
    <details
      className="history"
      onToggle={(event) => {
        if ((event.currentTarget as HTMLDetailsElement).open && loadedFor !== prompt.revision) void load();
      }}
    >
      <summary className="history__summary">
        <HistoryIcon aria-hidden="true" size={16} strokeWidth={2} />
        <span>Histórico deste prompt</span>
        <ChevronDown className="history__chevron" aria-hidden="true" size={14} strokeWidth={2} />
      </summary>
      {error && <p className="history__error">{error}</p>}
      {!entries && !error && <p className="muted small">Carregando histórico…</p>}
      {entries && (
        <ol className="history__list">
          {entries.map((entry) => (
            <li key={entry.revision} className={cx("history__item", entry.revision === prompt.revision && "is-current")}>
              <div className="history__line">
                <span className="history__rev mono">rev {entry.revision}</span>
                <span>{PROMPT_CHANGE_KINDS[entry.change_kind] ?? entry.change_kind}</span>
                {entry.changed_fields.length > 0 && entry.change_kind !== "generated" && (
                  <span className="muted"> · {entry.changed_fields.map((f) => PROMPT_FIELD_LABELS[f] ?? f).join(", ")}</span>
                )}
              </div>
              <div className="history__meta">
                {formatDateTime(entry.created_at)} · {entry.actor}
                {entry.note ? ` · ${entry.note}` : ""}
              </div>
              <details className="history__snapshot">
                <summary>Ver texto desta revisão</summary>
                <pre className="prompt-text">{entry.text}</pre>
              </details>
            </li>
          ))}
        </ol>
      )}
    </details>
  );
}

// ------------------------------------------------------------------ proposta do agente

export function ProposalCompare({
  proposal,
  prompt,
  disabled,
  onChanged,
}: {
  proposal: ProposalView;
  prompt: PromptView;
  disabled: boolean;
  onChanged: () => Promise<void>;
}) {
  const notify = useToast();
  const proposed = PROMPT_FIELDS.filter((f) => proposal.fields[f.id] !== undefined);
  const [chosen, setChosen] = useState<Set<PromptField>>(() => new Set(proposal.differences.filter((f): f is PromptField => f in PROMPT_FIELD_LABELS)));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function toggle(field: PromptField) {
    setChosen((current) => {
      const next = new Set(current);
      if (next.has(field)) next.delete(field);
      else next.add(field);
      return next;
    });
  }

  async function accept() {
    setBusy(true);
    setError(null);
    try {
      const saved = await api.acceptProposal(proposal.id, prompt.revision, [...chosen]);
      notify(`${chosen.size} campo(s) da proposta aceitos: prompt na revisão ${saved.revision}, em rascunho.`);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function discard() {
    setBusy(true);
    setError(null);
    try {
      await api.discardProposal(proposal.id);
      notify("Proposta descartada. O prompt não mudou.", "info");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="proposal" aria-label="Proposta do agente" data-testid="proposal">
      <header className="proposal__head">
        <Sparkles aria-hidden="true" size={16} strokeWidth={2} />
        <h3>
          Proposta {proposal.agent ? `de ${proposal.agent}` : "do agente"} <span className="tag">pendente</span>
        </h3>
        <span className="muted small">
          importada em {formatDateTime(proposal.imported_at)}
          {proposal.file_name ? ` · ${proposal.file_name}` : ""}
        </span>
      </header>
      {proposal.based_on_old_revision && (
        <p className="proposal__warning">
          <TriangleAlert aria-hidden="true" size={15} strokeWidth={2} />O agente leu a revisão {proposal.base_revision}; o prompt agora
          está na revisão {proposal.current_revision}. Compare com o texto atual antes de aceitar.
        </p>
      )}
      {proposal.rationale && <p className="proposal__rationale">“{proposal.rationale}”</p>}
      <div className="proposal__table" role="table" aria-label="Comparação campo a campo">
        <div className="proposal__row proposal__row--head" role="row">
          <span role="columnheader">Aceitar</span>
          <span role="columnheader">Campo</span>
          <span role="columnheader">Atual (rev {prompt.revision})</span>
          <span role="columnheader">Proposto</span>
        </div>
        {proposed.map((field) => {
          const different = proposal.differences.includes(field.id);
          return (
            <div key={field.id} className={cx("proposal__row", different && "is-different")} role="row">
              <span role="cell">
                <input
                  type="checkbox"
                  aria-label={`Aceitar ${field.label}`}
                  checked={chosen.has(field.id)}
                  disabled={!different}
                  onChange={() => toggle(field.id)}
                />
              </span>
              <span role="cell" className="proposal__field">
                {field.label}
                {!different && <span className="muted small"> (igual)</span>}
              </span>
              <span role="cell" className="proposal__current" data-label={`Atual (rev ${prompt.revision})`}>
                {fieldValue(prompt.fields, field.id) || <em className="muted">vazio</em>}
              </span>
              <span role="cell" className="proposal__proposed" data-label="Proposto">
                {fieldValue(proposal.fields, field.id) || <em className="muted">vazio</em>}
              </span>
            </div>
          );
        })}
      </div>
      {error && <p className="field-error">{error}</p>}
      {disabled && <p className="muted small">Salve ou descarte as alterações do prompt antes de aceitar.</p>}
      <div className="button-row">
        <Button variant="primary" disabled={busy || disabled || chosen.size === 0} onClick={() => void accept()}>
          Aceitar {chosen.size} campo(s) — nova revisão em rascunho
        </Button>
        <Button variant="ghost" icon={X} disabled={busy} onClick={() => void discard()}>
          Descartar proposta
        </Button>
      </div>
    </section>
  );
}
