// Coluna esquerda da Área de Trabalho da Cena (Antigravity rev. 4): Roteiro e decupagem (com o registro completo da
// leitura do original sob demanda, inclusive o JSON), Atuação e expressão por personagem, Falas e áudio. O texto vem do
// roteiro de produção aprovado (o que vai para a geração); a divisão em blocos só acontece quando o texto já tem essa
// forma — senão ele aparece inteiro, como está.
import { BookOpenText, Drama, MessageSquareText, Search, Wand2 } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { NarrativeBlockEntry, NarrativeClaim, PromptView } from "../../api/types";
import type { VoiceTake } from "../../api/vozes";
import { StatusBadge } from "../../components/ReviewStatus";
import { Button } from "../../components/ui";
import { formatRange, formatSeconds } from "../../lib/time";
import { NavLink, paths } from "../../navigation";
import { parseAction, parseDialogue } from "./scriptText";

/** “Gerar esta fala” com a voz que o personagem tem na Biblioteca (V05). O áudio fica salvo; nada toca sozinho. */
function SpeakLine({ projectId, speaker, text, lineRef }: { projectId: string; speaker: string; text: string; lineRef: string }) {
  const [busy, setBusy] = useState(false);
  const [take, setTake] = useState<VoiceTake | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function speak() {
    setBusy(true);
    setError(null);
    try {
      setTake(await api.speakLine(projectId, speaker, text, lineRef));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <span className="ws-speech__voice">
      <Button size="sm" variant="ghost" icon={Wand2} disabled={busy} onClick={() => void speak()}>
        {busy ? "Gerando…" : "Gerar esta fala"}
      </Button>
      {take && <audio controls preload="none" src={urls.voiceTake(take.id)} aria-label={`Fala gerada: ${take.text}`} />}
      {take && <span className="small muted">voz {take.voice_name}</span>}
      {error && <span className="small" role="alert">{error}</span>}
    </span>
  );
}

const BASIS: Record<NarrativeClaim["basis"], string> = { observado: "visto", dito: "dito", inferido: "inferido", proposto: "proposto" };

function ClaimLine({ label, claim }: { label: string; claim?: NarrativeClaim | null }) {
  if (!claim) return null;
  return (
    <p>
      <strong>{label}:</strong> {claim.text}{" "}
      <span className="ws-meta-note">
        (base: {BASIS[claim.basis] ?? claim.basis}, certeza: {claim.confidence}
        {claim.evidence.frame_ids.length ? ` · quadros: ${claim.evidence.frame_ids.join(", ")}` : ""}
        {claim.evidence.segment_ids.length ? ` · falas: ${claim.evidence.segment_ids.join(", ")}` : ""})
      </span>
    </p>
  );
}

/** Registro completo da leitura do original: referência, NÃO vai para a geração. */
function OriginalReading({ projectId, reading, derived }: { projectId: string; reading: NarrativeBlockEntry; derived: boolean }) {
  const r = reading.reading!;
  return (
    <details className="ws-fold" data-testid="scene-original">
      <summary>
        <span>
          <Search aria-hidden="true" size={13} /> Registro completo da leitura do original e incertezas — referência, <strong>não vai para a geração</strong>
        </span>
        <span className="ws-badge ws-badge--gray">Procedência</span>
      </summary>
      <div className="ws-fold__content">
        <p className="ws-meta-note">
          O que o agente leu no vídeo original{derived ? " (com os nomes do original)" : ""}. O roteiro de produção acima é o que vale para gerar.
        </p>
        <ClaimLine label="Função narrativa" claim={r.narrative_function} />
        <ClaimLine label="Atmosfera" claim={r.atmosphere} />
        <ClaimLine label="Efeito no público" claim={r.audience_effect} />
        <ClaimLine label="Onde" claim={r.setting} />
        <ClaimLine label="O que acontece" claim={r.action} />
        <ClaimLine label="Começa" claim={r.initial_state} />
        <ClaimLine label="Termina" claim={r.final_state} />
        <h4>Personagens (comportamento, emoção, intenção e mudança)</h4>
        {r.characters.length ? (
          <ul>
            {r.characters.map((c) => (
              <li key={c.name}>
                <strong>{c.name}</strong>
                {c.appearance_label ? ` (${c.appearance_label})` : ""}: {c.behavior.map((b) => b.text).join(" ") || "—"}{" "}
                <em>
                  [emoção: {c.emotion?.text ?? "não informada"} · intenção: {c.intention?.text ?? "—"} · mudança: {c.change?.text ?? "—"}]
                </em>
              </li>
            ))}
          </ul>
        ) : (
          <p className="ws-meta-note">Nenhum personagem registrado.</p>
        )}
        <h4>Objetos e adereços</h4>
        {r.objects.length ? (
          <ul>
            {r.objects.map((o, i) => (
              <li key={`${o.name ?? "objeto"}-${i}`}>
                <strong>{o.name || "Objeto"}</strong>: {o.text} <span className="ws-meta-note">(base: {BASIS[o.basis] ?? o.basis}, certeza: {o.confidence})</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="ws-meta-note">Nenhum objeto registrado.</p>
        )}
        <h4>Falas ligadas à leitura</h4>
        {r.dialogue.length ? (
          <ul>
            {r.dialogue.map((d) => (
              <li key={d.segment_id}>
                <strong>{d.speaker || "Locutor não identificado"}</strong> <span className="ws-meta-note">(fala {d.segment_id}; base: {BASIS[d.basis] ?? d.basis}, certeza: {d.confidence}{d.note ? `; ${d.note}` : ""})</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="ws-meta-note">Nenhuma fala ligada.</p>
        )}
        <h4>Incertezas anotadas na leitura</h4>
        {r.uncertainties.length ? (
          <ul>
            {r.uncertainties.map((u) => (
              <li key={u}>{u}</li>
            ))}
          </ul>
        ) : (
          <p className="ws-meta-note">Nenhuma incerteza registrada nesta cena.</p>
        )}
        <details className="ws-fold" data-testid="scene-original-json">
          <summary>{"{ }"} JSON integral do registro de leitura (procedência)</summary>
          <pre className="ws-code">{JSON.stringify(reading.reading, null, 2)}</pre>
        </details>
        <p className="ws-meta-note">
          Procedência: bloco <code>{reading.block_id}</code> · leitura {reading.proposal_id?.slice(0, 8) ?? "—"}
          {reading.agent ? ` de ${reading.agent}` : ""}
          {reading.accepted_by ? ` · aceita por ${reading.accepted_by}` : ""} · {reading.versions} versão(ões).{" "}
          <NavLink to={paths.story(projectId)}>Evidências e versões da leitura (História)</NavLink>
        </p>
      </div>
    </details>
  );
}

export function SceneScriptColumn({
  projectId,
  prompt,
  reading,
  hasReading,
  derived,
  blockId,
  range,
}: {
  projectId: string;
  prompt: PromptView | null;
  reading: NarrativeBlockEntry | undefined;
  hasReading: boolean;
  derived: boolean;
  blockId: string;
  range: { start_us: number; end_us: number };
}) {
  const action = parseAction(prompt?.fields.action);
  const dialogue = parseDialogue(prompt?.fields.dialogue);
  const acting = action?.acting ?? [];
  return (
    <div>
      <section className="ws-card" data-testid="scene-script" aria-labelledby="cena-roteiro">
        <h2 className="ws-card__title" id="cena-roteiro">
          <span>
            <BookOpenText aria-hidden="true" size={16} /> Roteiro e decupagem da cena
          </span>
          {prompt && (
            <span className="ws-badge ws-badge--gray" data-testid="scene-duration">
              {formatSeconds(prompt.fields.planned_duration_us)} s planejados ({formatRange(range.start_us, range.end_us)})
            </span>
          )}
        </h2>
        {prompt ? (
          <>
            <p className="ws-hint" data-testid="scene-script-source">
              <strong>É este texto que vai para a geração</strong> — roteiro de produção, revisão {prompt.revision} <StatusBadge state={prompt.review.state} compact />
              {prompt.review.state === "stale" && <span className="pipeline-warn"> · usa versões antigas: o próximo passo atualiza</span>}
            </p>
            <div data-testid="scene-script-action">
              {action ? (
                <>
                  {action.where && (
                    <div className="ws-block">
                      <div className="ws-label">Cenário e local</div>
                      <div className="ws-content">{action.where}</div>
                    </div>
                  )}
                  {action.what && (
                    <div className="ws-block">
                      <div className="ws-label">O que acontece na cena</div>
                      <div className="ws-content">{action.what}</div>
                    </div>
                  )}
                  {(action.starts || action.ends) && (
                    <div className="ws-pair">
                      <div className="ws-block" style={{ margin: 0 }}>
                        <div className="ws-label">Começa com</div>
                        <div className="ws-content ws-content--small">{action.starts ?? "—"}</div>
                      </div>
                      <div className="ws-block" style={{ margin: 0 }}>
                        <div className="ws-label">Termina com</div>
                        <div className="ws-content ws-content--small">{action.ends ?? "—"}</div>
                      </div>
                    </div>
                  )}
                  {action.objects && (
                    <div className="ws-block">
                      <div className="ws-label">Objetos de cena</div>
                      <div className="ws-content ws-content--small">{action.objects}</div>
                    </div>
                  )}
                  {action.extra.length > 0 && (
                    <div className="ws-block" data-testid="scene-script-extra">
                      <div className="ws-label">Outras indicações do roteiro</div>
                      <div className="ws-content ws-content--small">{action.extra.join("\n")}</div>
                    </div>
                  )}
                </>
              ) : (
                <div className="ws-block">
                  <div className="ws-label">Ação</div>
                  <div className="ws-content">{prompt.fields.action || <em className="muted">Ação ainda a definir.</em>}</div>
                </div>
              )}
            </div>
            {(prompt.fields.camera || prompt.fields.composition) && (
              <div className="ws-block">
                <div className="ws-label">Câmera e enquadramento</div>
                <div className="ws-content ws-content--camera">{[prompt.fields.camera, prompt.fields.composition].filter(Boolean).join(" · ")}</div>
              </div>
            )}
            <p className="ws-hint">
              <NavLink to={paths.prompts(projectId, blockId)}>Editar o texto, ver versões e histórico (Prompts)</NavLink>
            </p>
          </>
        ) : hasReading ? (
          <p className="muted" data-testid="scene-script-empty">
            Ainda não há roteiro de produção desta cena. O próximo passo cria o texto a partir da leitura aceita (ação e falas) e das fichas.
          </p>
        ) : (
          <p className="muted">Sem leitura, não há roteiro de produção.</p>
        )}
        {reading?.reading && <OriginalReading projectId={projectId} reading={reading} derived={derived} />}
      </section>

      <section className="ws-card" data-testid="scene-acting" aria-labelledby="cena-atuacao">
        <h2 className="ws-card__title" id="cena-atuacao">
          <span>
            <Drama aria-hidden="true" size={16} /> Atuação e expressão por personagem
          </span>
          <span className="ws-badge ws-badge--gray">
            {acting.length} {acting.length === 1 ? "personagem" : "personagens"} em cena
          </span>
        </h2>
        <p className="ws-hint">Distinção entre a ação visível descrita no roteiro e a intenção/emoção a transmitir.</p>
        {acting.length ? (
          <div className="ws-acting">
            {acting.map((a) => (
              <div key={`${a.name}-${a.look ?? ""}`} className="ws-acting__card" data-testid="scene-acting-entry">
                <div className="ws-acting__name">
                  {a.name} {a.look && <span>[{a.look}]</span>}
                </div>
                {a.seen && (
                  <div className="ws-acting__seen">
                    <strong>O que se vê:</strong> {a.seen}
                  </div>
                )}
                {(a.emotion || a.intention) && (
                  <div className="ws-acting__emotion">
                    <strong>Emoção / intenção:</strong> {[a.emotion, a.intention && `intenção: ${a.intention}`].filter(Boolean).join(" · ")}
                  </div>
                )}
                {a.change && (
                  <div className="ws-acting__seen">
                    <strong>Muda:</strong> {a.change}
                  </div>
                )}
                {a.other.map((o) => (
                  <div key={o} className="ws-acting__seen">
                    {o}
                  </div>
                ))}
              </div>
            ))}
          </div>
        ) : (
          <p className="ws-hint">
            {prompt ? "O roteiro desta cena não traz a atuação dividida por personagem: o que houver está no texto do roteiro, acima." : "Sem roteiro de produção."}
          </p>
        )}
      </section>

      <section className="ws-card" aria-labelledby="cena-falas">
        <h2 className="ws-card__title" id="cena-falas">
          <span>
            <MessageSquareText aria-hidden="true" size={16} /> Falas e áudio (pt-BR) — vão para a geração
          </span>
          <span className="ws-badge ws-badge--gray">{dialogue ? `${dialogue.lines.length} fala(s) com tempo` : prompt?.fields.dialogue ? "Texto das falas" : "Sem falas"}</span>
        </h2>
        <div data-testid="scene-dialogue">
          {dialogue ? (
            <>
              {dialogue.lines.map((d, i) => (
                <div key={`${d.speaker}-${i}`} className="ws-speech">
                  <strong>{d.speaker}</strong>: “{d.text}” {d.time && <span className="ws-speech__time">{d.time}</span>}
                  {d.note && <span className="ws-speech__note">Nota: {d.note}</span>}
                  <SpeakLine projectId={projectId} speaker={d.speaker} text={d.text} lineRef={`${blockId}:${i + 1}`} />
                </div>
              ))}
              {dialogue.notices.map((n) => (
                <div key={n} className="ws-speech ws-speech--notice">
                  {n}
                </div>
              ))}
            </>
          ) : prompt?.fields.dialogue ? (
            <div className="ws-speech">
              <span className="ws-content ws-content--small">{prompt.fields.dialogue}</span>
            </div>
          ) : (
            <p className="ws-hint">Sem falas nesta cena.</p>
          )}
        </div>
      </section>
    </div>
  );
}
