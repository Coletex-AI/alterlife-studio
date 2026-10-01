import { useState } from "react";
import { api, errorMessage } from "../api/client";
import type { Diagnostic, ImportResult, PackageView } from "../api/types";
import { DIAGNOSTIC_LEVELS } from "../lib/labels";
import { formatSeconds } from "../lib/time";

export function DiagnosticList({ diagnostics }: { diagnostics: Diagnostic[] }) {
  if (diagnostics.length === 0) return null;
  return (
    <ul className="diagnostics">
      {diagnostics.map((item, index) => (
        <li key={`${item.code}-${index}`} className={`diagnostics__item diagnostics__item--${item.level}`}>
          <span aria-hidden="true">{DIAGNOSTIC_LEVELS[item.level].icon} </span>
          <strong>{DIAGNOSTIC_LEVELS[item.level].label}:</strong> {item.message}
        </li>
      ))}
    </ul>
  );
}

interface Props {
  packages: PackageView[];
  targetProjectId?: string;
  onImported: (result: ImportResult) => void | Promise<void>;
  onOpen: (projectId: string) => void;
}

/** Pacotes descobertos pelo servidor nas pastas configuradas; o navegador só escolhe pelo ID. */
export function PackageImport({ packages, targetProjectId, onImported, onOpen }: Props) {
  const [mode, setMode] = useState<"copy" | "link">("copy");
  const [names, setNames] = useState<Record<string, string>>({});
  const [duplicate, setDuplicate] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, ImportResult>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function run(pkg: PackageView) {
    setBusy(pkg.package_id);
    setErrors((current) => ({ ...current, [pkg.package_id]: "" }));
    try {
      const result = await api.importPilot({
        package_id: pkg.package_id,
        mode,
        name: targetProjectId ? undefined : names[pkg.package_id]?.trim() || undefined,
        allow_duplicate: duplicate[pkg.package_id] ?? false,
        target_project_id: targetProjectId,
      });
      setResults((current) => ({ ...current, [pkg.package_id]: result }));
      await onImported(result);
    } catch (failure) {
      setErrors((current) => ({ ...current, [pkg.package_id]: errorMessage(failure) }));
    } finally {
      setBusy(null);
    }
  }

  if (packages.length === 0) {
    return (
      <p className="note note--warning">
        Nenhum pacote encontrado nas pastas de importação configuradas. Ajuste <code>[importacao] raizes</code> em{" "}
        <code>alterlife.toml</code> (veja <code>alterlife.example.toml</code>).
      </p>
    );
  }

  return (
    <div className="packages">
      <fieldset className="mode-choice">
        <legend>Como importar</legend>
        <label>
          <input type="radio" name="import-mode" value="copy" checked={mode === "copy"} onChange={() => setMode("copy")} />{" "}
          <strong>Copiar para o estúdio</strong> (recomendado): vídeo, frames e JSON vão para a pasta de dados; o pacote
          original não é tocado.
        </label>
        <label>
          <input type="radio" name="import-mode" value="link" checked={mode === "link"} onChange={() => setMode("link")} />{" "}
          <strong>Vincular somente leitura</strong>: o estúdio lê os arquivos no lugar; se o pacote mudar de pasta, a mídia
          aparecerá como ausente.
        </label>
      </fieldset>

      {packages.map((pkg) => {
        const result = results[pkg.package_id];
        const already = pkg.imported_projects.length > 0;
        return (
          <article key={pkg.package_id} className="card package" data-testid="package-card">
            <header>
              <h3>{pkg.name}</h3>
              <p className="muted small mono break">{pkg.display_path}</p>
            </header>
            {pkg.readable ? (
              <p>
                {pkg.duration_us ? `${formatSeconds(pkg.duration_us, 1)} s · ` : ""}
                {pkg.scene_count ?? "?"} blocos · {pkg.segment_count ?? "?"} falas · {pkg.frame_count ?? "?"} frames
                {pkg.source_url ? (
                  <>
                    {" "}
                    · origem: <span className="break">{pkg.source_url}</span>
                  </>
                ) : null}
              </p>
            ) : (
              <p className="note note--error">Pacote ilegível: {pkg.problem}</p>
            )}
            {already && (
              <div className="note note--info">
                Já importado como{" "}
                {pkg.imported_projects.map((project, index) => (
                  <span key={project.id}>
                    {index > 0 ? ", " : ""}
                    <button type="button" className="link-button" onClick={() => onOpen(project.id)}>
                      {project.name}
                    </button>
                  </span>
                ))}
                . Importar de novo não duplica nada, a menos que você marque a opção abaixo.
              </div>
            )}
            {!targetProjectId && (
              <label className="field">
                <span>Nome do projeto</span>
                <input
                  value={names[pkg.package_id] ?? ""}
                  placeholder={pkg.suggested_name}
                  onChange={(event) => setNames((current) => ({ ...current, [pkg.package_id]: event.target.value }))}
                  maxLength={120}
                />
              </label>
            )}
            {already && (
              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={duplicate[pkg.package_id] ?? false}
                  onChange={(event) => setDuplicate((current) => ({ ...current, [pkg.package_id]: event.target.checked }))}
                />{" "}
                Criar outro projeto mesmo assim (cópia independente)
              </label>
            )}
            <div className="button-row">
              <button
                type="button"
                className="button"
                disabled={!pkg.readable || busy !== null}
                onClick={() => void run(pkg)}
              >
                {busy === pkg.package_id ? "Importando…" : targetProjectId ? "Importar neste projeto" : "Importar pacote"}
              </button>
            </div>
            {errors[pkg.package_id] && (
              <p className="note note--error" role="alert">
                {errors[pkg.package_id]}
              </p>
            )}
            {result && (
              <div className="import-result" role="status">
                <p>
                  <strong>{result.created ? "Importação concluída." : "Nada foi duplicado."}</strong>
                </p>
                <DiagnosticList diagnostics={result.diagnostics} />
                {!targetProjectId && (
                  <button type="button" className="button" onClick={() => onOpen(result.project_id)}>
                    Abrir projeto
                  </button>
                )}
              </div>
            )}
          </article>
        );
      })}
    </div>
  );
}
