import { useEffect, useRef, useState } from "react";
import type { PendingItem } from "../../api/caixa";
import { api, errorMessage } from "../../api/client";
import { ImagePreview } from "../../components/ImageViewer";
import { useConfirm, useToast } from "../../components/feedback";
import { Button } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

/** O grupo aberto já é o pedido de conferir: ficha e vistas carregam direto, grandes. */
export function CandidateDecision({ item, busy, reload }: { item: PendingItem; busy: boolean; reload: () => Promise<void> }) {
  return <>
    {/* Abre a conferência deste candidato em Personagens novos (UX-S5), não o topo da página. */}
    <NavLink to={paths.candidate(item.key.slice(item.key.indexOf(":") + 1))} className="btn btn--sm btn--ghost">Abrir em Personagens novos</NavLink>
    <CandidateReview key={item.key} item={item} busy={busy} reload={reload} />
  </>;
}

function CandidateReview({ item, busy, reload }: { item: PendingItem; busy: boolean; reload: () => Promise<void> }) {
  const id = item.key.slice(item.key.indexOf(":") + 1);
  const resource = useResource(() => api.getCandidate(id), `inbox-candidate:${id}`);
  const projects = useResource(api.listProjects, "inbox-candidate-projects");
  const [project, setProject] = useState(item.project_id ?? "");
  const [seen, setSeen] = useState<Set<string>>(() => new Set());
  const [checked, setChecked] = useState(false);
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const lock = useRef(false);
  const gallery = useRef<HTMLDivElement>(null);
  const confirm = useConfirm();
  const notify = useToast();
  const candidate = resource.data;
  useEffect(() => {
    if (!candidate || !gallery.current) return;
    const element = gallery.current;
    const visible = new Set<HTMLImageElement>();
    const record = () => {
      for (const img of visible) if (img.complete && img.naturalWidth > 0) {
        setSeen(current => current.has(img.src) ? current : new Set(current).add(img.src));
      }
    };
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const img = entry.target as HTMLImageElement;
        if (entry.isIntersecting && entry.intersectionRatio >= 0.5) visible.add(img); else visible.delete(img);
      }
      record();
    }, { threshold: 0.5 });
    element.querySelectorAll("img").forEach(img => observer.observe(img));
    element.addEventListener("load", record, true);
    return () => { observer.disconnect(); element.removeEventListener("load", record, true); };
  }, [candidate]);
  const images = candidate?.views.map(view => ({ src: view.url, alt: view.label, caption: `${candidate.name} · ${view.label} · ${candidate.provenance_line}` })) ?? [];
  const allSeen = images.length > 0 && images.every(image => seen.has(new URL(image.src, location.href).href));
  async function decide(decision: "approved" | "rejected") {
    if (lock.current || busy || !candidate || (decision === "approved" && (!checked || !allSeen || !project))) return;
    lock.current = true;
    setSaving(true);
    try {
      if (decision === "rejected" && !await confirm({ title: `Recusar ${candidate.name}?`, body: "O candidato fica recusado; nenhuma imagem entra na Biblioteca.", confirmLabel: "Recusar", tone: "danger" })) return;
      if (decision === "approved") await api.approveCandidate(id, project);
      else await api.rejectCandidate(id, "Recusado pela pessoa em Para aprovar.");
      notify(`${decision === "approved" ? "Aprovado" : "Recusado"}: ${candidate.name}.`);
      await reload();
    } catch (error) { setFailure(errorMessage(error)); }
    finally { lock.current = false; setSaving(false); }
  }
  if (resource.error) return <p role="alert">{errorMessage(resource.error)}</p>;
  if (!candidate) return <p role="status">Carregando candidato…</p>;
  return <div className="inbox-candidate-review" aria-busy={saving}>
    <p>{candidate.identity_spec}</p><p>{candidate.style_spec}</p>
    <p>{candidate.provenance_line} · Licença: {candidate.license}</p>
    <div ref={gallery} className="inbox-grid inbox-grid--views">{images.map(image => <ImagePreview key={image.src} {...image} images={images} className="inbox-thumb" width={240} height={240} />)}</div>
    <label className="field">Biblioteca de destino para {candidate.name}<select value={project} disabled={busy || saving} onChange={event => setProject(event.target.value)}><option value="">Escolha o projeto</option>{projects.data?.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
    {!!projects.error && <p role="alert">{errorMessage(projects.error)}</p>}
    <label><input type="checkbox" checked={checked && allSeen} disabled={busy || saving || !allSeen} onChange={event => setChecked(event.target.checked)} /> Conferi a ficha e as {images.length} vistas de {candidate.name}</label>
    {failure && <p role="alert" className="inbox-failure">{failure}</p>}
    <div className="inbox-actions"><Button variant="approve" size="sm" aria-label={`Aprovar ${item.title}`} disabled={busy || saving || !checked || !allSeen || !project || candidate.state !== "pending"} onClick={() => void decide("approved")}>Aprovar candidato e {images.length} vistas</Button><Button size="sm" variant="ghost" aria-label={`Recusar ${item.title}`} disabled={busy || saving} onClick={() => void decide("rejected")}>Recusar</Button></div>
  </div>;
}
