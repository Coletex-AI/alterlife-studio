import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { BodyCompatibility } from "../../api/body";
import type { MotionView } from "../../api/types";
import { Callout, cx } from "../../components/ui";

/** Uma medição de cada vez, resultados progressivos; a chave impede notas da pessoa/revisão anterior. */
export function useBodyCompatibility(motions: MotionView[], entityId?: string, profileRevision?: number) {
  const key = `${entityId ?? ""}:${profileRevision ?? ""}:${motions.map(m => `${m.id}:${m.revision}`).join(",")}`;
  const [state, setState] = useState<{ key: string; notes: Record<string, BodyCompatibility> }>({ key: "", notes: {} });
  useEffect(() => {
    let cancelled = false;
    if (!entityId) return;
    const current = entityId;
    setState({ key, notes: {} });
    void (async () => {
      for (const motion of motions) {
        if (cancelled) break;
        let note: BodyCompatibility;
        try {
          note = await api.motionBody(motion.id, current);
          if (note.motion_revision !== motion.revision || (profileRevision !== undefined && note.profile_revision !== profileRevision)) {
            note = { ...note, status: "sem_medida", ratio: null, reason: "A revisão mudou; releia o banco para medir o trecho atual." };
          }
        } catch (error) {
          note = { name: "", status: "sem_medida", ratio: null, limit: 0.85, frames: 0, valid_frames: 0, intervals: [], reason: errorMessage(error) };
        }
        if (!cancelled) setState(s => ({ key, notes: { ...(s.key === key ? s.notes : {}), [motion.id]: note } }));
      }
    })();
    return () => { cancelled = true; };
    // A chave representa exatamente as escolhas; a identidade do array muda a cada render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return state.key === key ? state.notes : {};
}

export function BodyNote({ note, name }: { note?: BodyCompatibility; name?: string }) {
  const who = note?.name || name || "a referência";
  const text = !note ? "Medindo o corpo localmente…" : note.status === "compativel" ? `Corpo compatível com ${who} ✓`
    : note.status === "mais_magro" ? `Pessoa mais magra que ${who}: ele vai sair magro`
    : `Corpo não medido para ${who}: confira à mão`;
  return <span className={cx("ws-meta-note", note?.status === "mais_magro" && "field-error")} data-testid="body-note" title={note?.reason ?? undefined}>
    <span>{text}</span>
    {note?.ratio != null && <span> · ombros/ref. {note.ratio.toFixed(2).replace(".", ",")} · {note.valid_frames}/{note.frames} quadros de frente</span>}
    {note?.reason && <span> · {note.reason}</span>}
  </span>;
}

export function BodyReview({ notes }: { notes?: BodyCompatibility[] }) {
  if (!notes?.length) return null;
  return <div data-testid="video-body-review">{notes.map((note, i) => (
    <Callout key={i} tone={note.intervals.length || note.status === "mais_magro" || note.status === "sem_medida" ? "warning" : "info"}
      title={note.intervals.length ? `Ombros abaixo de ${note.name} em ${note.intervals.map(s => `${s.start_s}–${s.end_s} s`).join(" e ")}`
        : note.status === "compativel" ? `Corpo compatível com ${note.name} ✓` : `Confira o corpo de ${note.name} à mão`}>
      <p>{note.reason ?? `Ombros/tronco relativo à referência: ${note.ratio?.toFixed(2).replace(".", ",")} (limite ${note.limit.toFixed(2).replace(".", ",")}); ${note.valid_frames}/${note.frames} quadros de frente.`}</p>
      <p>Triagem provisória, não aprovação de identidade. A decisão continua sua.</p>
    </Callout>
  ))}</div>;
}
