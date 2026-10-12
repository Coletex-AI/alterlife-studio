// Área Influencers: todos os projetos, fichas, movimentos e personagens que podem virar influencer.
// A ação principal abre a ficha existente, sem passar pelo assistente de criação.
import { Clapperboard, Plus, Upload, UserRound, UserRoundPlus } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { HubCharacter, HubInfluencer, InfluencerHub } from "../../api/types";
import type { HubSwapRequest } from "../../api/swaps";
import { Button, Callout, EmptyState, Section, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useNavigation } from "../../navigation";
import { MotionImport } from "./MotionBank";
import { MotionGallery } from "./MotionGallery";
import { RequestedVideo, RequestedVideos, useVideoUpdates } from "./RequestedVideos";
import { PersonaExport } from "../library/PersonaPackage";
import { LibraryImage } from "./shared";

function InfluencerCard({ item, latest, reload }: { item: HubInfluencer; latest?: HubSwapRequest; reload: () => Promise<void> }) {
  return (
    <li className={cx("entity-card", item.ready ? "entity-card--approved" : "entity-card--draft")} data-testid="hub-influencer" data-name={item.entity_name}>
      <span className="entity-card__image">
        <LibraryImage asset={item.master} alt={`Imagem principal de ${item.entity_name}`} />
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
        {latest && <div><strong>Último vídeo pedido</strong><RequestedVideo request={latest} reload={reload} /></div>}
      </div>
    </li>
  );
}


function CharacterRow({ item }: { item: HubCharacter }) {
  return (
    <li className="inf-character" data-testid="hub-character">
      <span className="inf-character__image">
        <LibraryImage asset={item.image} alt={`Imagem de ${item.name}`} />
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
          <a href="#videos-pedidos" className="btn btn--secondary" onClick={e => { e.preventDefault(); document.getElementById("videos-pedidos")?.scrollIntoView({ block: "start" }); }}>Vídeos pedidos</a>
          <a href="#galeria-videos" className="btn btn--secondary" onClick={e => { e.preventDefault(); document.getElementById("galeria-videos")?.scrollIntoView({ block: "start" }); }}>Galeria de vídeos</a>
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

      <Section icon={UserRound} title={`Influencers (${view.influencers.length})`} className="influencer-section">
        {view.influencers.length === 0 ? (
          <EmptyState
            icon={UserRound}
            title="Nenhum influencer ainda"
            actions={
              <NavLink to={paths.createInfluencer({ projectId: home ?? undefined })} className="btn btn--primary btn--sm">
                <UserRoundPlus aria-hidden="true" size={14} /> Criar influencer
              </NavLink>
            }
          >
            <p>Em poucos passos: nome e conceito, a imagem do personagem, a ficha de 3 painéis e a sua conferência.</p>
          </EmptyState>
        ) : (
          <ul className="entity-cards" data-testid="hub-influencers">
            {view.influencers.map((i) => (
              <InfluencerCard key={i.entity_id} item={i} latest={view.requests.find(r => r.intent.people.some(p => p.entity_id === i.entity_id))} reload={hub.reload} />
            ))}
          </ul>
        )}
      </Section>

      <RequestedVideos requests={view.requests} names={names} reload={hub.reload} />

      <Section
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
        {view.motions.length === 0 && !uploading ? (
          <EmptyState
            icon={Clapperboard}
            title="Nenhum vídeo de movimento ainda"
            actions={
              home ? (
                <Button variant="primary" size="sm" icon={Upload} onClick={() => setUploading(true)}>
                  Subir um vídeo
                </Button>
              ) : (
                <NavLink to={paths.createInfluencer()} className="btn btn--primary btn--sm">
                  Criar o primeiro influencer
                </NavLink>
              )
            }
          >
            <p>{home ? `O vídeo entra no banco de “${names.get(home)}”, com os direitos.` : "O banco fica no projeto dos influencers: crie o primeiro influencer antes."}</p>
          </EmptyState>
        ) : null}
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
      </Section>

      <Section icon={UserRoundPlus} title="Outros personagens que podem virar influencer" className="influencer-section">
        {view.characters.length === 0 ? (
          <p className="ws-hint">Todos os personagens da Biblioteca já têm ficha. Para um personagem novo, use “Criar influencer”.</p>
        ) : (
          <>
            {near.length > 0 && (
              <ul className="inf-characters" data-testid="hub-characters">
                {near.map((c) => (
                  <CharacterRow key={c.entity_id} item={c} />
                ))}
              </ul>
            )}
            {far.length > 0 && (
              <details className="inf-more" open={near.length === 0}>
                <summary>Personagens de outros projetos ({far.length})</summary>
                <ul className="inf-characters">
                  {far.map((c) => (
                    <CharacterRow key={c.entity_id} item={c} />
                  ))}
                </ul>
              </details>
            )}
          </>
        )}
      </Section>
    </div>
  );
}
