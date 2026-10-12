import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import { Button, Callout, Section } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { DIRECTOR_LABELS, EPISODE_STAGE_LABELS, EPISODE_STEP_STATES } from "../../lib/labels";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

const GATES = { quadros: "Confirmar aprovação dos quadros A", videos: "Confirmar aprovação dos vídeos", postar: "Confirmar pronto para postar" };

export function EpisodeSection({ projectId }: { projectId: string }) {
  const resource = useResource(() => api.getEpisode(projectId), `${projectId}:episode`);
  const [note, setNote] = useState("");
  const [ceiling, setCeiling] = useState("");
  const [flow, setFlow] = useState("");
  const [copy, setCopy] = useState(false);
  const [junctionsChecked, setJunctionsChecked] = useState(false);
  useEffect(() => { setJunctionsChecked(false); }, [resource.data?.waiting?.junctions?.map(j => j.key).join("|")]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const timer = window.setInterval(() => void resource.reload(), 5000);
    return () => window.clearInterval(timer);
  }, [resource.reload]);
  useEffect(() => {
    if (resource.data?.config) {
      setCeiling(String(resource.data.config.ceiling));
      setFlow(resource.data.config.flow_project);
      setCopy(resource.data.config.allow_copy);
    }
  }, [resource.data?.config?.ceiling, resource.data?.config?.flow_project, resource.data?.config?.allow_copy]);

  async function act(decision: boolean) {
    const state = resource.data;
    if (!state) return;
    setBusy(true);
    setError(null);
    try {
      if (decision && state.waiting?.gate) {
        await api.decideEpisode(projectId, state.revision, state.waiting.gate, note.trim(), junctionsChecked ? (state.waiting.junctions ?? []).map(j => j.key) : []);
        setNote("");
      } else {
        await api.configureEpisode(projectId, {
          expected_revision: state.revision, ceiling: Number(ceiling), flow_project: flow.trim(),
          allow_copy: copy, model: state.config?.model ?? "video-omni", required_lines: state.config?.required_lines ?? [],
        });
      }
      await resource.reload();
    } catch (err) {
      setError(errorMessage(err));
      await resource.reload(); // conflito não reaplica nem aprova automaticamente
    } finally { setBusy(false); }
  }
  const state = resource.data;
  return <Section title="Esteira" hint="Do preparo ao MP4 editado. O roteiro espera sua decisão; nada é publicado.">
    {Boolean(error || resource.error) && <Callout tone="error" title="Esteira parada" role="alert"><p>{error ?? errorMessage(resource.error)}</p></Callout>}
    {!state ? <p role="status">Carregando esteira…</p> : <>
      <ol className="episode-steps" aria-label="Etapas da esteira">
        {state.steps.map(step => <li key={step.key} aria-current={step.status === "agora" ? "step" : undefined}><strong>{EPISODE_STAGE_LABELS[step.key] ?? step.key}</strong> · {EPISODE_STEP_STATES[step.status]}</li>)}
      </ol>
      <p>Créditos: <strong>{state.credits.spent} / {state.config?.ceiling ?? "teto não registrado"}</strong> · custo lido: {state.credits.read ?? "não lido"}. Gasto inclui tentativas incertas.</p>
      {state.status === "pronto_para_postar" && <Callout tone="success" title="Pronto para postar"><p>MP4 editado conferido; a esteira não publica.</p></Callout>}
      <details open={!state.config}><summary>Teto e conta/projeto do Flow</summary>
        <label>Teto de créditos do episódio<input aria-label="Teto de créditos do episódio" type="number" min={state.credits.spent} step="1" value={ceiling} onChange={e => setCeiling(e.target.value)} /></label>
        <label>Projeto do Flow do episódio<input aria-label="Projeto do Flow do episódio" value={flow} onChange={e => setFlow(e.target.value)} /></label>
        <label><input type="checkbox" checked={copy} onChange={e => setCopy(e.target.checked)} /> {DIRECTOR_LABELS.allow_copy}</label>
        <Button disabled={busy || !flow.trim() || ceiling === "" || !Number.isInteger(Number(ceiling)) || Number(ceiling) < state.credits.spent} onClick={() => void act(false)}>Registrar teto no projeto</Button>
      </details>
      {state.waiting && <Callout tone="warning" title="Espera decisão" role="status"><p>{state.waiting.message}</p>
        {state.waiting.code === "roteiro_nao_aprovado" && <NavLink to={paths.script(projectId)} className="btn btn--primary">Abrir roteiro</NavLink>}
        {state.waiting.gate === "videos" && <p>Também confira a fala e as emendas na Montagem abaixo; bloqueios dessa revisão impedem a confirmação.</p>}
        {state.waiting.gate && <>
          <p>Revise os resultados abaixo; a confirmação só vale com as aprovações e identidades registradas. No final, confira os sete itens da edição.</p>
          {state.waiting.blockers?.map(blocker => <p key={blocker}>{blocker}</p>)}
          {!!state.waiting.junctions?.length && <label><input type="checkbox" checked={junctionsChecked} onChange={e => setJunctionsChecked(e.target.checked)} /> Conferi as emendas: {state.waiting.junctions.map(j => j.message).join("; ")}</label>}
          <label>Nota da decisão<textarea aria-label="Nota da decisão da esteira" value={note} onChange={e => setNote(e.target.value)} /></label>
          <Button disabled={busy || !note.trim() || (!!state.waiting.junctions?.length && !junctionsChecked)} onClick={() => void act(true)}>{GATES[state.waiting.gate]}</Button>
        </>}
      </Callout>}
      <details><summary>Revisão e refações ({state.redos.length})</summary>
        {Object.entries(state.scenes).map(([code, scene]) => <div key={code}><h3>{code}</h3>
          {scene.warnings?.map(w => <p key={w}>{w}</p>)}
          {scene.identity?.map(sheet => <ImagePreview key={sheet.result_id} src={sheet.url} alt={`Identidade ${sheet.result_id.slice(0, 8)}`} caption={`${code} · identidade · episódio`}>Identidade {sheet.result_id.slice(0, 8)} · </ImagePreview>)}
          {scene.review && <p>Folha densa: {scene.review.interval_s} s · {scene.review.sheet}</p>}
        </div>)}
        {state.redos.map((redo, i) => <p key={i}><strong>{redo.scene} · {redo.kind}</strong>: {redo.reason}<br />Frase culpada: {redo.culprit}<br />Patch: {redo.prompt_patch}</p>)}
      </details>
    </>}
  </Section>;
}
