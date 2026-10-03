// Revisão em conjunto da cena: o que ainda falta aprovar (bloco, fichas, aparências, imagens e o prompt) numa só
// decisão, com as revisões exatas vistas aqui. Se algo mudar antes de aprovar, nada é aprovado. O que não pode entrar
// (campo faltando, proposta pendente) aparece com o motivo.
import { CheckCheck } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { ReviewSetResult } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button } from "../../components/ui";
import { useResource } from "../../lib/useResource";

const KIND: Record<string, string> = {
  storyboard_block: "Cena",
  library_entity: "Ficha",
  library_variant: "Aparência",
  library_reference: "Imagem",
  prompt: "Prompt",
};

export function ReviewSetPanel({
  projectId,
  blockId,
  version,
  onChanged,
}: {
  projectId: string;
  blockId: string;
  version: string;
  onChanged: () => Promise<void>;
}) {
  const notify = useToast();
  const set = useResource(() => api.reviewSet(projectId, [blockId]), `${projectId}:review-set:${blockId}:${version}`);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ReviewSetResult | null>(null);
  const [note, setNote] = useState("");
  const data = set.data;
  if (!data || (data.items.length === 0 && data.excluded.length === 0 && !result)) return null;

  async function approve() {
    setBusy(true);
    setError(null);
    try {
      const items = data!.items.map((i) => ({ subject_type: i.subject_type, subject_id: i.subject_id, revision: i.revision }));
      const out = data!.needs_note ? await api.approveReviewSet(projectId, [blockId], items, note.trim()) : await api.approveReviewSet(projectId, [blockId], items);
      setResult(out);
      notify(out.message, out.failed.length ? "info" : "success");
      await onChanged();
      await set.reload();
    } catch (failure) {
      setError(errorMessage(failure));
      await set.reload();
    } finally {
      setBusy(false);
    }
  }

  return (
    <section id={`conjunto-${blockId}`} className="card review-set" aria-labelledby={`review-set-${blockId}`} data-testid="review-set">
      <h3 id={`review-set-${blockId}`}>Revisão em conjunto desta cena</h3>
      {data.items.length > 0 ? (
        <>
          <p className="small muted">Uma decisão aprova tudo abaixo, nas revisões mostradas. Se algo mudar antes, nada é aprovado.</p>
          <ul className="small review-set__items">
            {data.items.map((i) => (
              <li key={`${i.subject_type}:${i.subject_id}`}>
                <strong>{KIND[i.subject_type] ?? i.subject_type}</strong> · {i.label} <span className="muted">(revisão {i.revision})</span>
                {i.provisional && (
                  <span className="pipeline-warn" data-testid="review-set-provisional">
                    {" "}
                    — entra em <strong>uso provisório</strong> (a revisão audiovisual não é feita no conjunto; fica pendente)
                  </span>
                )}
              </li>
            ))}
          </ul>
          {data.needs_note && (
            <label className="field small">
              <span>Nota do uso provisório (obrigatória: há imagem gerada no conjunto)</span>
              <input aria-label="Nota do uso provisório do conjunto" value={note} onChange={(e) => setNote(e.target.value)} />
            </label>
          )}
          <Button variant="primary" icon={CheckCheck} disabled={busy || (!!data.needs_note && !note.trim())} onClick={() => void approve()}>
            Aprovar conjunto ({data.items.length})
          </Button>
        </>
      ) : (
        <p className="small muted">Nada a aprovar nesta cena agora.</p>
      )}
      {data.excluded.length > 0 && (
        <ul className="small review-set__excluded">
          {data.excluded.map((e) => (
            <li key={e.label}>
              Fora do conjunto — {e.label}: {e.reason}
            </li>
          ))}
        </ul>
      )}
      {result && <p className="small" data-testid="review-set-result">{result.message}</p>}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}
