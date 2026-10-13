// Página História: a leitura do vídeo feita pelo agente — contexto da história e, por bloco, quem aparece, onde, o que
// acontece, emoções, quem fala e por que o bloco existe — com a base de cada afirmação (visto, dito, inferido,
// proposto) e a evidência. O agente escreve; quem decide (usuário, ou o agente numa delegação) aceita em grupo.
// Aceitar ainda não muda Biblioteca, storyboard nem prompts.
import { BookOpenText, Check, FileUp, X } from "lucide-react";
import { useRef, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type {
  NarrativeBlockReading,
  NarrativeClaim,
  NarrativeProposal,
  NarrativeStoryContext,
  NarrativeView,
  OtherShotEvidence,
  Workspace,
} from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Button, Callout, cx } from "../../components/ui";
import { formatDateTime, formatRange } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { NavLink, paths } from "../../navigation";
import { AnalysisPackageSection } from "./AnalysisPackageSection";
import { ContextChanges, defaultContextChoice } from "./ContextChanges";
import { LibraryPlanSection } from "./LibraryPlanSection";
import { ReadingPromptsSection } from "./ReadingPromptsSection";
import { TitlesSection } from "./TitlesSection";

const BASIS: Record<NarrativeClaim["basis"], { label: string; hint: string }> = {
  observado: { label: "Visto", hint: "visto nos frames (evidência abaixo)" },
  dito: { label: "Dito", hint: "está nas falas" },
  inferido: { label: "Inferido", hint: "interpretação do agente" },
  proposto: { label: "Proposto", hint: "sugestão criativa, não é fato do vídeo" },
};
const CONFIDENCE: Record<NarrativeClaim["confidence"], string> = { alta: "certeza alta", media: "certeza média", baixa: "certeza baixa" };

/** Frames que o pacote marcou como provavelmente de outro plano: id → marca (provável, não certa). */
type OtherShot = Record<string, string>;

function ClaimLine({ label, claim, ws, otherShot }: { label: string; claim?: NarrativeClaim | null; ws: Workspace; otherShot?: OtherShot }) {
  if (!claim) return null;
  const segments = claim.evidence.segment_ids.map((id) => ws.segments.find((s) => s.id === id)).filter(Boolean);
  return (
    <li className="claim">
      <span className="claim__label">{label}</span>
      <span className="claim__text">{claim.text}</span>
      <span className={cx("claim__basis", `claim__basis--${claim.basis}`)} title={BASIS[claim.basis].hint}>
        {BASIS[claim.basis].label}
      </span>
      <span className="claim__confidence small muted">{CONFIDENCE[claim.confidence]}</span>
      {(claim.evidence.frame_ids.length > 0 || segments.length > 0) && (
        <span className="claim__evidence">
          {claim.evidence.frame_ids.map((id) =>
            otherShot?.[id] ? (
              <span key={id} className="claim__frame claim__frame--other-shot" title={`Pacote: ${otherShot[id]}`} data-testid="frame-other-shot">
                <img src={urls.asset(id)} alt="Frame usado como evidência (provavelmente de outro plano)" loading="lazy" />
                <span className="claim__frame-badge">outro plano?</span>
              </span>
            ) : (
              <img key={id} src={urls.asset(id)} alt="Frame usado como evidência" loading="lazy" />
            ),
          )}
          {segments.map((s) => (
            <q key={s!.id} className="small">
              {s!.text}
            </q>
          ))}
        </span>
      )}
    </li>
  );
}

/** Aviso de frame provavelmente de outro plano: o mesmo texto no cartão da leitura e na cena com leitura aceita. */
function OtherShotList({ items, showScene }: { items: OtherShotEvidence[]; showScene: boolean }) {
  return (
    <ul>
      {items.map((o) => (
        <li key={`${o.block_id}:${o.field}:${o.frame_id}`}>
          {showScene ? `Cena ${String(o.position).padStart(2, "0")} · ` : ""}
          {o.field} ({BASIS[o.basis].label}): “{o.text}” — frame de {o.time}: {o.mark}.
        </li>
      ))}
    </ul>
  );
}

const OTHER_SHOT_NOTE =
  "A marca vem do corte visual e é provável, não certa: se a afirmação descreve a transição ou o plano anterior, pode estar certa; se descreve a cena como se fosse dela, confira.";

function ContextCard({ context, ws, by }: { context: NarrativeStoryContext; ws: Workspace; by?: string }) {
  return (
    <section className="card story-context" aria-label="Contexto da história">
      <h2>Contexto da história</h2>
      {by && <p className="small muted">{by}</p>}
      {context.synopsis ? <p className="story-context__synopsis">{context.synopsis}</p> : <p className="muted small">Sem sinopse.</p>}
      <dl className="story-context__facts">
        {context.premise && (
          <>
            <dt>Premissa</dt>
            <dd>{context.premise}</dd>
          </>
        )}
        {context.conflict && (
          <>
            <dt>Conflito</dt>
            <dd>{context.conflict}</dd>
          </>
        )}
        {context.structure && (
          <>
            <dt>Estrutura</dt>
            <dd>{context.structure}</dd>
          </>
        )}
      </dl>
      {context.characters.length > 0 && (
        <>
          <h3>Personagens</h3>
          <ul className="story-context__people">
            {context.characters.map((c) => (
              <li key={c.name}>
                <strong>{c.name}</strong> — {c.description}{" "}
                <span className={cx("claim__basis", `claim__basis--${c.basis}`)}>{BASIS[c.basis].label}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {context.main_events.length > 0 && (
        <>
          <h3>Principais acontecimentos</h3>
          <ul className="claims">
            {context.main_events.map((e, i) => (
              <ClaimLine key={i} label={`${i + 1}.`} claim={e} ws={ws} />
            ))}
          </ul>
        </>
      )}
      {context.uncertainties.length > 0 && (
        <p className="small story-doubts">Dúvidas: {context.uncertainties.join(" · ")}</p>
      )}
    </section>
  );
}

function BlockReadingView({ reading, ws, otherShot }: { reading: NarrativeBlockReading; ws: Workspace; otherShot?: OtherShot }) {
  return (
    <div className="block-reading">
      <p className="block-reading__title">
        <strong>{reading.title}</strong>
      </p>
      <ul className="claims">
        <ClaimLine label="Onde" claim={reading.setting} ws={ws} otherShot={otherShot} />
        <ClaimLine label="O que acontece" claim={reading.action} ws={ws} otherShot={otherShot} />
        <ClaimLine label="Começa" claim={reading.initial_state} ws={ws} otherShot={otherShot} />
        <ClaimLine label="Termina" claim={reading.final_state} ws={ws} otherShot={otherShot} />
        {reading.objects.map((o, i) => (
          <ClaimLine key={`o${i}`} label="Objeto" claim={o} ws={ws} otherShot={otherShot} />
        ))}
        <ClaimLine label="Função na história" claim={reading.narrative_function} ws={ws} otherShot={otherShot} />
        <ClaimLine label="Atmosfera" claim={reading.atmosphere} ws={ws} otherShot={otherShot} />
        <ClaimLine label="Efeito no público" claim={reading.audience_effect} ws={ws} otherShot={otherShot} />
      </ul>
      {reading.characters.map((c) => (
        <div key={c.name} className="block-reading__person">
          <h4>{c.name}</h4>
          <ul className="claims">
            <ClaimLine label="Aparência" claim={c.appearance} ws={ws} otherShot={otherShot} />
            <ClaimLine label="Emoção" claim={c.emotion} ws={ws} otherShot={otherShot} />
            <ClaimLine label="Intenção" claim={c.intention} ws={ws} otherShot={otherShot} />
            {c.behavior.map((b, i) => (
              <ClaimLine key={i} label="Comportamento" claim={b} ws={ws} otherShot={otherShot} />
            ))}
            <ClaimLine label="Mudança" claim={c.change} ws={ws} otherShot={otherShot} />
          </ul>
        </div>
      ))}
      {reading.dialogue.length > 0 && (
        <div className="block-reading__dialogue">
          <h4>Quem fala</h4>
          <ul>
            {reading.dialogue.map((d) => {
              const seg = ws.segments.find((s) => s.id === d.segment_id);
              return (
                <li key={d.segment_id} className="small">
                  <strong>{d.speaker || "não identificado"}</strong>: “{seg?.text ?? "fala não encontrada"}”{" "}
                  <span className={cx("claim__basis", `claim__basis--${d.basis}`)}>{BASIS[d.basis].label}</span>{" "}
                  <span className="muted">{CONFIDENCE[d.confidence]}</span>
                  {d.note ? <span className="muted"> — {d.note}</span> : null}
                </li>
              );
            })}
          </ul>
        </div>
      )}
      {reading.uncertainties.length > 0 && <p className="small story-doubts">Dúvidas: {reading.uncertainties.join(" · ")}</p>}
    </div>
  );
}

function ProposalCard({
  proposal,
  view,
  ws,
  onChanged,
}: {
  proposal: NarrativeProposal;
  view: NarrativeView;
  ws: Workspace;
  onChanged: () => Promise<void>;
}) {
  const notify = useToast();
  const confirm = useConfirm();
  const open = proposal.block_ids.filter((id) => !proposal.accepted_block_ids.includes(id));
  const [chosen, setChosen] = useState<Set<string>>(new Set(open));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const position = (id: string) => view.blocks.find((b) => b.block_id === id)?.position ?? 0;
  const plan = proposal.context_plan ?? null;
  const [decideContext, setDecideContext] = useState(true);
  const [contextChoice, setContextChoice] = useState<Set<string>>(() => (plan ? defaultContextChoice(plan) : new Set()));
  const withContext = plan !== null && decideContext;
  const contextCount = withContext ? plan.changes.filter((c) => contextChoice.has(c.key)).length : 0;
  const oldBlocks = proposal.old_version_blocks ?? [];
  const otherShotList = proposal.other_shot_evidence ?? [];
  const otherShot: OtherShot = Object.fromEntries(otherShotList.map((o) => [o.frame_id, o.mark]));
  const versionNow = proposal.version_changes_now ?? [];
  const pad = (n: number) => String(n).padStart(2, "0");
  /** "da cena 07" / "das cenas 06, 07" */
  const scenes = (ids: string[]) => (ids.length === 1 ? "da cena " : "das cenas ") + ids.map((id) => pad(position(id))).join(", ");

  async function accept() {
    const old = [...chosen].filter((id) => oldBlocks.includes(id));
    if (old.length > 0) {
      const ok = await confirm({
        title: "Aceitar leitura baseada em versão antiga?",
        body: (
          <>
            <p>
              Depois do pacote {proposal.package_code}: {versionNow.join("; ")}.
            </p>
            <p>
              A leitura {scenes(old)} foi feita sobre a versão anterior. Confira a cena atual no Estúdio antes de
              aceitar; se ela mudou de sentido, peça nova leitura em vez de aceitar esta.
            </p>
          </>
        ),
        confirmLabel: "Aceitar mesmo assim",
      });
      if (!ok) return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.acceptNarrative(proposal.id, {
        block_ids: [...chosen],
        include_context: withContext,
        context_changes: withContext ? plan.changes.filter((c) => contextChoice.has(c.key)).map((c) => c.key) : null,
        context_base: withContext ? (plan.base_version ?? "") : null,
        confirm_old_version: old.length > 0,
      });
      notify(
        `Leitura aceita: ${chosen.size} bloco(s)${withContext ? `; contexto: ${contextCount} mudança(s) aplicada(s)` : ""}. Biblioteca e prompts não mudaram.`,
        "success",
      );
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const discardReason = useRef("");

  async function discard() {
    discardReason.current = "";
    const ok = await confirm({
      title: "Descartar esta leitura?",
      body: (
        <>
          <p>Ela continua no histórico, mas não vale para o projeto.</p>
          <label className="field">
            <span className="small">Motivo do descarte (opcional)</span>
            <textarea
              aria-label="Motivo do descarte (opcional)"
              rows={3}
              maxLength={1000}
              onChange={(e) => {
                discardReason.current = e.target.value;
              }}
            />
          </label>
        </>
      ),
      confirmLabel: "Descartar leitura",
      tone: "danger",
    });
    if (!ok) return;
    try {
      const reason = discardReason.current.trim();
      if (reason) await api.discardNarrative(proposal.id, reason);
      else await api.discardNarrative(proposal.id);
      notify("Leitura descartada.", "info");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  return (
    <li className="card story-proposal" data-testid="narrative-proposal">
      <div className="story-proposal__head">
        <strong>Leitura de {proposal.agent}</strong>
        <span className="small muted">
          {formatDateTime(proposal.created_at)} ·{" "}
          {proposal.via === "mcp" ? "pelo MCP" : proposal.package_code ? `por arquivo, resposta ao pacote ${proposal.package_code}` : "por arquivo"} ·{" "}
          {proposal.has_context ? "contexto e " : ""}
          {proposal.block_ids.length} bloco(s){proposal.status === "partial" ? ` · ${proposal.accepted_block_ids.length} já aceito(s)` : ""}
        </span>
      </div>
      {proposal.document.base_proposal_id && (
        <p className="small muted">Corrige a leitura {proposal.document.base_proposal_id.slice(0, 8)} (nova revisão; a anterior fica no histórico).</p>
      )}
      {proposal.stale_blocks.length > 0 && (
        <p className="small story-proposal__warn" data-testid="proposal-stale">
          Baseada em leitura anterior: as cenas {proposal.stale_blocks.map((id) => String(position(id)).padStart(2, "0")).join(", ")} já têm leitura
          aceita mais nova. Aceitar substitui a atual.
        </p>
      )}
      {(versionNow.length > 0 || (proposal.version_warnings ?? []).length > 0) && (
        <p className="small story-proposal__warn" data-testid="proposal-version">
          <strong>Baseada em versão antiga:</strong> depois do pacote {proposal.package_code}, {(versionNow.length > 0 ? versionNow : (proposal.version_warnings ?? [])).join("; ")}.
          {oldBlocks.length > 0
            ? ` Aceitar ${scenes(oldBlocks).replace(/^d/, "")} pede confirmação.`
            : " Confira antes de aceitar."}
          {versionNow.length === 0 && " (Conferido na importação; agora não há diferença nas cenas.)"}
        </p>
      )}
      {otherShotList.length > 0 && (
        <div className="small story-proposal__warn" data-testid="proposal-other-shot">
          <p>
            <strong>Frame provavelmente de outro plano:</strong> a leitura usa como evidência frame(s) do outro lado do corte de imagem da cena
            (o limite da cena não coincide com o corte){proposal.package_code ? `; o pacote ${proposal.package_code} já marcava esses frames` : ""}.
            A marca é provável, não certa: se a afirmação descreve a transição ou o plano anterior, pode estar certa; se descreve a cena como se
            fosse dela, confira antes de aceitar.
          </p>
          <OtherShotList items={otherShotList} showScene />
        </div>
      )}
      {proposal.package_coverage && (
        <p className="small" data-testid="proposal-coverage">
          Cobertura do pacote {proposal.package_code}: {proposal.package_coverage.read.length} de {proposal.package_coverage.in_package} cena(s) lida(s)
          {proposal.package_coverage.read.length > 0 && ` (${proposal.package_coverage.read.map((p) => String(p).padStart(2, "0")).join(", ")})`}
          {proposal.package_coverage.skipped.map((s) => `; cena ${String(s.position).padStart(2, "0")} pulada: ${s.reason}`).join("")}
          {proposal.package_coverage.no_answer.length > 0 &&
            `; sem resposta: ${proposal.package_coverage.no_answer.map((p) => String(p).padStart(2, "0")).join(", ")}`}
          .
        </p>
      )}
      {proposal.warnings
        .filter((w) => !(proposal.package_coverage && w.startsWith("Cobertura do pacote")))
        .map((w) => (
          <p key={w} className="small story-proposal__warn">
            Aviso: {w}
          </p>
        ))}
      <fieldset className="story-proposal__blocks">
        <legend className="small">Blocos para aceitar</legend>
        {open.map((id) => (
          <label key={id} className="check small">
            <input
              type="checkbox"
              checked={chosen.has(id)}
              onChange={() =>
                setChosen((current) => {
                  const next = new Set(current);
                  if (next.has(id)) next.delete(id);
                  else next.add(id);
                  return next;
                })
              }
            />{" "}
            Cena {String(position(id)).padStart(2, "0")} — {proposal.document.blocks.find((b) => b.block_id === id)?.title}
            {oldBlocks.includes(id) && (
              <>
                {" "}
                <span className="story-proposal__warn" data-testid="block-old-version">
                  · mudou depois do pacote
                </span>{" "}
                <a href={paths.project(proposal.project_id, id)} className="small">
                  ver a cena atual
                </a>
              </>
            )}
          </label>
        ))}
      </fieldset>
      {plan && (
        <ContextChanges
          plan={plan}
          chosen={contextChoice}
          decide={decideContext}
          onDecideChange={setDecideContext}
          onToggle={(key) =>
            setContextChoice((current) => {
              const next = new Set(current);
              if (next.has(key)) next.delete(key);
              else next.add(key);
              return next;
            })
          }
        />
      )}
      {proposal.context_decision && (
        <p className="small muted" data-testid="context-decision">
          Contexto desta leitura já decidido por {proposal.context_decision.by}: {proposal.context_decision.applied.length} mudança(s) aplicada(s),{" "}
          {proposal.context_decision.declined.length} recusada(s).
        </p>
      )}
      <details className="small">
        <summary>Ver o que a leitura diz</summary>
        {proposal.document.context && <ContextCard context={proposal.document.context} ws={ws} by="Contexto como a leitura o escreveu (não é o aceito)" />}
        {proposal.document.blocks.map((b) => (
          <div key={b.block_id} className="story-proposal__preview">
            <p className="mono small">Cena {String(position(b.block_id)).padStart(2, "0")}</p>
            <BlockReadingView reading={b} ws={ws} otherShot={otherShot} />
          </div>
        ))}
      </details>
      <div className="button-row">
        <Button variant="primary" icon={Check} disabled={busy || (chosen.size === 0 && !withContext)} onClick={() => void accept()}>
          Aceitar {chosen.size} bloco(s)
          {withContext ? ` e ${contextCount} mudança(s) no contexto` : ""}
        </Button>
        {proposal.status === "pending" && (
          <Button variant="ghost" icon={X} disabled={busy} onClick={() => void discard()}>
            Descartar
          </Button>
        )}
      </div>
      {error && <p className="field-error">{error}</p>}
    </li>
  );
}

/** “2 leituras aguardando decisão (cenas 06, 07)”: conta as leituras pendentes, inclusive de cenas que já têm leitura
 * aceita (nova revisão), e diz em que cenas. Servidor antigo sem o campo: conta as propostas pendentes da lista. */
function waitingText(view: NarrativeView, pendingProposals: number): string {
  const n = view.coverage.leituras_aguardando ?? pendingProposals;
  const scenes = view.blocks.filter((b) => b.pending_proposals > 0).map((b) => String(b.position).padStart(2, "0"));
  const where = n > 0 && scenes.length > 0 ? ` (${scenes.length === 1 ? "cena" : "cenas"} ${scenes.join(", ")})` : "";
  return `${n} ${n === 1 ? "leitura aguardando" : "leituras aguardando"} decisão${where}`;
}

export function StoryPage({ projectId }: { projectId: string }) {
  const notify = useToast();
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:historia`);
  const story = useResource(() => api.narrative(projectId), `${projectId}:narrative`);
  const reviewer = useResource(() => api.reviewer(), "reviewer");
  const input = useRef<HTMLInputElement>(null);
  const [importError, setImportError] = useState<string | null>(null);

  async function reload() {
    await story.reload();
  }

  async function importFile(files: FileList | null) {
    const file = files?.[0];
    if (!file) return;
    setImportError(null);
    try {
      const out = await api.importNarrative(projectId, file);
      notify(out.created ? "Leitura recebida: confira e aceite abaixo." : "Esta leitura já tinha sido recebida.", "success");
      await reload();
    } catch (failure) {
      setImportError(errorMessage(failure));
    } finally {
      if (input.current) input.current.value = "";
    }
  }

  if (!workspace.data || !story.data) {
    return (
      <div className="page" role="status">
        {workspace.error || story.error ? (
          <Callout tone="error" title="Não foi possível abrir a História." role="alert">
            <p>{errorMessage(workspace.error ?? story.error)}</p>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  const ws = workspace.data;
  const view = story.data;
  const pending = view.proposals.filter((p) => p.status === "pending" || p.status === "partial");
  const discarded = view.proposals.filter((p) => p.status === "discarded");
  const who = reviewer.data;

  // E2E 12/10: na obra autoral não há vídeo para ler; a história (frase, sinopse, cenas e falas) é o Roteiro.
  if (isAuthoredProject(ws.project) && view.coverage.com_leitura === 0 && view.proposals.length === 0) {
    return (
      <div className="page story-page">
        <ProjectCrumbs projectId={projectId} authored name={ws.project.name} page="História" />
        <header className="page-header">
          <div>
            <h1>História</h1>
            <p className="page-header__lead">Esta é uma obra autoral: a história é o Roteiro (a frase, a sinopse, as cenas e as falas).</p>
          </div>
        </header>
        <ProjectNav projectId={projectId} area="historia" authored />
        <Callout tone="info" title="A leitura de vídeo não se aplica aqui" testId="story-authored">
          <p>Esta página serve para o agente ler um vídeo de referência. Para escrever ou mudar a história desta obra, use o Roteiro.</p>
          <NavLink to={paths.script(projectId)} className="btn btn--primary btn--sm">Abrir o Roteiro</NavLink>
        </Callout>
      </div>
    );
  }

  return (
    <div className="page story-page">
      <ProjectCrumbs projectId={projectId} authored={isAuthoredProject(ws.project)} name={ws.project.name} page="História" />
      <header className="page-header">
        <div>
          <h1>História</h1>
          <p className="page-header__lead">
            A leitura do vídeo feita pelo agente: o contexto e, em cada bloco, quem aparece, onde, o que acontece, as emoções e quem fala, com o
            grau de certeza de cada afirmação. O agente escreve; aceitar registra quem decidiu. Por enquanto, aceitar não muda Biblioteca nem prompts.
          </p>
        </div>
        <p className="library-summary mono" data-testid="story-coverage" aria-label="Cobertura da leitura">
          {view.coverage.com_leitura} de {view.coverage.blocos} blocos lidos · {waitingText(view, pending.length)} · {view.coverage.sem_leitura} sem leitura
        </p>
      </header>
      <ProjectNav projectId={projectId} area="historia" authored={isAuthoredProject(ws.project)} />

      <Callout tone="info" title="Como pedir a leitura ao Claude">
        <p>
          <strong>Pelo Claude Code (MCP):</strong> peça “leia a história do projeto “{ws.project.name}” pelo MCP do AlterLife e proponha a leitura
          narrativa”. O Claude vê os frames, lê as falas e envia a proposta; ela aparece aqui. Nada roda sozinho em segundo plano: é preciso pedir.
        </p>
        <p>
          <strong>Sem MCP:</strong> monte um pacote de análise (abaixo), envie ao Claude e importe aqui o JSON que ele devolver (formato{" "}
          <code>alterlife.narrative-reading/1</code>).
        </p>
        <div className="button-row">
          <input ref={input} id={`story-import-${projectId}`} type="file" accept="application/json,.json" hidden onChange={(e) => void importFile(e.target.files)} data-testid="story-import" />
          <label htmlFor={`story-import-${projectId}`} className="btn btn--secondary btn--sm">
            <FileUp aria-hidden="true" size={15} strokeWidth={2} /> Importar leitura (.json)
          </label>
          {who && (
            <span className="small muted" data-testid="story-reviewer">
              Quem decide aqui: {who.name} ({who.kind === "agent" ? "agente, por delegação" : "usuário"})
            </span>
          )}
        </div>
        {importError && <p className="field-error">{importError}</p>}
      </Callout>

      <AnalysisPackageSection
        projectId={projectId}
        view={view}
        version={view.proposals.map((p) => `${p.id}:${p.status}`).join("|") + view.blocks.map((b) => b.proposal_id ?? "").join("|")}
      />

      {pending.length > 0 && (
        <section aria-labelledby="story-pending">
          <h2 id="story-pending">Leituras aguardando decisão ({pending.length})</h2>
          <ul className="story-proposals">
            {pending.map((p) => (
              <ProposalCard key={`${p.id}:${p.accepted_block_ids.length}`} proposal={p} view={view} ws={ws} onChanged={reload} />
            ))}
          </ul>
        </section>
      )}

      {discarded.length > 0 && (
        <details className="card small story-discarded" data-testid="discarded-proposals">
          <summary>Leituras descartadas ({discarded.length})</summary>
          <ul>
            {discarded.map((p) => (
              <li key={p.id}>
                <strong>{p.agent}</strong>
                {p.package_code ? ` (pacote ${p.package_code})` : ""} · recebida em {formatDateTime(p.created_at)} · descartada por{" "}
                {p.resolved_by ?? "—"} ({p.resolved_actor_kind === "agent" ? "agente" : p.resolved_actor_kind === "human" ? "usuário" : "não registrado"})
                {p.resolved_at ? ` em ${formatDateTime(p.resolved_at)}` : ""}
                {p.resolution_note ? <span className="muted"> — Motivo: {p.resolution_note}</span> : <span className="muted"> — sem motivo registrado</span>}
              </li>
            ))}
          </ul>
        </details>
      )}

      {view.context ? (
        <ContextCard
          context={view.context}
          ws={ws}
          by={
            (view.context_sources ?? []).length > 1
              ? `Montado por ${(view.context_sources ?? []).length} decisões; a última: leitura de ${view.context_agent ?? "agente"}, aceita por ${view.context_accepted_by ?? "—"}`
              : `Leitura de ${view.context_agent ?? "agente"} · aceita por ${view.context_accepted_by ?? "—"}`
          }
        />
      ) : (
        <p className="muted">
          <BookOpenText aria-hidden="true" size={15} /> Ainda sem contexto aceito para esta história.
        </p>
      )}

      {view.coverage.com_leitura > 0 && (
        <LibraryPlanSection
          projectId={projectId}
          version={view.blocks.map((b) => `${b.block_id}:${b.proposal_id ?? ""}`).join("|") + `|${view.context_proposal_id ?? ""}`}
        />
      )}

      {view.coverage.com_leitura > 0 && (
        <TitlesSection projectId={projectId} version={view.blocks.map((b) => `${b.block_id}:${b.current_title}:${b.proposal_id ?? ""}`).join("|")} onDone={reload} />
      )}

      {view.coverage.com_leitura > 0 && <ReadingPromptsSection projectId={projectId} onDone={reload} />}

      <section aria-labelledby="story-blocks">
        <h2 id="story-blocks">Blocos</h2>
        <ol className="story-blocks">
          {view.blocks.map((b) => (
            <li key={b.block_id} className={cx("card story-block", !b.reading && "story-block--empty")} data-testid="story-block">
              <p className="story-block__head">
                <span className="mono">Cena {String(b.position).padStart(2, "0")}</span>
                <span className="mono muted small">{formatRange(b.start_us, b.end_us)}</span>
                <span className="small muted">no Estúdio: {b.current_title}</span>
              </p>
              {b.reading ? (
                <>
                  {(b.other_shot_evidence?.length ?? 0) > 0 && (
                    <div className="small story-proposal__warn" data-testid="block-other-shot">
                      <p>
                        <strong>Frame provavelmente de outro plano nesta leitura:</strong> {OTHER_SHOT_NOTE}
                      </p>
                      <OtherShotList items={b.other_shot_evidence!} showScene={false} />
                    </div>
                  )}
                  <BlockReadingView
                    reading={b.reading}
                    ws={ws}
                    otherShot={Object.fromEntries((b.other_shot_evidence ?? []).map((o) => [o.frame_id, o.mark]))}
                  />
                  <p className="small muted">
                    Leitura de {b.agent} · aceita por {b.accepted_by} ({b.accepted_actor_kind === "agent" ? "agente" : "usuário"})
                    {b.versions > 1 ? ` · revisão ${b.versions} da leitura desta cena (a anterior continua no histórico)` : ""}
                  </p>
                </>
              ) : (
                <p className="small muted">{b.pending_proposals > 0 ? "Leitura aguardando decisão (acima)." : "Sem leitura."}</p>
              )}
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
