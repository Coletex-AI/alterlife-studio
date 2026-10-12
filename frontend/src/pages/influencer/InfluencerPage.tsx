// Influencer: fichas, movimentos, posts e troca plugável de pessoa (F2-35).
import { Plus, UserRoundCheck } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Button, Callout, EmptyState, Section, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { NavLink, paths, useNavigation } from "../../navigation";
import { InfluencerProfile } from "./InfluencerProfile";
import { MotionBank } from "./MotionBank";
import { PostDrafts } from "./PostDrafts";
import { PersonSwaps } from "./PersonSwaps";
import { LibraryImage } from "./shared";
import { RequestedVideos, useVideoUpdates } from "./RequestedVideos";

export function InfluencerPage({ projectId, entityId }: { projectId: string; entityId?: string }) {
  const { navigate } = useNavigation();
  const list = useResource(() => api.influencers(projectId), `${projectId}:influencers:${entityId ?? ""}`);
  const motions = useResource(() => api.influencerMotions(projectId), `${projectId}:influencer-motions`);
  const posts = useResource(() => api.influencerPosts(projectId), `${projectId}:influencer-posts`);
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:influencer-workspace`);
  const videos = useResource(() => api.influencerHub(), `${projectId}:${entityId ?? ""}:requested-videos`);
  useVideoUpdates(videos.data?.requests, videos.reload);
  const [candidate, setCandidate] = useState("");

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
      </header>
      {workspace.data && <ProjectNav projectId={projectId} area="influencer" authored={isAuthoredProject(workspace.data.project)} />}

      {entityId ? (
        <>
          {videos.data && <RequestedVideos requests={videos.data.requests.filter(r => r.intent.people.some(p => p.entity_id === entityId))} reload={videos.reload} />}
          {videos.error && <Callout tone="error" role="alert">{errorMessage(videos.error)} — <NavLink to={paths.influencers}>Conferir Vídeos pedidos em Influencers</NavLink> · <Button onClick={() => void videos.reload()}>Tentar ler os vídeos de novo</Button></Callout>}
          <InfluencerProfile key={entityId} projectId={projectId} entityId={entityId} />
        </>
      ) : (
        <>
          <Section icon={UserRoundCheck} title="Influencers" className="influencer-section">
            {view.influencers.length === 0 && view.candidates.length === 0 ? (
              <EmptyState
                icon={UserRoundCheck}
                title="Nenhum personagem na Biblioteca"
                actions={
                  <NavLink to={paths.libraryNew(projectId, "character")} className="btn btn--primary btn--sm">
                    <Plus aria-hidden="true" size={14} /> Cadastrar personagem
                  </NavLink>
                }
              >
                <p>O influencer nasce de um personagem da Biblioteca, com as imagens aprovadas dele.</p>
              </EmptyState>
            ) : (
              <>
                {view.influencers.length > 0 && (
                  <ul className="entity-cards" data-testid="influencer-list">
                    {view.influencers.map((i) => (
                      <li
                        key={i.entity_id}
                        className={cx("entity-card", i.needs_review ? "entity-card--stale" : `entity-card--${i.status === "approved" ? "approved" : i.status === "rejected" ? "rejected" : "draft"}`)}
                      >
                        <span className="entity-card__image">
                          <LibraryImage asset={i.master} alt={`Imagem-mestra de ${i.entity_name}`} />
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
                )}
                {view.candidates.length > 0 && (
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
                )}
              </>
            )}
          </Section>

          {motions.data ? (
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

          {posts.data && motions.data ? (
            <PostDrafts
              projectId={projectId}
              influencers={view.influencers}
              motions={motions.data}
              posts={posts.data}
              reload={async () => {
                await Promise.all([posts.reload(), list.reload()]);
              }}
            />
          ) : posts.error ? (
            <Callout tone="error" title="Rascunhos de post indisponíveis." role="alert">
              <p>{errorMessage(posts.error)} — <NavLink to={paths.influencers}>Conferir vídeos e fichas em Influencers</NavLink>.</p>
            </Callout>
          ) : null}
          {posts.data && motions.data && <PersonSwaps projectId={projectId} posts={posts.data} motions={motions.data}
            influencers={view.influencers} reloadPosts={posts.reload} />}
        </>
      )}
    </div>
  );
}
