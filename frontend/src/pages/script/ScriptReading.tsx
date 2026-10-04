// Roteiro em sequência (proposta rev. 2 aprovada por Coletex em 04/10/2026): leitura contínua e compacta dos
// roteiros de produção — em cada cena, o que acontece e as falas com tempo; “Ver todos os campos” mostra o resto
// exatamente como está (identidade, estilo, composição, ação inteira, quadro inicial, câmera, falas, continuidade,
// evitar, duração). As sequências são agrupadas pelo cenário (navegação). Cena sem falas não é lacuna. Só leitura:
// para editar, Prompts ou a Área da Cena.
import { useEffect, useState } from "react";
import type { BlockPromptEntry, PipelineScene, PromptView } from "../../api/types";
import { StatusBadge } from "../../components/ReviewStatus";
import { PROMPT_FIELDS } from "../../lib/labels";
import { formatSeconds } from "../../lib/time";
import { NavLink, paths } from "../../navigation";
import { pad } from "../pipeline/shared";
import { parseAction, parseDialogue } from "../scene/scriptText";
import type { SceneSequence } from "./sceneInfo";

function AllFields({ prompt, open, projectId, blockId }: { prompt: PromptView; open: boolean; projectId: string; blockId: string }) {
  const [isOpen, setOpen] = useState(open);
  useEffect(() => setOpen(open), [open]);
  return (
    <details className="ws-fold" open={isOpen || undefined} onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)} data-testid="reading-all-fields">
      <summary>
        <span>Ver todos os campos do roteiro (revisão {prompt.revision})</span>
      </summary>
      <div className="ws-fold__content">
        <dl style={{ margin: 0 }}>
          {PROMPT_FIELDS.map((f) => {
            const value = (prompt.fields as unknown as Record<string, string | number | undefined>)[f.id];
            return (
              <div key={f.id} style={{ marginBottom: 6 }}>
                <dt className="ws-label">{f.label}</dt>
                <dd className="ws-content ws-content--small" style={{ margin: 0 }}>
                  {f.id === "planned_duration_us" ? `${formatSeconds(Number(value ?? 0))} s` : value ? String(value) : <em className="ws-meta-note">vazio</em>}
                </dd>
              </div>
            );
          })}
        </dl>
        <p className="ws-meta-note">
          <NavLink to={paths.scene(projectId, blockId)}>Abrir a área desta cena</NavLink> · <NavLink to={paths.prompts(projectId, blockId)}>Editar em Prompts</NavLink>
        </p>
      </div>
    </details>
  );
}

export function ScriptReading({
  projectId,
  scenes,
  entries,
  sequences,
}: {
  projectId: string;
  scenes: PipelineScene[];
  entries: Map<string, BlockPromptEntry>;
  sequences: SceneSequence[];
}) {
  const [allOpen, setAllOpen] = useState(false);
  const byId = new Map(scenes.map((s) => [s.block_id, s]));
  return (
    <section className="ws-card" data-testid="script-reading" aria-labelledby="leitura-titulo">
      <h2 className="ws-card__title" id="leitura-titulo">
        <span>Roteiro em sequência</span>
        <button type="button" className="ws-btn ws-btn--outline ws-btn--sm" aria-pressed={allOpen} onClick={() => setAllOpen((v) => !v)}>
          {allOpen ? "Recolher todos os campos" : "Ver todos os campos de todas as cenas"}
        </button>
      </h2>
      <p className="ws-hint">
        O texto dos roteiros de produção (o que vai para a geração), em ordem: o que acontece e as falas. As sequências são agrupadas pelo cenário de cada
        cena — só para navegar.
      </p>
      {sequences.map((seq) => (
        <div key={seq.key} id={seq.key} data-testid="reading-sequence" style={{ scrollMarginTop: 16 }}>
          <h3 className="ws-label" style={{ fontSize: 12, margin: "16px 0 8px", color: "var(--ws-cyan)" }}>
            {seq.first === seq.last ? `Cena ${pad(seq.first)}` : `Cenas ${pad(seq.first)}–${pad(seq.last)}`} · {seq.setting}
            {seq.fromReading ? " (leitura do original)" : ""}
          </h3>
          {seq.blockIds.map((blockId) => {
            const scene = byId.get(blockId)!;
            const prompt = entries.get(blockId)?.prompt ?? null;
            const action = parseAction(prompt?.fields.action);
            const dialogue = parseDialogue(prompt?.fields.dialogue);
            const raw = prompt?.fields.dialogue?.trim();
            return (
              <article key={blockId} className="ws-acting__card" style={{ marginBottom: 10 }} data-testid="reading-scene" data-position={scene.position}>
                <header className="ws-entity__row" style={{ marginBottom: 6 }}>
                  <strong style={{ color: "var(--ws-text)" }}>
                    Cena {pad(scene.position)} · {scene.production_title ?? scene.title}
                  </strong>
                  <span className="ws-meta-note">
                    {prompt ? (
                      <>
                        roteiro rev. {prompt.revision} <StatusBadge state={prompt.review.state} compact /> · {formatSeconds(prompt.fields.planned_duration_us)} s
                      </>
                    ) : (
                      "sem roteiro de produção"
                    )}{" "}
                    · <NavLink to={paths.scene(projectId, blockId)}>Abrir área</NavLink>
                  </span>
                </header>
                {prompt?.review.state === "stale" && (
                  <p className="ws-meta-note pipeline-warn" data-testid="reading-stale">
                    Roteiro desatualizado (usa versões antigas): mostrado com o texto atual.
                  </p>
                )}
                {!prompt ? (
                  <p className="ws-hint">Sem roteiro de produção (a cena não tem leitura aceita ou o roteiro ainda não foi criado).</p>
                ) : (
                  <>
                    <p className="ws-content ws-content--small" data-testid="reading-action">
                      {action?.what ?? prompt.fields.action}
                    </p>
                    <div data-testid="reading-dialogue" style={{ marginTop: 6 }}>
                      {dialogue ? (
                        <>
                          {dialogue.lines.map((d, i) => (
                            <div key={`${d.speaker}-${i}`} className="ws-speech">
                              <strong>{d.speaker}</strong>: “{d.text}” {d.time && <span className="ws-speech__time">{d.time}</span>}
                              {d.note && <span className="ws-speech__note">Nota: {d.note}</span>}
                            </div>
                          ))}
                          {dialogue.notices.map((n) => (
                            <div key={n} className="ws-speech ws-speech--notice">
                              {n}
                            </div>
                          ))}
                        </>
                      ) : raw ? (
                        <div className="ws-speech">{raw}</div>
                      ) : (
                        <p className="ws-meta-note">Cena sem falas.</p>
                      )}
                    </div>
                    <AllFields prompt={prompt} open={allOpen} projectId={projectId} blockId={blockId} />
                  </>
                )}
              </article>
            );
          })}
        </div>
      ))}
    </section>
  );
}
