import { useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AuthoredScriptProposeBody } from "../../api/types";
import { Button, Callout, Section } from "../../components/ui";
import { NavLink, paths, useNavigation } from "../../navigation";
import { useResource } from "../../lib/useResource";
import { AgentScriptRequest } from "./AgentScriptRequest";

export function NewEpisode({ sourceProjectId }: { sourceProjectId?: string }) {
  const { navigate } = useNavigation();
  const [open, setOpen] = useState(false);
  const [previous, setPrevious] = useState(sourceProjectId ?? "");
  const [series, setSeries] = useState("");
  const [episode, setEpisode] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const projects = useResource(() => open ? api.listProjects() : Promise.resolve([]), `new-episode:${open}`);
  const choice = useRef(0);

  async function choose(id: string) {
    setPrevious(id);
    const version = ++choice.current;
    try {
      const publication = await api.publication(id);
      // Não troca os campos se a pessoa escolheu outro projeto durante a leitura.
      if (publication.draft && choice.current === version) {
        setSeries(publication.draft.series);
        setEpisode(String(publication.draft.episode + 1));
      }
    } catch { /* Projeto sem ficha: a pessoa preenche a série e o número. */ }
  }

  async function prepare() {
    setError(null);
    setResult(null);
    let script: AuthoredScriptProposeBody;
    try { script = JSON.parse(text.replace(/^\uFEFF/, "")); }
    catch {
      setError("Não consegui ler o roteiro. Clique em Escolher roteiro.json para abrir o arquivo, ou corrija o texto em Roteiro do episódio.");
      return;
    }
    setBusy(true);
    try {
      const response = await api.newEpisode({ series: series.trim(), episode: Number(episode), source_project_id: previous, script });
      setResult(response.project_id);
    } catch (err) {
      setError(`${errorMessage(err)} Para continuar, confira os campos abaixo e clique novamente em Preparar episódio; o que já foi feito não será duplicado.`);
    } finally { setBusy(false); }
  }

  return <div>
    <Button onClick={() => { setOpen(!open); if (!open && sourceProjectId) void choose(sourceProjectId); }}>Novo episódio</Button>
    {open && <Section title="Novo episódio da série" hint="A Biblioteca vem do episódio anterior. O roteiro fica para sua aprovação; nenhum vídeo é gerado.">
      {projects.loading ? <p role="status">Carregando episódios anteriores…</p> : projects.error ? <Callout tone="error" role="alert"><p>Não consegui carregar os projetos. Clique em Tentar de novo.</p><Button onClick={() => void projects.reload()}>Tentar de novo</Button></Callout> : !projects.data?.length ? <Callout title="Ainda não há episódio anterior."><p>Clique em Novo projeto para começar a série. Depois, volte aqui para preparar o próximo episódio.</p><NavLink to={paths.newProject()} className="btn btn--primary">Novo projeto</NavLink></Callout> : <>
        <label className="field">Episódio anterior<select aria-label="Episódio anterior" value={previous} disabled={busy} onChange={e => void choose(e.target.value)}><option value="">Escolha o projeto anterior</option>{projects.data.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}</select></label>
        <label className="field">Série<input aria-label="Série" value={series} maxLength={100} disabled={busy} onChange={e => setSeries(e.target.value)} /></label>
        <AgentScriptRequest series={series} sourceProjectId={previous} disabled={busy} />
        <details>
          <summary>Tenho um roteiro pronto (avançado)</summary>
        <label className="field">Número do novo episódio<input aria-label="Número do novo episódio" type="number" min={1} max={9999} value={episode} disabled={busy} onChange={e => setEpisode(e.target.value)} /></label>
        <label className="field">Escolher roteiro.json<input aria-label="Escolher roteiro.json" type="file" accept=".json,application/json" disabled={busy} onChange={async e => {
          const file = e.target.files?.[0];
          if (!file) return;
          try { setText(await file.text()); setError(null); }
          catch { setError("Não consegui abrir o arquivo. Clique em Escolher roteiro.json e escolha novamente."); }
        }} /></label>
        <label className="field">Roteiro do episódio<textarea aria-label="Roteiro do episódio" rows={10} value={text} disabled={busy} onChange={e => setText(e.target.value)} placeholder="Cole aqui o conteúdo de roteiro.json, ou escolha o arquivo acima." /></label>
        <p>Use os itens da Biblioteca do episódio anterior no arquivo. A aprovação só é herdada quando a imagem copiada é exatamente igual e conferida.</p>
        {error && <Callout tone="error" title="O episódio ainda não foi preparado" role="alert"><p>{error}</p></Callout>}
        {result && <Callout tone="success" title="Episódio preparado — falta aprovar o roteiro" role="status"><p>A Publicação está em rascunho. Clique em Abrir roteiro para ler a proposta e decidir.</p><Button variant="primary" onClick={() => void navigate(paths.script(result))}>Abrir roteiro</Button></Callout>}
        <Button variant="primary" disabled={busy || !previous || !series.trim() || !Number.isInteger(Number(episode)) || Number(episode) < 1 || Number(episode) > 9999 || !text.trim()} onClick={() => void prepare()}>{busy ? "Preparando episódio…" : "Preparar episódio"}</Button>
        </details>
      </>}
    </Section>}
  </div>;
}
