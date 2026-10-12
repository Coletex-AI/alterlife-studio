import { useEffect, useRef, useState } from "react";
import { ApiError, api, errorMessage } from "../../api/client";
import type { JobView } from "../../api/types";
import { JobProgress, isActive } from "../../components/JobProgress";
import { Button } from "../../components/ui";

interface Props {
  codigo: string;
  url: string;
  temFicha: boolean;
  onProposed: (jobId: string) => void;
}

export function LinkAnalysis({ codigo, url, temFicha, onProposed }: Props) {
  const [job, setJob] = useState<JobView | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [permanent, setPermanent] = useState(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    api.getLaboratoryLinkAnalysis(codigo).then((next) => {
      if (alive.current) setJob(next);
    }).catch((failure) => {
      if (alive.current) setError(errorMessage(failure));
    }).finally(() => { if (alive.current) setLoading(false); });
    return () => { alive.current = false; };
  }, [codigo]);

  async function analyze() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const next = await api.analyzeLaboratoryLink(codigo);
      if (alive.current) setJob(next);
    } catch (failure) {
      if (alive.current) {
        setError(errorMessage(failure));
        if (failure instanceof ApiError && failure.code === "laboratory_link_unavailable") setPermanent(true);
      }
    } finally {
      if (alive.current) setBusy(false);
    }
  }

  function settled(next: JobView) {
    setJob(next);
    if (next.status === "succeeded") onProposed(next.id);
  }

  const unavailable = permanent || job?.error_code === "laboratory_link_unavailable";
  return <section aria-label="Análise automática do link" style={{ margin: "12px 0" }}>
    <Button size="sm" disabled={loading || busy || !url || temFicha || unavailable || !!(job && isActive(job))}
      onClick={() => void analyze()}>
      {busy ? "Iniciando análise…" : "Analisar este link"}
    </Button>
    <p className="small muted">
      {temFicha ? "Ficha existente preservada: não será substituída." : unavailable
        ? "Post apagado ou privado: não tentar novamente."
        : "vTower + proxy → quadros a cada 0,2 s → Whisper local → proposta com fontes temporais. Nunca aprova."}
    </p>
    {error && <p role="alert" className="field__error">{error}</p>}
    {job && <JobProgress key={job.id} jobId={job.id} initial={job} onSettled={settled} />}
  </section>;
}
