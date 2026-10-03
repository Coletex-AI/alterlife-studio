// O que precisa de decisão explícita antes de o texto ir ao Flow (revisão dos bloqueios da rodada 2):
// - dúvidas essenciais da leitura (locutor, identidade, ação): resolver no texto ou assumir;
// - notas técnicas da leitura: ficam aqui, só para revisão (não vão ao texto de geração);
// - duração planejada diferente da cena: usar a da cena, ou manter com a estratégia (adaptar ou dividir);
// - propostas antigas superadas por uma mais nova: ficam no histórico, sem pedir decisão.
import { Check, Clock3, History, HelpCircle } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import type { PromptView, ProposalView, ReadingDoubt } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout } from "../../components/ui";
import { formatDateTime, formatSeconds } from "../../lib/time";

type Run = (fn: () => Promise<void>) => void;

/** Uma dúvida: decidir (com nota opcional), ver quem decidiu e com que nota, e rever a decisão se a nota estiver errada. */
function DoubtRow({ doubt, busy, onDecide }: { doubt: ReadingDoubt; busy: boolean; onDecide: (decision: "resolvida" | "assumida", note?: string) => void }) {
  const [reviewing, setReviewing] = useState(false);
  const [note, setNote] = useState("");
  const [withNote, setWithNote] = useState(false);
  const d = doubt.decision;
  const deciding = !d || reviewing;
  function choose(decision: "resolvida" | "assumida") {
    onDecide(decision, note.trim() || undefined);
    setReviewing(false);
    setWithNote(false);
    setNote("");
  }
  return (
    <li data-testid="reading-doubt">
      <strong>{doubt.label}:</strong> {doubt.text}
      {d && (
        <span className="small muted">
          {" "}
          — {d.decision} por {d.actor} ({d.actor_kind === "agent" ? "agente" : "usuário"}) em {formatDateTime(d.at)}
          {d.note ? ` · Nota: ${d.note}` : " · sem nota"}
        </span>
      )}
      {d && !reviewing && (
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => setReviewing(true)}>
          Rever decisão
        </Button>
      )}
      {deciding && (
        <span className="button-row">
          {(reviewing || withNote) && (
            <input aria-label="Nota da decisão" className="small" placeholder="Por que (fica registrado)" value={note} onChange={(e) => setNote(e.target.value)} />
          )}
          {!reviewing && !withNote && (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => setWithNote(true)}>
              Com nota
            </Button>
          )}
          <Button size="sm" icon={Check} disabled={busy} onClick={() => choose("resolvida")}>
            Resolvi no texto
          </Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => choose("assumida")}>
            Assumir como está
          </Button>
        </span>
      )}
    </li>
  );
}

export function DoubtsPanel({ prompt, blockId, busy, run, onChanged }: { prompt: PromptView; blockId: string; busy: boolean; run: Run; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const doubts = prompt.reading_doubts ?? [];
  const notes = prompt.reading_notes ?? [];
  if (doubts.length === 0 && notes.length === 0) return null;
  const open = doubts.filter((d) => !d.decision);

  function decide(key: string, decision: "resolvida" | "assumida", note?: string) {
    run(async () => {
      await api.decideDoubt(prompt.id, note ? { doubt_key: key, decision, note } : { doubt_key: key, decision });
      notify(decision === "resolvida" ? "Dúvida marcada como resolvida no texto." : "Dúvida assumida como está.", "success");
      await onChanged();
    });
  }

  return (
    <section id={`duvidas-${blockId}`} className="card reading-checks" aria-label="Dúvidas da leitura" data-testid="reading-doubts">
      <h3>
        <HelpCircle aria-hidden="true" size={15} strokeWidth={2} /> Dúvidas da leitura {open.length > 0 ? `(${open.length} sem decisão)` : "(decididas)"}
      </h3>
      {doubts.length > 0 && (
        <>
          <p className="small muted">
            O texto de geração não leva dúvidas nem notas da análise. Antes de aprovar, resolva cada dúvida no texto (e marque “Resolvi”) ou assuma o texto como
            está.
          </p>
          <ul className="reading-checks__list">
            {doubts.map((d) => (
              <DoubtRow key={d.key} doubt={d} busy={busy} onDecide={(decision, note) => decide(d.key, decision, note)} />
            ))}
          </ul>
        </>
      )}
      {notes.length > 0 && (
        <details className="small" data-testid="reading-notes">
          <summary>Notas técnicas da leitura ({notes.length}): só para revisão, não vão ao Flow</summary>
          <ul>
            {notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

export function DurationPanel({ prompt, blockId, busy, run, onChanged }: { prompt: PromptView; blockId: string; busy: boolean; run: Run; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const div = prompt.duration_divergence;
  if (!div) return null;
  const planned = `${formatSeconds(div.planned_us, 3)} s`;
  const scene = `${formatSeconds(div.scene_us, 3)} s`;

  function keep(strategy: "adaptar" | "dividir") {
    run(async () => {
      await api.decideDuration(prompt.id, { strategy, expected_planned_us: div!.planned_us, expected_scene_us: div!.scene_us });
      notify(`Estratégia registrada: ${strategy === "adaptar" ? "adaptar o ritmo" : "dividir a cena"}. Nada foi cortado.`, "success");
      await onChanged();
    });
  }

  function useScene() {
    run(async () => {
      const saved = await api.updatePrompt(prompt.id, prompt.revision, { planned_duration_us: div!.scene_us });
      notify(`Duração planejada passou a ${scene} (revisão ${saved.revision}); aprove de novo.`, "success");
      await onChanged();
    });
  }

  return (
    <Callout tone={div.decision ? "info" : "warning"} title={`Duração planejada ${planned} × cena ${scene}`} testId="duration-divergence">
      <p id={`duracao-${blockId}`}>{div.message}</p>
      {div.decision && (
        <p className="small muted">
          Decidido por {div.decision.actor} ({div.decision.actor_kind === "agent" ? "agente" : "usuário"}) em {formatDateTime(div.decision.at)}. Mudar a duração
          planejada ou a cena pede decisão nova.
        </p>
      )}
      <div className="button-row">
        <Button size="sm" icon={Clock3} disabled={busy} onClick={useScene}>
          Usar a duração da cena ({scene})
        </Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => keep("adaptar")}>
          Manter {planned}: adaptar o ritmo
        </Button>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => keep("dividir")}>
          Manter {planned}: dividir a cena
        </Button>
      </div>
      <p className="small muted">Nenhuma fala é cortada e nada é acelerado sozinho. A duração confirmada (8 s) não é o máximo do modelo.</p>
    </Callout>
  );
}

export function SupersededHistory({ superseded }: { superseded: ProposalView[] }) {
  if (superseded.length === 0) return null;
  return (
    <details className="small reading-checks__history" data-testid="superseded-proposals">
      <summary>
        <History aria-hidden="true" size={13} strokeWidth={2} /> {superseded.length} proposta(s) anterior(es) superada(s) pela atual — no histórico, sem decisão
        pendente
      </summary>
      <ul>
        {superseded.map((p) => (
          <li key={p.id}>
            {p.agent ?? "agente"} · {formatDateTime(p.imported_at)} · campos: {Object.keys(p.fields).join(", ")} · superada pela {p.superseded_by?.slice(0, 8)}
          </li>
        ))}
      </ul>
    </details>
  );
}

export function OriginNotice({ prompt, busy, run, onChanged }: { prompt: PromptView; busy: boolean; run: Run; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const neutral = prompt.composition_without_origin;
  if (!neutral) return null;
  return (
    <Callout tone="info" title="A Composição cita a origem do frame" testId="composition-origin">
      <p className="small">
        O texto diz o tempo e o bloco do frame do vídeo original: é informação da análise e vai junto ao Flow. O guia de enquadramento continua anexado; o texto
        pode dizer só como usá-lo.
      </p>
      <p className="small muted">Fica assim: {neutral}</p>
      <Button
        size="sm"
        disabled={busy}
        onClick={() =>
          run(async () => {
            const saved = await api.updatePrompt(prompt.id, prompt.revision, { composition: neutral });
            notify(`Composição sem a origem do frame (revisão ${saved.revision}); aprove de novo.`, "success");
            await onChanged();
          })
        }
      >
        Tirar a origem do frame da Composição
      </Button>
    </Callout>
  );
}
