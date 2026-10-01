import { useState, type FormEvent } from "react";
import { api, errorMessage } from "../api/client";
import type { Diagnostics, ProjectSummary } from "../api/types";
import { PackageImport } from "../components/PackageImport";
import { formatDateTime, formatSeconds } from "../lib/time";
import { useResource } from "../lib/useResource";

interface Props {
  onOpen: (projectId: string) => void;
}

export function Projects({ onOpen }: Props) {
  const projects = useResource(() => api.listProjects(), "projects");
  const packages = useResource(() => api.listPackages(), "packages");
  const diagnostics = useResource(() => api.diagnostics(), "diagnostics");

  return (
    <div className="page">
      <section aria-labelledby="projects-title">
        <h1 id="projects-title">Projetos</h1>
        <ProjectList state={projects} onOpen={onOpen} />
      </section>

      <section aria-labelledby="import-title">
        <h2 id="import-title">Importar pacote</h2>
        <p className="muted">
          O estúdio procura pacotes nas pastas configuradas (padrão: <code>pacote/piloto</code>). Nenhum caminho é
          enviado pelo navegador.
        </p>
        {packages.loading && !packages.data ? (
          <p role="status">Procurando pacotes…</p>
        ) : packages.error ? (
          <p className="note note--error" role="alert">
            {errorMessage(packages.error)}
          </p>
        ) : (
          <PackageImport
            packages={packages.data ?? []}
            onImported={async () => {
              await Promise.all([projects.reload(), packages.reload()]);
            }}
            onOpen={onOpen}
          />
        )}
      </section>

      <section aria-labelledby="new-title">
        <h2 id="new-title">Novo projeto vazio</h2>
        <NewProject
          onCreated={async (project) => {
            await projects.reload();
            onOpen(project.id);
          }}
        />
      </section>

      <section aria-labelledby="env-title">
        <h2 id="env-title">Ambiente local</h2>
        <Environment diagnostics={diagnostics.data} error={diagnostics.error} />
      </section>
    </div>
  );
}

function ProjectList({
  state,
  onOpen,
}: {
  state: { data: ProjectSummary[] | null; error: unknown; loading: boolean; reload: () => Promise<void> };
  onOpen: (projectId: string) => void;
}) {
  if (state.loading && !state.data) {
    return (
      <p role="status" aria-busy="true">
        Carregando projetos…
      </p>
    );
  }
  if (state.error && !state.data) {
    return (
      <div className="note note--error" role="alert">
        <p>{errorMessage(state.error)}</p>
        <button type="button" className="button button--small" onClick={() => void state.reload()}>
          Tentar de novo
        </button>
      </div>
    );
  }
  const projects = state.data ?? [];
  if (projects.length === 0) {
    return (
      <div className="empty-state" role="status">
        <strong>Nenhum projeto ainda.</strong> Importe o piloto abaixo para começar a revisão.
      </div>
    );
  }
  return (
    <ul className="project-list">
      {projects.map((project) => (
        <li key={project.id} className="card project-card" data-testid="project-card">
          <div>
            <h3>{project.name}</h3>
            <p className="muted small">
              {project.language} · {project.aspect_ratio}
              {project.duration_us ? ` · ${formatSeconds(project.duration_us, 1)} s` : " · sem mídia"} · atualizado em{" "}
              {formatDateTime(project.updated_at)}
            </p>
            <p className="small">
              {project.block_count} blocos ({project.blocks_approved} aprovados) · {project.segment_count} falas (
              {project.segments_approved} aprovadas) · {project.frame_count} frames
            </p>
          </div>
          <button type="button" className="button" onClick={() => onOpen(project.id)}>
            Abrir
          </button>
        </li>
      ))}
    </ul>
  );
}

function NewProject({ onCreated }: { onCreated: (project: ProjectSummary) => Promise<void> }) {
  const [name, setName] = useState("");
  const [language, setLanguage] = useState("pt-BR");
  const [aspect, setAspect] = useState("9:16");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const project = await api.createProject({ name, language, aspect_ratio: aspect });
      setName("");
      await onCreated(project);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card new-project" onSubmit={(event) => void submit(event)}>
      <div className="field-row">
        <label className="field">
          <span>Nome</span>
          <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} />
        </label>
        <label className="field">
          <span>Idioma</span>
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="pt-BR">Português (pt-BR)</option>
            <option value="en">Inglês (en)</option>
            <option value="es">Espanhol (es)</option>
          </select>
        </label>
        <label className="field">
          <span>Proporção</span>
          <select value={aspect} onChange={(e) => setAspect(e.target.value)}>
            <option value="9:16">9:16 (vertical)</option>
            <option value="16:9">16:9 (horizontal)</option>
            <option value="1:1">1:1 (quadrado)</option>
            <option value="4:5">4:5</option>
          </select>
        </label>
      </div>
      <p className="muted small">
        Um projeto vazio recebe depois a importação de um pacote. Importar vídeo local ou URL chega na etapa 3.
      </p>
      {error && <p className="note note--error">{error}</p>}
      <button type="submit" className="button" disabled={busy || !name.trim()}>
        Criar projeto
      </button>
    </form>
  );
}

function Environment({ diagnostics, error }: { diagnostics: Diagnostics | null; error: unknown }) {
  if (error) return <p className="note note--error">{errorMessage(error)}</p>;
  if (!diagnostics) return <p role="status">Verificando ambiente…</p>;
  const ffmpeg = diagnostics.ffmpeg;
  return (
    <dl className="env card">
      <div>
        <dt>Servidor</dt>
        <dd>
          {diagnostics.host}:{diagnostics.port} {diagnostics.loopback ? "(somente este computador)" : "(acessível pela rede!)"}
        </dd>
      </div>
      <div>
        <dt>Dados</dt>
        <dd className="mono break">{diagnostics.data_dir}</dd>
      </div>
      <div>
        <dt>Revisor (aprovações)</dt>
        <dd>{diagnostics.reviewer_name}</dd>
      </div>
      <div>
        <dt>FFmpeg (só para cópia de compatibilidade)</dt>
        <dd>
          {ffmpeg.available ? (
            <>
              <span aria-hidden="true">✓ </span>disponível ({ffmpeg.version}, via {ffmpeg.origin})
            </>
          ) : (
            <>
              <span aria-hidden="true">⚠ </span>
              <strong>ferramenta indisponível</strong> — {ffmpeg.problem}
            </>
          )}
        </dd>
      </div>
      <div>
        <dt>Pastas de importação</dt>
        <dd>
          {diagnostics.import_roots.map((root) => (
            <div key={root.path} className="mono break">
              {root.path} {root.exists ? "" : "(não encontrada)"}
            </div>
          ))}
        </dd>
      </div>
      <div>
        <dt>Versões</dt>
        <dd>
          Estúdio {diagnostics.version} · Python {diagnostics.python} · SQLite {diagnostics.sqlite} · esquema{" "}
          {diagnostics.schema_version}
        </dd>
      </div>
    </dl>
  );
}
