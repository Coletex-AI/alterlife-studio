// História → pacote de análise para o Claude sem MCP (entrega 2.3): escolher as cenas, exportar o zip, enviar ao
// Claude, importar a resposta e revisar. O estúdio grava a foto das versões no pacote; a resposta que cita o pacote é
// conferida contra ela (outro projeto, ids de fora do pacote, versão antiga).
import { Download, PackageOpen } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { NarrativeView } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button } from "../../components/ui";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";

const pad = (n: number) => String(n).padStart(2, "0");

export function AnalysisPackageSection({ projectId, view, version }: { projectId: string; view: NarrativeView; version: string }) {
  const notify = useToast();
  const packages = useResource(() => api.analysisPackages(projectId), `${projectId}:analysis-packages:${version}`);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const select = (ids: string[]) => setChosen(new Set(ids));
  const withReading = view.blocks.filter((b) => b.reading).map((b) => b.block_id);
  const withoutReading = view.blocks.filter((b) => !b.reading).map((b) => b.block_id);

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const out = await api.createAnalysisPackage(projectId, [...chosen]);
      notify(`Pacote ${out.code} pronto: ${out.positions.length} cena(s). Baixe e envie ao Claude.`, "success");
      await packages.reload();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card analysis-package" aria-labelledby="analysis-package-title" data-testid="analysis-package">
      <h2 id="analysis-package-title">Pacote de análise para o Claude (sem MCP)</h2>
      <ol className="analysis-package__steps small">
        <li>
          <strong>Exportar:</strong> escolha as cenas e monte o pacote (zip com falas, frames, Biblioteca, leituras e instruções).
        </li>
        <li>
          <strong>Enviar ao Claude:</strong> numa conversa do Claude, anexe o zip e peça “Siga INSTRUCOES-PARA-O-CLAUDE.md e devolva a leitura em
          JSON”.
        </li>
        <li>
          <strong>Importar:</strong> salve a resposta como .json e use “Importar leitura (.json)” acima.
        </li>
        <li>
          <strong>Revisar:</strong> a leitura aparece em “Leituras aguardando decisão”, com a cobertura e os avisos; aceite só o que estiver certo.
        </li>
      </ol>
      <fieldset className="analysis-package__blocks">
        <legend className="small">
          Cenas do pacote ({chosen.size} de {view.blocks.length}){" "}
          <button type="button" className="link-button" onClick={() => select(withReading)}>
            com leitura ({withReading.length})
          </button>{" "}
          ·{" "}
          <button type="button" className="link-button" onClick={() => select(withoutReading)}>
            sem leitura ({withoutReading.length})
          </button>{" "}
          ·{" "}
          <button type="button" className="link-button" onClick={() => select([])}>
            nenhuma
          </button>
        </legend>
        {view.blocks.map((b) => (
          <label key={b.block_id} className="check small">
            <input
              type="checkbox"
              aria-label={`Cena ${pad(b.position)} no pacote`}
              checked={chosen.has(b.block_id)}
              onChange={() =>
                setChosen((current) => {
                  const next = new Set(current);
                  if (next.has(b.block_id)) next.delete(b.block_id);
                  else next.add(b.block_id);
                  return next;
                })
              }
            />{" "}
            {pad(b.position)}
            {b.reading ? "" : "*"}
          </label>
        ))}
        <p className="small muted">* sem leitura aceita.</p>
      </fieldset>
      <Button variant="primary" icon={PackageOpen} disabled={busy || chosen.size === 0} onClick={() => void create()}>
        Montar pacote ({chosen.size} cena(s))
      </Button>
      {error && <p className="field-error">{error}</p>}
      {(packages.data ?? []).length > 0 && (
        <ul className="analysis-package__list">
          {(packages.data ?? []).map((p) => (
            <li key={p.id} data-testid="analysis-package-item">
              <span className="mono">{p.code}</span> · {formatDateTime(p.created_at)} · cenas {p.positions.map(pad).join(", ")} · {p.frames} frames ·{" "}
              {p.segments} falas · por {p.created_by} ({p.actor_kind === "agent" ? "agente" : "pessoa"}){" "}
              <a className="link-button" href={urls.analysisPackage(p.id)} download={p.file_name}>
                <Download aria-hidden="true" size={13} strokeWidth={2} /> Baixar {p.file_name}
              </a>
              <span className="small muted">
                {" "}
                · {p.responses.length === 0 ? "nenhuma resposta importada" : `${p.responses.length} resposta(s) importada(s)`}
              </span>
              {p.changed_since.length > 0 && (
                <span className="small story-proposal__warn" data-testid="analysis-package-changed">
                  {" "}
                  · Mudou desde a exportação: {p.changed_since.join("; ")}. Uma resposta deste pacote virá marcada como versão antiga.
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
