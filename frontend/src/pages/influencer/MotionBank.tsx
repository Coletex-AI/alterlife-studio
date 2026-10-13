// Banco de movimentos (drivers) do Influencer: vídeo curto local de dança ou gesto, com origem, direitos, trecho de
// 3–10 s, miniatura e folha de quadros. “Só pesquisa” fica visível, mas nunca vai para um post. Não é scraper: o
// arquivo é escolhido no computador e enviado ao estúdio local.
import { Clapperboard, Scissors, Upload } from "lucide-react";
import { useId, useRef, useState, type FormEvent } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { MotionChecks, MotionKind, MotionRights, MotionView } from "../../api/types";
import { ArchiveButton } from "../../components/ArchiveButton";
import { useToast } from "../../components/feedback";
import { Button, EmptyState, Section, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { DIRECTOR_LABELS } from "../../lib/labels";
import { formatSeconds, formatSecondsInput, parseTimeToUs } from "../../lib/time";
import { RIGHTS_OPTIONS } from "./shared";
import { MotionGallery, PexelsSearchPanel } from "./MotionGallery";
import { CropVertical, MotionLinkImport } from "./MotionLink";
import { paths, useNavigation } from "../../navigation";

const CHECKS: { key: keyof MotionChecks; label: string }[] = [
  { key: "full_body", label: "Corpo inteiro visível (cabeça aos pés)" },
  { key: "single_person", label: "Uma pessoa só" },
  { key: "no_cuts", label: "Sem cortes (performance contínua)" },
  { key: "anonymous_person", label: "Pessoa anônima (não é figura pública)" },
];

export function MotionUsable({ motion }: { motion: MotionView }) {
  return motion.compat.usable ? (
    <span className="ws-badge ws-badge--ok">pode ir para post</span>
  ) : (
    <span className={cx("ws-badge", motion.rights === "research_only" ? "ws-badge--danger" : "ws-badge--warn")}>
      {motion.rights === "research_only" ? "só pesquisa · nunca vai para post" : "impedido"}
    </span>
  );
}

export function MotionImport({ projectId, onImported }: { projectId: string; onImported: () => Promise<void> }) {
  const notify = useToast();
  const formId = useId();
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState<MotionKind>("danca");
  const [rights, setRights] = useState<MotionRights | "">("");
  const [origin, setOrigin] = useState("");
  const [performer, setPerformer] = useState("");
  const [rightsNote, setRightsNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!file || !rights) {
      setError(!file ? "Escolha o vídeo." : "Diga de quem são os direitos do vídeo.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const motion = await api.importInfluencerMotion(projectId, file, { title: title.trim() || file.name, kind, rights, origin, performer, rightsNote });
      notify(`Movimento “${motion.title}” importado. Confira o trecho e o corpo inteiro.`, "success");
      form.reset();
      setFile(null);
      setTitle("");
      setRights("");
      setOrigin("");
      setPerformer("");
      setRightsNote("");
      await onImported();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
    <MotionLinkImport projectId={projectId} onImported={onImported} />
    <form className="influencer-import" onSubmit={(e) => void submit(e)} aria-labelledby={`${formId}-title`} data-testid="motion-import">
      <h3 id={`${formId}-title`}>Ou subir arquivo</h3>
      <div className="field-row">
        <label className="field">
          <span className="field__label">Vídeo (original até 180 s; Flow Omni corta em até 10 s, outros motores exigem 4–10 s)</span>
          <input type="file" accept="video/*" onChange={(e) => setFile(e.target.files?.[0] ?? null)} data-testid="motion-file" />
        </label>
        <label className="field">
          <span className="field__label">Nome</span>
          <input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} placeholder="ex.: giro do bigode" />
        </label>
        <label className="field field--narrow">
          <span className="field__label">Tipo</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as MotionKind)}>
            <option value="danca">Dança</option>
            <option value="gesto">Gesto</option>
          </select>
        </label>
      </div>
      <fieldset className="influencer-rights">
        <legend className="field__label">Direitos do vídeo</legend>
        {RIGHTS_OPTIONS.map((o) => (
          <label key={o.value} className="influencer-rights__option">
            <input type="radio" name={`${formId}-rights`} value={o.value} checked={rights === o.value} onChange={() => setRights(o.value)} />{" "}
            <strong>{o.label}</strong> {o.hint && <span className="field__hint">— {o.hint}</span>}
          </label>
        ))}
      </fieldset>
      <div className="field-row">
        <label className="field">
          <span className="field__label">{rights === "third_party" ? "Origem (link, autor, data)" : "Origem (onde, quando, link)"}</span>
          <input value={origin} maxLength={1000} onChange={(e) => setOrigin(e.target.value)} />
        </label>
        <label className="field">
          <span className="field__label">{rights === "third_party" ? "Quem aparece" : "Quem aparece (adulto que autorizou)"}</span>
          <input value={performer} maxLength={300} onChange={(e) => setPerformer(e.target.value)} />
        </label>
        {rights === "licensed" && (
          <label className="field">
            <span className="field__label">Licença (qual e o que permite)</span>
            <input value={rightsNote} maxLength={1000} onChange={(e) => setRightsNote(e.target.value)} />
          </label>
        )}
      </div>
      <div className="button-row">
        <Button type="submit" variant="primary" icon={Upload} disabled={busy}>
          {busy ? "Preparando trecho, miniatura e folha…" : "Importar movimento"}
        </Button>
        {rights !== "third_party" && <span className="ws-meta-note">O áudio fica fora do trecho até você escolher mantê-lo (música pode não ter direito).</span>}
      </div>
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </form>
    </>
  );
}

export function MotionEditor({ motion, onSaved }: { motion: MotionView; onSaved: () => void }) {
  const notify = useToast();
  const [start, setStart] = useState(formatSecondsInput(motion.trim_start_us));
  const [end, setEnd] = useState(formatSecondsInput(motion.trim_end_us));
  const [keepAudio, setKeepAudio] = useState(motion.keep_audio);
  const [checks, setChecks] = useState<MotionChecks>(motion.checks);
  const [rights, setRights] = useState<MotionRights>(motion.rights);
  const [rightsNote, setRightsNote] = useState(motion.rights_note);
  const [performer, setPerformer] = useState(motion.performer);
  const [origin, setOrigin] = useState(motion.origin);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function save(event: FormEvent) {
    event.preventDefault();
    const startUs = parseTimeToUs(start);
    const endUs = parseTimeToUs(end);
    if (startUs === null || endUs === null) {
      setError("Informe o início e o fim do trecho em segundos (ex.: 1,5).");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const next = await api.updateInfluencerMotion(motion.id, {
        expected_revision: motion.revision,
        trim_start_us: startUs,
        trim_end_us: endUs,
        keep_audio: keepAudio,
        checks,
        rights,
        rights_note: rightsNote,
        performer,
        origin,
      });
      notify(next.revision === motion.revision ? "Nada mudou." : `Movimento salvo (revisão ${next.revision}).`, "success");
      onSaved();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const derivedRevision = motion.derived?.revision;
  return (
    <form className="influencer-motion__editor" onSubmit={(e) => void save(e)} data-testid="motion-editor">
      <div className="influencer-motion__media">
        {motion.derived ? (
          <>
            <video
              className="influencer-motion__video"
              src={urls.motionFile(motion.id, "trecho", derivedRevision)}
              controls
              loop
              muted={!motion.derived.trim_has_audio}
              preload="metadata"
              aria-label={`Trecho de ${motion.title}`}
            />
            <ImagePreview
              className="influencer-motion__sheet"
              src={urls.motionFile(motion.id, "folha", derivedRevision)}
              alt={`Folha de quadros do trecho (${motion.derived.sheet_fps} por segundo)`}
              caption={`${motion.title} · folha de quadros · ${motion.origin}`}
            />
          </>
        ) : (
          <p className="field-error">O trecho não foi preparado: ajuste o trecho e salve para refazer.</p>
        )}
      </div>
      <div className="influencer-motion__controls">
        <div className="field-row">
          <label className="field field--narrow">
            <span className="field__label">Início (s)</span>
            <input value={start} onChange={(e) => setStart(e.target.value)} inputMode="decimal" />
          </label>
          <label className="field field--narrow">
            <span className="field__label">Fim (s)</span>
            <input value={end} onChange={(e) => setEnd(e.target.value)} inputMode="decimal" />
          </label>
          <label className="influencer-check">
            <input type="checkbox" checked={keepAudio} disabled={!motion.has_audio} onChange={(e) => setKeepAudio(e.target.checked)} /> Manter o áudio
            {!motion.has_audio && <span className="field__hint"> (o original não tem áudio)</span>}
          </label>
        </div>
        <p className="ws-meta-note">
          Original: {formatSeconds(motion.duration_us)} s · {motion.width}×{motion.height} · {motion.fps ?? "—"} q/s · sha256{" "}
          <span className="mono">{motion.original_sha256.slice(0, 12)}…</span> ·{" "}
          <a href={urls.motionFile(motion.id, "original")} target="_blank" rel="noreferrer">
            abrir o original
          </a>
        </p>
        <fieldset className="influencer-checks">
          <legend className="field__label">Conferência visual do trecho</legend>
          {CHECKS.map((c) => (
            <label key={c.key} className="field field--compact">
              <span>{c.label}</span>
              <select
                value={checks[c.key] === null ? "" : checks[c.key] ? "sim" : "nao"}
                onChange={(e) => setChecks({ ...checks, [c.key]: e.target.value === "" ? null : e.target.value === "sim" })}
              >
                <option value="">não conferido</option>
                <option value="sim">sim</option>
                <option value="nao">não</option>
              </select>
            </label>
          ))}
        </fieldset>
        <div className="field-row">
          <label className="field field--narrow">
            <span className="field__label">Direitos</span>
            <select value={rights} onChange={(e) => setRights(e.target.value as MotionRights)}>
              {RIGHTS_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span className="field__label">Quem aparece</span>
            <input value={performer} maxLength={300} onChange={(e) => setPerformer(e.target.value)} />
          </label>
          {rights !== "third_party" && <label className="field">
            <span className="field__label">Licença</span>
            <input value={rightsNote} maxLength={1000} onChange={(e) => setRightsNote(e.target.value)} />
          </label>}
          <label className="field">
            <span className="field__label">{rights === "third_party" ? "Origem (link, autor, data)" : "Origem"}</span>
            <input value={origin} maxLength={1000} onChange={(e) => setOrigin(e.target.value)} />
          </label>
        </div>
        <div className="button-row">
          <Button type="submit" variant="primary" size="sm" icon={Scissors} disabled={busy}>
            {busy ? "Refazendo o trecho…" : "Salvar (revisão nova)"}
          </Button>
          <span className="ws-meta-note">Flow Omni usa o trecho inteiro (ao menos 4 s), dividido em partes de até 10 s. Simulado/Genjutsu: 4–10 s. Trecho ou áudio novos refazem derivados e zeram a conferência.</span>
        </div>
        {error && (
          <p className="field-error" role="alert">
            {error}
          </p>
        )}
      </div>
    </form>
  );
}

export function MotionBank({ projectId, motions, reload }: { projectId: string; motions: MotionView[]; reload: () => Promise<void> }) {
  const [open, setOpen] = useState<string | null>(null);
  const { navigate } = useNavigation();
  const importForm = useRef<HTMLDivElement>(null);
  return (
    <Section
      icon={Clapperboard}
      title={DIRECTOR_LABELS.motion_bank}
      hint="Vídeos próprios, licenciados ou de referência. O Estúdio mede duração e formato; você confere corpo inteiro, uma pessoa e ausência de cortes."
      className="influencer-section"
    >
      <MotionGallery projectId={projectId} motions={motions} onChanged={reload} useLabel="Usar no Novo vídeo"
        onUse={(m) => void navigate(paths.influencerVideo({ projectId, motionId: m.id }))} />
      <details className="ref-more">
        <summary>Buscar vídeos (Pexels)</summary>
        <PexelsSearchPanel projectId={projectId} onImported={reload} />
      </details>
      <div ref={importForm}><MotionImport projectId={projectId} onImported={reload} /></div>
      {motions.length === 0 ? (
        <EmptyState icon={Clapperboard} title="Nenhum vídeo de movimento ainda"
          actions={<Button size="sm" icon={Upload} onClick={() => importForm.current?.querySelector<HTMLInputElement>('input[type="file"]')?.focus()}>Escolher um vídeo</Button>}>
          <p>Suba um vídeo de dança ou gesto para usar nos próximos vídeos do influencer.</p>
        </EmptyState>
      ) : (
        <ul className="influencer-motions" data-testid="motions">
          {motions.map((m) => (
            <li key={m.id} className={cx("influencer-motion", !m.compat.usable && "is-blocked")} data-testid={`motion-${m.id}`}>
              <div className="influencer-motion__row">
                {m.derived ? (
                  <ImagePreview className="influencer-motion__thumb" src={urls.motionFile(m.id, "miniatura", m.derived.revision)} alt={`Capa de ${m.title}`} caption={`${m.title} · capa · ${m.origin}`} />
                ) : (
                  <span className="influencer-motion__thumb influencer-image--missing">sem trecho</span>
                )}
                <div className="influencer-motion__info">
                  <p className="influencer-motion__title">
                    <strong>{m.title}</strong> <span className="ws-meta-note">· {m.kind_label} · rev. {m.revision}</span> <MotionUsable motion={m} />
                  </p>
                  <p className="ws-meta-note">
                    Trecho {formatSeconds(m.trim_start_us)}–{formatSeconds(m.trim_end_us)} s ({formatSeconds(m.compat.trim_duration_us, 1)} s) ·{" "}
                    {m.compat.aspect_label} · {m.rights_label}
                    {m.keep_audio ? " · com áudio" : " · sem áudio"}
                  </p>
                  {m.compat.blockers.length > 0 && (
                    <ul className="influencer-reasons" aria-label="Por que não pode ir para um post">
                      {m.compat.blockers.map((b) => (
                        <li key={b}>{b}</li>
                      ))}
                    </ul>
                  )}
                  <CropVertical motion={m} onCropped={() => reload()} />
                  {m.compat.warnings.length > 0 && (
                    <ul className="influencer-reasons influencer-reasons--warn" aria-label="Avisos">
                      {m.compat.warnings.map((w) => (
                        <li key={w}>{w}</li>
                      ))}
                    </ul>
                  )}
                </div>
                <div className="influencer-motion__actions">
                  <Button size="sm" variant="ghost" aria-expanded={open === m.id} onClick={() => setOpen(open === m.id ? null : m.id)}>
                    {open === m.id ? "Fechar" : "Abrir e aparar"}
                  </Button>
                  <ArchiveButton kind="movimento" itemId={m.id} name={m.title} onArchived={() => void reload()} />
                </div>
              </div>
              {open === m.id && <MotionEditor key={m.revision} motion={m} onSaved={() => void reload()} />}
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}
