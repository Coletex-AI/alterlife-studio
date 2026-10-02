// Página de Prompts do projeto: Escolher cena → Conferir personagens e referências → Preparar texto → Revisar.
// O prompt é só texto, montado de forma determinística a partir da cena e de quem aparece nela; nada aqui gera
// imagem ou vídeo (a geração pelo Flow fica para a etapa 5). Agente e propostas ficam numa seção à parte.
import { ArrowRight, Check, ChevronDown, Clapperboard, Download, FileText, ImageOff, RefreshCw, Save, Sparkles, TriangleAlert, Wand2 } from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type { AdaptationOverview, BlockPromptEntry, BlockView, CastMember, EntityView, PromptField, PromptView, ProposalView, Workspace } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { ReviewCard, ReviewMeter, StatusBadge } from "../../components/ReviewStatus";
import { Button, Callout, cx, EmptyState, Kbd } from "../../components/ui";
import { useDirtySet, useReportDirty, type MarkDirty } from "../../lib/dirty";
import { PROMPT_FIELDS } from "../../lib/labels";
import { formatRange, formatSeconds } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useLeaveGuard, useNavigation } from "../../navigation";
import { sceneThumb } from "../library/model";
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
  VisualGuides,
  type FieldsDraft,
} from "./parts";

const pad = (n: number) => String(n).padStart(2, "0");

interface Props {
  projectId: string;
  blockId?: string;
}

export function PromptsPage({ projectId, blockId }: Props) {
  const workspace = useResource(() => api.getProject(projectId), projectId);
  const board = useResource(() => api.promptsBoard(projectId), `${projectId}:prompts`);
  const proposals = useResource(() => api.listProposals(projectId, "pending"), `${projectId}:propostas`);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:biblioteca`);
  const overview = useResource<AdaptationOverview>(() => api.adaptationOverview(projectId), `${projectId}:resumo`);
  const { dirty, mark } = useDirtySet(() => undefined);
  const { navigate } = useNavigation();
  useLeaveGuard(dirty);

  const reloadAll = async () => {
    await Promise.all([board.reload(), proposals.reload(), library.reload(), overview.reload()]);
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
        <ProjectCrumbs projectId={projectId} name={ws.project.name} page="Prompts" />
        <ProjectNav projectId={projectId} area="prompts" blockId={entry?.block_id} overview={overview.data} />
      </header>

      <div className="page-header">
        <div>
          <h1>Prompts</h1>
          <p className="page-header__lead">
            O texto que descreve cada cena para uma geração futura. Aqui você só prepara e revisa o texto: nada gera imagem ou vídeo, e a
            geração pelo Flow ainda não está ligada (etapa 5).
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

interface Issue {
  text: string;
  to: string;
  action: string;
}

/** O que impede a aprovação vindo da cena e da biblioteca, com o lugar para resolver. */
export function sceneIssues(projectId: string, block: BlockView, cast: CastMember[]): Issue[] {
  const issues: Issue[] = [];
  if (block.review.state !== "approved") {
    issues.push({ text: `A cena ${pad(block.position)} ainda não foi aprovada no Estúdio.`, to: paths.project(projectId, block.id), action: "Abrir no Estúdio" });
  }
  for (const member of cast) {
    if (member.entity_state !== "approved") {
      issues.push({
        text: `“${member.name}” ainda não foi aprovado na Biblioteca${member.entity_state === "stale" ? " (mudou depois da aprovação)" : ""}.`,
        to: paths.libraryItem(projectId, member.entity_id, "conferir"),
        action: "Resolver na Biblioteca",
      });
    }
    if (member.variant_id && member.variant_state && member.variant_state !== "approved") {
      issues.push({
        text: `A aparência “${member.variant_name}” de “${member.name}” ainda não foi aprovada.`,
        to: paths.libraryItem(projectId, member.entity_id, "conferir"),
        action: "Resolver na Biblioteca",
      });
    }
    for (const ref of member.references) {
      if (ref.state !== "approved") {
        issues.push({
          text: `A imagem ${ref.caption ? `“${ref.caption}” ` : ""}de “${member.name}” ainda não foi aprovada.`,
          to: paths.libraryItem(projectId, member.entity_id, "imagens"),
          action: "Resolver na Biblioteca",
        });
      }
    }
  }
  return issues;
}

interface PanelProps {
  entry: BlockPromptEntry;
  block: BlockView;
  workspace: Workspace;
  entities: EntityView[];
  proposals: ProposalView[];
  mark: MarkDirty;
  onChanged: () => Promise<void>;
}

function ScenePanel({ entry, block, workspace, entities, proposals, mark, onChanged }: PanelProps) {
  const notify = useToast();
  const confirm = useConfirm();
  const projectId = workspace.project.id;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formDirty, setFormDirty] = useState(false);
  const prompt = entry.prompt ?? null;
  const label = `Prompt da cena ${pad(entry.position)}`;
  const issues = sceneIssues(projectId, block, entry.cast);
  const thumb = sceneThumb(workspace, block);

  const steps = [
    { label: "Escolher cena", done: true },
    { label: "Conferir personagens e referências", done: issues.length === 0 },
    { label: "Preparar texto", done: !!prompt },
    { label: "Revisar", done: prompt?.review.state === "approved" },
  ];
  const current = steps.findIndex((s) => !s.done);

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const created = await api.createPrompt(block.id, { expected_block_revision: entry.revision, entity_versions: castVersions(entry.cast) });
      notify(`${label} preparado (revisão ${created.revision}): revise e complete antes de aprovar.`);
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
            {block.title} {prompt && <span className="block-panel__rev mono">prompt revisão {prompt.revision}</span>}
          </h2>
          <p className="block-panel__origin">
            Cena no Estúdio: revisão {block.revision} · <StatusBadge state={block.review.state} />{" "}
            <NavLink to={paths.project(projectId, block.id)} className="link-button">
              <Clapperboard aria-hidden="true" size={13} strokeWidth={2} /> Abrir no Estúdio
            </NavLink>
          </p>
        </div>
      </header>

      <ol className="prompt-sequence" aria-label="Sequência desta cena">
        {steps.map((step, index) => (
          <li
            key={step.label}
            className={cx("prompt-sequence__step", step.done && "is-done", index === current && "is-current")}
            aria-current={index === current ? "step" : undefined}
          >
            <span className="prompt-sequence__dot" aria-hidden="true">
              {step.done ? <Check size={12} strokeWidth={2.5} /> : index + 1}
            </span>
            {step.label}
            <span className="sr-only">{step.done ? " (feito)" : index === current ? " (agora)" : ""}</span>
          </li>
        ))}
      </ol>

      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}

      <section className="prompt-step" aria-labelledby={`passo-conferir-${block.id}`}>
        <h3 className="prompt-step__title" id={`passo-conferir-${block.id}`}>
          2. Conferir personagens e referências
        </h3>
        {issues.length > 0 ? (
          <Callout tone="warning" title="Antes de aprovar, resolva:" testId="scene-issues">
            <ul className="issue-list">
              {issues.map((issue) => (
                <li key={issue.text}>
                  {issue.text}{" "}
                  <NavLink to={issue.to} className="link-button">
                    {issue.action}
                  </NavLink>
                </li>
              ))}
            </ul>
            <p className="small">O texto pode ser preparado e editado agora; só a aprovação espera.</p>
          </Callout>
        ) : entry.cast.length === 0 ? (
          <p className="muted small">Ninguém da biblioteca está ligado a esta cena. O texto pode ser preparado assim mesmo.</p>
        ) : (
          <p className="ok-line">
            <Check aria-hidden="true" size={14} strokeWidth={2.5} /> Cena e itens aprovados.
          </p>
        )}
        <CastEditor entry={entry} entities={entities} mark={mark} hasPrompt={!!prompt} onChanged={onChanged} />
        <VisualGuides block={block} entry={entry} prompt={prompt} />
      </section>

      <section className="prompt-step" aria-labelledby={`passo-texto-${block.id}`}>
        <h3 className="prompt-step__title" id={`passo-texto-${block.id}`}>
          3. Preparar texto {prompt && <StatusBadge state={prompt.review.state} />}
        </h3>
        {!prompt ? (
          <div className="prompt-empty">
            <p className="prompt-empty__title">Esta cena ainda não tem prompt.</p>
            <p className="muted small">
              O estúdio monta o texto a partir da cena e de quem aparece nela, sem inventar dados: a câmera fica em branco para você
              decidir, e o frame original entra só como guia de enquadramento. É só texto; nada é gerado.
            </p>
            <Button variant="primary" icon={Wand2} disabled={busy} onClick={() => void create()}>
              Preparar prompt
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
                    Preparar o texto de novo…
                  </Button>
                </div>
              </Callout>
            )}
            <PromptText prompt={prompt} />
          </>
        )}
      </section>

      {prompt && (
        <section className="prompt-step" aria-labelledby={`passo-revisar-${block.id}`}>
          <h3 className="prompt-step__title" id={`passo-revisar-${block.id}`}>
            4. Revisar
          </h3>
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
          <FieldsForm prompt={prompt} mark={mark} onDirty={setFormDirty} onSaved={onChanged} />
          <DependencyList prompt={prompt} />
          <PromptHistory prompt={prompt} />
        </section>
      )}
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
