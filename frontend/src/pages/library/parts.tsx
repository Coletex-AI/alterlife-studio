// Peças da Biblioteca usadas no percurso e nos cartões: exemplo do piloto, imagens de referência e aparências.
import { Box, ChevronDown, ImageOff, ImagePlus, Info, MapPin, Plus, Save, Trash2, User, type LucideIcon } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { EntityKind, EntityView, PilotExampleView, ReferenceView, VariantView } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { ReviewCard, StatusBadge } from "../../components/ReviewStatus";
import { Button, Callout, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { useReportDirty, type MarkDirty } from "../../lib/dirty";
import { formatSeconds } from "../../lib/time";
import { paths } from "../../navigation";
import { appearanceName, KIND_TEXT, pad, scenesOf } from "./model";

export const KIND_ICONS: Record<EntityKind, LucideIcon> = { character: User, setting: MapPin, prop: Box };

const MAX_IMAGE_BYTES = 25 * 1024 * 1024;
export const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];

export function checkImage(file: File): string | null {
  if (!IMAGE_TYPES.includes(file.type)) return `“${file.name}” não é PNG, JPEG nem WebP.`;
  if (file.size > MAX_IMAGE_BYTES) return `“${file.name}” tem mais de 25 MB. Reduza o tamanho e envie de novo.`;
  return null;
}

// ------------------------------------------------------------------ exemplo do piloto

/**
 * "Entenda este exemplo": dois frames do vídeo de referência lado a lado. Ensinam o conceito de aparência;
 * não são imagens geradas, nem aprovadas, nem um resultado garantido.
 */
export function PilotExample({ example }: { example: PilotExampleView }) {
  return (
    <section className="pilot-example" aria-label="Entenda este exemplo">
      <div className="pilot-example__frames">
        {example.frames.map((frame) => (
          <figure key={frame.time_us} className="pilot-example__frame">
            {frame.asset_id && frame.availability === "available" ? (
              <ImagePreview src={urls.asset(frame.asset_id)} alt={`${frame.label}: frame do vídeo de referência em ${formatSeconds(frame.time_us, 0)} s`} images={example.frames.filter(f => f.asset_id && f.availability === "available").map(f => ({ src: urls.asset(f.asset_id!), alt: f.label, caption: `${f.label} · ${formatSeconds(f.time_us, 0)} s · referência original` }))} />
            ) : (
              <span className="pilot-example__missing" role="img" aria-label={`${frame.label}: frame ausente`}>
                <ImageOff aria-hidden="true" size={22} strokeWidth={1.75} />
                Frame ausente ({frame.file_name})
              </span>
            )}
            <figcaption>
              <strong>{frame.label}</strong>
              <span className="mono">{formatSeconds(frame.time_us, 0)} s</span>
              <span className="guide-tag guide-tag--original">frame da referência</span>
            </figcaption>
          </figure>
        ))}
      </div>
      <div className="pilot-example__text">
        <p>
          No vídeo original, a personagem verde em forma de 6 aparece com um corpo e um vestido; depois da bebida, aparece
          esguia, de vestido preto. São <strong>duas aparências da mesma personagem</strong> naquela história.
        </p>
        <p>
          Na sua adaptação, você pode manter essas duas aparências, criar outras ou usar só uma. Cada aparência a mais é uma
          variante do mesmo personagem, não um personagem novo.
        </p>
        <p className="muted small">
          <Info aria-hidden="true" size={13} strokeWidth={2} /> Estas imagens são frames do vídeo de referência. Não foram geradas
          nem aprovadas, e não viram imagens da sua adaptação.
        </p>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ imagens de referência

function variantOptions(entity: EntityView) {
  return [
    { value: "", label: KIND_TEXT[entity.kind].whole },
    ...entity.variants.map((v) => ({ value: v.id, label: `Aparência “${v.name}”` })),
  ];
}

/** Carregar imagens para o item ou para uma aparência. Cada imagem nasce em rascunho. */
export function ReferenceUpload({ entity, onChanged }: { entity: EntityView; onChanged: () => Promise<void> }) {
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
        const result = await api.uploadImage(entity.project_id, file, file.name);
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
    <div className="reference-upload">
      <div className="field-row">
        <label className="field">
          <span className="field__label">Vale para</span>
          <select value={variantId} onChange={(e) => setVariantId(e.target.value)}>
            {variantOptions(entity).map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="field field--grow">
          <span className="field__label">Legenda (opcional)</span>
          <input value={caption} onChange={(e) => setCaption(e.target.value)} maxLength={500} placeholder="ex.: de frente, luz suave" />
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
      <label htmlFor={inputId} className={cx("btn", "btn--primary", busy && "is-disabled")} aria-disabled={busy}>
        <ImagePlus aria-hidden="true" size={16} strokeWidth={2} />
        <span>{busy ? "Enviando…" : "Carregar imagens…"}</span>
      </label>
      <p className="muted small">PNG, JPEG ou WebP, até 25 MB cada. O tipo é conferido pelo conteúdo do arquivo.</p>
      {error && (
        <Callout tone="error" role="alert" className="callout--compact">
          <p>{error}</p>
        </Callout>
      )}
    </div>
  );
}

/** Imagem da adaptação com miniatura grande, legenda, a aparência para a qual vale e a revisão. */
export function ReferenceCard({ entity, reference, onChanged }: { entity: EntityView; reference: ReferenceView; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const confirm = useConfirm();
  const replaceId = useId();
  const [caption, setCaption] = useState(reference.caption);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setCaption(reference.caption), [reference.id, reference.revision, reference.caption]);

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
      const result = await api.uploadImage(entity.project_id, file, file.name);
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
    <li id={`library-image-${reference.id}`} tabIndex={-1} className={cx("reference", `reference--${reference.review.state}`)}>
      <div className="reference__image">
        {available ? (
          <ImagePreview src={urls.asset(reference.asset.id)} alt={reference.caption || `Referência de ${entity.name}`} images={entity.references.filter(r => r.asset.availability === "available" && r.variant_id === reference.variant_id).map(r => ({ src: urls.asset(r.asset.id), alt: r.caption || `Referência de ${entity.name}`, caption: `${entity.name} · ${r.caption || "referência"} · Biblioteca` }))} />
        ) : (
          <span className="frames__missing">arquivo ausente</span>
        )}
        <span className="reference__tag">sua adaptação</span>
      </div>
      <div className="reference__body">
        <p className="reference__for">
          <strong>Vale para:</strong> {appearanceName(entity, reference.variant_id)}
        </p>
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
            onChange={(e) =>
              void update({ variant_id: e.target.value || null }, e.target.value ? "Imagem passou para a aparência" : "Imagem passou a valer para o item todo")
            }
          >
            {variantOptions(entity).map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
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
          decideIn={paths.inboxItem(entity.id)}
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

// ------------------------------------------------------------------ aparências (variantes)

/** Uma aparência a mais do mesmo item: o que muda, cenas em que é usada, edição e revisão própria. */
export function VariantCard({
  entity,
  variant,
  mark,
  onChanged,
  open = false,
}: {
  entity: EntityView;
  variant: VariantView;
  mark: MarkDirty;
  onChanged: () => Promise<void>;
  open?: boolean;
}) {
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
  const label = `Aparência “${variant.name}”`;
  const scenes = scenesOf(entity, variant);
  const images = entity.references.filter((r) => r.variant_id === variant.id);

  async function save(event?: FormEvent) {
    event?.preventDefault();
    if (!dirty || !draft.name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updateVariant(variant.id, variant.revision, patch);
      notify(`Aparência “${saved.name}” salva na revisão ${saved.revision}.`);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    const ok = await confirm({
      title: `Remover a aparência “${variant.name}”?`,
      body: "As cenas que a usavam passam para a aparência principal; imagens ligadas só a ela deixam de entrar nos prompts. Prompts que dependiam dela ficam com a aprovação desatualizada. O histórico guarda a revisão.",
      confirmLabel: "Remover aparência",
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
      <details open={open || dirty || undefined}>
        <summary className="variant__summary">
          <span className="variant__name">{variant.name}</span>
          <StatusBadge state={variant.review.state} feminine />
          <span className="muted small">{scenes.length > 0 ? `cenas ${scenes.map(pad).join(", ")}` : "nenhuma cena ainda"}</span>
          <span className="muted small">{images.length} imagem(ns)</span>
          <ChevronDown className="variant__chevron" aria-hidden="true" size={14} strokeWidth={2} />
        </summary>
        <form className="variant__form" onSubmit={(event) => void save(event)} aria-label={`Editar a aparência “${variant.name}”`}>
          <label className="field">
            <span className="field__label">Nome da aparência</span>
            <input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} maxLength={120} />
          </label>
          <label className="field">
            <span className="field__label">O que muda em relação à aparência principal</span>
            <textarea value={draft.variant_spec} onChange={(e) => setDraft({ ...draft, variant_spec: e.target.value })} rows={3} />
          </label>
          <label className="field">
            <span className="field__label">Notas (não entram no prompt)</span>
            <textarea value={draft.notes} onChange={(e) => setDraft({ ...draft, notes: e.target.value })} rows={2} />
          </label>
          <div className="button-row">
            <Button type="submit" size="sm" variant="primary" icon={Save} disabled={busy || !dirty || !draft.name.trim()}>
              Salvar aparência
            </Button>
            <Button
              size="sm"
              variant="ghost"
              disabled={!dirty}
              onClick={() => setDraft({ name: variant.name, variant_spec: variant.variant_spec, notes: variant.notes })}
            >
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
          decideIn={paths.inboxItem(entity.id)}
          subjectId={variant.id}
          revision={variant.revision}
          review={variant.review}
          label={label}
          feminine
          title="Revisão da aparência"
          dirty={dirty}
          blockers={variant.variant_spec.trim() ? [] : ["Diga o que muda nesta aparência e salve."]}
          onDecided={onChanged}
        />
      </details>
    </li>
  );
}

/** Acrescentar outra aparência ao mesmo item. */
export function NewVariantForm({ entity, mark, onChanged }: { entity: EntityView; mark: MarkDirty; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const [name, setName] = useState("");
  const [spec, setSpec] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useReportDirty(mark, `new-variant-${entity.id}`, name.trim() !== "" || spec.trim() !== "");

  async function add(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("Dê um nome a esta aparência.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api.addVariant(entity.id, { name: name.trim(), variant_spec: spec });
      notify(`Aparência “${created.name}” criada em rascunho.`);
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
    <form className="variant-new" onSubmit={(event) => void add(event)} aria-label="Nova aparência">
      <label className="field">
        <span className="field__label">Nome da aparência</span>
        <input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} placeholder={KIND_TEXT[entity.kind].variantExample} />
      </label>
      <label className="field">
        <span className="field__label">O que muda</span>
        <textarea value={spec} onChange={(e) => setSpec(e.target.value)} rows={2} placeholder="ex.: outra roupa, outro penteado, outra forma" />
      </label>
      <div className="button-row">
        <Button type="submit" icon={Plus} disabled={busy}>
          Acrescentar aparência
        </Button>
      </div>
      {error && <p className="field-error">{error}</p>}
    </form>
  );
}
