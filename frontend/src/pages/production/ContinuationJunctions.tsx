// F2-34: emendas de continuação na montagem. A cena que continua do último quadro da anterior entra sem clarão; aqui a
// pessoa escolhe corte seco ou fusão de 2 a 4 quadros e vê o salto medido entre o último quadro de A e o primeiro de B
// (diferença média de pixels: uma pista, não reconhece pose), com o aviso quando é grande.
import { useEffect, useState } from "react";
import { api, ApiError, errorMessage } from "../../api/client";
import type { ContinuationsView, TimelineView } from "../../api/types";
import { cx } from "../../components/ui";

const LEVEL: Record<string, [string, string]> = {
  suave: ["salto suave", "badge--approved"],
  visivel: ["salto visível", "badge--needs_review"],
  grande: ["salto grande", "badge--rejected"],
  nao_medido: ["salto não medido", "badge--stale"],
};

const OPTIONS = [
  { value: "cut", label: "Corte seco" },
  { value: "2", label: "Fusão de 2 quadros" },
  { value: "3", label: "Fusão de 3 quadros" },
  { value: "4", label: "Fusão de 4 quadros" },
];

function code(position: number) {
  return `C${String(position).padStart(2, "0")}`;
}

export function ContinuationJunctions({
  projectId,
  timeline,
  disabled,
  onChanged,
}: {
  projectId: string;
  timeline: TimelineView;
  disabled: boolean;
  onChanged: () => void;
}) {
  const [report, setReport] = useState<ContinuationsView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A medida do salto acompanha a montagem vista: outra linha do tempo (corte, vídeo trocado, emenda) pede outra leitura.
  useEffect(() => {
    let alive = true;
    api
      .listContinuations(projectId)
      .then((value) => alive && setReport(value))
      .catch((failure) => alive && setError(errorMessage(failure)));
    return () => {
      alive = false;
    };
  }, [projectId, timeline.timeline_sha256]);

  async function choose(continuationId: string, value: string) {
    setBusy(true);
    setError(null);
    try {
      await api.setContinuationJoin(continuationId, {
        mode: value === "cut" ? "cut" : "dissolve",
        frames: value === "cut" ? null : Number(value),
        expected_timeline_sha256: timeline.timeline_sha256,
      });
    } catch (failure) {
      setError(failure instanceof ApiError && failure.isConflict ? "A linha do tempo mudou em outra janela. Nada foi gravado; confira de novo." : errorMessage(failure));
    } finally {
      setBusy(false);
      onChanged();
    }
  }

  const junctions = report?.junctions ?? [];
  return (
    <div className="assembly-junctions" data-testid="assembly-continuations">
      <h4 className="subhead">Emendas de continuação</h4>
      {report?.chains.map((c) => (
        <p key={c.label} className="small" data-testid="assembly-chain">
          Corrente: {c.label}
        </p>
      ))}
      {!report && !error && <p className="small muted">Medindo as emendas…</p>}
      <ul className="small">
        {junctions.map((j) => {
          const [label, badge] = LEVEL[j.measure.level] ?? LEVEL.nao_medido!;
          const value = j.join.mode === "cut" ? "cut" : String(j.join.frames);
          return (
            <li key={j.continuation_id} data-testid="assembly-junction">
              <strong>
                {code(j.before_position)} → {code(j.after_position)}
              </strong>{" "}
              <select
                aria-label={`Emenda ${code(j.before_position)} → ${code(j.after_position)}`}
                value={value}
                disabled={disabled || busy || !j.adjacent}
                onChange={(e) => void choose(j.continuation_id, e.target.value)}
              >
                {OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>{" "}
              <span className={cx("badge", badge)}>
                {label}
                {j.measure.jump !== null ? ` (${Math.round(j.measure.jump * 100)}%)` : ""}
              </span>
              {j.measure.reason && <span className="muted"> — {j.measure.reason}</span>}
              {j.warning && (
                <p className="pipeline-warn" role="status">
                  {j.warning}
                </p>
              )}
              {j.cut_hint && <p className="muted">{j.cut_hint}</p>}
            </li>
          );
        })}
      </ul>
      {error && <p className="field-error">{error}</p>}
    </div>
  );
}
