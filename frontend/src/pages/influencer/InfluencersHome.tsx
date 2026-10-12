// Área Influencers: todos os projetos, fichas, movimentos e personagens que podem virar influencer.
// A ação principal abre a ficha existente, sem passar pelo assistente de criação.
import { Clapperboard, Plus, Upload, UserRound, UserRoundPlus } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { HubCharacter, HubInfluencer, InfluencerHub } from "../../api/types";
import { Button, Callout, Section, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useNavigation } from "../../navigation";
import { MotionImport } from "./MotionBank";
import { MotionGallery } from "./MotionGallery";
import { RequestedVideos, useVideoUpdates } from "./RequestedVideos";
import { PersonaExport } from "../library/PersonaPackage";
import { LibraryImage } from "./shared";

function InfluencerCard({ item }: { item: HubInfluencer }) {
  return (
    <li className={cx("entity-card", item.ready ? "entity-card--approved" : "entity-card--draft")} data-testid="hub-influencer" data-name={item.entity_name}>
      <span className="entity-card__image">
        <LibraryImage asset={item.master} alt={`Imagem principal de ${item.entity_name}`} caption={`${item.entity_name} · principal · Biblioteca`} />
      </span>
      <div className="entity-card__body">
        <h3 className="entity-card__name">{item.entity_name}</h3>
        <p className="entity-card__kind">
          {item.ready ? <span className="ws-badge ws-badge--ok">Pronto para vídeos</span> : <span className="ws-badge ws-badge--warn">Ficha incompleta</span>}
          <span>{item.project_name}</span>
        </p>
        {(item.niche || item.signature_trait) && <p className="ws-meta-note">{[item.niche, item.signature_trait].filter(Boolean).join(" · ")}</p>}
        <p className="ws-meta-note">
          {item.videos} vídeo{item.videos === 1 ? "" : "s"}
          {item.to_review > 0 && (
            <>
              {" · "}
              <NavLink to={paths.influencer(item.project_id, item.entity_id)}>{item.to_review} para conferir</NavLink>
            </>
          )}
        </p>
        {!item.ready && item.missing.length > 0 && (
          <p className="inf-why" data-testid="hub-missing">
            Falta: {item.missing[0]}
            {item.missing.length > 1 && ` (e mais ${item.missing.length - 1})`} — <NavLink to={paths.influencer(item.project_id, item.entity_id)}>Completar ficha</NavLink>
          </p>
        )}
        <div className="button-row">
          <NavLink to={paths.influencer(item.project_id, item.entity_id)} className="btn btn--primary btn--sm">
            Ver ficha
          </NavLink>
        </div>
        <PersonaExport projectId={item.project_id} entityId={item.entity_id} name={item.entity_name} />
      </div>
    </li>
  );
}


function CharacterRow({ item }: { item: HubCharacter }) {
  return (
    <li className="inf-character" data-testid="hub-character">
      <span className="inf-character__image">
        <LibraryImage asset={item.image} alt={`Imagem de ${item.name}`} caption={`${item.name} · referência · Biblioteca`} />
      </span>
      <span className="inf-character__text">
        <strong>{item.name}</strong>
        <span className="ws-meta-note">Personagem de “{item.project_name}”, ainda sem ficha de influencer</span>
      </span>
      <NavLink to={paths.createInfluencer({ projectId: item.project_id, entityId: item.entity_id })} className="btn btn--secondary btn--sm">
        Criar ficha
      </NavLink>
    </li>
  );
}

function GlobalPostDrafts({ projects }: { projects: InfluencerHub["projects"] }) {
  const posts = useResource(async () => (await Promise.all(projects.map(async p =>
    (await api.influencerPosts(p.id)).map(post => ({ ...post, project_name: p.name, project_id: p.id }))))).flat(),
    `hub-posts:${projects.map(p => p.id).join(",")}`);
  if (posts.error) return <Callout tone="error">{errorMessage(posts.error)} — <Button onClick={() => void posts.reload()}>Atualizar rascunhos</Button></Callout>;
  if (!posts.data?.length) return null;
  return <Section title={`Rascunhos de post (${posts.data.length})`}>
    {posts.data.map(post => <div key={post.id}><p><strong>{post.title}</strong> · {post.project_name} · <NavLink to={paths.influencer(post.project_id)}>Abrir rascunho</NavLink></p>
      {post.video_candidates?.filter(c => c.review === "approved").map(c => <p key={c.request_id}><a href={c.video_url}>Vídeo aprovado · {c.engine}</a></p>)}
    </div>)}
  </Section>;
}

export function InfluencersHome() {
  const { navigate } = useNavigation();
  const hub = useResource(() => api.influencerHub(), "influencer-hub");
  const [uploading, setUploading] = useState(false);
  useVideoUpdates(hub.data?.requests, hub.reload);

  if (!hub.data) {
    return (
      <div className="page" role="status">
        {hub.error ? (
          <Callout tone="error" title="Não foi possível abrir os Influencers." role="alert">
            <p>{errorMessage(hub.error)} — <a href={paths.influencers} onClick={e => { e.preventDefault(); void hub.reload(); }}>Atualizar Influencers aqui</a>.</p>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  const view: InfluencerHub = hub.data;
  const ready = view.influencers.filter((i) => i.ready);
  const names = new Map(view.projects.map((p) => [p.id, p.name]));
  const home = view.home_project_id;
  const near = view.characters.filter((c) => c.project_id === home);
  const far = view.characters.filter((c) => c.project_id !== home);

  return (
    <div className="page inf-page">
      <header className="page-header">
        <div>
          <h1>Influencers</h1>
          <p className="page-header__lead">
            Seus personagens que viram gente nas redes. Escolha um e faça um vídeo novo a partir de um vídeo de movimento: o resultado volta para você
            conferir; nada é postado sozinho.
          </p>
        </div>
        <div className="inf-actions">
          {view.requests.some(r => r.state === "ready" && r.review === "candidate") && <a href="#videos-pedidos" className="btn btn--secondary" onClick={e => { e.preventDefault(); document.getElementById("videos-pedidos")?.scrollIntoView({ block: "start" }); }}>Para conferir agora</a>}
          {view.motions.length > 0 && <a href="#galeria-videos" className="btn btn--secondary" onClick={e => { e.preventDefault(); document.getElementById("galeria-videos")?.scrollIntoView({ block: "start" }); }}>Galeria de vídeos</a>}
          {home && view.motions.length === 0 && <Button icon={Upload} onClick={() => setUploading(true)}>Subir um vídeo</Button>}
          <NavLink to={paths.createInfluencer({ projectId: home ?? undefined })} className="btn btn--secondary">
            <UserRoundPlus aria-hidden="true" size={16} /> Criar influencer
          </NavLink>
          {ready.length > 0 ? (
            <NavLink to={paths.influencerVideo()} className="btn btn--primary" data-testid="hub-new-video">
              <Plus aria-hidden="true" size={16} /> Novo vídeo
            </NavLink>
          ) : (
            <span className="inf-disabled">
              <Button variant="primary" icon={Plus} disabled>
                Novo vídeo
              </Button>
              <span className="inf-why">Falta um influencer pronto: <NavLink to={paths.createInfluencer({ projectId: home ?? undefined })}>crie um</NavLink> ou complete a ficha abaixo.</span>
            </span>
          )}
        </div>
      </header>
      {!!hub.error && <Callout tone="error" role="alert">{errorMessage(hub.error)} — <NavLink to={paths.influencers}>Influencers</NavLink> · <Button onClick={() => void hub.reload()}>Atualizar vídeos e fichas</Button></Callout>}

      <RequestedVideos requests={view.requests} names={names} reload={hub.reload} />

      {view.influencers.length > 0 && <Section icon={UserRound} title={`Influencers (${view.influencers.length})`} className="influencer-section">
          <ul className="entity-cards" data-testid="hub-influencers">
            {view.influencers.map((i) => (
              <InfluencerCard key={i.entity_id} item={i} />
            ))}
          </ul>
      </Section>}


      {(view.motions.length > 0 || uploading) && <Section
        icon={Clapperboard}
        title={`Galeria de vídeos de movimento (${view.motions.length})`}
        hint="Uma pessoa dançando ou fazendo um gesto; o influencer entra no lugar dela. Só vídeo gravado por nós, licenciado ou referência de terceiro vira vídeo."
        className="influencer-section"
        labelledBy="galeria-videos"
        actions={
          home && view.motions.length > 0 ? (
            <Button size="sm" icon={Upload} onClick={() => setUploading((v) => !v)} aria-expanded={uploading}>
              Subir um vídeo
            </Button>
          ) : undefined
        }
      >
        {uploading && home && (
          <MotionImport
            projectId={home}
            onImported={async () => {
              setUploading(false);
              await hub.reload();
            }}
          />
        )}
        {view.motions.length > 0 && (
          <div data-testid="hub-motions">
            {view.projects.filter(p => view.motions.some(m => m.project_id === p.id)).map(p => <div key={p.id}>
              <h3>Galeria · {p.name}</h3>
              <MotionGallery projectId={p.id} motions={view.motions.filter(m => m.project_id === p.id)} onChanged={hub.reload}
                useLabel="Usar no Novo vídeo" onUse={m => void navigate(paths.influencerVideo({ projectId: p.id, motionId: m.id }))} />
            </div>)}
          </div>
        )}
      </Section>}
      <GlobalPostDrafts key={view.requests.map(r => `${r.id}:${r.review}`).join(",")} projects={view.projects} />

      {view.characters.length > 0 && <details className="inf-more">
        <summary>Outros personagens que podem virar influencer ({view.characters.length})</summary>
        <ul className="inf-characters" data-testid="hub-characters">
          {[...near, ...far].map(c => <CharacterRow key={c.entity_id} item={c} />)}
        </ul>
      </details>}
    </div>
  );
}
