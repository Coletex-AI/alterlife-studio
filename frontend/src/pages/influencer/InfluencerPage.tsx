// Influencer: fichas, movimentos, posts e troca plugável de pessoa (F2-35).
import { Plus, UserRoundCheck } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Button, Callout, Section, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { NavLink, paths, useNavigation } from "../../navigation";
import { InfluencerProfile } from "./InfluencerProfile";
import { MotionBank } from "./MotionBank";
import { PostDrafts } from "./PostDrafts";
import { LibraryImage } from "./shared";
import { RequestedVideos, useVideoUpdates } from "./RequestedVideos";
import { PersonSwaps } from "./PersonSwaps";

export function InfluencerPage({ projectId, entityId }: { projectId: string; entityId?: string }) {
  const { navigate } = useNavigation();
  const list = useResource(() => api.influencers(projectId), `${projectId}:influencers:${entityId ?? ""}`);
  const motions = useResource(() => api.influencerMotions(projectId), `${projectId}:influencer-motions`);
  const posts = useResource(() => api.influencerPosts(projectId), `${projectId}:influencer-posts`);
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:influencer-workspace`);
  const videos = useResource(() => api.influencerHub(), `${projectId}:${entityId ?? ""}:requested-videos`);
  useVideoUpdates(videos.data?.requests, videos.reload);
  const [candidate, setCandidate] = useState("");
  const [newPost, setNewPost] = useState(false);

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
  const view = list.data;
  const current = entityId ? view.influencers.find((i) => i.entity_id === entityId) : null;
  const candidateName = entityId ? view.candidates.find((c) => c.entity_id === entityId)?.name : null;

  return (
    <div className="page page--library influencer-page">
      <ProjectCrumbs
        projectId={projectId}
        authored={workspace.data ? isAuthoredProject(workspace.data.project) : false}
        name={view.project_name}
        page="Influencer"
        pageTo={paths.influencer(projectId)}
        current={entityId ? (current?.entity_name ?? candidateName ?? "Ficha") : undefined}
      />
      <header className="page-header">
        <div>
          <h1>Influencer</h1>
          <p className="page-header__lead">
            Uma pessoa adulta fictícia, com um traço absurdo-marca, ligada a um personagem da Biblioteca. Aqui ficam a ficha, o banco de
            movimentos e os rascunhos de post. “Trocar a pessoa” produz candidatos; gasto pago exige sua confirmação.
          </p>
        </div>
        <p className="library-summary mono" data-testid="influencer-summary">
          {view.influencers.length} influencer{view.influencers.length === 1 ? "" : "s"} · {motions.data?.length ?? "…"} movimento
          {motions.data?.length === 1 ? "" : "s"} · {posts.data?.length ?? "…"} rascunho{posts.data?.length === 1 ? "" : "s"}
        </p>
        <NavLink className="btn btn--primary" to={paths.influencerVideo({ projectId, entityId })}>Novo vídeo</NavLink>
      </header>
      {workspace.data && <ProjectNav projectId={projectId} area="influencer" authored={isAuthoredProject(workspace.data.project)} />}

      {videos.data && <RequestedVideos motions={videos.data.motions} requests={videos.data.requests.filter(r => r.project_id === projectId && (!entityId || r.intent.people.some(p => p.entity_id === entityId)))} reload={async () => { await Promise.all([videos.reload(), posts.reload(), list.reload()]); }} />}
      {!!videos.error && <Callout tone="error" role="alert">{errorMessage(videos.error)} — <NavLink to={paths.influencers}>Conferir vídeos em Influencers</NavLink> · <Button onClick={() => void videos.reload()}>Tentar ler os vídeos de novo</Button></Callout>}

      {entityId ? (
        <>
          <InfluencerProfile key={entityId} projectId={projectId} entityId={entityId} />
        </>
      ) : (
        <>
          {view.influencers.length > 0 && <Section icon={UserRoundCheck} title={`Influencers (${view.influencers.length})`} className="influencer-section">
                  <ul className="entity-cards" data-testid="influencer-list">
                    {view.influencers.map((i) => (
                      <li
                        key={i.entity_id}
                        className={cx("entity-card", i.needs_review ? "entity-card--stale" : `entity-card--${i.status === "approved" ? "approved" : i.status === "rejected" ? "rejected" : "draft"}`)}
                      >
                        <span className="entity-card__image">
                          <LibraryImage asset={i.master} alt={`Imagem-mestra de ${i.entity_name}`} caption={`${i.entity_name} · imagem-mestra · Biblioteca`} />
                        </span>
                        <div className="entity-card__body">
                          <p className="entity-card__kind">
                            {i.status_label} · ficha rev. {i.revision}
                            {i.needs_review && " · precisa de revisão"}
                          </p>
                          <h3 className="entity-card__name">
                            <NavLink to={paths.influencer(projectId, i.entity_id)}>{i.entity_name}</NavLink>
                          </h3>
                          <p className="ws-meta-note">
                            {[i.handle, i.niche].filter(Boolean).join(" · ") || "sem @ e nicho"}
                          </p>
                          {i.signature_trait && <p className="ws-meta-note">Traço-marca: {i.signature_trait}</p>}
                          <p className="ws-meta-note">
                            {i.posts} rascunho{i.posts === 1 ? "" : "s"} · {i.ready_posts} pronto{i.ready_posts === 1 ? "" : "s"}
                          </p>
                        </div>
                      </li>
                    ))}
                  </ul>
          </Section>}
        </>
      )}

          {motions.data?.length ? (
            <MotionBank
              projectId={projectId}
              motions={motions.data}
              reload={async () => {
                await Promise.all([motions.reload(), posts.reload()]);
              }}
            />
          ) : motions.error ? (
            <Callout tone="error" title="Banco de movimentos indisponível." role="alert">
              <p>{errorMessage(motions.error)} — <NavLink to={paths.influencers}>Abrir a galeria em Influencers</NavLink>.</p>
            </Callout>
          ) : null}
          {!entityId && posts.data && motions.data && <details><summary>Orçamento e pedido avançado</summary>
            <PersonSwaps projectId={projectId} posts={posts.data} motions={motions.data} influencers={view.influencers} reloadPosts={posts.reload} />
          </details>}

          {posts.data && !posts.data.some(p => !entityId || p.entity_id === entityId) && !newPost && <Button onClick={() => setNewPost(true)}>Novo rascunho</Button>}
          {posts.data && (newPost || posts.data.some(p => !entityId || p.entity_id === entityId)) && motions.data ? (
            <PostDrafts
              key={newPost ? "new" : "posts"}
              startNew={newPost}
              onCloseNew={() => setNewPost(false)}
              projectId={projectId}
              influencers={view.influencers}
              motions={motions.data}
              posts={posts.data.filter(p => !entityId || p.entity_id === entityId)}
              reload={async () => {
                await Promise.all([posts.reload(), list.reload()]);
              }}
            />
          ) : posts.error ? (
            <Callout tone="error" title="Rascunhos de post indisponíveis." role="alert">
              <p>{errorMessage(posts.error)} — <NavLink to={paths.influencers}>Conferir vídeos e fichas em Influencers</NavLink>.</p>
            </Callout>
          ) : null}
                {!entityId && view.candidates.length > 0 && <details className="inf-more"><summary>Outros personagens que podem virar influencer ({view.candidates.length})</summary>
                  <div className="field-row" data-testid="influencer-create">
                    <label className="field">
                      <span className="field__label">Criar ficha para um personagem da Biblioteca</span>
                      <select value={candidate} onChange={(e) => setCandidate(e.target.value)}>
                        <option value="">— escolha o personagem</option>
                        {view.candidates.map((c) => (
                          <option key={c.entity_id} value={c.entity_id}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <Button
                      variant="primary"
                      size="sm"
                      className="field-row__button"
                      icon={Plus}
                      disabled={!candidate}
                      onClick={() => void navigate(paths.influencer(projectId, candidate))}
                    >
                      Abrir ficha
                    </Button>
                  </div>
                </details>}
    </div>
  );
}
