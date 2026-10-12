import { Check, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { PendingItem } from "../../api/caixa";
import { urls } from "../../api/client";
import { ImagePreview } from "../../components/ImageViewer";
import { Button, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/time";
import { NavLink } from "../../navigation";
import { CandidateDecision } from "./CandidateDecision";

export function groupPending(items: PendingItem[]): PendingItem[][] {
  const groups = new Map<string, PendingItem[]>();
  for (const item of items) {
    // Ficha, cadastro, aparência e referências têm regras distintas; nunca aprovamos dependentes por arrasto.
    const key = item.action?.kind === "biblioteca" && item.entity_id
      ? `${item.project_id}:${item.entity_id}:${item.action.subject_type}` : item.key;
    const group = groups.get(key);
    if (group) group.push(item); else groups.set(key, [item]);
  }
  return [...groups.values()];
}

function fingerprint(item: PendingItem): string { return JSON.stringify(item); }

/** Só registra apresentação da versão exata; checkbox abaixo é a confirmação humana de conferência. */
function SeenCard({ item, onSeen, children }: { item: PendingItem; onSeen: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLElement>(null);
  const seen = useRef(onSeen);
  seen.current = onSeen;
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return; // Sem prova de apresentação, lote permanece desabilitado.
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
  return <article ref={ref} className="inbox-card" data-testid="inbox-item" tabIndex={0}>{children}</article>;
}

export function PendingGroup({ items, titles, busy, failures, decide, approve, target, reload }: {
  items: PendingItem[]; titles: Map<string, string>; busy: boolean; failures: Record<string, string>;
  decide: (item: PendingItem, decision: "approved" | "rejected") => Promise<void>;
  approve: (items: PendingItem[]) => Promise<void>; target: (item: PendingItem) => string; reload: () => Promise<void>;
}) {
  const [seen, setSeen] = useState<Set<string>>(() => new Set());
  const [confirmed, setConfirmed] = useState<string | null>(null);
  const ready = (item: PendingItem) => item.decider === "pessoa" && item.action && !item.blockers.length && !item.waits_for.some(key => titles.has(key));
  const eligible = items.filter(item => ready(item) && item.action?.kind !== "arquivo_teste");
  const signature = eligible.map(fingerprint).join("\n");
  const allSeen = eligible.length > 0 && eligible.every(item => seen.has(fingerprint(item)));
  const first = items[0]!;
  const name = first.entity_name ?? first.title;
  const references = first.action?.subject_type === "library_reference";
  const label = references ? `${name} — ${items.length} ${items.length === 1 ? "referência nova" : "referências novas"}` : first.title;
  const batch = items.length > 1 && first.action?.kind === "biblioteca";
  return <section className="inbox-group" aria-label={label}>
    <header className="inbox-group-header"><h3>{label}</h3><span>{first.project_name ?? "Sem projeto"}</span></header>
    <div className="inbox-grid">{items.map(item => {
      const before = item.waits_for.map(key => titles.get(key)).filter((title): title is string => !!title);
      const why = before.length ? `Aprove antes: ${before.join(", ")}.` : item.blockers.join(" ");
      return <SeenCard key={fingerprint(item)} item={item} onSeen={() => setSeen(current => {
        const key = fingerprint(item);
        return current.has(key) ? current : new Set(current).add(key);
      })}>
        <strong>{item.title}</strong>
        {item.thumbnail_asset_id && <ImagePreview className="inbox-thumb" src={urls.asset(item.thumbnail_asset_id)} alt={item.title} caption={`${item.title} · ${item.detail ?? ""}`} width={200} height={200} />}
        {item.detail && <p className="inbox-detail">{item.detail}</p>}
        {before.length > 0 && <p className="inbox-order" data-testid="inbox-order">Aprove antes: {before.join(", ")}.</p>}
        {item.blockers.length > 0 && <ul className="inbox-blockers" aria-label="Falta na ficha">{item.blockers.map(b => <li key={b}>{b}</li>)}</ul>}
        <p className="inbox-meta">{item.episode && <span>{item.episode} · </span>}{item.since ? formatDateTime(item.since) : "—"} · {item.requested_by ?? "—"}</p>
        <span className={cx("inbox-decider", `inbox-decider--${item.decider}`)}>{item.decider_label}</span>
        {failures[item.key] && <p className="inbox-failure" role="alert">{failures[item.key]}</p>}
        {item.source === "personagens_novos" ? <CandidateDecision item={item} busy={busy} reload={reload} /> : item.action ? <div className="inbox-actions">
          <Button size="sm" variant="approve" icon={Check} aria-label={`Aprovar ${item.title}`} disabled={busy || !ready(item)} title={why || "A: aprovar este item"} onClick={() => void decide(item, "approved")}>Aprovar</Button>
          <Button size="sm" variant="ghost" icon={X} aria-label={`Recusar ${item.title}`} disabled={busy} title="R: recusar este item" onClick={() => void decide(item, "rejected")}>Recusar</Button>
          {item.action.kind === "ficha_influencer" && <NavLink to={target(item)} className="btn btn--sm btn--ghost">Abrir ficha</NavLink>}
        </div> : <NavLink to={target(item)} className="btn btn--sm" title={item.open_label}>Abrir<span className="sr-only"> {item.open_label}</span></NavLink>}
      </SeenCard>;
    })}</div>
    {batch && <div className="inbox-batch">
      <label><input type="checkbox" checked={confirmed === signature && allSeen} disabled={busy || !allSeen} onChange={event => setConfirmed(event.target.checked ? signature : null)} /> Conferi os {eligible.length} itens disponíveis para aprovar</label>
      <Button variant="approve" icon={Check} disabled={busy || !allSeen || confirmed !== signature} onClick={() => { setConfirmed(null); void approve(eligible); }}>Aprovar {references ? "as" : "os"} {eligible.length}</Button>
      <p className="small muted">Confira todas as miniaturas e descrições deste grupo. Itens fora da tela, imagens não carregadas e itens bloqueados não entram. Cada decisão fica no histórico; falhas não desfazem as demais.</p>
    </div>}
  </section>;
}
