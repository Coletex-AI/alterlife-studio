// Abertura do Roteiro: “Do que trata a história” (proposta rev. 2 aprovada por Coletex em 04/10/2026). Resumida: a
// frase e a sinopse DA ADAPTAÇÃO (texto próprio, com autoria, revisão e decisão), os números, os personagens e a
// navegação por sequências (agrupadas pelo cenário, dito assim). Sob demanda: a leitura do original, a
// correspondência do elenco, as fontes da sinopse (trecho → cenas e as versões exatas dos roteiros) e o histórico.
// Se um roteiro usado mudou, a sinopse aparece como “precisa de revisão”; nada é alterado sozinho.
import { BookOpenText, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { AdaptationView, EntityView, NarrativeView, PipelineView, PromptsBoard, StorySynopsisView, SynopsisRevision } from "../../api/types";
import { useToast } from "../../components/feedback";
import { cx } from "../../components/ui";
import { formatDateTime, formatSeconds } from "../../lib/time";
import { NavLink, paths } from "../../navigation";
import { pad } from "../pipeline/shared";
import type { SceneSequence } from "./sceneInfo";

const REVIEW_LABEL: Record<string, string> = { approved: "aprovado", stale: "desatualizado", needs_review: "a revisar", draft: "rascunho", rejected: "recusado" };

function who(name: string | null, kind: string | null) {
  return name ? `${name}${kind === "agent" ? " (agente)" : ""}` : "—";
}

function minutes(us: number) {
  const s = Math.round(us / 1e6);
  return `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`;
}

/** O texto mostrado: a mais nova; se ela foi recusada, a aprovada anterior (se houver). A API manda `shown` e a
 * validade dele; respostas antigas (sem `shown`) caem na mesma regra, sem conferir as fontes. */
function shownOf(view: StorySynopsisView | null): { shown: SynopsisRevision | null; changes: StorySynopsisView["changes"]; stale: boolean } {
  if (!view?.current) return { shown: null, changes: [], stale: false };
  if (view.shown !== undefined) return { shown: view.shown ?? null, changes: view.shown_changes ?? [], stale: !!view.shown_needs_review };
  const shown = view.current.status === "rejected" ? view.approved : view.current;
  return { shown, changes: shown === view.current ? view.changes : [], stale: shown === view.current && view.needs_review };
}

/** O selo descreve o TEXTO MOSTRADO (revisão S1 do Codex): qual revisão, o estado dela e se ela precisa de revisão. */
function SynopsisStatus({ view }: { view: StorySynopsisView }) {
  const current = view.current!;
  const { shown, stale } = shownOf(view);
  if (!shown) return <span className="ws-badge ws-badge--danger">revisão {current.revision} recusada · nenhuma aprovada</span>;
  const label = shown.status === "approved" ? `aprovada · revisão ${shown.revision}` : shown.status === "proposed" ? `proposta · revisão ${shown.revision} · aguarda decisão` : `revisão ${shown.revision} recusada`;
  if (stale) return <span className="ws-badge ws-badge--warn">{label} · precisa de revisão</span>;
  return <span className={cx("ws-badge", shown.status === "approved" ? "ws-badge--ok" : "ws-badge--purple")}>{label}</span>;
}

export function StoryOpening({
  projectId,
  synopsis,
  onSynopsis,
  pipeline,
  board,
  narrative,
  adaptation,
  entities,
  sequences,
  onSequence,
}: {
  projectId: string;
  synopsis: StorySynopsisView | null;
  onSynopsis: (view: StorySynopsisView) => void;
  pipeline: PipelineView;
  board: PromptsBoard;
  narrative: NarrativeView;
  adaptation: AdaptationView | null;
  entities: EntityView[];
  sequences: SceneSequence[];
  onSequence: (sequence: SceneSequence) => void;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const current = synopsis?.current ?? null;
  // O texto mostrado: a revisão mais nova, se aprovada ou proposta; recusada, a última aprovada (se houver). A
  // validade é a DO TEXTO MOSTRADO, pelas fontes dele (revisão S1).
  const { shown, changes: shownChanges, stale: shownStale } = shownOf(synopsis);
  const olderShown = !!shown && !!current && shown.revision !== current.revision;
  const scenes = pipeline.scenes;
  const entries = board.entries;
  const total = scenes.reduce((sum, s) => sum + (entries.find((e) => e.block_id === s.block_id)?.prompt?.fields.planned_duration_us || s.end_us - s.start_us), 0);
  const states = entries.reduce<Record<string, number>>((acc, e) => {
    const state = e.prompt?.review.state ?? "sem_roteiro";
    acc[state] = (acc[state] ?? 0) + 1;
    return acc;
  }, {});
  const stale = entries.filter((e) => e.prompt?.review.state === "stale").map((e) => pad(e.position));
  const production = scenes.reduce<Record<string, number>>((acc, s) => ({ ...acc, [s.production]: (acc[s.production] ?? 0) + 1 }), {});
  const characters = (adaptation?.roles ?? [])
    .filter((r) => r.kind === "character" && r.entity_id && r.decision !== "omit")
    .reduce<{ id: string; name: string; originals: string[] }[]>((acc, r) => {
      const found = acc.find((c) => c.id === r.entity_id);
      if (found) found.originals.push(r.original_name);
      else acc.push({ id: r.entity_id!, name: r.entity_name ?? r.original_name, originals: [r.original_name] });
      return acc;
    }, []);
  const thumb = (id: string) => {
    const refs = entities.find((e) => e.id === id)?.references ?? [];
    const ref = refs.find((r) => r.review.state === "approved" && !r.variant_id) ?? refs.find((r) => r.review.state === "approved") ?? null;
    return ref ? urls.asset(ref.asset.id) : null;
  };
  const ctx = narrative.context;
  const source = narrative.context_sources?.[0];

  async function run(action: () => Promise<StorySynopsisView>, done: string) {
    setBusy(true);
    setError(null);
    try {
      onSynopsis(await action());
      notify(done, "success");
      setNote("");
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="ws-card" data-testid="story-opening" aria-labelledby="historia-titulo">
      <h2 className="ws-card__title" id="historia-titulo">
        <span>
          <BookOpenText aria-hidden="true" size={16} /> Do que trata a história
        </span>
        {synopsis?.current && <SynopsisStatus view={synopsis} />}
      </h2>

      {shown ? (
        <div data-testid="story-synopsis">
          <p className="ws-label">Em uma frase</p>
          <p className="ws-content" style={{ fontWeight: 600, marginBottom: 10 }} data-testid="story-logline">
            {shown.logline}
          </p>
          <p className="ws-label">Sinopse da adaptação</p>
          <p className="ws-content" style={{ marginBottom: 8 }} data-testid="story-synopsis-text">
            {shown.synopsis}
          </p>
          <p className="ws-meta-note" data-testid="story-synopsis-meta">
            Revisão {shown.revision} · escrita por {who(shown.author, shown.author_kind)} em {formatDateTime(shown.created_at)} a partir de {shown.sources.length} roteiros de produção
            {shown.status === "approved" && ` · aprovada por ${who(shown.decided_by, shown.decided_kind)} em ${formatDateTime(shown.decided_at!)}`}
            {shown.decision_note ? ` · nota: ${shown.decision_note}` : ""}
          </p>
          {olderShown && current && (
            <p className="ws-meta-note pipeline-warn" data-testid="story-synopsis-shown">
              Mostrando a revisão {shown.revision} ({shown.status_label}). A revisão {current.revision}, mais nova, foi {current.status_label}
              {current.decided_by ? ` por ${who(current.decided_by, current.decided_kind)} em ${formatDateTime(current.decided_at!)}` : ""}
              {current.decision_note ? ` (nota: ${current.decision_note})` : ""} — o texto dela fica no histórico.
            </p>
          )}
        </div>
      ) : (
        <p className="ws-hint" data-testid="story-synopsis-empty">
          {current?.status === "rejected" ? "A última revisão da sinopse foi recusada e não há outra aprovada." : "Ainda não há sinopse da adaptação."} A leitura do original fica abaixo, sob demanda.
        </p>
      )}

      {shownStale && shown && current && (
        <div className="ws-refs__warning" role="alert" data-testid="story-synopsis-changes">
          <TriangleAlert aria-hidden="true" size={13} /> <strong>O texto mostrado (revisão {shown.revision}, {shown.status_label}) precisa de revisão:</strong> roteiros
          usados por ele mudaram depois.
          <ul style={{ margin: "4px 0 4px 18px" }}>
            {shownChanges.map((c) => (
              <li key={`${c.kind}:${c.block_id}`}>{c.message}</li>
            ))}
          </ul>
          <button
            type="button"
            className="ws-btn ws-btn--outline ws-btn--sm"
            disabled={busy}
            onClick={() =>
              void run(
                () =>
                  api.proposeStorySynopsis(projectId, {
                    expected_revision: current.revision,
                    logline: shown.logline,
                    synopsis: shown.synopsis,
                    source_map: shown.source_map,
                    note: `Mesmo texto da revisão ${shown.revision}, conferido com os roteiros atuais.`,
                  }),
                "Revisão nova da sinopse registrada com os roteiros atuais (aguarda decisão).",
              )
            }
          >
            Registrar revisão nova com os roteiros atuais (texto da revisão {shown.revision})
          </button>{" "}
          <span className="ws-meta-note">Se o texto precisar mudar, a revisão nova é proposta com o texto novo.</span>
        </div>
      )}

      {current?.status === "proposed" && !synopsis?.needs_review && (
        <div className="ws-inset" style={{ margin: "8px 0", fontSize: 12 }} data-testid="story-synopsis-decide">
          <label className="field">
            <span>Nota da decisão (opcional)</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} />
          </label>
          <div className="ws-media__actions" style={{ marginTop: 6 }}>
            <button
              type="button"
              className="ws-btn ws-btn--primary ws-btn--sm"
              disabled={busy}
              onClick={() => void run(() => api.decideStorySynopsis(projectId, { expected_revision: current.revision, decision: "approved", note: note.trim() || null }), "Sinopse aprovada.")}
            >
              Aprovar a sinopse
            </button>
            <button
              type="button"
              className="ws-btn ws-btn--outline ws-btn--sm"
              disabled={busy}
              onClick={() => void run(() => api.decideStorySynopsis(projectId, { expected_revision: current.revision, decision: "rejected", note: note.trim() || null }), "Revisão da sinopse recusada.")}
            >
              Recusar
            </button>
          </div>
        </div>
      )}
      {error && <p className="field-error">{error}</p>}

      <p className="ws-meta-note" style={{ margin: "10px 0" }} data-testid="story-numbers">
        <strong>{scenes.length} cenas</strong> · {minutes(total)} planejados ({formatSeconds(total)} s) · roteiros: {Object.entries(states).map(([k, v]) => `${v} ${REVIEW_LABEL[k] ?? k}`).join(", ")}
        {stale.length > 0 && ` (cena${stale.length > 1 ? "s" : ""} ${stale.join(", ")}: roteiro desatualizado, mostrado com o texto atual)`} · produção: {production.video_validado ?? 0} vídeo(s) validado(s),{" "}
        {production.pacote_pronto ?? 0} pacote(s) pronto(s), {production.aguarda_quadro ?? 0} aguardam o Quadro A
        {production.pacote_desatualizado ? `, ${production.pacote_desatualizado} pacote(s) desatualizado(s)` : ""}
        {board.pending_proposals > 0 && (
          <>
            {" "}
            · <NavLink to={paths.prompts(projectId)}>{board.pending_proposals} proposta(s) de correção dos roteiros aguardam sua avaliação (Prompts)</NavLink>
          </>
        )}
      </p>

      {characters.length > 0 && (
        <>
          <p className="ws-label">Personagens da adaptação</p>
          <ul className="ws-filters" style={{ listStyle: "none", padding: 0, margin: "0 0 10px" }} data-testid="story-characters">
            {characters.map((c) => {
              const src = thumb(c.id);
              return (
                <li key={c.id} className="ws-badge ws-badge--gray" style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 11.5, padding: "2px 8px 2px 2px" }}>
                  {src ? <img src={src} alt="" width={22} height={22} style={{ borderRadius: 4, objectFit: "cover" }} loading="lazy" /> : <span style={{ width: 4 }} />}
                  {c.name}
                </li>
              );
            })}
          </ul>
        </>
      )}

      <p className="ws-label">
        Navegar por sequências <span style={{ textTransform: "none", letterSpacing: 0, fontWeight: 500 }}>— agrupadas pelo cenário de cada cena (automático; não é a estrutura da história)</span>
      </p>
      <div className="ws-filters" data-testid="story-sequences">
        {sequences.map((s) => (
          <button key={s.key} type="button" className="ws-filter" onClick={() => onSequence(s)} title={`Ir às cenas ${pad(s.first)}–${pad(s.last)} na leitura em sequência`}>
            {s.first === s.last ? pad(s.first) : `${pad(s.first)}–${pad(s.last)}`} · {s.setting}
            {s.fromReading ? " (leitura do original)" : ""}
          </button>
        ))}
      </div>

      {ctx && (
        <details className="ws-fold" data-testid="story-original">
          <summary>
            <span>Sinopse e premissa da leitura do original</span>
            <span className="ws-badge ws-badge--gray">nomes do original</span>
          </summary>
          <div className="ws-fold__content">
            {ctx.premise && (
              <p>
                <strong>Premissa:</strong> {ctx.premise}
              </p>
            )}
            {ctx.synopsis && (
              <p>
                <strong>Sinopse:</strong> {ctx.synopsis}
              </p>
            )}
            {ctx.conflict && (
              <p>
                <strong>Conflito:</strong> {ctx.conflict}
              </p>
            )}
            {ctx.structure && (
              <p>
                <strong>Estrutura:</strong> {ctx.structure}
              </p>
            )}
            {ctx.uncertainties.length > 0 && (
              <>
                <h4>Incertezas registradas na leitura</h4>
                <ul>
                  {ctx.uncertainties.map((u) => (
                    <li key={u}>{u}</li>
                  ))}
                </ul>
              </>
            )}
            <p className="ws-meta-note">
              Procedência: {source ? `${source.agent} · aceita por ${source.accepted_by}${source.actor_kind === "agent" ? " (agente)" : ""} em ${formatDateTime(source.accepted_at)}` : narrative.context_accepted_by ?? "—"}.{" "}
              <NavLink to={paths.story(projectId)}>Ver na História</NavLink>
            </p>
          </div>
        </details>
      )}

      {adaptation && adaptation.roles.length > 0 && (
        <details className="ws-fold" data-testid="story-cast-map">
          <summary>
            <span>Correspondência do elenco (original → adaptação)</span>
            <span className="ws-badge ws-badge--gray">{adaptation.roles.length} papéis</span>
          </summary>
          <div className="ws-fold__content">
            <table className="ws-mini-table">
              <thead>
                <tr>
                  <th>No original</th>
                  <th>Na adaptação</th>
                  <th>Decisão</th>
                </tr>
              </thead>
              <tbody>
                {adaptation.roles.map((r) => (
                  <tr key={r.role_key}>
                    <td>{r.original_name}</td>
                    <td>{r.entity_name ?? "—"}</td>
                    <td>{r.decision_label ?? r.decision ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {adaptation.glossary.length > 0 && (
              <p className="ws-meta-note" style={{ marginTop: 6 }}>
                Glossário: {adaptation.glossary.map((g) => `${g.original} → ${g.replacement}`).join(" · ")}
              </p>
            )}
          </div>
        </details>
      )}

      {shown && (
        <details className="ws-fold" data-testid="story-sources">
          <summary>
            <span>Fontes da sinopse (trecho → cenas e as versões dos roteiros usados)</span>
            <span className="ws-badge ws-badge--gray">{shown.sources.length} roteiros</span>
          </summary>
          <div className="ws-fold__content">
            {shown.source_map.length > 0 && (
              <table className="ws-mini-table" style={{ marginBottom: 10 }}>
                <thead>
                  <tr>
                    <th>Trecho</th>
                    <th>Cenas</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.source_map.map((e) => (
                    <tr key={e.excerpt}>
                      <td>{e.excerpt}</td>
                      <td className="mono">{e.positions.map(pad).join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <p className="ws-meta-note">
              Versões gravadas com a revisão {shown.revision}:{" "}
              {shown.sources.map((s) => `${pad(s.position)} rev. ${s.prompt_revision} (${REVIEW_LABEL[s.review_state] ?? s.review_state})`).join(" · ")}
            </p>
            {shown.note && <p className="ws-meta-note">Nota de quem escreveu: {shown.note}</p>}
          </div>
        </details>
      )}

      {synopsis && synopsis.revisions.length > 0 && (
        <details className="ws-fold" data-testid="story-synopsis-history">
          <summary>
            <span>Histórico da sinopse ({synopsis.revisions.length})</span>
          </summary>
          <div className="ws-fold__content">
            <ol className="ws-list">
              {synopsis.revisions.map((r) => (
                <li key={r.revision} className={cx("ws-rev", r.status === "approved" && "ws-rev--current")}>
                  <div className="ws-rev__head">
                    <span>
                      Revisão {r.revision} · {r.status_label}
                    </span>
                    <span className="ws-meta-note">{formatDateTime(r.created_at)}</span>
                  </div>
                  <div className="ws-meta-note">
                    Escrita por {who(r.author, r.author_kind)}
                    {r.decided_by ? ` · decidida por ${who(r.decided_by, r.decided_kind)} em ${formatDateTime(r.decided_at!)}` : ""}
                    {r.decision_note ? ` · nota: ${r.decision_note}` : ""}
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </details>
      )}
    </section>
  );
}
