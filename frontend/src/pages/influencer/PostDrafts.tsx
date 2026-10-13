// Rascunhos de post do Influencer (MVP1): influencer (revisão aprovada da ficha), rota (imagem → vídeo ou movimento
// guiado), movimento quando for o caso, gancho dos 0–2 s, legenda e rótulo de IA. Só rascunho: sem envio e sem fila.
// O pacote de entrada (manifesto, imagens, trecho e roteiro) sai só de post pronto, para uso manual autorizado.
import { Download, Megaphone, PenLine, Plus } from "lucide-react";
import { useEffect, useId, useState, type FormEvent } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { InfluencerPostView, InfluencerProfileView, InfluencerSummary, MotionView, PostRoute } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, EmptyState, Section, cx } from "../../components/ui";
import { ArchiveButton } from "../../components/ArchiveButton";
import { ImagePreview } from "../../components/ImageViewer";
import { NavLink, paths, useLeaveGuard } from "../../navigation";
import { MotionUsable } from "./MotionBank";
import { DEFAULT_AI_LABEL, LibraryImage, VIEW_LABELS } from "./shared";

interface Draft {
  entityId: string;
  profileRevision: number | null;
  title: string;
  route: PostRoute;
  motionId: string | null;
  motionRevision: number | null;
  hook: string;
  caption: string;
  aiLabel: string;
}

const NEW_DRAFT: Draft = {
  entityId: "", profileRevision: null, title: "", route: "image_to_video", motionId: null, motionRevision: null,
  hook: "", caption: "", aiLabel: DEFAULT_AI_LABEL,
}; // prettier-ignore

function draftOf(post: InfluencerPostView): Draft {
  return {
    entityId: post.entity_id, profileRevision: post.profile_revision, title: post.title, route: post.route,
    motionId: post.motion_id, motionRevision: post.motion_revision, hook: post.hook, caption: post.caption, aiLabel: post.ai_label,
  }; // prettier-ignore
}

function PostEditor({
  projectId,
  post,
  influencers,
  motions,
  onDone,
}: {
  projectId: string;
  post: InfluencerPostView | null;
  influencers: InfluencerSummary[];
  motions: MotionView[];
  onDone: (saved: boolean) => void;
}) {
  const notify = useToast();
  const formId = useId();
  const start = post ? draftOf(post) : NEW_DRAFT;
  const [draft, setDraft] = useState<Draft>(start);
  const [profile, setProfile] = useState<InfluencerProfileView | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useLeaveGuard(JSON.stringify(draft) !== JSON.stringify(start));

  useEffect(() => {
    if (!draft.entityId) return;
    let alive = true;
    api.influencerProfile(draft.entityId).then(
      (view) => alive && setProfile(view),
      () => alive && setProfile(null),
    );
    return () => {
      alive = false;
    };
  }, [draft.entityId]);

  const choosable = influencers.filter((i) => i.approved_revision !== null);
  const summary = influencers.find((i) => i.entity_id === draft.entityId);
  const motion = motions.find((m) => m.id === draft.motionId) ?? null;
  const revision = profile?.revisions.find((r) => r.revision === draft.profileRevision) ?? null;
  const refs = new Map(profile?.options.references.map((r) => [r.id, r]) ?? []);
  const body = revision?.look.views.find((v) => v.view === "corpo_inteiro") ?? revision?.look.views[0];
  const referenceImages = revision ? [revision.look.master_reference_id, ...revision.look.views.map(v => v.reference_id)].flatMap((refId, index) => {
    const ref = refId ? refs.get(refId) : null;
    if (!ref || ref.asset.availability !== "available") return [];
    const label = index === 0 ? "Imagem-mestra" : VIEW_LABELS[revision.look.views[index - 1]!.view];
    return [{ src: urls.asset(ref.asset.id), alt: label, caption: `${profile!.entity_name} · ${label} · ficha rev. ${revision.revision}` }];
  }) : [];
  const fullCaption = draft.caption.trim() ? `${draft.caption.trim()}\n\n${draft.aiLabel.trim()}` : draft.aiLabel.trim();

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!draft.entityId || draft.profileRevision === null) {
      setError("Escolha o influencer (só ficha aprovada).");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const saved = await api.saveInfluencerPost(projectId, post?.id ?? null, {
        expected_revision: post?.revision ?? 0,
        entity_id: draft.entityId,
        profile_revision: draft.profileRevision,
        title: draft.title,
        route: draft.route,
        motion_id: draft.route === "guided_motion" ? draft.motionId : null,
        motion_revision: draft.route === "guided_motion" ? draft.motionRevision : null,
        hook: draft.hook,
        caption: draft.caption,
        ai_label: draft.aiLabel,
      });
      notify(saved.ready ? "Rascunho salvo com as entradas prontas. Nada foi enviado." : "Rascunho salvo, com pendências. Nada foi enviado.", "success");
      onDone(true);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="influencer-post-form" onSubmit={(e) => void submit(e)} aria-labelledby={`${formId}-title`} data-testid="post-editor">
      <h3 id={`${formId}-title`}>{post ? `Editar “${post.title}” (revisão ${post.revision})` : "Novo rascunho de post"}</h3>
      <div className="field-row">
        <label className="field">
          <span className="field__label">Influencer</span>
          <select
            value={draft.entityId}
            onChange={(e) => {
              const next = influencers.find((i) => i.entity_id === e.target.value);
              setDraft({ ...draft, entityId: e.target.value, profileRevision: next?.approved_revision ?? null });
            }}
          >
            <option value="">— escolha</option>
            {choosable.map((i) => (
              <option key={i.entity_id} value={i.entity_id}>
                {i.entity_name} {i.handle} (ficha rev. {i.approved_revision})
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span className="field__label">Título interno</span>
          <input value={draft.title} maxLength={120} onChange={(e) => setDraft({ ...draft, title: e.target.value })} placeholder="usa o gancho se ficar vazio" />
        </label>
      </div>
      {choosable.length === 0 && <EmptyState icon={Megaphone} title="Falta uma ficha aprovada"
        actions={<NavLink to={paths.createInfluencer({ projectId, entityId: influencers[0]?.entity_id })} className="btn btn--secondary btn--sm">Preparar a ficha do influencer</NavLink>}>
        <p>Complete e confira a ficha antes de preparar um post.</p>
      </EmptyState>}
      {summary && draft.profileRevision !== null && summary.approved_revision !== null && summary.approved_revision !== draft.profileRevision && (
        <p className="ws-refs__warning" role="status" data-testid="post-profile-older">
          Este post usa a revisão {draft.profileRevision} da ficha; a aprovada agora é a {summary.approved_revision}. O rosto não muda sozinho.{" "}
          <Button size="sm" variant="ghost" onClick={() => setDraft({ ...draft, profileRevision: summary.approved_revision })}>
            Usar a revisão {summary.approved_revision}
          </Button>
        </p>
      )}

      <fieldset className="influencer-route">
        <legend className="field__label">Rota</legend>
        <label>
          <input type="radio" name={`${formId}-route`} checked={draft.route === "image_to_video"} onChange={() => setDraft({ ...draft, route: "image_to_video" })} /> Imagem →
          vídeo <span className="field__hint">(atuação e situação a partir da imagem; não copia coreografia)</span>
        </label>
        <label>
          <input type="radio" name={`${formId}-route`} checked={draft.route === "guided_motion"} onChange={() => setDraft({ ...draft, route: "guided_motion" })} />{" "}
          Movimento guiado <span className="field__hint">(o influencer repete um movimento do banco)</span>
        </label>
      </fieldset>

      {draft.route === "guided_motion" && (
        <fieldset className="influencer-route" data-testid="post-motions">
          <legend className="field__label">Movimento</legend>
          {motions.length === 0 && <EmptyState icon={Megaphone} title="Nenhum vídeo de movimento ainda"
            actions={<NavLink to={paths.influencerVideo({ projectId, entityId: draft.entityId || undefined })} className="btn btn--secondary btn--sm">Escolher um vídeo de movimento</NavLink>}>
            <p>No assistente, você pode subir um vídeo ou escolher um do banco.</p>
          </EmptyState>}
          {motions.map((m) => {
            const kept = post?.motion_id === m.id && draft.motionId === m.id;
            const blocked = !m.compat.usable && !kept;
            return (
              <div key={m.id} className={cx("influencer-route__motion", blocked && "is-blocked")}>
                <label>
                  <input
                    type="radio"
                    name={`${formId}-motion`}
                    checked={draft.motionId === m.id}
                    disabled={blocked}
                    onChange={() => setDraft({ ...draft, motionId: m.id, motionRevision: m.revision })}
                  />{" "}
                  {m.title} <span className="ws-meta-note">rev. {m.revision}</span> <MotionUsable motion={m} />
                </label>
                {!m.compat.usable && <span className="influencer-reasons__inline">{m.compat.blockers.join(" ")}</span>}
                {draft.motionId === m.id && draft.motionRevision !== m.revision && (
                  <span className="influencer-reasons__inline">
                    O post usa a revisão {draft.motionRevision}.{" "}
                    {m.compat.usable && (
                      <Button size="sm" variant="ghost" onClick={() => setDraft({ ...draft, motionRevision: m.revision })}>
                        Usar a revisão {m.revision}
                      </Button>
                    )}
                  </span>
                )}
              </div>
            );
          })}
        </fieldset>
      )}

      <label className="field">
        <span className="field__label">Gancho dos 0–2 s</span>
        <input value={draft.hook} maxLength={200} required onChange={(e) => setDraft({ ...draft, hook: e.target.value })} placeholder="o que aparece logo no começo" />
      </label>
      <label className="field">
        <span className="field__label">Legenda</span>
        <textarea rows={3} value={draft.caption} maxLength={2000} onChange={(e) => setDraft({ ...draft, caption: e.target.value })} />
      </label>
      <label className="field">
        <span className="field__label">Rótulo de IA (vai junto da legenda)</span>
        <input value={draft.aiLabel} maxLength={200} required onChange={(e) => setDraft({ ...draft, aiLabel: e.target.value })} />
        <small className="field__hint small">Ao publicar, marque também o selo de IA da própria rede; o rótulo não substitui direitos.</small>
      </label>
      <div className="influencer-caption-preview" data-testid="post-caption-preview">
        <span className="field__label">Como a legenda fica</span>
        <pre>{fullCaption}</pre>
      </div>

      {revision && (
        <div className="influencer-compare" data-testid="post-compare">
          <figure>
            <LibraryImage asset={revision.look.master_reference_id ? refs.get(revision.look.master_reference_id)?.asset : null} alt="Imagem-mestra" images={referenceImages} />
            <figcaption>Imagem-mestra · ficha rev. {revision.revision}</figcaption>
          </figure>
          {body && (
            <figure>
              <LibraryImage asset={refs.get(body.reference_id)?.asset} alt={VIEW_LABELS[body.view]} images={referenceImages} />
              <figcaption>{VIEW_LABELS[body.view]}</figcaption>
            </figure>
          )}
          {draft.route === "guided_motion" && motion?.derived && (
            <>
              <figure>
                <video src={urls.motionFile(motion.id, "trecho", motion.derived.revision)} controls loop muted preload="metadata" aria-label={`Movimento ${motion.title}`} />
                <figcaption>Movimento · {motion.compat.aspect_label}</figcaption>
              </figure>
              <figure className="influencer-compare__sheet">
                <ImagePreview src={urls.motionFile(motion.id, "folha", motion.derived.revision)} alt="Folha de quadros do movimento" caption={`${motion.title} · folha de quadros · ${motion.origin}`} />
                <figcaption>Compare enquadramento, corpo e mãos</figcaption>
              </figure>
            </>
          )}
        </div>
      )}

      <div className="button-row">
        <Button type="submit" variant="primary" disabled={busy}>
          Salvar rascunho
        </Button>
        <Button variant="ghost" disabled={busy} onClick={() => onDone(false)}>
          Cancelar
        </Button>
        <span className="ws-meta-note">Sem envio e sem fila: o rascunho só organiza as entradas.</span>
      </div>
      {error && (
        <p className="field-error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}

export function PostDrafts({
  projectId,
  influencers,
  motions,
  posts,
  reload,
  startNew = false,
  onCloseNew,
}: {
  projectId: string;
  influencers: InfluencerSummary[];
  motions: MotionView[];
  posts: InfluencerPostView[];
  reload: () => Promise<void>;
  startNew?: boolean;
  onCloseNew?: () => void;
}) {
  const [editing, setEditing] = useState<InfluencerPostView | "new" | null>(startNew ? "new" : null);
  return (
    <Section
      icon={Megaphone}
      title="Rascunhos de post"
      hint="Cada post usa a versão aprovada da ficha e do vídeo de movimento. Se algo muda, o post deixa de estar pronto e mostra o porquê."
      actions={
        editing === null && posts.length > 0 && (
          <Button size="sm" icon={Plus} onClick={() => setEditing("new")}>
            Novo rascunho
          </Button>
        )
      }
      className="influencer-section"
    >
      {editing !== null && (
        <PostEditor
          key={editing === "new" ? "new" : `${editing.id}:${editing.revision}`}
          projectId={projectId}
          post={editing === "new" ? null : editing}
          influencers={influencers}
          motions={motions}
          onDone={(saved) => {
            setEditing(null);
            onCloseNew?.();
            if (saved) void reload();
          }}
        />
      )}
      {posts.length === 0 ? (
        editing === null && <EmptyState icon={Megaphone} title="Nenhum rascunho de post ainda"
          actions={<Button variant="primary" size="sm" icon={Plus} onClick={() => setEditing("new")}>Novo rascunho</Button>}>
          <p>Prepare o gancho e a legenda de um post antes de conferir e publicar.</p>
        </EmptyState>
      ) : (
        <ul className="influencer-posts" data-testid="posts">
          {posts.map((p) => (
            <li key={p.id} className={cx("influencer-post", p.ready ? "is-ready" : "is-pending")} data-testid={`post-${p.id}`}>
              <div className="influencer-post__head">
                <strong>{p.title}</strong>
                <span className={cx("ws-badge", p.ready ? "ws-badge--ok" : "ws-badge--warn")}>{p.ready ? "entradas prontas · nada enviado" : "rascunho com pendências"}</span>
              </div>
              <p className="ws-meta-note">
                {p.entity_name} · ficha rev. {p.profile_revision} · {p.route_label}
                {p.motion_title ? ` · ${p.motion_title} (rev. ${p.motion_revision})` : ""} · revisão {p.revision}
              </p>
              <p className="influencer-post__hook">
                <span className="field__label">0–2 s:</span> {p.hook}
              </p>
              {p.blockers.length > 0 && (
                <ul className="influencer-reasons" aria-label="Pendências">
                  {p.blockers.map((b) => (
                    <li key={b}>{b}</li>
                  ))}
                </ul>
              )}
              {p.video_candidates?.filter(candidate => candidate.review === "approved").map(candidate => <p key={candidate.request_id}>
                <a href={candidate.video_url}>Vídeo aprovado · {candidate.engine}</a>
                {" · "}<ImagePreview src={candidate.sheet_url} alt="Folha 1 q/s" caption={`Post ${p.id} · folha 1 q/s · ${candidate.engine}`}>Folha 1 q/s</ImagePreview>
              </p>)}
              <div className="button-row">
                <Button size="sm" variant="ghost" icon={PenLine} onClick={() => setEditing(p)}>
                  Editar
                </Button>
                {p.ready && (
                  <a className="btn btn--secondary btn--sm" href={urls.influencerPostPackage(p.id)} download data-testid={`post-package-${p.id}`}>
                    <Download aria-hidden="true" size={14} /> Pacote de entrada (.zip)
                  </a>
                )}
                <ArchiveButton kind="post" itemId={p.id} name={p.title || "Post sem título"} onArchived={() => void reload()} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}
