// Galeria de vídeos de referência do banco de movimentos (M02): grade com capa; ao passar o mouse, a prévia toca muda;
// ao clicar, a prévia grande com play, duração, formato, origem/licença e a receita (conjunto Fenaky). “Usar este
// vídeo” escolhe; a conferência de sempre (compat do backend) continua decidindo se pode virar vídeo. Também: importar
// o conjunto Fenaky de uma vez (não duplica) e buscar no Pexels com prévia antes de importar.
import { Check, Download, Search, X } from "lucide-react";
import { Fragment, useEffect, useId, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { MotionKind, MotionRecipe, MotionView, PexelsVideo } from "../../api/types";
import { ArchiveButton } from "../../components/ArchiveButton";
import { useToast } from "../../components/feedback";
import { Button, Callout, EmptyState, IconButton, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { formatSeconds } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { MotionUsable } from "./MotionBank";
import { CropVertical } from "./MotionLink";

import type { HubInfluencer } from "../../api/types";
import { BodyNote, useBodyCompatibility } from "./BodyCompatibility";
const CATEGORY_LABELS: Record<string, string> = {
  "acao-cinematica": "Ação cinematográfica",
  "animais-fofos": "Animais fofos",
  "comedia-sketch": "Comédia (esquete)",
  danca: "Dança",
  gesto: "Gesto",
  "efeito-visual": "Efeito visual",
  esporte: "Esporte",
  lifestyle: "Estilo de vida",
  "moda-transicao": "Moda e transição",
  "musica-performance": "Música e performance",
  "produto-anuncio": "Produto e anúncio",
  "ugc-fala": "UGC (fala)",
};
const DURATIONS = { ate5: "até 5 s", de6a10: "6 a 10 s", mais10: "mais de 10 s" } as const;
const PEOPLE = { "1": "1 pessoa", "2": "2 pessoas", "3": "3 ou mais" } as const;

const categoryLabel = (c: string) => CATEGORY_LABELS[c] ?? c;
function durationBucket(us: number): keyof typeof DURATIONS {
  const s = Math.round(us / 1_000_000);
  return s <= 5 ? "ate5" : s <= 10 ? "de6a10" : "mais10";
}
/** Quantas pessoas: as receitas dizem; sem receita, só a conferência “uma pessoa só” diz algo. */
function peopleOf(m: MotionView, recipes: MotionRecipe[]): (keyof typeof PEOPLE)[] {
  const counts = recipes.length ? recipes.map((r) => r.pessoas_max) : [m.checks.single_person ? 1 : null];
  return counts.flatMap((n) => (n === null ? [] : [n >= 3 ? "3" : (String(n) as "1" | "2")]));
}
const lowRes = (m: MotionView) => !!m.width && !!m.height && Math.min(m.width, m.height) <= 360;
/** Aviso de baixa resolução com a resolução real do vídeo (largura×altura). */
const lowResNote = (m: MotionView) => `${m.width}×${m.height} px: referência de movimento e ideia, não material final.`;

/** Janela da prévia grande; Esc ou o X fecham. */
function PreviewDialog({ title, onClose, children, testId }: { title: string; onClose: () => void; children: ReactNode; testId: string }) {
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => box.current?.focus(), []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="ref-dialog" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div ref={box} tabIndex={-1} className="ref-dialog__box" role="dialog" aria-modal="true" aria-labelledby={id} data-testid={testId}>
        <header className="ref-dialog__head">
          <h3 id={id}>{title}</h3>
          <IconButton icon={X} label="Fechar a prévia" onClick={onClose} />
        </header>
        {children}
      </div>
    </div>
  );
}

/** Capa que vira prévia muda ao passar o mouse (ou focar pelo teclado). */
function HoverTile({ image, video, children, chosen, onOpen, label }: {
  image: string | null; video: string | null; children: ReactNode; chosen?: boolean; onOpen: () => void; label: string;
}) {
  const [hover, setHover] = useState(false);
  return (
    <li className={cx("ref-tile", chosen && "is-chosen")}>
      <span className="ref-tile__media" onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)}>
        {image ? <ImagePreview src={image} alt={`Capa: ${label}`} caption={`${label} · capa · galeria de vídeos`} /> : <span className="influencer-image--missing">sem capa</span>}
        {hover && video && <video src={video} muted autoPlay loop playsInline aria-hidden="true" data-testid="ref-hover-video" style={{ pointerEvents: "none" }} />}
        {chosen && <span className="ref-tile__chosen"><Check aria-hidden="true" size={14} /> escolhido</span>}
      </span>
      <button type="button" className="ref-tile__main" onClick={onOpen} aria-label={label}
        onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)} onFocus={() => setHover(true)} onBlur={() => setHover(false)}>
        <span className="ref-tile__text">{children}</span>
      </button>
    </li>
  );
} // prettier-ignore

function RecipeBlock({ recipe, n, of }: { recipe: MotionRecipe; n: number; of: number }) {
  return (
    <section className="ref-recipe" aria-label="Receita" data-testid="ref-recipe">
      <h4>{of > 1 ? `Receita ${n} de ${of}` : "Receita"}</h4>
      <dl>
        <dt>Título</dt><dd>{recipe.titulo}</dd>
        <dt>Categoria</dt><dd>{categoryLabel(recipe.categoria)}</dd>
        {recipe.papeis.map((p, i) => <Fragment key={i}><dt>{p.papel || "Papel"}</dt><dd>{p.acao}</dd></Fragment>)}
      </dl>
      {recipe.prompt_visivel && (<><h5>Prompt visível</h5><p className="ref-recipe__prompt">{recipe.prompt_visivel}</p></>)}
    </section>
  );
} // prettier-ignore

/** Importa o conjunto Fenaky para o banco do projeto (vídeos + receitas); rodar de novo não duplica e troca a cópia leve pelo original quando ele chega. */
/** Sem projeto (instalação nova, Influencers vazio): cria "Influencers", como o criador de influencer, e importa nele. */
export function FenakyImport({ projectId, has, onImported }: { projectId: string | null; has: number; onImported: () => Promise<void> }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [failed, setFailed] = useState<string[]>([]);
  async function run() {
    setBusy(true);
    setError(null);
    try {
      const where = projectId ?? (await api.createProject({ name: "Influencers", language: "pt-BR", aspect_ratio: "9:16" })).id;
      const r = await api.importFenakyMotions(where);
      setFailed(r.failed);
      notify(`Conjunto Fenaky: ${r.imported} novo(s), ${r.linked} receita(s) ligada(s) a vídeo idêntico, ${r.already} já no banco${r.upgraded.length ? `, ${r.upgraded.length} trocado(s) pelo original em alta` : ""}${r.playback.length ? `, ${r.playback.length} pela cópia leve (sem original em alta)` : ""}${r.failed.length ? `, ${r.failed.length} com problema` : ""}.`, r.failed.length ? "info" : "success");
      await onImported();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="ref-fenaky" data-testid="fenaky-import">
      <Button size="sm" icon={Download} disabled={busy} onClick={() => void run()} data-testid="fenaky-import-go">
        {busy ? "Importando o conjunto Fenaky…" : has ? "Conferir conjunto Fenaky (só traz o que falta)" : "Importar conjunto Fenaky"}
      </Button>
      <span className="inf-why">{busy ? "Cada vídeo ganha trecho, capa e folha; pode levar alguns minutos." : "Fenaky, autorização de reuso do criador relatada por Coletex em 11/10/2026."}</span>
      {error && <p className="field-error" role="alert">{error}</p>}
      {failed.length > 0 && <ul className="influencer-reasons">{failed.map((f) => <li key={f}>{f}</li>)}</ul>}
    </div>
  );
} // prettier-ignore

export function MotionGallery({ projectId, motions, chosen, influencer, onUse, onChanged, useLabel = "Usar este vídeo" }: {
  projectId: string; motions: MotionView[]; chosen?: string | null; influencer?: HubInfluencer; onUse: (m: MotionView) => void;
  onChanged: () => Promise<void>; useLabel?: string;
}) {
  const refs = useResource(() => api.influencerMotionReferences(projectId), `motion-refs:${projectId}:${motions.map((m) => m.id).join(",")}`);
  const byMotion = useMemo(() => new Map((refs.data ?? []).map((r) => [r.motion_id, r])), [refs.data]);
  const [category, setCategory] = useState("");
  const [duration, setDuration] = useState("");
  const [format, setFormat] = useState("");
  const [people, setPeople] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [onlyCompatible, setOnlyCompatible] = useState(false);
  const [bodyWho, setBodyWho] = useState("");
  const hub = useResource(() => influencer ? Promise.resolve(null) : api.influencerHub(), `gallery-body-who:${projectId}:${influencer?.entity_id ?? ""}`);
  const bodyInfluencers = hub.data?.influencers.filter(i => i.project_id === projectId && i.ready) ?? [];
  const bodyInfluencer = influencer ?? bodyInfluencers.find(i => i.entity_id === bodyWho);
  const bodies = useBodyCompatibility(motions, bodyInfluencer?.entity_id, bodyInfluencer?.revision);
  const recipesOf = (m: MotionView) => byMotion.get(m.id)?.recipes ?? [];
  const categoriesOf = (m: MotionView) => (recipesOf(m).length ? recipesOf(m).map((r) => r.categoria) : [m.kind]);
  const categories = [...new Set(motions.flatMap(categoriesOf))].sort((a, b) => categoryLabel(a).localeCompare(categoryLabel(b)));
  const formats = [...new Set(motions.map((m) => m.compat.aspect_label))].sort();
  const shown = motions.filter((m) =>
    (!category || categoriesOf(m).includes(category)) && (!duration || durationBucket(m.duration_us) === duration)
    && (!format || m.compat.aspect_label === format) && (!people || peopleOf(m, recipesOf(m)).includes(people as keyof typeof PEOPLE))
    && (!onlyCompatible || !bodyInfluencer || bodies[m.id]?.status === "compativel"),
  ); // prettier-ignore
  const fenaky = (refs.data ?? []).filter((r) => r.source === "fenaky").length;
  const current = motions.find((m) => m.id === open) ?? null;
  const ref = current ? byMotion.get(current.id) : undefined;
  const select = (label: string, value: string, set: (v: string) => void, options: [string, string][], testId: string) => (
    <label className="field field--narrow">
      <span className="field__label">{label}</span>
      <select value={value} onChange={(e) => set(e.target.value)} data-testid={testId}>
        <option value="">Todos</option>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </label>
  ); // prettier-ignore

  return (
    <div className="ref-gallery" data-testid="motion-gallery">
      <FenakyImport projectId={projectId} has={fenaky} onImported={onChanged} />
      {!influencer && <label className="field field--narrow"><span className="field__label">Comparar o corpo com</span>
        <select value={bodyWho} onChange={e => setBodyWho(e.target.value)} data-testid="ref-body-who">
          <option value="">Escolha um influencer aprovado</option>
          {bodyInfluencers.map(i => <option key={i.entity_id} value={i.entity_id}>{i.entity_name}</option>)}
        </select></label>}
      {bodyInfluencer && <p className="ws-meta-note">Triagem provisória do trecho escolhido, não aprovação de identidade. O Flow Omni tende a manter o corpo original. Aviso, não bloqueio.</p>}
      {motions.length > 0 && (
        <div className="field-row ref-filters" role="group" aria-label="Filtros">
          {select("Categoria", category, setCategory, categories.map((c) => [c, categoryLabel(c)]), "ref-filter-category")}
          {select("Duração", duration, setDuration, Object.entries(DURATIONS), "ref-filter-duration")}
          {select("Formato", format, setFormat, formats.map((f) => [f, f]), "ref-filter-format")}
          {select("Pessoas", people, setPeople, Object.entries(PEOPLE), "ref-filter-people")}
          {bodyInfluencer && <label className="influencer-check">
            <input type="checkbox" checked={onlyCompatible} onChange={e => setOnlyCompatible(e.target.checked)} data-testid="ref-filter-body" /> Só compatíveis
          </label>}
          <span className="ws-meta-note ref-filters__count" role="status">{shown.length} de {motions.length}</span>
        </div>
      )}
      {motions.length > 0 && shown.length === 0 ? (
        <EmptyState icon={Search} title="Nenhum vídeo com esses filtros"
          actions={<Button size="sm" onClick={() => { setCategory(""); setDuration(""); setFormat(""); setPeople(""); setOnlyCompatible(false); }}>Limpar filtros</Button>}>
          <p>Troque ou limpe um filtro para ver os outros vídeos do banco.</p>
        </EmptyState>
      ) : (
        <ul className="ref-grid" data-testid="ref-grid">
          {shown.map((m) => {
            const labels = [...new Set(categoriesOf(m))].map(categoryLabel).join(" · ");
            return (
              <HoverTile key={m.id} chosen={chosen === m.id} onOpen={() => setOpen(m.id)} label={`Prévia de ${m.title}`}
                image={m.derived ? urls.motionFile(m.id, "miniatura", m.derived.revision) : null}
                video={m.derived ? urls.motionFile(m.id, "trecho", m.derived.revision) : null}>
                <strong>{m.title}</strong>
                <span className="ws-meta-note">{formatSeconds(m.duration_us, 1)} s · {m.compat.aspect_label} · {labels}</span>
                <MotionUsable motion={m} />
                {bodyInfluencer && <BodyNote note={bodies[m.id]} name={bodyInfluencer.entity_name} />}
                {lowRes(m) && <span className="ref-lowres">{lowResNote(m)}</span>}
              </HoverTile>
            );
          })}
        </ul>
      )}
      {current && (
        <PreviewDialog title={current.title} onClose={() => setOpen(null)} testId="ref-preview">
          <div className="ref-dialog__body">
            <video className="ref-dialog__video" src={urls.motionFile(current.id, "original")} controls muted playsInline preload="metadata"
              poster={current.derived ? urls.motionFile(current.id, "miniatura", current.derived.revision) : undefined} data-testid="ref-preview-video" />
            <div className="ref-dialog__info">
              <p className="ref-facts">
                <span>Duração <strong>{formatSeconds(current.duration_us, 1)} s</strong></span>
                <span>Formato <strong>{current.compat.aspect_label}</strong>{current.width && current.height ? ` (${current.width}×${current.height})` : ""}</span>
                <span>Trecho <strong>{formatSeconds(current.compat.trim_duration_us, 1)} s</strong></span>
              </p>
              <p className="ws-meta-note" data-testid="ref-origin">{[current.origin, `${current.rights_label}${current.rights_note ? `: ${current.rights_note}` : ""}`].filter(Boolean).join(" · ")}</p>
              {lowRes(current) && <p className="ref-lowres">{lowResNote(current)}</p>}
              <MotionUsable motion={current} />
              {bodyInfluencer && <BodyNote note={bodies[current.id]} name={bodyInfluencer.entity_name} />}
              {current.compat.blockers.length > 0 && (
                <ul className="influencer-reasons" aria-label="O que falta">{current.compat.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
              )}
              {current.compat.warnings.length > 0 && (
                <ul className="influencer-reasons influencer-reasons--warn" aria-label="Avisos">{current.compat.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
              )}
              <CropVertical motion={current} onCropped={async made => { await onChanged(); setFormat(""); setOpen(made.id); }} />
              <div className="button-row">
                <Button variant="primary" icon={Check} onClick={() => { onUse(current); setOpen(null); }} data-testid="ref-use">{useLabel}</Button>
                <ArchiveButton kind="movimento" itemId={current.id} name={current.title} onArchived={() => { setOpen(null); void onChanged(); }} />
              </div>
              {ref?.recipes.length ? ref.recipes.map((r, i) => <RecipeBlock key={ref.keys[i] ?? i} recipe={r} n={i + 1} of={ref.recipes.length} />)
                : <p className="ws-meta-note">Sem receita: vídeo subido, por link ou da busca.</p>}
            </div>
          </div>
        </PreviewDialog>
      )}
    </div>
  );
} // prettier-ignore

/** Busca no Pexels (gratuito) com prévia antes de importar. Sem chave, mostra como obter em 2 passos. */
export function PexelsSearchPanel({ projectId, onImported }: { projectId: string; onImported: (m: MotionView) => Promise<void> }) {
  const notify = useToast();
  const id = useId();
  const status = useResource(() => api.searchPexelsMotions(""), "pexels-status");
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<MotionKind>("danca");
  const [results, setResults] = useState<PexelsVideo[] | null>(null);
  const [busy, setBusy] = useState<"search" | number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<PexelsVideo | null>(null);

  async function search(event: FormEvent) {
    event.preventDefault();
    setBusy("search");
    setError(null);
    try {
      setResults((await api.searchPexelsMotions(query.trim())).videos);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(null);
    }
  }
  async function bring(v: PexelsVideo) {
    setBusy(v.id);
    setError(null);
    try {
      const made = await api.importPexelsMotion(projectId, { video_id: v.id, kind });
      notify(`“${made.title}” guardado no banco (licença Pexels). Confira o trecho e o corpo inteiro.`, "success");
      setOpen(null);
      await onImported(made);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(null);
    }
  }

  if (!status.data) return <p role="status">{status.error ? errorMessage(status.error) : "Carregando…"}</p>;
  if (!status.data.configured) {
    return (
      <Callout tone="info" title="Buscar vídeos no Pexels: falta a chave (gratuita)" testId="pexels-no-key">
        <ol>
          <li>Entre em <strong>pexels.com/api</strong> com a sua conta e copie “Your API Key”.</li>
          <li>Salve só a chave num arquivo de texto em <code>{status.data.key_path}</code> e clique em “Conferir de novo”.</li>
        </ol>
        <Button size="sm" onClick={() => void status.reload()}>Conferir de novo</Button>
      </Callout>
    );
  } // prettier-ignore
  return (
    <div className="ref-pexels" data-testid="pexels-search">
      <form className="field-row" onSubmit={(e) => void search(e)}>
        <label className="field field--grow" htmlFor={`${id}-q`}>
          <span className="field__label">Buscar vídeos (Pexels, verticais)</span>
          <input id={`${id}-q`} type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="ex.: dança na rua" disabled={busy !== null} data-testid="pexels-query" />
        </label>
        <label className="field field--narrow">
          <span className="field__label">Tipo</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as MotionKind)}><option value="danca">Dança</option><option value="gesto">Gesto</option></select>
        </label>
        <Button type="submit" variant="primary" icon={Search} className="field-row__button" disabled={busy !== null || !query.trim()}>{busy === "search" ? "Buscando…" : "Buscar"}</Button>
      </form>
      {error && <p className="field-error" role="alert">{error}</p>}
      {results && results.length === 0 && <p className="ws-meta-note" role="status">Nada encontrado. Tente outras palavras (em inglês costuma trazer mais).</p>}
      {results && results.length > 0 && (
        <ul className="ref-grid" data-testid="pexels-results">
          {results.map((v) => (
            <HoverTile key={v.id} image={v.image || null} video={v.preview_url} onOpen={() => setOpen(v)} label={`Prévia de ${v.title}`}>
              <strong>{v.title}</strong>
              <span className="ws-meta-note">{v.duration_s} s · {v.width}×{v.height} · {v.author}</span>
            </HoverTile>
          ))}
        </ul>
      )}
      {open && (
        <PreviewDialog title={open.title} onClose={() => setOpen(null)} testId="pexels-preview">
          <div className="ref-dialog__body">
            {open.preview_url ? <video className="ref-dialog__video" src={open.preview_url} poster={open.image} controls playsInline preload="metadata" /> : <ImagePreview className="ref-dialog__video" src={open.image} alt={open.title} caption={`${open.title} · capa · Pexels`} />}
            <div className="ref-dialog__info">
              <p className="ref-facts"><span>Duração <strong>{open.duration_s} s</strong></span><span>Formato <strong>{open.width}×{open.height}</strong></span></p>
              <p className="ws-meta-note">Pexels · {open.author} · licença Pexels (uso gratuito). <a href={open.page_url} target="_blank" rel="noreferrer">Ver no Pexels</a></p>
              {open.duration_s > 10 && <p className="ws-meta-note">Mais de 10 s: entra com trecho inicial de 10 s; ajuste depois.</p>}
              <div className="button-row">
                <Button variant="primary" icon={Download} disabled={busy !== null} onClick={() => void bring(open)} data-testid="pexels-import">
                  {busy === open.id ? "Baixando…" : "Importar para o banco"}
                </Button>
              </div>
            </div>
          </div>
        </PreviewDialog>
      )}
    </div>
  );
} // prettier-ignore
