// História → títulos das cenas pela leitura: prévia (atual × proposto), escolha e ajuste por cena antes de aplicar.
// Trocar o título cria uma revisão nova da cena (volta para aprovação) e desatualiza o prompt dela; o anterior fica
// no histórico.
import { Heading } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import { useToast } from "../../components/feedback";
import { Button } from "../../components/ui";
import { useResource } from "../../lib/useResource";

export function TitlesSection({ projectId, version, onDone }: { projectId: string; version: string; onDone: () => Promise<void> }) {
  const notify = useToast();
  const titles = useResource(() => api.narrativeTitles(projectId), `${projectId}:titles:${version}`);
  const [chosen, setChosen] = useState<Record<string, string | null>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const list = titles.data ?? [];
  useEffect(() => setChosen({}), [titles.data]);
  if (list.length === 0 && !message) return null;
  const marked = list.filter((t) => chosen[t.block_id] != null);

  async function apply() {
    setBusy(true);
    setError(null);
    try {
      const out = await api.applyNarrativeTitles(
        projectId,
        marked.map((t) => ({ block_id: t.block_id, expected_revision: t.block_revision, title: (chosen[t.block_id] ?? t.proposed).trim() })),
      );
      setMessage(out.message);
      notify(out.message, out.failed.length ? "info" : "success");
      await titles.reload();
      await onDone();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card titles-section" aria-labelledby="titles-title" data-testid="titles-section">
      <h2 id="titles-title">Títulos pela leitura</h2>
      <p className="muted small">
        Marque as cenas cujo título quer trocar (pode ajustar o texto). Trocar cria uma revisão nova da cena — ela volta para aprovação — e o
        prompt dela fica desatualizado até ser atualizado. O título anterior fica no histórico.
      </p>
      <ul className="titles-section__list">
        {list.map((t) => (
          <li key={t.block_id} data-testid="title-row">
            <label className="check">
              <input
                type="checkbox"
                checked={chosen[t.block_id] != null}
                onChange={() => setChosen({ ...chosen, [t.block_id]: chosen[t.block_id] != null ? null : t.proposed })}
              />{" "}
              <span className="mono small">Cena {String(t.position).padStart(2, "0")}</span>
            </label>
            <span className="small muted">Atual: {t.current}</span>
            {chosen[t.block_id] != null ? (
              <input
                aria-label={`Novo título da cena ${String(t.position).padStart(2, "0")}`}
                value={chosen[t.block_id] ?? ""}
                maxLength={200}
                onChange={(e) => setChosen({ ...chosen, [t.block_id]: e.target.value })}
              />
            ) : (
              <span className="small">Proposto: {t.proposed}</span>
            )}
          </li>
        ))}
      </ul>
      <Button variant="primary" icon={Heading} disabled={busy || marked.length === 0} onClick={() => void apply()}>
        Trocar {marked.length} título(s)
      </Button>
      {message && (
        <p className="small" data-testid="titles-result">
          {message}
        </p>
      )}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}
