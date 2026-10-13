// Página de Prompts, parte guiada: o que a cena mostra (em português), o próximo passo com uma única ação principal,
// as pendências com a ação que resolve cada uma, e a proposta do agente explicada em linguagem simples.
// "Aceitar proposta" cria uma revisão nova do texto (em rascunho). "Aprovar prompt" é a decisão que libera o texto
// para o pacote do Flow. As duas nunca aparecem com o mesmo peso nem com o mesmo nome.
import { ArrowRight, Check, CheckCircle2, ExternalLink, Flag, ImageOff, PenLine, RefreshCw, Sparkles, Wand2, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { BlockPromptEntry, BlockView, CastMember, FlowCapability, PromptField, PromptView, ProposalView, Workspace } from "../../api/types";
import { useToast } from "../../components/feedback";
import { StatusBadge } from "../../components/ReviewStatus";
import { Button, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { PROMPT_FIELD_LABELS } from "../../lib/labels";
import { formatRange, formatSeconds } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { fieldValue } from "./parts";

const pad = (n: number) => String(n).padStart(2, "0");
const KIND: Record<string, string> = { character: "Personagem", setting: "Cenário", prop: "Objeto" };

export type StepAction =
  | { type: "run"; label: string; run: () => Promise<void>; icon?: typeof Check; secondary?: { label: string; run: () => Promise<void> } }
  | { type: "link"; label: string; to: string }
  | { type: "scroll"; label: string; target: string };

export interface Step {
  id: string;
  /** Frase no imperativo: o que fazer. */
  title: string;
  detail?: ReactNode;
  action: StepAction;
  /** O último passo (aprovar) ou o seguinte (Produção) não são pendências. */
  final?: boolean;
  testId?: string;
}

export interface StepHandlers {
  create: () => Promise<void>;
  refresh: (mode: "keep_fields" | "regenerate") => Promise<void>;
}

export function editTarget(blockId: string): string {
  return `editar-${blockId}`;
}

export function proposalTarget(proposalId: string): string {
  return `proposta-${proposalId}`;
}

/** Abre o <details> do destino (se for um) e rola até ele. */
export function goTo(target: string): void {
  const element = document.getElementById(target);
  if (!element) return;
  if (element instanceof HTMLDetailsElement) element.open = true;
  element.scrollIntoView({ behavior: "smooth", block: "start" });
  const focusable = element.querySelector<HTMLElement>("summary, textarea, button");
  focusable?.focus({ preventScroll: true });
}

/** Passos em ordem. O primeiro é a ação principal; os demais, as pendências que vêm depois. */
export function nextSteps(args: {
  projectId: string;
  block: BlockView;
  entry: BlockPromptEntry;
  prompt: PromptView | null;
  proposals: ProposalView[];
  formDirty: boolean;
  handlers: StepHandlers;
}): Step[] {
  const { projectId, block, entry, prompt, proposals, formDirty, handlers } = args;
  const steps: Step[] = [];
  if (!prompt) {
    steps.push({
      id: "create",
      title: "Prepare o prompt desta cena",
      detail: "O estúdio monta o texto a partir da cena e de quem aparece nela, sem inventar dados. Depois você revisa e completa.",
      action: { type: "run", label: "Preparar prompt", run: handlers.create, icon: Wand2 },
    });
  }
  if (formDirty) {
    steps.push({
      id: "dirty",
      title: "Salve ou descarte o que você mudou no texto",
      action: { type: "scroll", label: "Ir para o texto", target: editTarget(block.id) },
    });
  }
  for (const proposal of proposals) {
    steps.push({
      id: `proposal-${proposal.id}`,
      title: `Decida a proposta do agente (${proposal.differences.length} campo(s) mudam)`,
      detail: "Aceitar põe esses campos numa revisão nova do texto, em rascunho. Não aprova nada.",
      action: { type: "scroll", label: "Ver o que a proposta muda", target: proposalTarget(proposal.id) },
    });
  }
  const blockers = prompt?.blockers ?? [];
  const dependencies = blockers.find((b) => b.kind === "dependencies");
  if (prompt && (dependencies || prompt.changes.length > 0)) {
    steps.push({
      id: "dependencies",
      title: "Atualize o prompt para as versões atuais da cena e da Biblioteca",
      testId: "prompt-changes",
      detail: (
        <>
          <ul className="step-detail__list">
            {prompt.changes.map((change) => (
              <li key={`${change.kind}-${change.subject_id ?? change.label}`}>
                <strong>{change.label}</strong>: {change.message}
              </li>
            ))}
          </ul>
          <p>
            Nada é atualizado sozinho. “Manter o texto” troca as versões usadas e mantém o texto que você escreveu; Identidade e Estilo que vieram só
            das fichas, sem edição, passam a seguir as fichas atuais.
          </p>
        </>
      ),
      action: {
        type: "run",
        label: "Usar as versões atuais e manter o texto",
        run: () => handlers.refresh("keep_fields"),
        icon: RefreshCw,
        secondary: { label: "Preparar o texto de novo…", run: () => handlers.refresh("regenerate") },
      },
    });
  }
  // Cena, fichas, aparências e imagens que faltam aprovar viram UM passo: a revisão em conjunto (uma decisão).
  const chosen = prompt?.flow_references ? new Set(prompt.flow_references.map((r) => r.reference_id)) : null;
  const pendingParts: string[] = [];
  if (block.review.state !== "approved") pendingParts.push(`a cena ${pad(block.position)}`);
  for (const member of entry.cast) {
    if (member.entity_state !== "approved") pendingParts.push(`a ficha de “${member.name}”`);
    else if (member.variant_id && member.variant_state && member.variant_state !== "approved")
      pendingParts.push(`a aparência “${member.variant_name}” de “${member.name}”`);
    const images = member.references.filter((ref) => ref.state !== "approved" && (!chosen || chosen.has(ref.id))).length;
    if (images) pendingParts.push(images > 1 ? `${images} imagens de “${member.name}”` : `a imagem de “${member.name}”`);
  }
  if (pendingParts.length > 0) {
    steps.push({
      id: "review-set",
      title: "Revise e aprove em conjunto: cena, elenco e imagens",
      detail: `Uma decisão no painel “Revisão em conjunto desta cena”: ${pendingParts.join(", ")}.`,
      action: { type: "scroll", label: "Ir para a revisão em conjunto", target: `conjunto-${block.id}` },
      testId: "step-review-set",
    });
  }
  for (const blocker of blockers.filter((b) => b.kind === "field")) {
    steps.push({
      id: `field-${blocker.label}`,
      title: blocker.label === "Campos" ? "Complete o texto do prompt" : `Corrija o texto: ${blocker.label}`,
      detail: blocker.message,
      action: { type: "scroll", label: "Editar o texto", target: editTarget(block.id) },
    });
  }
  if (blockers.some((b) => b.kind === "doubt")) {
    const open = (prompt?.reading_doubts ?? []).filter((d) => !d.decision).length;
    steps.push({
      id: "doubts",
      title: `Decida ${open} dúvida(s) da leitura`,
      detail: "Locutor, identidade ou ação incertos: resolva no texto ou assuma como está. O texto de geração não leva dúvidas.",
      action: { type: "scroll", label: "Ver as dúvidas", target: `duvidas-${block.id}` },
      testId: "step-doubts",
    });
  }
  for (const blocker of blockers.filter((b) => b.kind === "technical")) {
    steps.push({
      id: "technical",
      title: "Tire as notas da análise do texto de geração",
      detail: blocker.message,
      action: { type: "link", label: "Propor de novo pela leitura", to: paths.story(projectId) },
      testId: "step-technical",
    });
  }
  // Pendência que o servidor conhece e esta tela não detalhou (ex.: imagem fora do elenco atual).
  const known = new Set(["dependencies", "field", "block", "entity", "variant", "reference", "doubt", "technical"]);
  for (const blocker of blockers.filter((b) => !known.has(b.kind))) {
    steps.push({ id: `other-${blocker.label}`, title: blocker.message, action: { type: "scroll", label: "Ver detalhes", target: `historico-${block.id}` } });
  }
  if (prompt && steps.length === 0) {
    if (prompt.review.state === "approved" && prompt.duration_divergence && !prompt.duration_divergence.decision) {
      steps.push({
        id: "duration",
        title: "Decida a duração antes de exportar",
        detail: prompt.duration_divergence.message,
        action: { type: "scroll", label: "Ver as opções de duração", target: `duracao-${block.id}` },
        testId: "step-duration",
      });
    } else if (prompt.review.state === "approved") {
      steps.push({
        id: "production",
        final: true,
        title: "Prompt aprovado. Agora monte o pacote de vídeo na Produção",
        detail: "Na Produção, em “Pacote para gerar no Flow”, marque Vídeos e monte o pacote. Nada é gerado sem você.",
        action: { type: "link", label: "Ir para a Produção", to: paths.production(projectId) },
      });
    } else {
      steps.push({
        id: "approve",
        final: true,
        title: `Aprove o prompt (revisão ${prompt.revision})`,
        detail: "Aprovar libera este texto para o pacote do Flow. Confira antes o texto completo de vídeo e de imagem, logo abaixo.",
        // Decidir só em Para aprovar (Coletex, 12/10): abre este prompt lá e volta para esta cena.
        action: { type: "link", label: `Decidir em Para aprovar (revisão ${prompt.revision})`, to: paths.inboxDecision("prompt", prompt.id, paths.prompts(projectId, block.id)) },
      });
    }
  }
  return steps;
}


function ActionButton({ action, primary, busy, run }: { action: StepAction; primary: boolean; busy: boolean; run: (fn: () => Promise<void>) => void }) {
  if (action.type === "link") {
    return (
      <NavLink to={action.to} className={cx("btn", primary ? "btn--primary" : "btn--secondary", !primary && "btn--sm")}>
        <span>{action.label}</span>
        <ArrowRight aria-hidden="true" size={primary ? 16 : 14} strokeWidth={2} />
      </NavLink>
    );
  }
  if (action.type === "scroll") {
    return (
      <Button variant={primary ? "primary" : "secondary"} size={primary ? "md" : "sm"} trailingIcon={ArrowRight} onClick={() => goTo(action.target)}>
        {action.label}
      </Button>
    );
  }
  return (
    <>
      <Button variant={primary ? "primary" : "secondary"} size={primary ? "md" : "sm"} icon={action.icon} disabled={busy} onClick={() => run(action.run)}>
        {action.label}
      </Button>
      {primary && action.secondary && (
        <Button variant="ghost" size="sm" icon={Wand2} disabled={busy} onClick={() => run(action.secondary!.run)}>
          {action.secondary.label}
        </Button>
      )}
    </>
  );
}

/** O próximo passo da cena: uma frase, uma ação principal; o resto da lista vem recolhido logo abaixo. */
export function NextStepCard({ steps, busy, run }: { steps: Step[]; busy: boolean; run: (fn: () => Promise<void>) => void }) {
  const [first, ...rest] = steps;
  if (!first) return null;
  const pending = steps.filter((s) => !s.final).length;
  return (
    <section className={cx("next-step", first.final && "next-step--final")} aria-labelledby="proximo-passo" data-testid="next-step">
      <p className="next-step__eyebrow" id="proximo-passo">
        {first.id === "production" ? (
          <>
            <CheckCircle2 aria-hidden="true" size={14} strokeWidth={2.25} /> Pronto nesta cena
          </>
        ) : (
          <>
            <Flag aria-hidden="true" size={14} strokeWidth={2.25} /> Próximo passo
            {pending > 0 && <span className="next-step__count">{pending === 1 ? "falta 1 para aprovar" : `faltam ${pending} para aprovar`}</span>}
          </>
        )}
      </p>
      <h3 className="next-step__title">{first.title}</h3>
      {first.detail && (
        <div className="next-step__detail" data-testid={first.testId}>
          {first.detail}
        </div>
      )}
      <div className="next-step__actions">
        <ActionButton action={first.action} primary busy={busy} run={run} />
      </div>
      {rest.length > 0 && (
        <details className="next-step__rest">
          <summary>Depois disso ({rest.length})</summary>
          <ol className="next-step__list">
            {rest.map((step) => (
              <li key={step.id} data-testid={step.testId}>
                <span className="next-step__list-title">{step.title}</span>
                <ActionButton action={step.action} primary={false} busy={busy} run={run} />
              </li>
            ))}
          </ol>
        </details>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ a cena em português

export function SceneSummary({
  projectId,
  block,
  entry,
  prompt,
  workspace,
  busy,
  run,
  onChanged,
}: {
  projectId: string;
  block: BlockView;
  entry: BlockPromptEntry;
  prompt: PromptView | null;
  workspace: Workspace;
  busy: boolean;
  run: (fn: () => Promise<void>) => void;
  onChanged: () => Promise<void>;
}) {
  const frameId = prompt?.dependencies.composition_frame_id ?? block.frame_asset_ids[0] ?? null;
  const fields = prompt?.fields;
  const original = workspace.segments.filter((s) => s.block_ids.includes(block.id));
  const duration = fields ? fields.planned_duration_us : block.source_end_us - block.source_start_us;
  return (
    <section className="scene-summary" aria-labelledby={`cena-${block.id}`} data-testid="scene-summary">
      <h3 className="scene-summary__heading" id={`cena-${block.id}`}>
        A cena em português
      </h3>
      <div className="scene-summary__grid">
        <figure className="scene-summary__frame">
          {frameId ? (
            <img src={urls.asset(frameId)} alt={`Frame do vídeo original na cena ${pad(block.position)}`} loading="lazy" />
          ) : (
            <span className="frames__missing">sem frame</span>
          )}
          <figcaption>
            <span className="guide-tag guide-tag--original">vídeo original</span> só guia de enquadramento
          </figcaption>
        </figure>
        <dl className="scene-summary__facts">
          {fields?.still ? (
            <>
              <dt>Quadro inicial (imagem)</dt>
              <dd>{fields.still}</dd>
            </>
          ) : null}
          <dt>O que acontece</dt>
          <dd>{fields?.action || block.observed_visual || <em className="muted">a definir</em>}</dd>
          <dt>Duração</dt>
          <dd className="mono">
            {formatSeconds(duration)} s · {formatRange(block.source_start_us, block.source_end_us)} do vídeo
          </dd>
        </dl>
      </div>

      <h4 className="scene-summary__sub">Quem aparece e onde</h4>
      {entry.cast.length === 0 ? (
        <p className="muted small">Ninguém da Biblioteca está ligado a esta cena (abra “Mudar quem aparece” abaixo para ligar).</p>
      ) : (
        <ul className="cast-cards">
          {entry.cast.map((member) => (
            <li key={member.entity_id} className={cx("cast-card", member.entity_state !== "approved" && "is-pending")} data-testid="cast-card">
              <div className="cast-card__head">
                <span className="cast-card__kind">{KIND[member.kind] ?? "Item"}</span>
                <strong className="cast-card__name">{member.name}</strong>
                {member.variant_name && <span className="muted small">· {member.variant_name}</span>}
                <StatusBadge state={member.entity_state} compact />
                <NavLink to={paths.libraryItem(projectId, member.entity_id, "conferir", block.id)} className="link-button cast-card__open">
                  {member.entity_state === "approved" ? "Abrir na Biblioteca" : "Ver na Biblioteca"} <ExternalLink aria-hidden="true" size={12} strokeWidth={2} />
                </NavLink>
                {(member.entity_state !== "approved" || member.references.some((r) => r.state !== "approved")) && (
                  <NavLink to={paths.inboxItem(member.entity_id)} className="link-button cast-card__open">Decidir em Para aprovar</NavLink>
                )}
              </div>
              {member.references.length === 0 ? (
                <p className="cast-card__empty small">
                  <ImageOff aria-hidden="true" size={13} strokeWidth={2} /> Sem imagem de referência.{" "}
                  <NavLink to={paths.libraryItem(projectId, member.entity_id, "imagens", block.id)}>Carregar na Biblioteca</NavLink>
                </p>
              ) : (
                <ul className="cast-card__refs">
                  {member.references.map((ref) => (
                    <li key={ref.id} className={cx("ref-tile", ref.state !== "approved" && "is-pending")} data-testid="ref-tile">
                      <ImagePreview src={urls.asset(ref.asset_id)} alt={ref.caption || `Referência de ${member.name}`} className="ref-tile__image"
                        images={member.references.map(r => ({ src: urls.asset(r.asset_id), alt: r.caption || `Referência de ${member.name}`, caption: `${member.name} · ${r.caption || "referência"} · Biblioteca` }))} />
                      <p className="ref-tile__caption" title={ref.caption}>
                        {ref.caption || "Sem legenda."}
                      </p>
                      <div className="ref-tile__actions">
                        {ref.state !== "approved" && <StatusBadge state={ref.state} feminine compact />}
                        {ref.state !== "approved" ? (
                          <NavLink to={paths.inboxItem(member.entity_id)} className="btn btn--sm">Decidir em Para aprovar</NavLink>
                        ) : (
                          <span className="small ok-line">
                            <Check aria-hidden="true" size={12} strokeWidth={2.5} /> aprovada
                          </span>
                        )}
                        <NavLink to={paths.libraryItem(projectId, member.entity_id, "imagens", block.id)} className="link-button small">
                          Na Biblioteca
                        </NavLink>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}

      {prompt && prompt.flow_references && <FlowReferencesPicker prompt={prompt} entry={entry} busy={busy} run={run} onChanged={onChanged} />}

      <h4 className="scene-summary__sub">Falas da adaptação (pt-BR)</h4>
      {fields?.dialogue ? (
        <p className="scene-summary__dialogue" data-testid="scene-dialogue">
          {fields.dialogue}
        </p>
      ) : (
        <p className="muted small">Sem falas da adaptação nesta cena{prompt ? "" : " (o prompt ainda não existe)"}.</p>
      )}
      {original.length > 0 && (
        <details className="scene-summary__original">
          <summary>Falas originais (referência; não vão para o Flow)</summary>
          <ul>
            {original.map((segment) => (
              <li key={segment.id}>
                <span className="mono muted">{formatRange(segment.start_us, segment.end_us)}</span> {segment.text}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ imagens para o Flow (limite por operação)

/** Quantas imagens vão em cada operação do Flow, com a escolha atual: o limite é do modelo, não um número global. */
function capacityLines(count: number, caps: FlowCapability[]): { label: string; text: string; warn: boolean }[] {
  return caps.map((cap) => {
    if (cap.max_references != null && count > cap.max_references) {
      return { label: cap.label, text: `vão ${cap.max_references}; ${count - cap.max_references} fica(m) de fora, avisado no pacote`, warn: true };
    }
    if (count > cap.confirmed_references) {
      return { label: cap.label, text: `vão ${count}; acima das ${cap.confirmed_references} já confirmadas — confira no Flow`, warn: true };
    }
    return { label: cap.label, text: `vão ${count}`, warn: false };
  });
}

/** As imagens escolhidas para a geração, na ordem de anexo, com a função de cada uma. Itens essenciais vão primeiro e
 * entram no começo do texto exportado. O limite vale na exportação, por operação/modelo; o resto fica na Biblioteca. */
function FlowReferencesPicker({
  prompt,
  entry,
  busy,
  run,
  onChanged,
}: {
  prompt: PromptView;
  entry: BlockPromptEntry;
  busy: boolean;
  run: (fn: () => Promise<void>) => void;
  onChanged: () => Promise<void>;
}) {
  const notify = useToast();
  const caps = useResource(() => api.flowCapabilities(), "flow-capabilities");
  const chosen = prompt.flow_references ?? [];
  const chosenIds = chosen.map((r) => r.reference_id);
  const essentials = prompt.essential_entity_ids ?? [];
  const others = entry.cast.flatMap((member) =>
    member.references.filter((ref) => !chosenIds.includes(ref.id)).map((ref) => ({ member, ref })),
  );
  const lines = capacityLines(chosen.length, caps.data ?? []);

  async function save(ids: string[] | null, done: string) {
    await api.setFlowReferences(prompt.id, prompt.revision, ids);
    notify(`${done} O texto ganhou uma revisão nova: aprove o prompt de novo.`, "success");
    await onChanged();
  }

  async function toggleEssential(member: CastMember) {
    const on = essentials.includes(member.entity_id);
    const next = on ? essentials.filter((id) => id !== member.entity_id) : [...essentials, member.entity_id];
    await api.setEssentials(prompt.id, prompt.revision, next);
    notify(
      on
        ? `“${member.name}” deixou de ser essencial nesta cena.`
        : `“${member.name}” é essencial: vai primeiro nas imagens e entra no começo do texto. Aprove o prompt de novo.`,
      "success",
    );
    await onChanged();
  }

  return (
    <section className="flow-refs" aria-labelledby={`flow-refs-${prompt.id}`} data-testid="flow-refs">
      <h4 className="scene-summary__sub" id={`flow-refs-${prompt.id}`}>
        Imagens para o Flow nesta geração ({chosen.length})
        <span className="muted small"> · {prompt.flow_references_auto ? "escolha automática" : "escolhidas por você"}</span>
      </h4>
      {lines.length > 0 && (
        <ul className="small flow-refs__caps" data-testid="flow-caps">
          {lines.map((line) => (
            <li key={line.label} className={line.warn ? "flow-refs__cap--warn" : undefined}>
              <strong>{line.label}:</strong> {line.text}
            </li>
          ))}
        </ul>
      )}
      {(prompt.missing_essentials ?? []).length > 0 && (
        <p className="small flow-refs__cap--warn" role="status">
          Essencial sem imagem nesta geração: {(prompt.missing_essentials ?? []).join(", ")}. Vai só pelo texto — escolha uma imagem
          abaixo.
        </p>
      )}
      {chosen.length === 0 ? (
        <p className="muted small">Nenhuma imagem vai ao Flow: a geração usa só o texto.</p>
      ) : (
        <ol className="flow-refs__chosen">
          {chosen.map((ref, index) => (
            <li key={ref.reference_id} className="flow-ref" data-testid="flow-ref">
              <span className="flow-ref__index mono">{index + 1}</span>
              <img src={urls.asset(ref.asset_id)} alt={ref.caption || ref.role_label} loading="lazy" />
              <div className="flow-ref__body">
                <strong>{ref.role_label}</strong>
                <span className="small muted" title={ref.caption}>
                  {ref.caption || "Sem legenda."}
                </span>
              </div>
              <Button
                size="sm"
                variant="ghost"
                icon={X}
                disabled={busy}
                onClick={() =>
                  run(() =>
                    save(
                      chosenIds.filter((id) => id !== ref.reference_id),
                      `Imagem de “${ref.entity_name}” tirada desta geração (continua na Biblioteca).`,
                    ),
                  )
                }
              >
                Tirar desta geração
              </Button>
            </li>
          ))}
        </ol>
      )}
      {entry.cast.length > 0 && (
        <fieldset className="flow-refs__essentials" data-testid="flow-essentials">
          <legend className="small">Essencial nesta cena (não pode faltar nem mudar)</legend>
          {entry.cast.map((member) => (
            <label key={member.entity_id} className="check small">
              <input
                type="checkbox"
                checked={essentials.includes(member.entity_id)}
                disabled={busy}
                onChange={() => run(() => toggleEssential(member))}
              />{" "}
              {KIND[member.kind] ?? "Item"}: {member.name}
            </label>
          ))}
        </fieldset>
      )}
      {others.length > 0 && (
        <details className="flow-refs__others">
          <summary>Ficam na Biblioteca, fora desta geração ({others.length})</summary>
          <ul className="flow-refs__list">
            {others.map(({ member, ref }) => (
              <li key={ref.id} className="flow-ref flow-ref--other">
                <img src={urls.asset(ref.asset_id)} alt={ref.caption || `Imagem de ${member.name}`} loading="lazy" />
                <div className="flow-ref__body">
                  <strong>
                    {KIND[member.kind] ?? "Item"}: {member.name}
                    {member.variant_name ? ` (${member.variant_name})` : ""}
                  </strong>
                  <span className="small muted" title={ref.caption}>
                    {ref.caption || "Sem legenda."}
                  </span>
                </div>
                <Button
                  size="sm"
                  disabled={busy}
                  onClick={() => run(() => save([...chosenIds, ref.id], `Imagem de “${member.name}” entra nesta geração.`))}
                >
                  Usar nesta geração
                </Button>
              </li>
            ))}
          </ul>
        </details>
      )}
      {!prompt.flow_references_auto && (
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => run(() => save(null, "Voltou à escolha automática."))}>
          Voltar à escolha automática
        </Button>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ proposta explicada

/** Trechos do texto (frases, linhas ou itens separados por ponto e vírgula), para dizer o que entra e o que sai. */
function clauses(text: string): string[] {
  return text
    .split(/\n+|;\s*|(?<=[.!?])\s+/)
    .map((part) => part.replace(/\s+/g, " ").replace(/[.;]+$/, "").trim())
    .filter(Boolean);
}

export function clauseDiff(now: string, next: string): { added: string[]; removed: string[] } {
  const key = (part: string) => part.toLocaleLowerCase("pt-BR");
  const before = clauses(now);
  const after = clauses(next);
  const had = new Set(before.map(key));
  const has = new Set(after.map(key));
  return { added: after.filter((part) => !had.has(key(part))), removed: before.filter((part) => !has.has(key(part))) };
}

/** A proposta em linguagem simples: o que muda no texto atual, com Aceitar e Descartar; a tabela fica recolhida. */
export function ProposalCard({
  proposal,
  prompt,
  disabled,
  onChanged,
  children,
}: {
  proposal: ProposalView;
  prompt: PromptView;
  disabled: boolean;
  onChanged: () => Promise<void>;
  children: ReactNode;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const changed = proposal.differences.filter((f): f is PromptField => f in PROMPT_FIELD_LABELS);
  const accepted = prompt.provenance.method === "agent_proposal" ? String(prompt.provenance.proposal_id ?? "") : "";
  const corrective = proposal.based_on_old_revision && accepted !== "" && accepted !== proposal.id;

  async function act(fn: () => Promise<unknown>, done: string) {
    setBusy(true);
    setError(null);
    try {
      await fn();
      notify(done, "success");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="proposal-card" id={proposalTarget(proposal.id)} aria-label="Proposta do agente" data-testid="proposal-card" tabIndex={-1}>
      <header className="proposal-card__head">
        <Sparkles aria-hidden="true" size={16} strokeWidth={2} />
        <h3>Proposta {proposal.agent ? `de ${proposal.agent.replace(/ \(MCP\)$/, "")}` : "do agente"}</h3>
        <span className="tag">aguardando você</span>
      </header>
      {corrective ? (
        <p className="proposal-card__lead" data-testid="proposal-corrective">
          É uma <strong>correção</strong> da proposta que você já aceitou (ela está na revisão {prompt.revision} do texto). Esta muda só{" "}
          {changed.length === 1 ? "um campo" : `${changed.length} campos`}; o resto do seu texto fica como está.
        </p>
      ) : (
        <p className="proposal-card__lead">
          Comparada com o seu texto atual (revisão {prompt.revision}), ela muda {changed.length === 1 ? "um campo" : `${changed.length} campos`}.
          {proposal.based_on_old_revision && ` O agente escreveu sobre a revisão ${proposal.base_revision}.`}
        </p>
      )}
      <ul className="proposal-changes" data-testid="proposal-changes">
        {changed.map((field) => {
          const now = fieldValue(prompt.fields, field);
          const next = fieldValue(proposal.fields, field);
          return (
            <li key={field}>
              <p className="proposal-changes__field">
                <strong>{PROMPT_FIELD_LABELS[field]}</strong> <span className={cx("tag", !now && "tag--new")}>{now ? "substitui" : "novo"}</span>
              </p>
              {now ? (
                <FieldChange now={now} next={next} />
              ) : (
                <p className="proposal-changes__next">{next || <em className="muted">fica vazio</em>}</p>
              )}
            </li>
          );
        })}
      </ul>
      {proposal.rationale && <p className="proposal-card__why small">Motivo do agente: “{proposal.rationale}”</p>}
      {error && <p className="field-error">{error}</p>}
      {disabled && <p className="muted small">Salve ou descarte as alterações do texto antes de aceitar.</p>}
      <div className="button-row">
        <Button
          variant="primary"
          icon={Check}
          disabled={busy || disabled || changed.length === 0}
          onClick={() =>
            void act(
              () => api.acceptProposal(proposal.id, prompt.revision, changed),
              `Proposta aceita: ${changed.length} campo(s) entraram numa revisão nova do texto, em rascunho. O prompt ainda não está aprovado.`,
            )
          }
        >
          Aceitar proposta ({changed.length} {changed.length === 1 ? "campo" : "campos"})
        </Button>
        <Button variant="ghost" icon={X} disabled={busy} onClick={() => void act(() => api.discardProposal(proposal.id), "Proposta descartada. O texto não mudou.")}>
          Descartar proposta
        </Button>
      </div>
      <p className="muted small">Aceitar não aprova o prompt: a aprovação é um passo seu, depois.</p>
      <details className="proposal-card__technical">
        <summary>Comparar lado a lado e escolher só alguns campos</summary>
        {children}
      </details>
    </section>
  );
}

function FieldChange({ now, next }: { now: string; next: string }) {
  const { added, removed } = clauseDiff(now, next);
  return (
    <>
      {added.length > 0 && (
        <div className="proposal-changes__delta proposal-changes__delta--added">
          <span className="proposal-changes__label">Acrescenta</span>
          <ul>
            {added.map((part) => (
              <li key={part}>{part}</li>
            ))}
          </ul>
        </div>
      )}
      {removed.length > 0 && (
        <div className="proposal-changes__delta proposal-changes__delta--removed">
          <span className="proposal-changes__label">Tira</span>
          <ul>
            {removed.map((part) => (
              <li key={part}>{part}</li>
            ))}
          </ul>
        </div>
      )}
      {added.length === 0 && removed.length === 0 && <p className="small muted">Só muda a pontuação ou a ordem das palavras.</p>}
      <details className="proposal-changes__full">
        <summary>Ver o campo inteiro como fica</summary>
        <p className="proposal-changes__next">{next || <em className="muted">fica vazio</em>}</p>
      </details>
    </>
  );
}

/** Depois de aceitar uma proposta: o que entrou no texto (a última proposta aceita, pelo histórico do prompt). */
export function AcceptedNote({ prompt }: { prompt: PromptView }) {
  const history = useResource(() => api.promptRevisions(prompt.id), `${prompt.id}:${prompt.revision}:aceitas`);
  const accepted = (history.data ?? []).filter((r) => r.change_kind === "proposal_accepted").sort((x, y) => y.revision - x.revision);
  const last = accepted[0];
  if (!last) return null;
  const fields = last.changed_fields.filter((f): f is PromptField => f in PROMPT_FIELD_LABELS);
  const later = prompt.revision - last.revision;
  return (
    <section className="accepted-note" data-testid="accepted-note" aria-label="Proposta aceita">
      <p>
        <CheckCircle2 aria-hidden="true" size={15} strokeWidth={2.25} /> Revisão {last.revision}: você aceitou a proposta do agente. Entraram no
        texto: {fields.map((f) => PROMPT_FIELD_LABELS[f]).join(", ") || "nenhum campo novo"}.
        {later > 0 && ` Depois disso, ${later === 1 ? "mais uma revisão" : `mais ${later} revisões`} (o texto atual é a revisão ${prompt.revision}).`}
        {accepted.length > 1 && ` Antes, você já tinha aceitado outra proposta (revisão ${accepted[1]!.revision}).`}
      </p>
      <details>
        <summary>
          <PenLine aria-hidden="true" size={13} strokeWidth={2} /> Ver o texto incorporado
        </summary>
        <dl className="accepted-note__fields">
          {fields.map((field) => (
            <div key={field}>
              <dt>{PROMPT_FIELD_LABELS[field]}</dt>
              <dd>{fieldValue(last.fields, field) || <em className="muted">vazio</em>}</dd>
            </div>
          ))}
        </dl>
      </details>
    </section>
  );
}
