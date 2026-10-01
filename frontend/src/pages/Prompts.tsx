// Prompts revisáveis por bloco (etapa 2). Cada revisão guarda as versões exatas do bloco, do elenco e das
// imagens que usou; quando algo delas muda, a aprovação fica desatualizada e o usuário decide como atualizar.
// Propostas de um agente chegam como arquivo, ficam pendentes e só entram campo a campo, com aceite humano.
import {
  Box,
  ChevronDown,
  Clipboard,
  Download,
  FileInput,
  FileText,
  History as HistoryIcon,
  Images,
  MapPin,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Trash2,
  TriangleAlert,
  User,
  Users,
  Wand2,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../api/client";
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
  Workspace,
} from "../api/types";
import { useConfirm, useToast } from "../components/feedback";
import { ReviewCard, ReviewMeter, StatusBadge } from "../components/ReviewStatus";
import { Button, Callout, cx, EmptyState, IconButton, Kbd, Section } from "../components/ui";
import { useDirtySet, useReportDirty, type MarkDirty } from "../lib/dirty";
import { ENTITY_KINDS, PROMPT_CHANGE_KINDS, PROMPT_FIELD_LABELS, PROMPT_FIELDS } from "../lib/labels";
import { formatDateTime, formatRange, formatSeconds, formatSecondsInput, parseTimeToUs } from "../lib/time";
import { useResource } from "../lib/useResource";

const pad = (n: number) => String(n).padStart(2, "0");
const KIND_ICONS: Record<EntityKind, LucideIcon> = { character: User, setting: MapPin, prop: Box };
const MAX_PROPOSAL_BYTES = 2 * 1024 * 1024;

function castVersions(cast: CastMember[]): CastVersionRef[] {
  return cast.map((m) => ({
    entity_id: m.entity_id,
    entity_revision: m.entity_revision,
    variant_id: m.variant_id ?? null,
    variant_revision: m.variant_revision ?? null,
  }));
}

function fieldValue(fields: Partial<PromptFields>, field: PromptField): string {
  const value = fields[field];
  if (value === undefined) return "";
  if (field === "planned_duration_us") return `${formatSeconds(value as number)} s`;
  return String(value);
}

// ------------------------------------------------------------------ tela

interface Props {
  workspace: Workspace;
  selectedBlockId: string | null;
  onSelectBlock: (blockId: string) => void;
  onDirtyChange: (dirty: boolean) => void;
  onChanged: () => Promise<void> | void;
}

export function Prompts({ workspace, selectedBlockId, onSelectBlock, onDirtyChange, onChanged }: Props) {
  const projectId = workspace.project.id;
  const board = useResource(() => api.promptsBoard(projectId), projectId);
  const proposals = useResource(() => api.listProposals(projectId, "pending"), `${projectId}:propostas`);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:biblioteca`);
  const { mark } = useDirtySet(onDirtyChange);

  const reloadAll = async () => {
    await Promise.all([board.reload(), proposals.reload(), library.reload()]);
    await onChanged();
  };

  if (board.loading && !board.data) return <p role="status">Carregando prompts…</p>;
  if (!board.data) {
    return (
      <Callout tone="error" title="Não foi possível carregar os prompts." role="alert">
        <p>{errorMessage(board.error)}</p>
        <Button size="sm" icon={RefreshCw} onClick={() => void board.reload()}>
          Tentar de novo
        </Button>
      </Callout>
    );
  }

  const data = board.data;
  const entry = data.entries.find((e) => e.block_id === selectedBlockId) ?? data.entries[0] ?? null;
  const block = entry ? workspace.blocks.find((b) => b.id === entry.block_id) ?? null : null;
  const withPrompt = data.entries.length - data.without_prompt;
  const pending = proposals.data ?? [];

  return (
    <div className="prompts">
      <div className="aggregate" aria-label="Prompts: situação da revisão">
        <div className="aggregate__title">
          <strong>Prompts</strong>
          <span className="aggregate__rev mono">
            {withPrompt} de {data.entries.length} blocos
          </span>
        </div>
        <ReviewMeter counts={data.counts} total={data.entries.length} itemLabel="prompts" />
        <div className="aggregate__actions">
          <a className="btn btn--secondary btn--sm" href={urls.export(projectId, "prompt-package.zip")} download>
            <Download aria-hidden="true" size={14} strokeWidth={2} />
            <span>Pacote para o agente (.zip)</span>
          </a>
          <ProposalImport projectId={projectId} onImported={reloadAll} />
        </div>
      </div>
      <details className="provenance">
        <summary>
          <Sparkles aria-hidden="true" size={16} strokeWidth={2} />
          <span>
            <strong>Aprimorar com um agente:</strong> baixe o pacote, entregue ao Claude (ou outro agente) e importe a
            proposta.json devolvida. {data.pending_proposals > 0 && <strong>{data.pending_proposals} proposta(s) pendente(s).</strong>}
          </span>
          <ChevronDown className="provenance__chevron" aria-hidden="true" size={16} strokeWidth={2} />
        </summary>
        <div className="provenance__body">
          <ul>
            <li>O pacote leva os blocos, o elenco com as versões exatas, as imagens da adaptação e o modelo da proposta.</li>
            <li>A proposta é só dado: importar não aprova nem troca o texto de nenhum prompt, e nada nela é executado.</li>
            <li>Você compara campo a campo e aceita só o que quiser; o aceite cria uma revisão nova em rascunho.</li>
            <li>Nada aqui gera imagem ou vídeo, nem usa APIs pagas.</li>
          </ul>
        </div>
      </details>

      {data.entries.length === 0 ? (
        <EmptyState icon={FileText} title="Nenhum bloco no storyboard.">
          <p>Os prompts são por bloco. Importe um pacote ou crie blocos no storyboard primeiro.</p>
        </EmptyState>
      ) : (
        <div className="studio-split">
          <PromptBlockList entries={data.entries} workspace={workspace} selectedId={entry?.block_id ?? null} onSelect={onSelectBlock} />
          {entry && block ? (
            <PromptPanel
              key={entry.block_id}
              entry={entry}
              block={block}
              workspace={workspace}
              entities={library.data?.entities ?? []}
              proposals={pending.filter((p) => p.prompt_id === entry.prompt?.id)}
              mark={mark}
              onChanged={reloadAll}
            />
          ) : (
            <p className="muted">Selecione um bloco.</p>
          )}
        </div>
      )}

      {data.orphans.length > 0 && (
        <details className="orphans">
          <summary>
            {data.orphans.length} prompt(s) de blocos que não existem mais (unidos ou removidos) — só leitura
          </summary>
          <ul>
            {data.orphans.map((prompt) => (
              <li key={prompt.id}>
                <strong>
                  Bloco {pad(prompt.dependencies.block_position)} · {prompt.dependencies.block_title}
                </strong>{" "}
                <span className="mono muted">rev {prompt.revision}</span>
                <pre className="prompt-text">{prompt.text}</pre>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ importar proposta

function ProposalImport({ projectId, onImported }: { projectId: string; onImported: () => Promise<void> }) {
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

// ------------------------------------------------------------------ lista de blocos

function PromptBlockList({
  entries,
  workspace,
  selectedId,
  onSelect,
}: {
  entries: BlockPromptEntry[];
  workspace: Workspace;
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  function move(event: KeyboardEvent<HTMLOListElement>) {
    const index = entries.findIndex((e) => e.block_id === selectedId);
    let next = index;
    if (event.key === "ArrowDown") next = Math.min(entries.length - 1, index + 1);
    else if (event.key === "ArrowUp") next = Math.max(0, index - 1);
    else return;
    event.preventDefault();
    const target = entries[next];
    if (target && target.block_id !== selectedId) {
      onSelect(target.block_id);
      window.requestAnimationFrame(() => document.getElementById(`prompt-item-${target.block_id}`)?.focus());
    }
  }

  return (
    <ol className="block-list" role="listbox" aria-label="Prompts por bloco" onKeyDown={move}>
      {entries.map((entry) => {
        const block = workspace.blocks.find((b) => b.id === entry.block_id);
        const selected = entry.block_id === selectedId;
        const state = entry.prompt?.review.state;
        return (
          <li
            key={entry.block_id}
            id={`prompt-item-${entry.block_id}`}
            role="option"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            className={cx("block-item", "block-item--prompt", state ? `block-item--${state}` : "block-item--empty", selected && "is-selected")}
            onClick={() => onSelect(entry.block_id)}
            data-testid={`prompt-item-${entry.position}`}
          >
            <div className="block-item__body">
              <div className="block-item__head">
                <span className="block-item__number mono">{pad(entry.position)}</span>
                {block && <span className="block-item__range mono">{formatRange(block.source_start_us, block.source_end_us)}</span>}
              </div>
              <div className="block-item__title">{block?.title ?? "Bloco"}</div>
              <div className="block-item__meta">
                {state ? <StatusBadge state={state} /> : <span className="badge badge--none">Sem prompt</span>}
                <span className="block-item__counts">
                  {entry.cast.length} no elenco
                  {entry.prompt && entry.prompt.pending_proposals > 0 && ` · ${entry.prompt.pending_proposals} proposta`}
                </span>
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

// ------------------------------------------------------------------ painel do bloco

interface PanelProps {
  entry: BlockPromptEntry;
  block: BlockView;
  workspace: Workspace;
  entities: EntityView[];
  proposals: ProposalView[];
  mark: MarkDirty;
  onChanged: () => Promise<void>;
}

function PromptPanel({ entry, block, workspace, entities, proposals, mark, onChanged }: PanelProps) {
  const notify = useToast();
  const confirm = useConfirm();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formDirty, setFormDirty] = useState(false);
  const prompt = entry.prompt ?? null;
  const label = `Prompt do bloco ${pad(entry.position)}`;

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const created = await api.createPrompt(block.id, { expected_block_revision: entry.revision, entity_versions: castVersions(entry.cast) });
      notify(`${label} criado (revisão ${created.revision}): revise e complete antes de aprovar.`);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function refresh(mode: "keep_fields" | "regenerate") {
    if (!prompt) return;
    if (mode === "regenerate") {
      const ok = await confirm({
        title: "Refazer os campos pelo modelo?",
        body: (
          <ul className="dialog__list">
            <li>Os oito campos voltam a ser montados a partir do bloco e do elenco atuais.</li>
            <li>O texto que você escreveu continua no histórico (revisão {prompt.revision}).</li>
            <li>A nova revisão precisa de revisão humana antes de ser aprovada.</li>
          </ul>
        ),
        confirmLabel: "Refazer pelo modelo",
      });
      if (!ok) return;
    }
    setBusy(true);
    setError(null);
    try {
      const saved = await api.refreshPrompt(prompt.id, {
        expected_revision: prompt.revision,
        expected_block_revision: entry.revision,
        entity_versions: castVersions(entry.cast),
        mode,
      });
      notify(`${label} passou a usar as versões atuais (revisão ${saved.revision}).`);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="block-panel prompt-panel" aria-label={label}>
      <header className="block-panel__header">
        <div className="block-panel__heading">
          <p className="eyebrow">
            Bloco {pad(entry.position)} de {pad(workspace.blocks.length)} ·{" "}
            <span className="mono">{formatRange(block.source_start_us, block.source_end_us)}</span>
          </p>
          <h2 className="block-panel__title">
            {block.title}{" "}
            {prompt && <span className="block-panel__rev mono">prompt revisão {prompt.revision}</span>}
          </h2>
          <p className="block-panel__origin">
            Bloco no storyboard: revisão {block.revision} · <StatusBadge state={block.review.state} />
          </p>
        </div>
      </header>

      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}

      <CastEditor entry={entry} entities={entities} mark={mark} hasPrompt={!!prompt} onChanged={onChanged} />
      <VisualGuides block={block} entry={entry} prompt={prompt} />

      {!prompt ? (
        <div className="prompt-empty">
          <p className="prompt-empty__title">Este bloco ainda não tem prompt.</p>
          <p className="muted small">
            O rascunho é montado pelo modelo a partir do bloco e do elenco atuais, sem inventar dados: a câmera fica em
            branco para você decidir, e o frame original entra só como guia de enquadramento.
          </p>
          <Button variant="primary" icon={Wand2} disabled={busy} onClick={() => void create()}>
            Criar rascunho do prompt
          </Button>
        </div>
      ) : (
        <>
          {prompt.changes.length > 0 && (
            <Callout tone="warning" title="O que este prompt usou mudou depois desta revisão." testId="prompt-changes">
              <ul>
                {prompt.changes.map((change) => (
                  <li key={`${change.kind}-${change.subject_id ?? change.label}`}>
                    <strong>{change.label}</strong>: {change.message}
                  </li>
                ))}
              </ul>
              <p>Nada é atualizado sozinho. Escolha:</p>
              <div className="callout__actions">
                <Button size="sm" icon={RefreshCw} disabled={busy || formDirty} onClick={() => void refresh("keep_fields")}>
                  Usar as versões atuais e manter o texto
                </Button>
                <Button size="sm" variant="ghost" icon={Wand2} disabled={busy || formDirty} onClick={() => void refresh("regenerate")}>
                  Refazer pelo modelo…
                </Button>
              </div>
            </Callout>
          )}

          <ReviewCard
            subjectType="prompt"
            subjectId={prompt.id}
            revision={prompt.revision}
            review={prompt.review}
            label={label}
            dirty={formDirty}
            blockers={prompt.blockers.map((b) => b.message)}
            onDecided={onChanged}
          />

          {proposals.map((proposal) => (
            <ProposalCompare key={proposal.id} proposal={proposal} prompt={prompt} disabled={formDirty} onChanged={onChanged} />
          ))}

          <PromptForm prompt={prompt} mark={mark} onDirty={setFormDirty} onSaved={onChanged} />
          <PromptText prompt={prompt} />
          <DependencyList prompt={prompt} />
          <PromptHistory prompt={prompt} />
        </>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ elenco do bloco

function CastEditor({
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
      notify(`Elenco do bloco ${pad(entry.position)} salvo (${links.length} item(ns)).`);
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
      title={`Elenco do bloco (${entry.cast.length})`}
      hint="Quem e o que aparece neste bloco, nas versões atuais da biblioteca. Mudar o elenco não muda a revisão do bloco."
      actions={
        !editing && (
          <Button size="sm" variant="ghost" onClick={() => setEditing(true)} disabled={entities.length === 0} title={entities.length === 0 ? "A biblioteca está vazia." : undefined}>
            Editar elenco
          </Button>
        )
      }
    >
      {!editing ? (
        entry.cast.length === 0 ? (
          <p className="muted small">{entities.length === 0 ? "A biblioteca está vazia: cadastre itens na aba Biblioteca." : "Ninguém ligado a este bloco ainda."}</p>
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
                  <IconButton icon={Trash2} label={`Tirar ${entity.name} do elenco`} onClick={() => setLinks((current) => current.filter((_, i) => i !== index))} />
                </li>
              );
            })}
          </ul>
          {available.length > 0 && (
            <div className="field-row">
              <label className="field">
                <span className="field__label">Acrescentar ao elenco</span>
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
            <p className="savebar__warning">Se o prompt deste bloco estiver aprovado, a aprovação fica desatualizada ao salvar o elenco.</p>
          )}
          {error && <p className="field-error">{error}</p>}
          <div className="button-row">
            <Button variant="primary" icon={Save} disabled={busy || !dirty} onClick={() => void save()}>
              Salvar elenco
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

function VisualGuides({ block, entry, prompt }: { block: BlockView; entry: BlockPromptEntry; prompt: PromptView | null }) {
  const frameId = prompt?.dependencies.composition_frame_id ?? block.frame_asset_ids[0] ?? null;
  const references = entry.cast.flatMap((member) => member.references.map((ref) => ({ member, ref })));
  const titleId = useId();
  return (
    <Section
      icon={Images}
      title="Guias visuais"
      labelledBy={titleId}
      hint="O frame do vídeo original é observação: serve só de guia de enquadramento. As imagens da adaptação são as que você carregou na biblioteca."
    >
      <div className="guides">
        <figure className="guide-frame">
          {frameId ? <img src={urls.asset(frameId)} alt={`Frame do vídeo original no bloco ${pad(entry.position)}`} loading="lazy" /> : <span className="frames__missing">sem frame</span>}
          <figcaption>
            <span className="guide-tag guide-tag--original">vídeo original</span> enquadramento
          </figcaption>
        </figure>
        {references.length === 0 ? (
          <p className="muted small guides__empty">Nenhuma imagem da adaptação no elenco deste bloco.</p>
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

type FieldsDraft = Record<PromptField, string>;

function draftFrom(fields: PromptFields): FieldsDraft {
  return {
    identity: fields.identity,
    style: fields.style,
    composition: fields.composition,
    action: fields.action,
    camera: fields.camera,
    continuity: fields.continuity,
    negatives: fields.negatives,
    planned_duration_us: formatSecondsInput(fields.planned_duration_us),
  };
}

function buildPatch(fields: PromptFields, draft: FieldsDraft): { patch: PromptFieldsPatch; errors: string[] } {
  const patch: PromptFieldsPatch = {};
  const errors: string[] = [];
  for (const { id } of PROMPT_FIELDS) {
    if (id === "planned_duration_us") {
      const us = parseTimeToUs(draft.planned_duration_us);
      if (us === null || us < 100_000 || us > 600_000_000) errors.push("Duração planejada: use segundos entre 0,1 e 600.");
      else if (us !== fields.planned_duration_us) patch.planned_duration_us = us;
    } else if (draft[id].trim() !== fields[id].trim()) {
      patch[id] = draft[id];
    }
  }
  return { patch, errors };
}

function PromptForm({ prompt, mark, onDirty, onSaved }: { prompt: PromptView; mark: MarkDirty; onDirty: (d: boolean) => void; onSaved: () => Promise<void> }) {
  const notify = useToast();
  const [draft, setDraft] = useState<FieldsDraft>(() => draftFrom(prompt.fields));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<string | null>(null);

  useEffect(() => {
    setDraft(draftFrom(prompt.fields));
    setError(null);
    setConflict(null);
  }, [prompt.id, prompt.revision]);

  const { patch, errors } = buildPatch(prompt.fields, draft);
  const dirty = Object.keys(patch).length > 0 || errors.length > 0;
  useReportDirty(mark, `prompt-${prompt.id}`, dirty);
  useEffect(() => onDirty(dirty), [dirty, onDirty]);
  const human = new Set(Array.isArray(prompt.provenance.human_fields) ? (prompt.provenance.human_fields as string[]) : []);

  async function save(event?: FormEvent) {
    event?.preventDefault();
    if (errors.length > 0 || Object.keys(patch).length === 0) return;
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updatePrompt(prompt.id, prompt.revision, patch);
      notify(`Prompt salvo na revisão ${saved.revision}.`);
      await onSaved();
    } catch (failure) {
      if (failure instanceof ApiError && failure.isConflict) setConflict(failure.message);
      else setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="block-form prompt-form"
      onSubmit={(event) => void save(event)}
      onKeyDown={(event) => {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
          event.preventDefault();
          void save();
        }
      }}
      aria-label="Editar prompt"
    >
      <Section icon={FileText} title="Campos do prompt" hint="Campos marcados com * são necessários para aprovar. Texto vazio = ainda a definir.">
        {PROMPT_FIELDS.map((field) =>
          field.id === "planned_duration_us" ? (
            <label key={field.id} className="field field--narrow">
              <span className="field__label">
                {field.label} (s) *<span className="field__hint">— duração do bloco: {formatSeconds(prompt.dependencies.block_end_us - prompt.dependencies.block_start_us)} s</span>
              </span>
              <input
                className="mono"
                inputMode="decimal"
                value={draft.planned_duration_us}
                onChange={(e) => setDraft({ ...draft, planned_duration_us: e.target.value })}
              />
            </label>
          ) : (
            <label key={field.id} className={cx("field", `field--prompt-${field.id}`)}>
              <span className="field__label">
                {field.label}
                {field.required ? " *" : ""} <span className="field__hint">— {field.hint}</span>
                {human.has(field.id) && <span className="tag">seu texto</span>}
              </span>
              <textarea
                value={draft[field.id]}
                onChange={(e) => setDraft({ ...draft, [field.id]: e.target.value })}
                rows={field.id === "identity" || field.id === "action" ? 4 : 2}
                aria-invalid={field.required && draft[field.id].trim() === ""}
              />
            </label>
          ),
        )}
      </Section>
      {conflict && (
        <Callout tone="error" title="Conflito de revisão." role="alert">
          <p>{conflict}</p>
          <Button size="sm" onClick={() => void onSaved()}>
            Recarregar o prompt (descarta o que não foi salvo)
          </Button>
        </Callout>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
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
          <Button variant="ghost" disabled={busy || !dirty} onClick={() => setDraft(draftFrom(prompt.fields))}>
            Descartar
          </Button>
          <Button type="submit" variant="primary" icon={Save} disabled={busy || !dirty || errors.length > 0}>
            Salvar <Kbd>Ctrl+S</Kbd>
          </Button>
        </div>
        {errors.length > 0 && (
          <ul className="savebar__errors">
            {errors.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        )}
      </div>
    </form>
  );
}

function PromptText({ prompt }: { prompt: PromptView }) {
  const notify = useToast();
  async function copy() {
    try {
      await navigator.clipboard.writeText(prompt.text);
      notify("Texto do prompt copiado.");
    } catch {
      notify("Não foi possível copiar automaticamente: selecione o texto e copie.", "info");
    }
  }
  return (
    <Section
      icon={Clipboard}
      title="Texto final"
      hint={`Montado a partir dos campos salvos (revisão ${prompt.revision}). Para usar fora do estúdio.`}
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
  );
}

function DependencyList({ prompt }: { prompt: PromptView }) {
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

function PromptHistory({ prompt }: { prompt: PromptView }) {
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

function ProposalCompare({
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
