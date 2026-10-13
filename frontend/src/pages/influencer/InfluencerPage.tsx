// Influencer: fichas, movimentos, posts e troca plugável de pessoa (F2-35). Com o personagem, a ficha (UX-S4):
// cabeçalho com foto, nome, status da ficha e “Novo vídeo”; abas Visão geral · Vídeos · Ficha e referências · Posts · Mais.
import { ChevronRight, CircleCheck, Plus, TriangleAlert, UserRoundCheck } from "lucide-react";
import { useEffect, useState, type KeyboardEvent, type ReactNode } from "react";
import { api, errorMessage } from "../../api/client";
import type { InfluencerHub, InfluencerListView, InfluencerPostView, InfluencerProfileView, MotionView, Workspace } from "../../api/types";
import { ArchiveButton } from "../../components/ArchiveButton";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { showDestination, useReveal } from "../../components/ShowDestination";
import { Button, Callout, Section, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { INFLUENCER_TABS, NavLink, paths, useNavigation, type InfluencerTab } from "../../navigation";
import { PersonaExport } from "../library/PersonaPackage";
import { InfluencerProfile } from "./InfluencerProfile";
import { MotionBank } from "./MotionBank";
import { PostDrafts } from "./PostDrafts";
import { LibraryImage } from "./shared";
import { VideoList, useVideoUpdates } from "./RequestedVideos";
import { PersonSwaps } from "./PersonSwaps";

const TAB_LABELS: Record<InfluencerTab, string> = { geral: "Visão geral", videos: "Vídeos", ficha: "Ficha e referências", posts: "Posts", mais: "Mais" };
/** O botão “Aprovar ficha” da aba Ficha: o cabeçalho e a Visão geral levam até ele (abre a aba e destaca). */
const DECIDE_TARGET = { selector: '[data-testid="influencer-profile-decide"] button', text: "Aprovar ficha" };

export function InfluencerPage({ projectId, entityId, tab }: { projectId: string; entityId?: string; tab?: InfluencerTab }) {
  const list = useResource(() => api.influencers(projectId), `${projectId}:influencers:${entityId ?? ""}`);
  const motions = useResource(() => api.influencerMotions(projectId), `${projectId}:influencer-motions`);
  const posts = useResource(() => api.influencerPosts(projectId), `${projectId}:influencer-posts`);
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:influencer-workspace`);
  const videos = useResource(() => api.influencerHub(), `${projectId}:${entityId ?? ""}:requested-videos`);
  useVideoUpdates(videos.data?.requests, videos.reload);

  if (!list.data) {
    return (
      <div className="page" role="status">
        {list.error ? (
          <Callout tone="error" title="Não foi possível abrir o Influencer." role="alert">
            <p>{errorMessage(list.error)} — <NavLink to={paths.influencers}>Escolher influencer no topo</NavLink>.</p>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  const reloadVideos = async () => { await Promise.all([videos.reload(), posts.reload(), list.reload()]); };
  const shared = { projectId, view: list.data, motions: motions.data, motionsError: motions.error, posts: posts.data, postsError: posts.error,
    reloadMotions: async () => { await Promise.all([motions.reload(), posts.reload()]); },
    reloadPosts: async () => { await Promise.all([posts.reload(), list.reload()]); } }; // prettier-ignore
  const videoError = !!videos.error && <Callout tone="error" role="alert">{errorMessage(videos.error)} — <NavLink to={paths.influencers}>Conferir vídeos em Influencers</NavLink> · <Button onClick={() => void videos.reload()}>Tentar ler os vídeos de novo</Button></Callout>;
  return entityId
    ? <InfluencerSheet key={entityId} {...shared} entityId={entityId} tab={tab} hub={videos.data} videoError={videoError} reloadVideos={reloadVideos} workspace={workspace.data} />
    : <ProjectInfluencers {...shared} hub={videos.data} videoError={videoError} reloadVideos={reloadVideos} workspace={workspace.data} />;
}

interface SharedProps {
  projectId: string; view: InfluencerListView; motions: MotionView[] | null; motionsError: unknown; posts: InfluencerPostView[] | null; postsError: unknown;
  reloadMotions: () => Promise<void>; reloadPosts: () => Promise<void>;
  hub: InfluencerHub | null; videoError: ReactNode; reloadVideos: () => Promise<void>; workspace: Workspace | null;
}

function Motions({ projectId, motions, motionsError, reloadMotions }: SharedProps) {
  if (motions?.length) return <MotionBank projectId={projectId} motions={motions} reload={reloadMotions} />;
  if (!motionsError) return null;
  return <Callout tone="error" title="Banco de movimentos indisponível." role="alert">
    <p>{errorMessage(motionsError)} — <NavLink to={paths.influencers}>Abrir a galeria em Influencers</NavLink>.</p>
  </Callout>;
}

function Posts({ projectId, view, motions, posts, postsError, reloadPosts, entityId }: SharedProps & { entityId?: string }) {
  const [newPost, setNewPost] = useState(false);
  const mine = posts?.filter(p => !entityId || p.entity_id === entityId) ?? [];
  if (postsError) return <Callout tone="error" title="Rascunhos de post indisponíveis." role="alert">
    <p>{errorMessage(postsError)} — <NavLink to={paths.influencers}>Conferir vídeos e fichas em Influencers</NavLink>.</p>
  </Callout>;
  if (!posts) return null;
  return <>
    {!mine.length && !newPost && <Button onClick={() => setNewPost(true)}>Novo rascunho</Button>}
    {(newPost || mine.length > 0) && motions && <PostDrafts key={newPost ? "new" : "posts"} startNew={newPost} onCloseNew={() => setNewPost(false)}
      projectId={projectId} influencers={view.influencers} motions={motions} posts={mine} reload={reloadPosts} />}
  </>;
}

/** Página do projeto sem personagem escolhido: todos os influencers, movimentos e rascunhos do projeto. */
function ProjectInfluencers(props: SharedProps) {
  const { navigate } = useNavigation();
  const { projectId, view, hub, workspace, posts, motions } = props;
  const [candidate, setCandidate] = useState("");
  return (
    <div className="page page--library influencer-page">
      <ProjectCrumbs projectId={projectId} authored={workspace ? isAuthoredProject(workspace.project) : false} name={view.project_name}
        page="Influencer" pageTo={paths.influencer(projectId)} />
      <header className="page-header">
        <div>
          <h1>Influencer</h1>
          <p className="page-header__lead">
            Uma pessoa adulta fictícia, com um traço absurdo-marca, ligada a um personagem da Biblioteca. Aqui ficam a ficha, o banco de
            movimentos e os rascunhos de post. “Trocar a pessoa” produz candidatos; gasto pago exige sua confirmação.
          </p>
        </div>
        <p className="library-summary mono" data-testid="influencer-summary">
          {view.influencers.length} influencer{view.influencers.length === 1 ? "" : "s"} · {motions?.length ?? "…"} movimento
          {motions?.length === 1 ? "" : "s"} · {posts?.length ?? "…"} rascunho{posts?.length === 1 ? "" : "s"}
        </p>
        <NavLink className="btn btn--primary" to={paths.influencerVideo({ projectId })}>Novo vídeo</NavLink>
      </header>
      {workspace && <ProjectNav projectId={projectId} area="influencer" authored={isAuthoredProject(workspace.project)} />}

      {hub && <VideoList motions={hub.motions} requests={hub.requests.filter(r => r.project_id === projectId)} reload={props.reloadVideos} />}
      {props.videoError}

      {view.influencers.length > 0 && <Section icon={UserRoundCheck} title={`Influencers (${view.influencers.length})`} className="influencer-section">
        <ul className="entity-cards" data-testid="influencer-list">
          {view.influencers.map((i) => (
            <li key={i.entity_id}
              className={cx("entity-card", i.needs_review ? "entity-card--stale" : `entity-card--${i.status === "approved" ? "approved" : i.status === "rejected" ? "rejected" : "draft"}`)}>
              <span className="entity-card__image">
                <LibraryImage asset={i.master} alt={`Imagem-mestra de ${i.entity_name}`} caption={`${i.entity_name} · imagem-mestra · Biblioteca`} />
              </span>
              <div className="entity-card__body">
                <p className="entity-card__kind">{i.status_label} · ficha rev. {i.revision}{i.needs_review && " · precisa de revisão"}</p>
                <h3 className="entity-card__name"><NavLink to={paths.influencer(projectId, i.entity_id)}>{i.entity_name}</NavLink></h3>
                <p className="ws-meta-note">{[i.handle, i.niche].filter(Boolean).join(" · ") || "sem @ e nicho"}</p>
                {i.signature_trait && <p className="ws-meta-note">Traço-marca: {i.signature_trait}</p>}
                <p className="ws-meta-note">{i.posts} rascunho{i.posts === 1 ? "" : "s"} · {i.ready_posts} pronto{i.ready_posts === 1 ? "" : "s"}</p>
              </div>
            </li>
          ))}
        </ul>
      </Section>}

      <Motions {...props} />
      {posts && motions && <details><summary>Orçamento e pedido avançado</summary>
        <PersonSwaps projectId={projectId} posts={posts} motions={motions} influencers={view.influencers} reloadPosts={props.reloadPosts} />
      </details>}
      <Posts {...props} />
      {view.candidates.length > 0 && <details className="inf-more"><summary>Outros personagens que podem virar influencer ({view.candidates.length})</summary>
        <div className="field-row" data-testid="influencer-create">
          <label className="field">
            <span className="field__label">Criar ficha para um personagem da Biblioteca</span>
            <select value={candidate} onChange={(e) => setCandidate(e.target.value)}>
              <option value="">— escolha o personagem</option>
              {view.candidates.map((c) => <option key={c.entity_id} value={c.entity_id}>{c.name}</option>)}
            </select>
          </label>
          <Button variant="primary" size="sm" className="field-row__button" icon={Plus} disabled={!candidate}
            onClick={() => void navigate(paths.influencer(projectId, candidate))}>
            Abrir ficha
          </Button>
        </div>
      </details>}
    </div>
  );
}

/** Status da ficha no cabeçalho: a revisão mais nova e, se ela não vale, a aprovada em uso. */
function ProfileStatus({ profile, fallback, openFicha }: {
  profile: InfluencerProfileView | null; fallback?: { status: string; revision: number; needs_review: boolean }; openFicha: () => void;
}) {
  const current = profile ? profile.current : fallback ? { status: fallback.status, revision: fallback.revision } : null;
  const stale = profile ? profile.needs_review : !!fallback?.needs_review;
  const approved = profile?.approved && profile.approved.revision !== current?.revision ? profile.approved : null;
  if (!profile && !fallback) return <p className="inf-sheet__status" data-testid="influencer-status">Carregando a ficha…</p>;
  return <div className="inf-sheet__status" data-testid="influencer-status">
    {!current ? <>
      <span className="ws-badge ws-badge--gray">sem ficha</span>
      <Button size="sm" variant="primary" onClick={openFicha}>Preencher a ficha</Button>
    </> : current.status === "draft" ? <>
      <span className="ws-badge ws-badge--purple">rev. {current.revision} · rascunho</span>
      <Button size="sm" variant="approve" icon={CircleCheck} data-testid="influencer-status-approve"
        onClick={() => showDestination(window.location.hash, DECIDE_TARGET)}>Aprovar</Button>
    </> : stale ? <>
      <span className="ws-badge ws-badge--warn"><TriangleAlert aria-hidden="true" size={12} /> rev. {current.revision} · precisa de revisão</span>
      <Button size="sm" onClick={openFicha}>Revisar a ficha</Button>
    </> : current.status === "approved" ? (
      <span className="ws-badge ws-badge--ok inf-sheet__approved"><CircleCheck aria-hidden="true" size={13} /> rev. {current.revision} · aprovada</span>
    ) : <>
      <span className="ws-badge ws-badge--danger">rev. {current.revision} · recusada</span>
      <Button size="sm" onClick={openFicha}>Abrir a ficha</Button>
    </>}
    {approved && <span className="ws-meta-note">em uso: rev. {approved.revision} aprovada</span>}
  </div>;
}

function InfluencerSheet(props: SharedProps & { entityId: string; tab?: InfluencerTab }) {
  const { projectId, entityId, view, hub, workspace, posts, motions } = props;
  const summary = view.influencers.find((i) => i.entity_id === entityId);
  const name = summary?.entity_name ?? view.candidates.find((c) => c.entity_id === entityId)?.name ?? "Ficha";
  const { navigate } = useNavigation();
  const [profile, setProfile] = useState<InfluencerProfileView | null>(null);
  const [active, setActive] = useState<InfluencerTab>(props.tab ?? "geral");
  useEffect(() => { if (props.tab) setActive(props.tab); }, [props.tab]);
  const revealRef = useReveal<InfluencerTab>("ficha", setActive);
  const mine = hub?.requests.filter(r => r.project_id === projectId && r.intent.people.some(p => p.entity_id === entityId)) ?? [];
  const pending = {
    review: mine.filter(r => r.state === "ready" && r.review === "candidate").length,
    confirm: mine.filter(r => r.state === "awaiting_confirmation" || r.state === "draft").length,
    problem: mine.filter(r => r.state === "failed" || (r.state === "ready" && r.review === "redo")).length,
  };
  const returnTo = `${paths.influencer(projectId, entityId)}?aba=${active}`;
  const firstReview = mine.find(r => r.state === "ready" && r.review === "candidate");
  const firstConfirm = mine.find(r => r.state === "awaiting_confirmation");
  const firstDraft = mine.find(r => r.state === "draft");
  const myPosts = posts?.filter(p => p.entity_id === entityId) ?? [];
  const fields = (profile?.shown ?? profile?.current)?.fields;
  const current = profile?.current;
  const badge: Partial<Record<InfluencerTab, number>> = { videos: pending.review + pending.confirm + pending.problem, posts: myPosts.length };
  function onTabKey(event: KeyboardEvent<HTMLDivElement>) {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    const next = INFLUENCER_TABS[(INFLUENCER_TABS.indexOf(active) + step + INFLUENCER_TABS.length) % INFLUENCER_TABS.length]!;
    setActive(next);
    document.getElementById(`aba-${next}`)?.focus();
  }
  // Cada pendência leva à primeira linha da etiqueta certa, na aba Vídeos (o ShowDestination abre aba e etiqueta).
  const firstRow = (list: string) => () => showDestination(window.location.hash, { selector: `#${list} [data-testid="requested-video"]` });
  const todo: { id: string; text: string; action: ReactNode }[] = [];
  if (current?.status === "draft") todo.push({ id: "ficha", text: `A ficha rev. ${current.revision} está em rascunho, esperando sua aprovação.`,
    // Decidir só em Para aprovar (Coletex, 12/10): o botão leva às pendências deste influencer lá.
    action: <NavLink className="btn btn--sm btn--approve" to={entityId ? paths.inboxItem(entityId) : paths.inbox}>Aprovar em Para aprovar</NavLink> });
  else if (profile?.needs_review) todo.push({ id: "ficha", text: "A Biblioteca mudou depois da ficha aprovada: grave uma revisão nova.",
    action: <Button size="sm" onClick={() => setActive("ficha")}>Revisar a ficha</Button> });
  if (pending.review) todo.push({ id: "conferir", text: `${pending.review} vídeo${pending.review === 1 ? "" : "s"} pronto${pending.review === 1 ? "" : "s"} para conferir.`,
    action: <NavLink className="btn btn--primary btn--sm" to={firstReview ? paths.inboxRequest(firstReview.id, returnTo) : paths.inbox}>Decidir em Para aprovar</NavLink> });
  if (pending.confirm) todo.push({ id: "confirmar", text: `${pending.confirm} pedido${pending.confirm === 1 ? "" : "s"} esperando a confirmação do envio.`,
    action: <NavLink className="btn btn--sm" to={firstConfirm ? paths.inboxRequest(firstConfirm.id, returnTo) : paths.influencerVideo({ projectId, entityId, motionId: firstDraft?.intent.motion_id })}>{firstConfirm ? "Confirmar em Para aprovar" : "Conferir o rascunho"}</NavLink> });
  if (pending.problem) todo.push({ id: "problema", text: `${pending.problem} vídeo${pending.problem === 1 ? "" : "s"} com problema.`,
    action: <Button size="sm" onClick={firstRow("videos-com-problema-lista")}>Ver problemas</Button> });

  return (
    <div className="page page--library influencer-page inf-sheet" ref={revealRef}>
      <nav className="crumbs" aria-label="Você está em">
        <NavLink to={paths.influencers}>Influencers</NavLink>
        <ChevronRight aria-hidden="true" size={14} strokeWidth={2} />
        <span aria-current="page">{name}</span>
      </nav>
      <header className="inf-sheet__head" data-testid="influencer-sheet-head">
        <span className="inf-sheet__photo">
          <LibraryImage asset={summary?.master} alt={`Foto de ${name}`} caption={`${name} · imagem-mestra · Biblioteca`} />
        </span>
        <div className="inf-sheet__who">
          <h1>{name}</h1>
          <p className="inf-sheet__meta">{[summary?.handle, summary?.niche, view.project_name].filter(Boolean).join(" · ")}</p>
          <ProfileStatus profile={profile} fallback={summary} openFicha={() => setActive("ficha")} />
        </div>
        <NavLink className="btn btn--primary" to={paths.influencerVideo({ projectId, entityId })} data-testid="influencer-new-video">
          <Plus aria-hidden="true" size={16} /> Novo vídeo com {name}
        </NavLink>
        {summary && <ArchiveButton kind="influencer" itemId={entityId} name={name} onArchived={() => void navigate(paths.influencers)} />}
      </header>

      <div className="tabs" role="tablist" aria-label={`Ficha de ${name}`} onKeyDown={onTabKey}>
        {INFLUENCER_TABS.map(id => <button key={id} type="button" role="tab" id={`aba-${id}`} aria-controls={`painel-${id}`} aria-selected={active === id}
          tabIndex={active === id ? 0 : -1} className={cx("tabs__tab", active === id && "is-active")} data-testid={`influencer-tab-${id}`} onClick={() => setActive(id)}>
          {TAB_LABELS[id]}{!!badge[id] && <> <span className="tabs__count"><span className="mono">{badge[id]}</span></span></>}
        </button>)}
      </div>

      <div role="tabpanel" id="painel-geral" aria-labelledby="aba-geral" hidden={active !== "geral"} data-reveal="ficha:geral" className="inf-sheet__panel">
        <Section title="O que espera você">
          {todo.length ? <ul className="inf-todo" data-testid="influencer-todo">
            {todo.map(t => <li key={t.id}><span>{t.text}</span>{t.action}</li>)}
          </ul> : <p className="video-list__empty">Nada esperando você agora.</p>}
        </Section>
        {fields && <Section title="Quem é">
          <dl className="inf-facts">
            {fields.persona && <><dt>Persona</dt><dd>{fields.persona}</dd></>}
            {fields.signature_trait && <><dt>Traço-marca</dt><dd>{fields.signature_trait}</dd></>}
            {fields.niche && <><dt>Nicho</dt><dd>{fields.niche}</dd></>}
            {fields.catchphrases.length > 0 && <><dt>Bordões</dt><dd>{fields.catchphrases.map(c => `“${c}”`).join(" · ")}</dd></>}
            {fields.signature_dance && <><dt>Dança-marca</dt><dd>{fields.signature_dance}</dd></>}
          </dl>
        </Section>}
      </div>

      <div role="tabpanel" id="painel-videos" aria-labelledby="aba-videos" hidden={active !== "videos"} data-reveal="ficha:videos" className="inf-sheet__panel">
        {hub && <VideoList motions={hub.motions} requests={mine} reload={props.reloadVideos} returnTo={returnTo} />}
        {props.videoError}
      </div>

      <div role="tabpanel" id="painel-ficha" aria-labelledby="aba-ficha" hidden={active !== "ficha"} data-reveal="ficha:ficha" className="inf-sheet__panel">
        <InfluencerProfile key={entityId} projectId={projectId} entityId={entityId} onView={setProfile} />
      </div>

      <div role="tabpanel" id="painel-posts" aria-labelledby="aba-posts" hidden={active !== "posts"} data-reveal="ficha:posts" className="inf-sheet__panel">
        <Posts {...props} />
      </div>

      <div role="tabpanel" id="painel-mais" aria-labelledby="aba-mais" hidden={active !== "mais"} data-reveal="ficha:mais" className="inf-sheet__panel">
        <Section title="Projeto" hint="Roteiro, Cenas e Montagem do projeto deste influencer.">
          {workspace && <ProjectNav projectId={projectId} area="influencer" authored={isAuthoredProject(workspace.project)} />}
          <p><NavLink to={paths.influencer(projectId)}>Todos os influencers e movimentos de “{view.project_name}”</NavLink></p>
        </Section>
        <Motions {...props} />
        {posts && motions && <details><summary>Trocas avançadas: orçamento e pedido manual</summary>
          <PersonSwaps projectId={projectId} posts={posts} motions={motions} influencers={view.influencers} reloadPosts={props.reloadPosts} />
        </details>}
        <PersonaExport projectId={projectId} entityId={entityId} name={name} />
      </div>
    </div>
  );
}
