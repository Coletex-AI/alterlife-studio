import { Check, ChevronDown, Clapperboard, FileText, Image, Inbox, ScrollText, UserPlus, Video, X, type LucideIcon } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type { PendingItem } from "../../api/caixa";
import { urls } from "../../api/client";
import { ImagePreview } from "../../components/ImageViewer";
import { useConfirm } from "../../components/feedback";
import { Button, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/time";
import { NavLink } from "../../navigation";
import { CandidateDecision } from "./CandidateDecision";
import { SwapDecision } from "./SwapDecision";
import { KINDS, type PendingGroupData, type PendingKind } from "./grouping";

const KIND_ICONS: Record<PendingKind, LucideIcon> = {
  videos: Video, referencias: Image, fichas: FileText, personagens: UserPlus, roteiros: ScrollText, episodios: Clapperboard,
  outros: Inbox,
};

/** Decisões cujo conteúdo inteiro mora em outra página (roteiro, sinopse, prompt, ficha, voz): a linha resume e o link
 * abre o texto completo para ler antes de decidir aqui. */
const OPEN_TO_READ = new Set<string>(["roteiro_autoral", "sinopse", "cena", "prompt", "ficha_dramatica", "voz_personagem"]);

function fingerprint(item: PendingItem): string { return JSON.stringify(item); }

/** Só registra apresentação da versão exata; a seleção abaixo é a confirmação humana de conferência. */
function SeenCard({ item, onSeen, wide, children }: { item: PendingItem; onSeen: () => void; wide: boolean; children: React.ReactNode }) {
  const ref = useRef<HTMLElement>(null);
  const seen = useRef(onSeen);
  seen.current = onSeen;
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return; // Sem prova de apresentação, a seleção permanece desabilitada.
    const element = ref.current!;
    let visible = false;
    const record = () => {
      const images = [...element.querySelectorAll("img")];
      if (visible && images.every(img => img.complete && img.naturalWidth > 0)) seen.current();
    };
    const observer = new IntersectionObserver(entries => {
      visible = entries.some(entry => entry.isIntersecting && entry.intersectionRatio >= 0.5);
      record();
    }, { threshold: 0.5 });
    observer.observe(element);
    element.addEventListener("load", record, true);
    return () => { observer.disconnect(); element.removeEventListener("load", record, true); };
  }, [item]);
  return <article ref={ref} className={cx("inbox-card", wide && "inbox-card--wide")} data-testid="inbox-item" tabIndex={0}>{children}</article>;
}

export function PendingGroup({ group, open, onToggle, titles, busy, failures, decide, approve, target, reload }: {
  group: PendingGroupData; open: boolean; onToggle: () => void;
  titles: Map<string, string>; busy: boolean; failures: Record<string, string>;
  decide: (item: PendingItem, decision: "approved" | "rejected") => Promise<void>;
  approve: (items: PendingItem[]) => Promise<void>; target: (item: PendingItem) => string; reload: () => Promise<void>;
}) {
  const { items, kind, label } = group;
  const panel = useId();
  const confirm = useConfirm();
  const [seen, setSeen] = useState<Set<string>>(() => new Set());
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const ready = (item: PendingItem) => (item.decider === "pessoa" || item.decider === "revisor") && item.action && !item.blockers.length && !item.waits_for.some(key => titles.has(key));
  // Lote só para Biblioteca (cadastro, aparência, imagem) e prompts de cena; fichas, roteiro e arquivamento nunca vão por arrasto.
  const eligible = items.filter(item => ready(item) && (item.action?.kind === "biblioteca" || item.action?.kind === "prompt"));
  const conferred = eligible.filter(item => seen.has(fingerprint(item)));
  const chosen = conferred.filter(item => selected.has(fingerprint(item)));
  const first = items[0]!;
  const feminine = kind === "referencias";
  const thumbs = items.filter(item => item.thumbnail_asset_id).slice(0, 4);
  const Icon = KIND_ICONS[kind];
  const kindLabel = KINDS.find(k => k.id === kind)!.label;
  const latest = items.map(item => item.since).filter((since): since is string => !!since).sort().at(-1);
  // “Aprovar as 5 selecionadas”, “Aprovar 1 selecionada”, “Aprovar as selecionadas” (nenhuma ainda).
  const article = feminine ? "as" : "os";
  const many = chosen.length === 1 ? "1" : chosen.length ? `${article} ${chosen.length}` : article;
  const approveLabel = `Aprovar ${many} ${chosen.length === 1 ? (feminine ? "selecionada" : "selecionado") : feminine ? "selecionadas" : "selecionados"}`;

  async function approveChosen() {
    const ok = await confirm({
      title: `${approveLabel}?`,
      body: `São ${chosen.length} ${feminine ? (chosen.length === 1 ? "referência" : "referências") : chosen.length === 1 ? "item" : "itens"} de ${first.entity_name ?? first.title}, conferid${feminine ? "as" : "os"} na tela. Cada aprovação fica registrada no histórico separadamente.`,
      confirmLabel: `Aprovar ${many}`,
    });
    if (!ok) return;
    setSelected(new Set());
    await approve(chosen);
  }

  return <section className={cx("inbox-group", open && "is-open")} data-testid="inbox-group" data-group={group.key} aria-label={label}>
    <h3 className="inbox-group__heading">
      <button type="button" className="inbox-group-toggle" aria-expanded={open} aria-controls={panel} onClick={onToggle}>
        <span className="inbox-group__thumbs" aria-hidden="true">
          {thumbs.length ? thumbs.map(item => <img key={item.key} src={urls.asset(item.thumbnail_asset_id!)} alt="" width={56} height={56} loading="lazy" />)
            : <span className="inbox-group__icon"><Icon size={22} strokeWidth={1.75} /></span>}
        </span>
        <span className="inbox-group__text">
          <span className="inbox-group__title">{label}</span>
          <span className="inbox-group__meta">
            <span className={cx("inbox-kind", `inbox-kind--${kind}`)}>{kindLabel}</span>
            <span>{first.project_name ?? "Sem projeto"}</span>
            <span className={cx("inbox-decider", `inbox-decider--${first.decider}`)}>{first.decider_label}</span>
            {latest && <span>{formatDateTime(latest)}</span>}
          </span>
        </span>
        <span className="inbox-group__open">{open ? "Fechar" : items.length > 1 ? `Ver ${feminine ? "as" : "os"} ${items.length}` : "Ver"}<ChevronDown aria-hidden="true" size={16} strokeWidth={2} /></span>
      </button>
    </h3>
    {open && <div id={panel} className="inbox-group__body">
      <div className="inbox-grid">{items.map(item => {
        const before = item.waits_for.map(key => titles.get(key)).filter((title): title is string => !!title);
        const why = before.length ? `Aprove antes: ${before.join(", ")}.` : item.blockers.join(" ");
        const key = fingerprint(item);
        const selectable = eligible.includes(item);
        return <SeenCard key={key} item={item} wide={item.source === "personagens_novos" || /^trocar_pessoa:[^:]+:(conferir|confirmar)$/.test(item.key)} onSeen={() => setSeen(current => current.has(key) ? current : new Set(current).add(key))}>
          <strong>{item.title}</strong>
          {item.thumbnail_asset_id && <ImagePreview className="inbox-thumb" src={urls.asset(item.thumbnail_asset_id)} alt={item.title} caption={`${item.title} · ${item.detail ?? ""}`} width={240} height={240} />}
          {item.detail && <p className="inbox-detail">{item.detail}</p>}
          {before.length > 0 && <p className="inbox-order" data-testid="inbox-order">Aprove antes: {before.join(", ")}.</p>}
          {item.blockers.length > 0 && <ul className="inbox-blockers" aria-label="Falta na ficha">{item.blockers.map(b => <li key={b}>{b}</li>)}</ul>}
          <p className="inbox-meta">{item.episode && <span>{item.episode} · </span>}{item.since ? formatDateTime(item.since) : "—"} · {item.requested_by ?? "—"}</p>
          <span className={cx("inbox-decider", `inbox-decider--${item.decider}`)}>{item.decider_label}</span>
          {failures[item.key] && <p className="inbox-failure" role="alert">{failures[item.key]}</p>}
          {selectable && <label className="inbox-select">
            <input type="checkbox" aria-label={`Selecionar ${item.title}`} checked={selected.has(key) && seen.has(key)} disabled={busy || !seen.has(key)}
              title={seen.has(key) ? undefined : "Veja o item inteiro na tela, com a imagem carregada, para poder selecionar."}
              onChange={event => setSelected(current => { const next = new Set(current); if (event.target.checked) next.add(key); else next.delete(key); return next; })} />
            Selecionar
          </label>}
          {item.source === "personagens_novos" ? <CandidateDecision item={item} busy={busy} reload={reload} /> : /^trocar_pessoa:[^:]+:(conferir|confirmar)$/.test(item.key) ? <SwapDecision item={item} reload={reload} /> : item.action ? <div className="inbox-actions">
            <Button size="sm" variant="approve" icon={Check} aria-label={`Aprovar ${item.title}`} disabled={busy || !ready(item)} title={why || "A: aprovar este item"} onClick={() => void decide(item, "approved")}>Aprovar</Button>
            <Button size="sm" variant="ghost" icon={X} aria-label={`Recusar ${item.title}`} disabled={busy} title="R: recusar este item" onClick={() => void decide(item, "rejected")}>Recusar</Button>
            {item.action.kind === "ficha_influencer" && <NavLink to={target(item)} className="btn btn--sm btn--ghost">Abrir ficha</NavLink>}
            {OPEN_TO_READ.has(item.action.kind) && <NavLink to={target(item)} className="btn btn--sm btn--ghost">{item.open_label}</NavLink>}
          </div> : <NavLink to={target(item)} className="btn btn--sm" title={item.open_label}>Abrir<span className="sr-only"> {item.open_label}</span></NavLink>}
        </SeenCard>;
      })}</div>
      {eligible.length > 1 && <div className="inbox-batch">
        <Button size="sm" disabled={busy || conferred.length === 0 || chosen.length === conferred.length} onClick={() => setSelected(new Set(conferred.map(fingerprint)))}>
          Selecionar {feminine ? "todas as conferidas" : "todos os conferidos"} ({conferred.length})
        </Button>
        <Button variant="approve" icon={Check} disabled={busy || chosen.length === 0} onClick={() => void approveChosen()}>{approveLabel}</Button>
        <p className="small muted">Só dá para selecionar o que você viu inteiro na tela, com a imagem carregada. Itens bloqueados e a ficha não entram. Cada aprovação fica no histórico separadamente; falhas não desfazem as demais.</p>
      </div>}
    </div>}
  </section>;
}
