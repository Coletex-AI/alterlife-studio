// Percurso guiado de um item da biblioteca: Quem é → Como aparece → Imagens → Onde aparece → Conferir.
// Mostra e edita os dados que já existem (mesmo ID, revisões, aprovações e histórico). Salvar e aprovar são
// ações separadas: avançar nunca aprova nada.
import { ArrowLeft, ArrowRight, Check, ChevronDown, FileText, ImageOff, Info, Save, Trash2 } from "lucide-react";
import { useEffect, useId, useMemo, useState, type FormEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type { EntityKind, EntityPatch, EntityView, PilotExampleView, Workspace } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { approvedBy, ReviewCard, StatusBadge } from "../../components/ReviewStatus";
import { RevisionHistory } from "../../components/RevisionHistory";
import { Button, Callout, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { useReportDirty, type MarkDirty } from "../../lib/dirty";
import { ENTITY_KIND_ORDER, ENTITY_KINDS, LIBRARY_CHANGE_KINDS } from "../../lib/labels";
import { formatRange } from "../../lib/time";
import { LIBRARY_STEPS, NavLink, paths, useNavigation, type LibraryStep } from "../../navigation";
import { appearanceName, KIND_TEXT, missingParts, pad, sceneThumb, scenesOf, STEP_LABELS, stepDone } from "./model";
import { DramaticProfile } from "./DramaticProfile";
import { KIND_ICONS, NewVariantForm, PilotExample, ReferenceCard, ReferenceUpload, VariantCard } from "./parts";

interface Props {
  workspace: Workspace;
  entity: EntityView | null;
  newKind: EntityKind;
  step: LibraryStep;
  example: PilotExampleView | null;
  mark: MarkDirty;
  onChanged: () => Promise<void>;
}

export function EntityFlow({ workspace, entity, newKind, step, example, mark, onChanged }: Props) {
  const { navigate } = useNavigation();
  const projectId = workspace.project.id;
  const kind = entity?.kind ?? newKind;
  const hasScenes = workspace.blocks.length > 0;
  const index = LIBRARY_STEPS.indexOf(step);
  const previous = index > 0 ? LIBRARY_STEPS[index - 1] : undefined;
  const following = LIBRARY_STEPS[index + 1];

  const go = (target: LibraryStep, afterSave = false) => {
    if (!entity) return;
    void navigate(paths.libraryItem(projectId, entity.id, target), { afterSave });
  };
  const back = () => (previous && entity ? go(previous) : void navigate(paths.library(projectId)));
  const footer = { previous, following, go, back };

  return (
    <div className="flow">
      <header className="flow__head">
        <p className="eyebrow">
          {ENTITY_KINDS[kind].label}
          {entity?.origin === "pilot_suggestion" ? " · do exemplo do piloto, adaptável" : entity ? " · criado no estúdio" : " · novo cadastro"}
        </p>
        <h1 className="flow__title">
          {entity ? entity.name : KIND_TEXT[kind].newTitle}
          {entity && <span className="block-panel__rev mono">revisão {entity.revision}</span>}
        </h1>
        {entity && (
          <div className="flow__state">
            <StatusBadge state={entity.review.state} />
            {entity.review.state === "stale" && <span className="muted small">O cadastro mudou depois da aprovação: confira e aprove de novo.</span>}
            {approvedBy(entity.review) && (
              <span className="muted small" data-testid="approved-by">
                {approvedBy(entity.review)}.
              </span>
            )}
          </div>
        )}
      </header>

      <ol className="flow-steps-nav" aria-label="Passos do cadastro">
        {LIBRARY_STEPS.map((item, i) => {
          const done = stepDone(entity, item, hasScenes);
          const current = item === step;
          return (
            <li key={item}>
              <button
                type="button"
                className={cx("flow-steps-nav__btn", current && "is-current", done && "is-done")}
                aria-current={current ? "step" : undefined}
                disabled={!entity && !current}
                title={!entity && !current ? "Salve o primeiro passo para seguir" : undefined}
                onClick={() => go(item)}
              >
                <span className="flow-steps-nav__dot" aria-hidden="true">
                  {done && !current ? <Check size={13} strokeWidth={2.5} /> : i + 1}
                </span>
                <span>{STEP_LABELS[item]}</span>
                <span className="sr-only">{current ? " (atual)" : done ? " (feito)" : ""}</span>
              </button>
            </li>
          );
        })}
      </ol>

      {step === "quem" || !entity ? (
        <WhoStep workspace={workspace} entity={entity} kind={kind} mark={mark} onChanged={onChanged} footer={footer} />
      ) : step === "aparencia" ? (
        <AppearanceStep entity={entity} example={example} mark={mark} onChanged={onChanged} footer={footer} />
      ) : step === "imagens" ? (
        <ImagesStep entity={entity} onChanged={onChanged} footer={footer} />
      ) : step === "cenas" ? (
        <ScenesStep workspace={workspace} entity={entity} mark={mark} onChanged={onChanged} footer={footer} />
      ) : (
        <ReviewStep workspace={workspace} entity={entity} mark={mark} onChanged={onChanged} footer={footer} />
      )}
    </div>
  );
}

// ------------------------------------------------------------------ rodapé dos passos

interface Footer {
  previous?: LibraryStep;
  following?: LibraryStep;
  go: (step: LibraryStep, afterSave?: boolean) => void;
  back: () => void;
}

function StepFooter({
  footer,
  busy = false,
  dirty = false,
  invalid = false,
  optional = false,
  onSave,
  nextLabel,
  unsaved = false,
}: {
  footer: Footer;
  /** Cadastro novo: ainda não há nada salvo. */
  unsaved?: boolean;
  busy?: boolean;
  dirty?: boolean;
  invalid?: boolean;
  optional?: boolean;
  /** Salva o que estiver pendente; devolve false se não deu para salvar. */
  onSave?: () => Promise<boolean>;
  nextLabel?: string;
}) {
  async function next() {
    if (onSave && dirty) {
      const ok = await onSave();
      if (!ok) return;
      if (footer.following) footer.go(footer.following, true);
      return;
    }
    if (footer.following) footer.go(footer.following);
  }
  return (
    <div className={cx("flow-footer", dirty && "flow-footer--dirty")}>
      <Button variant="ghost" icon={ArrowLeft} onClick={footer.back}>
        {footer.previous ? `Voltar: ${STEP_LABELS[footer.previous]}` : "Voltar à Biblioteca"}
      </Button>
      <span className="flow-footer__status" aria-live="polite">
        {dirty ? "Alterações não salvas" : unsaved ? "Ainda não cadastrado" : "Tudo salvo."}
      </span>
      {optional && footer.following && !dirty && (
        <Button variant="ghost" onClick={() => footer.go(footer.following!)}>
          Pular este passo
        </Button>
      )}
      {footer.following && (
        <Button variant="primary" trailingIcon={ArrowRight} disabled={busy || invalid} onClick={() => void next()}>
          {nextLabel ?? (dirty ? `Salvar e continuar` : `Continuar: ${STEP_LABELS[footer.following]}`)}
        </Button>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ 1. quem é

interface WhoDraft {
  kind: EntityKind;
  name: string;
  identity_spec: string;
  notes: string;
}

function WhoStep({
  workspace,
  entity,
  kind,
  mark,
  onChanged,
  footer,
}: {
  workspace: Workspace;
  entity: EntityView | null;
  kind: EntityKind;
  mark: MarkDirty;
  onChanged: () => Promise<void>;
  footer: Footer;
}) {
  const notify = useToast();
  const { navigate } = useNavigation();
  const nameId = useId();
  const identityId = useId();
  const initial: WhoDraft = useMemo(
    () => ({ kind: entity?.kind ?? kind, name: entity?.name ?? "", identity_spec: entity?.identity_spec ?? "", notes: entity?.notes ?? "" }),
    [entity, kind],
  );
  const [draft, setDraft] = useState<WhoDraft>(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // O rascunho volta ao salvo só quando o item ou a revisão mudam (não a cada nova renderização).
  useEffect(() => setDraft(initial), [entity?.id, entity?.revision]);

  const patch: EntityPatch = {};
  if (entity) {
    if (draft.kind !== entity.kind) patch.kind = draft.kind;
    if (draft.name.trim() !== entity.name) patch.name = draft.name.trim();
    if (draft.identity_spec.trim() !== entity.identity_spec.trim()) patch.identity_spec = draft.identity_spec;
    if (draft.notes.trim() !== entity.notes.trim()) patch.notes = draft.notes;
  }
  const dirty = entity ? Object.keys(patch).length > 0 : draft.name.trim() !== "" || draft.identity_spec.trim() !== "" || draft.notes.trim() !== "";
  useReportDirty(mark, `who-${entity?.id ?? "novo"}`, dirty);
  const nameMissing = draft.name.trim() === "";
  const text = KIND_TEXT[draft.kind];

  async function save(): Promise<boolean> {
    if (nameMissing) {
      setError("Dê um nome ao item.");
      return false;
    }
    setBusy(true);
    setError(null);
    try {
      if (!entity) {
        const created = await api.createEntity(workspace.project.id, {
          kind: draft.kind,
          name: draft.name.trim(),
          identity_spec: draft.identity_spec,
          notes: draft.notes,
        });
        notify(`${ENTITY_KINDS[created.kind].label} “${created.name}” criado em rascunho.`);
        mark(`who-novo`, false);
        await onChanged();
        void navigate(paths.libraryItem(workspace.project.id, created.id, "aparencia"), { afterSave: true });
        return false; // a navegação já foi feita
      }
      const saved = await api.updateEntity(entity.id, entity.revision, patch);
      notify(`${ENTITY_KINDS[saved.kind].label} “${saved.name}” salvo na revisão ${saved.revision}.`);
      await onChanged();
      return true;
    } catch (failure) {
      setError(failure instanceof ApiError && failure.isConflict ? `${failure.message} Recarregue a página.` : errorMessage(failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  const touchesPrompts = entity && entity.review.state === "approved" && (patch.identity_spec !== undefined || patch.name !== undefined || patch.kind !== undefined);
  return (
    <form
      className="guided-step"
      aria-label={STEP_LABELS.quem}
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        void save().then((ok) => ok && footer.following && footer.go(footer.following, true));
      }}
    >
      <h2 className="guided-step__title">1. {STEP_LABELS.quem}</h2>
      <p className="guided-step__lead">
        O que define {text.the} e precisa ser igual em todas as cenas. O agente preenche os campos; Coletex confere e aprova.
      </p>
      {!entity && (
        <fieldset className="kind-choice">
          <legend className="field__label">Tipo</legend>
          {ENTITY_KIND_ORDER.map((option) => {
            const Icon = KIND_ICONS[option];
            return (
              <label key={option} className={cx("kind-choice__option", draft.kind === option && "is-checked")}>
                <input type="radio" name="kind" value={option} checked={draft.kind === option} onChange={() => setDraft({ ...draft, kind: option })} />
                <Icon aria-hidden="true" size={16} strokeWidth={2} />
                {ENTITY_KINDS[option].label}
              </label>
            );
          })}
        </fieldset>
      )}
      <div className="field">
        <label className="field__label" htmlFor={nameId}>
          Nome
        </label>
        <input id={nameId} value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} maxLength={120} autoFocus={!entity} aria-invalid={!!error && nameMissing} />
      </div>
      <div className="field">
        <label className="field__label" htmlFor={identityId}>
          {text.identityLabel}
        </label>
        <textarea
          id={identityId}
          value={draft.identity_spec}
          onChange={(e) => setDraft({ ...draft, identity_spec: e.target.value })}
          rows={4}
          placeholder={text.identityExample}
          aria-describedby={`${identityId}-hint`}
        />
        <p className="field__help" id={`${identityId}-hint`}>
          O exemplo em cinza some quando você escreve. Sem esta descrição o item pode ser salvo, mas ainda não pode ser aprovado.
        </p>
      </div>
      {entity && (
        <label className="field field--narrow">
          <span className="field__label">Tipo</span>
          <select value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value as EntityKind })}>
            {ENTITY_KIND_ORDER.map((option) => (
              <option key={option} value={option}>
                {ENTITY_KINDS[option].label}
              </option>
            ))}
          </select>
        </label>
      )}
      <details className="flow-more" open={draft.notes.trim() !== "" || undefined}>
        <summary>
          Notas e incertezas (opcional, não entram no prompt)
          <ChevronDown className="flow-more__chevron" aria-hidden="true" size={14} strokeWidth={2} />
        </summary>
        <label className="field">
          <span className="sr-only">Notas e incertezas</span>
          <textarea value={draft.notes} onChange={(e) => setDraft({ ...draft, notes: e.target.value })} rows={3} />
        </label>
      </details>
      {touchesPrompts && (
        <p className="savebar__warning">Ao salvar, o cadastro (e os prompts aprovados que o usam) ficam com a aprovação desatualizada.</p>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      <StepFooter
        footer={footer}
        busy={busy}
        dirty={dirty}
        invalid={nameMissing}
        onSave={save}
        nextLabel={!entity ? "Criar e continuar" : undefined}
        unsaved={!entity}
      />
    </form>
  );
}

// ------------------------------------------------------------------ 2. como aparece

function AppearanceStep({
  entity,
  example,
  mark,
  onChanged,
  footer,
}: {
  entity: EntityView;
  example: PilotExampleView | null;
  mark: MarkDirty;
  onChanged: () => Promise<void>;
  footer: Footer;
}) {
  const notify = useToast();
  const styleId = useId();
  const text = KIND_TEXT[entity.kind];
  const [style, setStyle] = useState(entity.style_spec);
  const [more, setMore] = useState(entity.variants.length > 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setStyle(entity.style_spec), [entity.id, entity.revision]);
  useEffect(() => {
    if (entity.variants.length > 0) setMore(true);
  }, [entity.variants.length]);
  const dirty = style.trim() !== entity.style_spec.trim();
  useReportDirty(mark, `style-${entity.id}`, dirty);

  async function save(): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updateEntity(entity.id, entity.revision, { style_spec: style });
      notify(`Aparência principal de “${saved.name}” salva na revisão ${saved.revision}.`);
      await onChanged();
      return true;
    } catch (failure) {
      setError(errorMessage(failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="guided-step" role="group" aria-label={STEP_LABELS.aparencia}>
      <h2 className="guided-step__title">2. {STEP_LABELS.aparencia}</h2>
      <div className="field">
        <label className="field__label" htmlFor={styleId}>
          Aparência principal
        </label>
        <textarea id={styleId} value={style} onChange={(e) => setStyle(e.target.value)} rows={3} placeholder={text.styleExample} />
        <p className="field__help">Como {text.the} aparece na maior parte das cenas da sua adaptação: estilo, cores, roupa ou forma.</p>
      </div>
      {dirty && (
        <div className="button-row">
          <Button size="sm" variant="primary" icon={Save} disabled={busy} onClick={() => void save()}>
            Salvar aparência principal
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setStyle(entity.style_spec)}>
            Descartar
          </Button>
        </div>
      )}

      <fieldset className="other-appearance">
        <legend className="other-appearance__question">{text.otherQuestion}</legend>
        <p className="muted small">{text.otherExplain}</p>
        <label className="check">
          <input type="radio" name={`mais-${entity.id}`} checked={!more} disabled={entity.variants.length > 0} onChange={() => setMore(false)} />
          Não, uma aparência basta
        </label>
        <label className="check">
          <input type="radio" name={`mais-${entity.id}`} checked={more} onChange={() => setMore(true)} />
          Sim, cadastrar outra aparência
        </label>
        {entity.variants.length > 0 && <p className="muted small">Para ficar com uma só, remova as outras aparências abaixo.</p>}
      </fieldset>

      {more && (
        <div className="appearances">
          {entity.variants.length > 0 && (
            <ul className="variant-list">
              {entity.variants.map((variant) => (
                <VariantCard key={variant.id} entity={entity} variant={variant} mark={mark} onChanged={onChanged} />
              ))}
            </ul>
          )}
          <NewVariantForm entity={entity} mark={mark} onChanged={onChanged} />
        </div>
      )}

      {example && entity.kind === "character" && (
        <details className="flow-more">
          <summary>
            Entenda com o exemplo do piloto
            <ChevronDown className="flow-more__chevron" aria-hidden="true" size={14} strokeWidth={2} />
          </summary>
          <PilotExample example={example} />
        </details>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      <StepFooter footer={footer} busy={busy} dirty={dirty} optional onSave={save} />
    </div>
  );
}

// ------------------------------------------------------------------ 3. imagens

function ImagesStep({ entity, onChanged, footer }: { entity: EntityView; onChanged: () => Promise<void>; footer: Footer }) {
  return (
    <div className="guided-step" role="group" aria-label={STEP_LABELS.imagens}>
      <h2 className="guided-step__title">3. {STEP_LABELS.imagens}</h2>
      <p className="guided-step__lead">
        Imagens que você carrega para guiar a adaptação, para o item todo ou para uma aparência. Não são frames do vídeo original:
        esses continuam no Estúdio, só como observação.
      </p>
      {entity.references.length === 0 ? (
        <div className="no-image" role="status">
          <ImageOff aria-hidden="true" size={24} strokeWidth={1.75} />
          <p>
            <strong>Ainda sem imagem de referência.</strong> Carregue uma imagem sua quando tiver; o cadastro pode seguir sem ela.
          </p>
        </div>
      ) : (
        <ul className="reference-grid reference-grid--large">
          {entity.references.map((reference) => (
            <ReferenceCard key={reference.id} entity={entity} reference={reference} onChanged={onChanged} />
          ))}
        </ul>
      )}
      <ReferenceUpload entity={entity} onChanged={onChanged} />
      <StepFooter footer={footer} optional />
    </div>
  );
}

// ------------------------------------------------------------------ 4. onde aparece

function ScenesStep({
  workspace,
  entity,
  mark,
  onChanged,
  footer,
}: {
  workspace: Workspace;
  entity: EntityView;
  mark: MarkDirty;
  onChanged: () => Promise<void>;
  footer: Footer;
}) {
  const notify = useToast();
  const initial = useMemo(() => new Map(entity.blocks.map((b) => [b.block_id, b.variant_id ?? ""])), [entity.blocks]);
  const [links, setLinks] = useState<Map<string, string>>(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setLinks(new Map(initial)), [initial]);
  const dirty = links.size !== initial.size || [...links].some(([id, variant]) => initial.get(id) !== variant);
  useReportDirty(mark, `scenes-${entity.id}`, dirty);

  function toggle(blockId: string) {
    setLinks((current) => {
      const next = new Map(current);
      if (next.has(blockId)) next.delete(blockId);
      else next.set(blockId, "");
      return next;
    });
  }

  async function save(): Promise<boolean> {
    setBusy(true);
    setError(null);
    try {
      const ordered = workspace.blocks.filter((b) => links.has(b.id));
      await api.setEntityBlocks(
        entity.id,
        ordered.map((b) => ({ block_id: b.id, variant_id: links.get(b.id) || null })),
      );
      notify(`${entity.name}: aparece em ${ordered.length} cena(s).`);
      await onChanged();
      return true;
    } catch (failure) {
      setError(errorMessage(failure));
      return false;
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="guided-step" role="group" aria-label={STEP_LABELS.cenas}>
      <h2 className="guided-step__title">4. {STEP_LABELS.cenas}</h2>
      {workspace.blocks.length === 0 ? (
        <Callout tone="info" title="Este projeto ainda não tem cenas.">
          <p>
            As cenas são os blocos do vídeo importado. Quando houver vídeo, volte aqui para dizer em quais cenas {KIND_TEXT[entity.kind].the} aparece.
            O cadastro pode ser salvo e aprovado sem isso.
          </p>
        </Callout>
      ) : (
        <>
          <p className="guided-step__lead">
            Marque as cenas em que {KIND_TEXT[entity.kind].the} aparece{entity.variants.length > 0 ? " e qual aparência vale em cada uma" : ""}. Isso
            não muda a revisão das cenas no Estúdio; prompts aprovados dessas cenas ficam desatualizados quando o elenco muda.
          </p>
          <ul className="scene-links">
            {workspace.blocks.map((block) => {
              const linked = links.has(block.id);
              const thumb = sceneThumb(workspace, block);
              return (
                <li key={block.id} className={cx("scene-link", linked && "is-linked")}>
                  <label className="scene-link__check">
                    <input type="checkbox" checked={linked} onChange={() => toggle(block.id)} />
                    <span className="scene-link__thumb" aria-hidden="true">
                      {thumb ? <img src={urls.asset(thumb)} alt="" loading="lazy" /> : <ImageOff size={16} strokeWidth={1.75} />}
                    </span>
                    <span className="scene-link__text">
                      <span className="mono">Cena {pad(block.position)}</span>
                      <span className="scene-link__title">{block.title}</span>
                      <span className="mono muted small">{formatRange(block.source_start_us, block.source_end_us)}</span>
                    </span>
                  </label>
                  {linked && entity.variants.length > 0 && (
                    <select
                      aria-label={`Aparência na cena ${pad(block.position)}`}
                      value={links.get(block.id) ?? ""}
                      onChange={(e) => setLinks((current) => new Map(current).set(block.id, e.target.value))}
                    >
                      <option value="">Aparência principal</option>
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
          {dirty && (
            <div className="button-row">
              <Button variant="primary" icon={Save} disabled={busy} onClick={() => void save()}>
                Salvar cenas
              </Button>
              <Button variant="ghost" onClick={() => setLinks(new Map(initial))}>
                Descartar
              </Button>
            </div>
          )}
        </>
      )}
      {error && <p className="field-error">{error}</p>}
      <StepFooter footer={footer} busy={busy} dirty={dirty} optional={workspace.blocks.length === 0} onSave={save} />
    </div>
  );
}

// ------------------------------------------------------------------ 5. conferir

function ReviewStep({ workspace, entity, mark, onChanged, footer }: { workspace: Workspace; entity: EntityView; mark: MarkDirty; onChanged: () => Promise<void>; footer: Footer }) {
  const notify = useToast();
  const confirm = useConfirm();
  const { navigate } = useNavigation();
  const projectId = workspace.project.id;
  const hasScenes = workspace.blocks.length > 0;
  const missing = missingParts(entity, hasScenes);
  const label = `${ENTITY_KINDS[entity.kind].label} “${entity.name}”`;
  const firstScene = entity.blocks[0]?.block_id ?? null;
  const appearances = [null, ...entity.variants];

  async function remove() {
    const ok = await confirm({
      title: `Remover ${label} da biblioteca?`,
      body: (
        <ul className="dialog__list">
          <li>Sai da biblioteca e das cenas; as aparências e imagens dele também saem.</li>
          <li>Prompts que usavam este item ficam com a aprovação desatualizada.</li>
          <li>O histórico guarda todas as revisões.</li>
        </ul>
      ),
      confirmLabel: "Remover item",
      tone: "danger",
    });
    if (!ok) return;
    try {
      await api.deleteEntity(entity.id, entity.revision);
      notify(`${label} removido.`, "info");
      await onChanged();
      void navigate(paths.library(projectId), { afterSave: true });
    } catch (failure) {
      notify(errorMessage(failure), "info");
    }
  }

  return (
    <div className="guided-step" role="group" aria-label={STEP_LABELS.conferir}>
      <h2 className="guided-step__title">5. {STEP_LABELS.conferir}</h2>

      <section className="entity-summary" aria-label="Resumo do cadastro">
        <div className="entity-summary__who">
          <h3>Quem é</h3>
          {entity.identity_spec.trim() ? <p>{entity.identity_spec}</p> : <p className="muted">Ainda sem descrição.</p>}
          <NavLink to={paths.libraryItem(projectId, entity.id, "quem")} className="link-button">
            Editar
          </NavLink>
        </div>

        <div className="entity-summary__appearances">
          <h3>Aparências ({appearances.length})</h3>
          <ul className="appearance-cards">
            {appearances.map((variant) => {
              const images = entity.references.filter((r) => (r.variant_id ?? null) === (variant?.id ?? null) && r.review.state !== "rejected");
              const image = images.find((r) => r.asset.availability === "available");
              const scenes = scenesOf(entity, variant);
              return (
                <li key={variant?.id ?? "principal"} className="appearance-card">
                  <div className="appearance-card__image">
                    {image ? (
                      <ImagePreview src={urls.asset(image.asset.id)} alt={image.caption || `Imagem de ${appearanceName(entity, variant?.id)}`} images={images.filter(r => r.asset.availability === "available").map(r => ({ src: urls.asset(r.asset.id), alt: r.caption || entity.name, caption: `${entity.name} · ${r.caption || "referência"} · Biblioteca` }))} />
                    ) : (
                      <span className="appearance-card__noimage">
                        <ImageOff aria-hidden="true" size={18} strokeWidth={1.75} />
                        Sem imagem da adaptação
                      </span>
                    )}
                  </div>
                  <div className="appearance-card__body">
                    <p className="appearance-card__name">
                      {variant ? variant.name : entity.variants.length > 0 ? "Aparência principal" : "Única aparência"}
                      {variant && <StatusBadge state={variant.review.state} feminine compact />}
                    </p>
                    <p className="small">
                      {variant ? variant.variant_spec || <em className="muted">o que muda ainda não foi descrito</em> : entity.style_spec || <em className="muted">ainda sem descrição</em>}
                    </p>
                    <p className="muted small">
                      {scenes.length > 0 ? `Cenas ${scenes.map(pad).join(", ")}` : "Nenhuma cena"} · {images.length} imagem(ns)
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
          <p className="muted small">
            <Info aria-hidden="true" size={13} strokeWidth={2} /> Este é o resultado do cadastro. Nenhuma imagem ou vídeo é gerado aqui: as imagens
            mostradas são as que você carregou.
          </p>
        </div>
      </section>

      {missing.length > 0 ? (
        <Callout tone="warning" title="O que falta revisar" testId="missing">
          <ul>
            {missing.map((item) => (
              <li key={item.text}>
                {item.text}{" "}
                {item.step !== "conferir" && (
                  <NavLink to={paths.libraryItem(projectId, entity.id, item.step)} className="link-button">
                    Ir para “{STEP_LABELS[item.step]}”
                  </NavLink>
                )}
              </li>
            ))}
          </ul>
        </Callout>
      ) : (
        <Callout tone="success" title="Cadastro pronto para os prompts.">
          <p>O item, as aparências e as imagens estão aprovados.</p>
        </Callout>
      )}

      <section className="approvals" aria-label="Aprovações">
        <h3>Aprovações</h3>
        <p className="muted small">Cada parte é aprovada na revisão exata que você vê. Salvar e aprovar são ações separadas.</p>
        <ReviewCard
          subjectType="library_entity"
            decideIn={paths.inboxItem(entity.id)}
          subjectId={entity.id}
          revision={entity.revision}
          review={entity.review}
          label={label}
          title="Cadastro"
          blockers={entity.identity_spec.trim() ? [] : ["Descreva quem é (passo 1) e salve."]}
          onDecided={onChanged}
        />
        {entity.variants.map((variant) => (
          <ReviewCard
            key={variant.id}
            compact
            subjectType="library_variant"
            decideIn={paths.inboxItem(entity.id)}
            subjectId={variant.id}
            revision={variant.revision}
            review={variant.review}
            label={`Aparência “${variant.name}”`}
            feminine
            title={`Aparência “${variant.name}”`}
            blockers={variant.variant_spec.trim() ? [] : ["Diga o que muda nesta aparência (passo 2)."]}
            onDecided={onChanged}
          />
        ))}
        {entity.references.map((reference) => (
          <ReviewCard
            key={reference.id}
            compact
            subjectType="library_reference"
            decideIn={paths.inboxItem(entity.id)}
            subjectId={reference.id}
            revision={reference.revision}
            review={reference.review}
            label={`Imagem ${reference.caption ? `“${reference.caption}”` : `“${reference.asset.original_name ?? "de referência"}”`}`}
            feminine
            title={`Imagem ${reference.caption ? `“${reference.caption}”` : ""} · ${appearanceName(entity, reference.variant_id)}`}
            blockers={reference.asset.availability === "available" ? [] : ["O arquivo da imagem não está disponível."]}
            onDecided={onChanged}
          />
        ))}
      </section>

      {entity.kind === "character" && <DramaticProfile entity={entity} mark={mark} />}

      <div className="flow-next">
        <NavLink to={paths.prompts(projectId, firstScene)} className="btn btn--secondary">
          <FileText aria-hidden="true" size={16} strokeWidth={2} />
          <span>Preparar os prompts{firstScene ? ` (a partir da cena ${pad(entity.blocks[0]!.position)})` : ""}</span>
        </NavLink>
        <NavLink to={paths.library(projectId)} className="btn btn--ghost">
          <span>Voltar à Biblioteca</span>
        </NavLink>
        {/* T67 (Coletex, 12/10: "não tem nenhuma opção de remover nada"): à vista, não mais dentro de "opções avançadas". */}
        <Button variant="ghost" icon={Trash2} onClick={() => void remove()}>
          Remover da biblioteca…
        </Button>
      </div>

      <details className="flow-more">
        <summary>
          Histórico deste item
          <ChevronDown className="flow-more__chevron" aria-hidden="true" size={14} strokeWidth={2} />
        </summary>
        <RevisionHistory title="Histórico deste item" revision={entity.revision} load={() => api.entityRevisions(entity.id)} changeLabels={LIBRARY_CHANGE_KINDS} />
      </details>
      <StepFooter footer={footer} />
    </div>
  );
}
