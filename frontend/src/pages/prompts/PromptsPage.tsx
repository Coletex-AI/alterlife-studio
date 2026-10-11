// Página de Prompts do projeto. Cada cena mostra primeiro o que ela é (em português: o que acontece, quem aparece,
// imagens, falas) e um único próximo passo; as pendências vêm com a ação que resolve cada uma; edição, versões e
// histórico ficam recolhidos. O prompt é só texto; nada aqui gera imagem ou vídeo nem gasta créditos.
import { ArrowRight, ChevronDown, Clapperboard, Download, FileText, History, ImageOff, PenLine, RefreshCw, Save, Sparkles, TriangleAlert, Users } from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type {
  AdaptationOverview,
  BlockPromptEntry,
  BlockView,
  CastMember,
  DurationFit,
  EntityView,
  PromptField,
  PromptView,
  ProposalView,
  ReferenceBrief,
  Workspace,
} from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { approvedBy, ReviewCard, ReviewMeter, StatusBadge } from "../../components/ReviewStatus";
import { Button, Callout, cx, EmptyState, Kbd } from "../../components/ui";
import { useDirtySet, useReportDirty, type MarkDirty } from "../../lib/dirty";
import { PROMPT_FIELDS } from "../../lib/labels";
import { isAuthoredProject } from "../../lib/nextStep";
import { formatRange, formatSeconds } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useLeaveGuard, useNavigation } from "../../navigation";
import { sceneThumb } from "../library/model";
import { AcceptedNote, editTarget, NextStepCard, nextSteps, ProposalCard, SceneSummary } from "./guide";
import { DoubtsPanel, DurationPanel, OriginNotice, SupersededHistory } from "./ReadingChecks";
import { ReviewSetPanel } from "./ReviewSetPanel";
import {
  buildPatch,
  CastEditor,
  castVersions,
  DependencyList,
  draftFrom,
  PromptHistory,
  PromptText,
  ProposalCompare,
  ProposalImport,
  type FieldsDraft,
} from "./parts";

const pad = (n: number) => String(n).padStart(2, "0");

interface Props {
  projectId: string;
  blockId?: string;
}

/** Passa do que já foi confirmado (máximo desconhecido) ou do máximo conhecido. */
const overClip = (f: DurationFit) => f.fits === false || f.status === "acima_do_confirmado";

export function PromptsPage({ projectId, blockId }: Props) {
  const workspace = useResource(() => api.getProject(projectId), projectId);
  const board = useResource(() => api.promptsBoard(projectId), `${projectId}:prompts`);
  const proposals = useResource(() => api.listProposals(projectId, "pending"), `${projectId}:propostas`);
  const superseded = useResource(() => api.listProposals(projectId, "superseded"), `${projectId}:propostas-superadas`);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:biblioteca`);
  const overview = useResource<AdaptationOverview>(() => api.adaptationOverview(projectId), `${projectId}:resumo`);
  const { dirty, mark } = useDirtySet(() => undefined);
  const { navigate } = useNavigation();
  useLeaveGuard(dirty);

  const reloadAll = async () => {
    await Promise.all([board.reload(), proposals.reload(), superseded.reload(), library.reload(), overview.reload(), workspace.reload()]);
  };

  if ((workspace.loading && !workspace.data) || (board.loading && !board.data)) {
    return (
      <div className="page" role="status" aria-busy="true">
        <p className="page-loading">Carregando prompts…</p>
      </div>
    );
  }
  if (!workspace.data || !board.data) {
    return (
      <div className="page page--narrow">
        <Callout tone="error" title="Não foi possível abrir os prompts." role="alert">
          <p>{errorMessage(workspace.error ?? board.error)}</p>
          <Button size="sm" icon={RefreshCw} onClick={() => void Promise.all([workspace.reload(), board.reload()])}>
            Tentar de novo
          </Button>
        </Callout>
      </div>
    );
  }

  const ws = workspace.data;
  const data = board.data;
  const entry = data.entries.find((e) => e.block_id === blockId) ?? data.entries[0] ?? null;
  const block = entry ? (ws.blocks.find((b) => b.id === entry.block_id) ?? null) : null;
  const pending = proposals.data ?? [];
  const withPrompt = data.entries.length - data.without_prompt;
  const select = (id: string) => void navigate(paths.prompts(projectId, id));

  return (
    <div className="page page--prompts">
      <header className="project-head">
        <ProjectCrumbs projectId={projectId} authored={isAuthoredProject(ws.project)} name={ws.project.name} page="Prompts" />
        <ProjectNav projectId={projectId} area="prompts" authored={isAuthoredProject(ws.project)} blockId={entry?.block_id} overview={overview.data} />
      </header>

      <div className="page-header">
        <div>
          <h1>Prompts</h1>
          <p className="page-header__lead">
            O texto que descreve cada cena para gerar no Flow. Aqui você confere a cena, resolve o que falta e aprova o texto; aprovar libera
            o texto para o pacote do Flow na Produção. Nada aqui gera imagem ou vídeo nem gasta créditos.
          </p>
        </div>
        {data.entries.length > 0 && (
          <div className="prompts-summary">
            <span className="mono small">
              {withPrompt} de {data.entries.length} cenas com prompt
            </span>
            <ReviewMeter counts={data.counts} total={data.entries.length} itemLabel="prompts" />
          </div>
        )}
      </div>

      {pending.length > 0 && (
        <Callout tone="info" title={`${pending.length} proposta(s) do agente aguardando comparação.`} testId="proposals-notice">
          <p>
            Nada foi aplicado. Abra a cena para comparar campo a campo:{" "}
            {[...new Set(pending.map((p) => p.block_id))].map((id, i) => {
              const position = data.entries.find((e) => e.block_id === id)?.position;
              return (
                <span key={id}>
                  {i > 0 && ", "}
                  <NavLink to={paths.prompts(projectId, id)}>cena {position ? pad(position) : "?"}</NavLink>
                </span>
              );
            })}
            .
          </p>
        </Callout>
      )}

      {data.entries.length === 0 ? (
        <EmptyState icon={FileText} title="Ainda não há cenas.">
          <p>Os prompts são por cena (bloco do vídeo). Importe um pacote no Estúdio para ter cenas; a Biblioteca já pode ser cadastrada.</p>
        </EmptyState>
      ) : (
        <div className="studio-split prompts-split">
          <SceneList entries={data.entries} workspace={ws} selectedId={entry?.block_id ?? null} onSelect={select} />
          {entry && block ? (
            <ScenePanel
              key={entry.block_id}
              entry={entry}
              block={block}
              workspace={ws}
              entities={library.data?.entities ?? []}
              proposals={pending.filter((p) => p.prompt_id === entry.prompt?.id)}
              superseded={(superseded.data ?? []).filter((p) => p.prompt_id === entry.prompt?.id)}
              mark={mark}
              onChanged={reloadAll}
            />
          ) : (
            <p className="muted">Escolha uma cena.</p>
          )}
        </div>
      )}

      <AgentSection projectId={projectId} pending={pending.length} onImported={reloadAll} />

      {data.orphans.length > 0 && (
        <details className="orphans">
          <summary>{data.orphans.length} prompt(s) de cenas que não existem mais (unidas ou removidas) — só leitura</summary>
          <ul>
            {data.orphans.map((prompt) => (
              <li key={prompt.id}>
                <strong>
                  Cena {pad(prompt.dependencies.block_position)} · {prompt.dependencies.block_title}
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

// ------------------------------------------------------------------ lista de cenas

function SceneList({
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
      window.requestAnimationFrame(() => document.getElementById(`scene-${target.block_id}`)?.focus());
    }
  }
  return (
    <ol className="block-list scene-list" role="listbox" aria-label="Cenas" onKeyDown={move}>
      {entries.map((entry) => {
        const block = workspace.blocks.find((b) => b.id === entry.block_id);
        const selected = entry.block_id === selectedId;
        const state = entry.prompt?.review.state;
        const thumb = block ? sceneThumb(workspace, block) : null;
        return (
          <li
            key={entry.block_id}
            id={`scene-${entry.block_id}`}
            role="option"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            className={cx("block-item", "scene-item", state ? `block-item--${state}` : "block-item--empty", selected && "is-selected")}
            onClick={() => onSelect(entry.block_id)}
            data-testid={`scene-item-${entry.position}`}
          >
            <span className="block-item__thumb" aria-hidden="true">
              {thumb ? <img src={urls.asset(thumb)} alt="" loading="lazy" /> : <ImageOff size={14} strokeWidth={1.75} />}
            </span>
            <div className="block-item__body">
              <div className="block-item__head">
                <span className="block-item__number mono">Cena {pad(entry.position)}</span>
                {block && <span className="block-item__range mono">{formatRange(block.source_start_us, block.source_end_us)}</span>}
              </div>
              <div className="block-item__title">{block?.title ?? "Cena"}</div>
              <div className="block-item__meta">
                {state ? <StatusBadge state={state} /> : <span className="badge badge--none">Sem prompt</span>}
                <span className="block-item__counts">
                  {entry.cast.length} {entry.cast.length === 1 ? "item" : "itens"}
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

// ------------------------------------------------------------------ painel da cena

interface PanelProps {
  entry: BlockPromptEntry;
  block: BlockView;
  workspace: Workspace;
  entities: EntityView[];
  proposals: ProposalView[];
  superseded: ProposalView[];
  mark: MarkDirty;
  onChanged: () => Promise<void>;
}

function ScenePanel({ entry, block, workspace, entities, proposals, superseded, mark, onChanged }: PanelProps) {
  const notify = useToast();
  const confirm = useConfirm();
  const projectId = workspace.project.id;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formDirty, setFormDirty] = useState(false);
  const prompt = entry.prompt ?? null;
  const label = `Prompt da cena ${pad(entry.position)}`;
  const thumb = sceneThumb(workspace, block);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function create() {
    const created = await api.createPrompt(block.id, { expected_block_revision: entry.revision, entity_versions: castVersions(entry.cast) });
    notify(`${label} preparado (revisão ${created.revision}): revise e complete antes de aprovar.`);
    await onChanged();
  }

  async function refresh(mode: "keep_fields" | "regenerate") {
    if (!prompt) return;
    if (mode === "regenerate") {
      const ok = await confirm({
        title: "Preparar o texto de novo?",
        body: (
          <ul className="dialog__list">
            <li>Os campos voltam a ser montados a partir da cena e de quem aparece nela, nas versões atuais.</li>
            <li>O texto que você escreveu continua no histórico (revisão {prompt.revision}).</li>
            <li>A nova revisão precisa de revisão humana antes de ser aprovada.</li>
          </ul>
        ),
        confirmLabel: "Preparar de novo",
      });
      if (!ok) return;
    }
    const saved = await api.refreshPrompt(prompt.id, {
      expected_revision: prompt.revision,
      expected_block_revision: entry.revision,
      entity_versions: castVersions(entry.cast),
      mode,
    });
    notify(`${label} passou a usar as versões atuais (revisão ${saved.revision}); o texto que você escreveu continua igual.`);
    await onChanged();
  }

  async function approveReference(member: CastMember, ref: ReferenceBrief) {
    await api.decide({ subject_type: "library_reference", subject_id: ref.id, subject_revision: ref.revision, decision: "approved" });
    notify(`Imagem de “${member.name}” aprovada (revisão ${ref.revision}).`, "success");
    await onChanged();
  }

  async function approvePrompt() {
    if (!prompt) return;
    await api.decide({ subject_type: "prompt", subject_id: prompt.id, subject_revision: prompt.revision, decision: "approved" });
    notify(`${label} aprovado (revisão ${prompt.revision}). Ele já pode entrar no pacote do Flow.`, "success");
    await onChanged();
  }

  const steps = nextSteps({
    projectId,
    block,
    entry,
    prompt,
    proposals,
    formDirty,
    handlers: { create, refresh, approveReference, approvePrompt },
  });
  const fieldTrouble = formDirty || (prompt?.blockers ?? []).some((b) => b.kind === "field");
  const readyToApprove = steps[0]?.id === "approve";

  return (
    <section className="block-panel prompt-scene" aria-label={label}>
      <header className="scene-head">
        <span className="scene-head__thumb" aria-hidden="true">
          {thumb ? <img src={urls.asset(thumb)} alt="" /> : <ImageOff size={18} strokeWidth={1.75} />}
        </span>
        <div className="scene-head__text">
          <p className="eyebrow">
            Cena {pad(entry.position)} de {pad(workspace.blocks.length)} · <span className="mono">{formatRange(block.source_start_us, block.source_end_us)}</span>
          </p>
          <h2 className="block-panel__title">
            {block.title}{" "}
            {prompt ? <StatusBadge state={prompt.review.state} /> : <span className="badge badge--none">Sem prompt</span>}
          </h2>
          <p className="block-panel__origin">
            {prompt ? `Texto na revisão ${prompt.revision}` : "Ainda sem texto"} · cena no Estúdio: revisão {block.revision}{" "}
            <StatusBadge state={block.review.state} compact />{" "}
            <NavLink to={paths.project(projectId, block.id)} className="link-button">
              <Clapperboard aria-hidden="true" size={13} strokeWidth={2} /> Abrir no Estúdio
            </NavLink>{" "}
            <NavLink to={paths.scene(projectId, block.id)} className="link-button">
              Abrir na tela da cena
            </NavLink>
          </p>
          {(prompt && approvedBy(prompt.review)) || approvedBy(block.review) ? (
            <p className="block-panel__origin small" data-testid="approved-by">
              {prompt && approvedBy(prompt.review) && <span>Prompt: {approvedBy(prompt.review)}. </span>}
              {approvedBy(block.review) && <span>Cena: {approvedBy(block.review, true)}.</span>}
            </p>
          ) : null}
        </div>
      </header>

      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}

      <NextStepCard steps={steps} busy={busy} run={(fn) => void run(fn)} />

      {prompt && (prompt.duration_fits ?? []).some(overClip) && (
        <Callout
          tone="warning"
          title={(prompt.duration_fits ?? []).some((f) => f.fits === false) ? "A cena não cabe num clipe" : "A cena passa da duração confirmada"}
          testId="duration-notice"
        >
          {(prompt.duration_fits ?? [])
            .filter(overClip)
            .map((f) => (
              <div key={f.model_label}>
                <p>
                  <strong>{f.model_label}:</strong> {f.message}
                </p>
                <ul className="small">
                  {f.options.map((o) => (
                    <li key={o}>{o}</li>
                  ))}
                </ul>
              </div>
            ))}
        </Callout>
      )}

      {prompt && <DurationPanel prompt={prompt} blockId={block.id} busy={busy} run={(fn) => void run(fn)} onChanged={onChanged} />}

      {prompt && <OriginNotice prompt={prompt} busy={busy} run={(fn) => void run(fn)} onChanged={onChanged} />}

      {prompt && <DoubtsPanel prompt={prompt} blockId={block.id} busy={busy} run={(fn) => void run(fn)} onChanged={onChanged} />}

      {prompt?.reading_notice && (
        <Callout tone="warning" testId="reading-notice">
          <p>{prompt.reading_notice}</p>
        </Callout>
      )}

      {prompt && <AcceptedNote prompt={prompt} />}

      <ReviewSetPanel projectId={projectId} blockId={block.id} version={`${prompt?.revision ?? 0}:${prompt?.review.state ?? ""}:${prompt?.pending_proposals ?? 0}:${entry.cast.map((c) => `${c.entity_revision}${c.entity_state}${c.variant_state ?? ""}`).join(",")}:${block.revision}:${block.review.state}:${(prompt?.reading_doubts ?? []).map((d) => d.decision?.decision ?? "-").join("")}:${(prompt?.technical_markers ?? []).length}`} onChanged={onChanged} />

      <SceneSummary
        projectId={projectId}
        block={block}
        entry={entry}
        prompt={prompt}
        workspace={workspace}
        busy={busy}
        run={(fn) => void run(fn)}
        approveReference={approveReference}
        onChanged={onChanged}
      />

      <SupersededHistory superseded={superseded} />

      {prompt &&
        proposals.map((proposal) => (
          <ProposalCard key={proposal.id} proposal={proposal} prompt={prompt} disabled={formDirty} onChanged={onChanged}>
            <ProposalCompare proposal={proposal} prompt={prompt} disabled={formDirty} onChanged={onChanged} />
          </ProposalCard>
        ))}

      {prompt && (
        <details className="prompt-fold" open={readyToApprove || undefined} data-testid="final-texts">
          <summary>
            <FileText aria-hidden="true" size={15} strokeWidth={2} /> O que vai para o Flow: texto de vídeo e texto de imagem
            <ChevronDown className="prompt-fold__chevron" aria-hidden="true" size={14} strokeWidth={2} />
          </summary>
          <PromptText prompt={prompt} />
        </details>
      )}

      <div className="prompt-folds" aria-label="Edição e detalhes">
        {prompt && (
          <details className="prompt-fold" id={editTarget(block.id)} open={fieldTrouble || undefined}>
            <summary>
              <PenLine aria-hidden="true" size={15} strokeWidth={2} /> Editar o texto (campos)
              {formDirty && <span className="tag">não salvo</span>}
              <ChevronDown className="prompt-fold__chevron" aria-hidden="true" size={14} strokeWidth={2} />
            </summary>
            <FieldsForm key={`${prompt.id}:${prompt.revision}`} prompt={prompt} mark={mark} onDirty={setFormDirty} onSaved={onChanged} />
          </details>
        )}
        <details className="prompt-fold">
          <summary>
            <Users aria-hidden="true" size={15} strokeWidth={2} /> Mudar quem aparece nesta cena
            <ChevronDown className="prompt-fold__chevron" aria-hidden="true" size={14} strokeWidth={2} />
          </summary>
          <CastEditor entry={entry} entities={entities} mark={mark} hasPrompt={!!prompt} onChanged={onChanged} />
        </details>
        {prompt && (
          <details className="prompt-fold" id={`historico-${block.id}`}>
            <summary>
              <History aria-hidden="true" size={15} strokeWidth={2} /> Versões, histórico e decisão (rejeitar ou retirar aprovação)
              <ChevronDown className="prompt-fold__chevron" aria-hidden="true" size={14} strokeWidth={2} />
            </summary>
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
            <DependencyList prompt={prompt} />
            <PromptHistory prompt={prompt} />
          </details>
        )}
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ campos, em seções

const SECTIONS: { title: string; hint: string; fields: PromptField[] }[] = [
  { title: "Quem aparece e estilo", hint: "vem da biblioteca; ajuste se precisar", fields: ["identity", "style"] },
  { title: "A cena: enquadramento, ação, câmera e duração", hint: "o que acontece e como é filmado", fields: ["composition", "action", "camera", "planned_duration_us"] },
  { title: "Quadro inicial e falas da adaptação (pt-BR)", hint: "opcionais: o quadro só vai no texto de imagem; as falas só no de vídeo", fields: ["still", "dialogue"] },
  { title: "Continuidade e o que evitar", hint: "opcional", fields: ["continuity", "negatives"] },
];

function FieldsForm({ prompt, mark, onDirty, onSaved }: { prompt: PromptView; mark: MarkDirty; onDirty: (d: boolean) => void; onSaved: () => Promise<void> }) {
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
  // Seções abertas quando falta algo obrigatório nelas (calculado sobre a revisão salva).
  const openSections = useMemo(
    () =>
      SECTIONS.map((section) =>
        section.fields.some((id) => {
          const field = PROMPT_FIELDS.find((f) => f.id === id);
          return field?.required && id !== "planned_duration_us" && String(prompt.fields[id]).trim() === "";
        }),
      ),
    [prompt.id, prompt.revision],
  );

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
      <p className="muted small">Campos com * são necessários para aprovar. Texto vazio = ainda a definir.</p>
      {SECTIONS.map((section, index) => (
        <details key={section.title} className="field-section" open={openSections[index] || undefined}>
          <summary>
            <span className="field-section__title">{section.title}</span> <span className="muted small">— {section.hint}</span>
            {section.fields.some((id) => PROMPT_FIELDS.find((f) => f.id === id)?.required && id !== "planned_duration_us" && draft[id].trim() === "") && (
              <span className="field-section__missing">
                <TriangleAlert aria-hidden="true" size={13} strokeWidth={2} /> falta preencher
              </span>
            )}
            <ChevronDown className="field-section__chevron" aria-hidden="true" size={14} strokeWidth={2} />
          </summary>
          {section.fields.map((id) => {
            const field = PROMPT_FIELDS.find((f) => f.id === id)!;
            return id === "planned_duration_us" ? (
              <label key={id} className="field field--narrow">
                <span className="field__label">
                  {field.label} (s) *<span className="field__hint">— a cena dura {formatSeconds(prompt.dependencies.block_end_us - prompt.dependencies.block_start_us)} s</span>
                </span>
                <input className="mono" inputMode="decimal" value={draft.planned_duration_us} onChange={(e) => setDraft({ ...draft, planned_duration_us: e.target.value })} />
              </label>
            ) : (
              <label key={id} className={cx("field", `field--prompt-${id}`)}>
                <span className="field__label">
                  {field.label}
                  {field.required ? " *" : ""} <span className="field__hint">— {field.hint}</span>
                  {human.has(id) && <span className="tag">seu texto</span>}
                </span>
                <textarea
                  value={draft[id]}
                  onChange={(e) => setDraft({ ...draft, [id]: e.target.value })}
                  rows={id === "identity" || id === "action" ? 4 : 2}
                  aria-invalid={field.required && draft[id].trim() === ""}
                />
              </label>
            );
          })}
        </details>
      ))}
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

// ------------------------------------------------------------------ agente (à parte)

function AgentSection({ projectId, pending, onImported }: { projectId: string; pending: number; onImported: () => Promise<void> }) {
  return (
    <details className="agent-section" open={pending > 0 || undefined}>
      <summary>
        <Sparkles aria-hidden="true" size={16} strokeWidth={2} />
        <span>
          <strong>Aprimorar com um agente (opcional)</strong> — pacote para o Claude ou outro agente e importação da proposta devolvida
        </span>
        <ChevronDown className="agent-section__chevron" aria-hidden="true" size={16} strokeWidth={2} />
      </summary>
      <div className="agent-section__body">
        <ol className="agent-steps">
          <li>
            Baixe o pacote: leva as cenas, quem aparece (nas versões exatas), as imagens da adaptação e o modelo da proposta. O vídeo não
            vai.
          </li>
          <li>Entregue ao agente e peça a proposta.json. O estúdio não chama nenhum agente nem API.</li>
          <li>Importe a proposta: importar não aprova nem troca texto; você compara campo a campo na cena e aceita só o que quiser.</li>
        </ol>
        <div className="button-row">
          <a className="btn btn--secondary" href={urls.export(projectId, "prompt-package.zip")} download>
            <Download aria-hidden="true" size={16} strokeWidth={2} />
            <span>Pacote para o agente (.zip)</span>
          </a>
          <ProposalImport projectId={projectId} onImported={onImported} />
        </div>
        <p className="muted small">
          Nada aqui gera imagem ou vídeo, usa o Flow ou chama APIs pagas. <ArrowRight aria-hidden="true" size={12} strokeWidth={2} /> Aceitar um
          campo cria uma revisão nova em rascunho, nunca aprovada.
        </p>
      </div>
    </details>
  );
}
