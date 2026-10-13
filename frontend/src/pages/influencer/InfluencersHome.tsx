// Área Influencers (UX-S3): o que fazer agora primeiro. Meus influencers numa faixa compacta; os vídeos numa lista
// com etiquetas (assistir ≠ confirmar gasto) e o detalhe num painel; cadastros e rascunhos recolhidos no fim.
import { Plus, Upload, UserRoundPlus } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { HubCharacter, HubInfluencer, InfluencerHub } from "../../api/types";
import { Button, Callout, Section, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useNavigation } from "../../navigation";
import { MotionImport } from "./MotionBank";
import { FenakyImport, MotionGallery } from "./MotionGallery";
import { VideoList, useVideoUpdates } from "./RequestedVideos";
import { LibraryImage } from "./shared";

function InfluencerCard({ item }: { item: HubInfluencer }) {
  return (
    <li className={cx("inf-person", item.ready ? "inf-person--ready" : "inf-person--draft")} data-testid="hub-influencer" data-name={item.entity_name}>
      <span className="inf-person__image">
        <LibraryImage asset={item.master} alt={`Imagem principal de ${item.entity_name}`} caption={`${item.entity_name} · principal · Biblioteca`} />
      </span>
      <span className="inf-person__text">
        <strong>{item.entity_name}</strong>
        <span className="inf-person__meta">
          {item.ready ? <span className="ws-badge ws-badge--ok">Pronto para vídeos</span> : <span className="ws-badge ws-badge--warn">Ficha incompleta</span>}
          {" "}{item.videos} vídeo{item.videos === 1 ? "" : "s"}{item.to_review > 0 && ` · ${item.to_review} para conferir`}
        </span>
        {!item.ready && item.missing.length > 0 && (
          <span className="inf-why" data-testid="hub-missing">
            Falta: {item.missing[0]}{item.missing.length > 1 && ` (e mais ${item.missing.length - 1})`}
          </span>
        )}
      </span>
      <NavLink to={paths.influencer(item.project_id, item.entity_id)} className="btn btn--secondary btn--sm">
        Ver ficha
      </NavLink>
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
  return <details className="inf-more" data-testid="hub-posts">
    <summary>Rascunhos de post ({posts.data.length})</summary>
    {posts.data.map(post => <div key={post.id}><p><strong>{post.title}</strong> · {post.entity_name} · {post.project_name} · <NavLink to={paths.influencer(post.project_id, post.entity_id, "posts")}>Abrir rascunho</NavLink></p>
      {post.video_candidates?.filter(c => c.review === "approved").map(c => <p key={c.request_id}><a href={c.video_url}>Vídeo aprovado · {c.engine}</a></p>)}
    </div>)}
  </details>;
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

  const gallery = <Section
    title={`Galeria de vídeos de movimento (${view.motions.length})`}
    hint="Uma pessoa dançando ou fazendo um gesto; o influencer entra no lugar dela. Só vídeo gravado por nós, licenciado ou referência de terceiro vira vídeo."
    className="influencer-section"
    labelledBy="galeria-videos"
    actions={home && view.motions.length > 0 ? <Button size="sm" icon={Upload} onClick={() => setUploading((v) => !v)} aria-expanded={uploading}>Subir um vídeo</Button> : undefined}
  >
    {uploading && home && view.motions.length > 0 && <MotionImport projectId={home} onImported={async () => { setUploading(false); await hub.reload(); }} />}
    {view.motions.length === 0 && <>
      {/* Instalação nova (13/10): a galeria de referência vem pelo instalar-tudo.bat; daqui ela entra no banco. */}
      <p className="video-list__empty">Nenhum vídeo de movimento ainda. Comece pela galeria de referência (126 vídeos do Fenaky) ou suba um vídeo seu.</p>
      <FenakyImport projectId={home ?? null} has={0} onImported={hub.reload} />
    </>}
    {view.motions.length > 0 && (
      <div data-testid="hub-motions">
        {view.projects.filter(p => view.motions.some(m => m.project_id === p.id)).map(p => <div key={p.id}>
          <h3>Galeria · {p.name}</h3>
          <MotionGallery projectId={p.id} motions={view.motions.filter(m => m.project_id === p.id)} onChanged={hub.reload}
            useLabel="Usar no Novo vídeo" onUse={m => void navigate(paths.influencerVideo({ projectId: p.id, motionId: m.id }))} />
        </div>)}
      </div>
    )}
  </Section>;

  return (
    <div className="page inf-page">
      <header className="page-header">
        <div>
          <h1>Influencers</h1>
          <p className="page-header__lead">Confira os vídeos que voltaram, confirme envios e faça vídeos novos. Nada é postado sozinho.</p>
        </div>
        <div className="inf-actions">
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
              <span className="inf-why">Falta um influencer pronto: <NavLink to={paths.createInfluencer({ projectId: home ?? undefined })}>crie um</NavLink> ou complete a ficha.</span>
            </span>
          )}
        </div>
      </header>
      {!!hub.error && <Callout tone="error" role="alert">{errorMessage(hub.error)} — <NavLink to={paths.influencers}>Influencers</NavLink> · <Button onClick={() => void hub.reload()}>Atualizar vídeos e fichas</Button></Callout>}
      {uploading && home && view.motions.length === 0 && <MotionImport projectId={home} onImported={async () => { setUploading(false); await hub.reload(); }} />}

      <VideoList requests={view.requests} names={names} motions={view.motions} reload={hub.reload} movements={{ count: view.motions.length, panel: gallery }} />

      {view.influencers.length > 0 && <Section title={`Meus influencers (${view.influencers.length})`} className="influencer-section">
        <ul className="inf-people" data-testid="hub-influencers">
          {view.influencers.map((i) => <InfluencerCard key={i.entity_id} item={i} />)}
        </ul>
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
