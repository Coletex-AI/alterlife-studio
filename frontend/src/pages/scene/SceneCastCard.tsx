// Elenco, cenário e referências da cena (Antigravity rev. 4): quem aparece, a aparência desta cena e a imagem que vai à
// geração (e por quê), com as decisões e tentativas de imagem ali mesmo; no topo, a conta das referências que vão ao
// vídeo. Em Elementos (padrão), o Quadro A aprovado vai sempre e cada imagem do elenco pode ir JUNTO, até o limite
// confirmado do modelo (Omni: 4 no total = A + 3); passar disso bloqueia, e nada é retirado sozinho. Em Frames, as
// extras não vão: as caixas ficam desabilitadas e a escolha gravada fica como está. Mudar a escolha cria uma revisão
// nova do roteiro (aprove de novo antes de montar o pacote de vídeo). Cena SEM escolha (F2-21): mostra que vai só o
// Quadro A e a escolha padrão proposta (regra do agente), que só vale ao clicar em “Aplicar escolha padrão”; aplicada,
// fica identificada como da regra, nunca como escolha humana.
import { ExternalLink, ImageOff, Send, Users } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { AssetExportView, BlockPromptEntry, EntityView, PipelineScene, PipelineView, PromptView, VideoMode } from "../../api/types";
import { useToast } from "../../components/feedback";
import { StatusBadge } from "../../components/ReviewStatus";
import { cx } from "../../components/ui";
import { queueOpen, type FlowStatus } from "../../lib/useFlowStatus";
import { NavLink, paths } from "../../navigation";
import { useMutationGuard } from "../../lib/mutationGuard";
import { AppearanceDecisions, ImageAttempt } from "../pipeline/shared";
import { imageFor } from "./sceneLogic";

const KIND: Record<string, string> = { character: "Personagem", setting: "Cenário", prop: "Objeto" };

export function SceneCastCard({
  projectId,
  scene,
  data,
  entry,
  prompt,
  entities,
  flow,
  assetExports,
  mode,
  startApproved,
  confirmed,
  model,
  modelKey,
  onChanged,
}: {
  projectId: string;
  scene: PipelineScene;
  data: PipelineView;
  entry: BlockPromptEntry | undefined;
  prompt: PromptView | null;
  entities: Map<string, EntityView>;
  flow: FlowStatus;
  /** null = ainda carregando (o “Gerar no Flow” espera, para não apontar o caminho errado). */
  assetExports: AssetExportView[] | null;
  mode: VideoMode;
  startApproved: boolean;
  confirmed: number | null;
  model: string;
  /** Chave do modelo de vídeo (ex.: video-omni): o limite dele vale ao aplicar a escolha padrão. */
  modelKey: string;
  onChanged: () => void;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const { guard, blocked } = useMutationGuard();
  const [error, setError] = useState<string | null>(null);
  const imageResults = data.image_results ?? [];
  const cast = entry?.cast ?? [];
  const chosen = prompt?.dependencies?.video_reference_ids ?? [];
  const depsCast = prompt?.dependencies?.cast ?? [];
  const total = 1 + chosen.length;
  const over = confirmed != null && total > confirmed;
  const full = confirmed != null && total >= confirmed;
  const problems = prompt?.video_reference_problems ?? [];
  const choice = prompt?.video_reference_choice ?? null;
  const proposal = prompt && !choice ? prompt.video_reference_default ?? null : null;
  const fitting = confirmed != null ? Math.max(0, confirmed - 1) : null; // o Quadro A ocupa uma das confirmadas
  const frames = mode === "Frames";
  const locked = busy || frames || !startApproved || !prompt || blocked(["results", "capabilities"]);

  async function toggle(id: string, on: boolean) {
    if (!prompt) return;
    setBusy(true);
    setError(null);
    try {
      const next = on ? [...chosen, id] : chosen.filter((x) => x !== id);
      await guard("setVideoReferences", ["results", "capabilities"], () => api.setVideoReferences(prompt.id, prompt.revision, next), scene.block_id);
      notify("Imagens do vídeo atualizadas: revisão nova do roteiro (aprove de novo).", "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function applyDefault() {
    if (!prompt) return;
    setBusy(true);
    setError(null);
    try {
      await guard("applyDefaultVideoReferences", ["results", "capabilities"], () => api.applyDefaultVideoReferences(prompt.id, prompt.revision, modelKey), scene.block_id);
      notify("Escolha padrão aplicada como regra do agente: revisão nova do roteiro (aprove de novo).", "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  // As imagens do roteiro (dependências do prompt) de cada membro; as que não casam com ninguém ficam no topo, sem sumir.
  const imagesOf = (entityId: string) => depsCast.filter((c) => c.entity_id === entityId).flatMap((c) => c.references.map((r) => ({ cast: c, ref: r })));
  const listed = new Set(cast.flatMap((m) => imagesOf(m.entity_id).map((i) => i.ref.reference_id)));
  const loose = depsCast.flatMap((c) => c.references.map((r) => ({ cast: c, ref: r }))).filter((i) => !listed.has(i.ref.reference_id));

  const checkbox = (item: { cast: (typeof depsCast)[number]; ref: (typeof depsCast)[number]["references"][number] }) => {
    const on = chosen.includes(item.ref.reference_id);
    return (
      <label key={item.ref.reference_id} className="ws-check">
        <input type="checkbox" disabled={locked || (!on && full)} checked={on} onChange={(e) => void toggle(item.ref.reference_id, e.target.checked)} />
        <span>
          Usar como referência extra no pacote{item.ref.caption ? ` — ${item.ref.caption}` : ""}
          <span className="sr-only">
            {" "}
            · {item.cast.entity_name}
            {item.cast.variant_name ? ` (${item.cast.variant_name})` : ""}
            {item.ref.caption ? ` — ${item.ref.caption}` : ""}
          </span>
        </span>
      </label>
    );
  };

  return (
    <section className="ws-card" id="cena-elenco" data-testid="scene-cast" aria-labelledby="cena-elenco-titulo">
      <h2 className="ws-card__title" id="cena-elenco-titulo">
        <span>
          <Users aria-hidden="true" size={16} /> Elenco, cenário e referências
        </span>
        <span className="ws-badge ws-badge--purple">
          {cast.length} {cast.length === 1 ? "membro" : "membros"}
        </span>
      </h2>

      <div className="ws-refs" data-testid="scene-video-refs">
        <div className="ws-refs__head">
          <div>
            <strong>Referências ativas para o vídeo no Flow:</strong>{" "}
            <span className={cx("ws-badge", frames ? "ws-badge--warn" : "ws-badge--purple")}>{frames ? "Modo Frames (A + B)" : `${total} ${total === 1 ? "ativa" : "ativas"}`}</span>
          </div>
          <div className="ws-refs__breakdown" data-testid="scene-video-refs-count">
            {frames
              ? "Orientado pelos 2 quadros (A inicial e B final); as extras do elenco são só de Elementos — a escolha fica guardada"
              : `${total} de ${confirmed ?? "?"} no ${model} (o quadro inicial conta): Quadro A + ${chosen.length} extra${chosen.length === 1 ? "" : "s"} do elenco`}
          </div>
        </div>
        <p className="ws-meta-note" style={{ margin: 0 }}>
          {frames
            ? "Frames: interpolação entre o Quadro A (Início) e o Quadro B (Fim), os dois aprovados."
            : `Elementos (padrão): o Quadro A aprovado guia composição, cenário, luz, roupas e identidade; as imagens do elenco são opcionais (limite do ${model}: ${confirmed ?? "?"} no total = Quadro A + até ${confirmed != null ? confirmed - 1 : "?"} extras).`}
          {!startApproved && " As caixas ficam liberadas depois que o Quadro A for aprovado."}
        </p>
        {!frames && over && (
          <p className="ws-refs__warning" role="alert">
            <strong>Passou do limite do modelo:</strong> {total} referências (limite: {confirmed} no total). O pacote fica bloqueado até desmarcar — nada é retirado sozinho.
          </p>
        )}
        {problems.length > 0 && (
          <ul className="ws-refs__warning" data-testid="scene-video-refs-problems">
            {problems.map((p) => (
              <li key={p}>{p} Revise a escolha.</li>
            ))}
          </ul>
        )}
        {!frames && choice?.origin === "regra_padrao" && (
          <div className="ws-meta-note" data-testid="scene-video-refs-rule">
            <strong>Escolha padrão (regra do agente, não escolha humana)</strong>
            {choice.requested_by ? `, aplicada a pedido de ${choice.requested_by}` : ""}
            {choice.revision ? ` na revisão ${choice.revision}` : ""}.
            {choice.reasons.length > 0 && (
              <ul style={{ margin: "2px 0 0" }}>
                {choice.reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            )}
          </div>
        )}
        {!frames && proposal && (proposal.candidates.length > 0 || proposal.pending.length > 0) && (
          <div className="ws-refs__warning" data-testid="scene-video-refs-default">
            <p style={{ margin: 0 }}>
              <strong>Sem escolha das imagens do vídeo:</strong> o pacote em Elementos leva só o Quadro A, sem as referências do elenco.
            </p>
            {proposal.candidates.length > 0 && (
              <>
                <p style={{ margin: "4px 0 0" }}>{proposal.rule_label}</p>
                <ol style={{ margin: "2px 0 0" }}>
                  {proposal.candidates.map((c, i) => (
                    <li key={c.reference_id}>
                      {c.entity_name} — {c.reason}
                      {fitting != null && i >= fitting ? ` (fica fora pelo limite do ${model})` : ""}
                    </li>
                  ))}
                </ol>
              </>
            )}
            {proposal.pending.length > 0 && (
              <ul style={{ margin: "2px 0 0" }} data-testid="scene-video-refs-default-pending">
                {proposal.pending.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            )}
            {proposal.candidates.length > 0 && (
              <button type="button" className="ws-btn ws-btn--outline ws-btn--sm" style={{ marginTop: 6 }} disabled={locked} onClick={() => void applyDefault()}>
                Aplicar escolha padrão
              </button>
            )}
          </div>
        )}
        {loose.length > 0 && <div>{loose.map(checkbox)}</div>}
        {prompt && <p className="ws-meta-note" style={{ margin: "4px 0 0" }}>Mudar a escolha cria uma revisão nova do roteiro (aprove de novo antes de montar o pacote de vídeo).</p>}
        {error && <p className="field-error">{error}</p>}
      </div>

      {cast.length === 0 ? (
        <p className="ws-hint">Ninguém da Biblioteca ligado a esta cena ainda.</p>
      ) : (
        <ul className="ws-list">
          {cast.map((member) => {
            const entity = entities.get(member.entity_id);
            const variant = entity?.variants.find((v) => v.id === member.variant_id);
            const look = imageFor(member, scene, data, imageResults);
            // Tentativas desta aparência e da imagem principal (que vai como apoio): as mesmas que a aprovação em conjunto considera.
            const attempts = imageResults.filter((r) => r.entity_id === member.entity_id && [null, member.variant_id ?? null].includes(r.variant_id ?? null));
            const openAttempts = attempts.filter((r) => ["pendente", "provisorio"].includes(r.stages.review.status));
            // Fila do Flow: o item deste membro na fila mais recente, e o pacote atual que o leva (para “Gerar no Flow”).
            const sameLook = (x: { entity_id?: string | null; variant_id?: string | null }) =>
              x.entity_id === member.entity_id && (x.variant_id ?? null) === (member.variant_id ?? null);
            const queued = flow.run?.items.find(sameLook) ?? null;
            const queuedLast = queued?.attempts[queued.attempts.length - 1];
            const inQueue = !!queued && queueOpen(flow.run) && !["finished", "skipped", "blocked"].includes(queued.state);
            const packItem = (assetExports ?? [])
              .filter((pack) => !pack.superseded_by)
              .flatMap((pack) => pack.items.filter((i) => sameLook(i) && !i.stale_reason).map((i) => ({ pack, item: i })))[0];
            const needsImage = look.tone !== "ok";
            return (
              <li key={member.entity_id} className="ws-entity" data-testid="scene-member" data-name={member.name}>
                <div className="ws-entity__thumb">
                  {look.ref ? (
                    <img src={urls.asset(look.ref.asset_id)} alt={`Imagem de ${member.name}`} loading="lazy" />
                  ) : (
                    <span>
                      <ImageOff aria-hidden="true" size={16} />
                      <br />
                      sem imagem
                    </span>
                  )}
                </div>
                <div className="ws-entity__body">
                  <div className="ws-entity__row">
                    <span className="ws-entity__name">
                      {member.name} {member.entity_state !== "approved" && <StatusBadge state={member.entity_state} compact />}
                    </span>
                    <span className="ws-badge ws-badge--gray">{KIND[member.kind] ?? "Item"}</span>
                  </div>
                  <p className="ws-entity__variant" data-testid="scene-member-look">
                    {variant ? (
                      <>
                        Aparência nesta cena: <strong>{variant.name}</strong> — {variant.variant_spec || <em>sem descrição</em>}
                      </>
                    ) : (
                      <>Aparência principal{entity?.style_spec ? `: ${entity.style_spec}` : ""}</>
                    )}
                  </p>
                  <p className={cx("ws-entity__provenance", look.tone === "warn" && "is-warn")} data-testid="scene-member-image">
                    Imagem que vai à geração: {look.role}
                    {look.provisional && <strong> · uso provisório (revisão audiovisual não concluída)</strong>}
                  </p>
                  {openAttempts.length > 0 && (
                    <p className="ws-entity__provenance" data-testid="scene-member-to-review">
                      <span className="ws-badge ws-badge--warn">
                        {openAttempts.length} {openAttempts.length === 1 ? "variação" : "variações"} para revisar
                      </span>{" "}
                      em “Imagens importadas”, abaixo
                    </p>
                  )}
                  {inQueue && (
                    <p className="ws-entity__provenance" data-testid="scene-member-queue">
                      <Send aria-hidden="true" size={12} /> Na fila do Flow ({flow.run!.status_label}): <strong>{queuedLast?.state_label ?? queued!.status_label}</strong>
                      {queuedLast?.message ? ` — ${queuedLast.message}` : null} <NavLink to={paths.queue(projectId)}>ver a fila</NavLink>
                    </p>
                  )}
                  {needsImage && !inQueue && openAttempts.length === 0 && assetExports && (
                    <p className="ws-entity__provenance" data-testid="scene-member-generate">
                      {packItem ? (
                        <NavLink
                          to={paths.queue(projectId, { packId: packItem.pack.id, itemCodes: [packItem.item.code] })}
                          className="ws-btn ws-btn--outline ws-btn--sm"
                          title={`Abre a Fila do Flow com ${packItem.item.file_prefix} escolhido. Criar a fila não envia nada.`}
                        >
                          <Send aria-hidden="true" size={12} /> Gerar no Flow
                        </NavLink>
                      ) : (
                        <NavLink to={paths.library(projectId)}>Montar o pacote de imagens na Biblioteca para gerar no Flow</NavLink>
                      )}
                    </p>
                  )}
                  {imagesOf(member.entity_id).map(checkbox)}
                  {look.decision && <AppearanceDecisions projectId={projectId} items={[look.decision]} onChanged={onChanged} inline />}
                  {/* Detalhes do membro num só recolhível (como o card compacto do protótipo); nada sai da tela. */}
                  <details className="ws-fold" data-testid="scene-member-attempts">
                    <summary>
                      <span>
                        Imagens importadas ({attempts.length}){openAttempts.length > 0 ? ` — ${openAttempts.length} para revisar ou concluir` : ""}, identidade e ficha
                      </span>
                    </summary>
                    <div className="ws-fold__content">
                      {attempts.length > 0 ? (
                        <>
                          <h4>Imagens importadas{member.variant_id ? " (desta aparência e da principal)" : ""}</h4>
                          <ul className="pipeline-attempts">
                            {attempts.map((r) => (
                              <ImageAttempt key={`${r.id}:${r.reference_revision ?? ""}:${r.stages.review.status}`} result={r} onChanged={onChanged} compact />
                            ))}
                          </ul>
                        </>
                      ) : (
                        <p className="ws-meta-note">Nenhuma imagem importada para este membro.</p>
                      )}
                      <h4>Quem é (identidade, igual em todas as aparências)</h4>
                      <p>{entity?.identity_spec || <em>sem descrição</em>}</p>
                      <p>
                        <NavLink to={paths.libraryItem(projectId, member.entity_id, variant ? "aparencia" : "quem", scene.block_id)}>
                          Ficha completa na Biblioteca <ExternalLink aria-hidden="true" size={11} />
                        </NavLink>
                      </p>
                    </div>
                  </details>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
