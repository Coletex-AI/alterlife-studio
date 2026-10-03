// História → Prompts: propõe o texto do prompt de cada cena com leitura aceita (ação com atuação, falas com quem
// fala, identidade e estilo pelas fichas). Nada é aceito nem aprovado aqui: cada proposta abre na página Prompts,
// com as diferenças, para aceitar e depois aprovar. Cena sem leitura não recebe proposta.
import { ArrowRight, FileText } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { ReadingPromptsResult } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button } from "../../components/ui";
import { NavLink, paths } from "../../navigation";

const FIELD: Record<string, string> = { action: "Ação", dialogue: "Falas", identity: "Identidade", style: "Estilo", negatives: "Evitar", continuity: "Continuidade" };

export function ReadingPromptsSection({ projectId, onDone }: { projectId: string; onDone: () => Promise<void> }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ReadingPromptsResult | null>(null);

  async function propose() {
    setBusy(true);
    setError(null);
    try {
      const out = await api.proposePromptsFromReading(projectId);
      setResult(out);
      notify(out.message, "success");
      await onDone();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card reading-prompts" aria-labelledby="reading-prompts-title" data-testid="reading-prompts">
      <h2 id="reading-prompts-title">Prompts pela leitura</h2>
      <p className="muted small">
        Escreve uma proposta de texto para cada cena com leitura aceita: a ação com a atuação visível, a intenção, o começo e o fim, as
        falas com quem fala e a Identidade/Estilo pelas fichas atuais — marcando o que é visto, dito ou inferido. Câmera, composição e
        duração ficam como estão. Nada é aceito aqui: a proposta abre na página Prompts com as diferenças.
      </p>
      <Button variant="primary" icon={FileText} disabled={busy} onClick={() => void propose()}>
        Propor prompts pelas leituras aceitas
      </Button>
      {result && (
        <ul className="small reading-prompts__items" data-testid="reading-prompts-result">
          {result.items
            .filter((i) => i.proposal_id || !i.skipped?.startsWith("sem leitura"))
            .map((i) => (
              <li key={i.block_id}>
                <strong>Cena {String(i.position).padStart(2, "0")}</strong>:{" "}
                {i.proposal_id ? (
                  <>
                    proposta {i.prompt_created ? "(prompt novo) " : ""}com {i.fields.map((f) => FIELD[f] ?? f).join(", ")} ·{" "}
                    <NavLink to={paths.prompts(projectId, i.block_id)}>
                      ver e decidir <ArrowRight aria-hidden="true" size={12} />
                    </NavLink>
                  </>
                ) : (
                  i.skipped
                )}
                {i.warnings.map((w) => (
                  <span key={w} className="library-plan__warn">
                    {" "}
                    {w}
                  </span>
                ))}
              </li>
            ))}
          <li className="muted">
            {result.items.filter((i) => i.skipped?.startsWith("sem leitura")).length} cena(s) sem leitura aceita: nada proposto.
          </li>
        </ul>
      )}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}
