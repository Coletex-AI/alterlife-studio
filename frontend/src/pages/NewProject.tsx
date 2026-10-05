import {
  ArrowLeft,
  ArrowRight,
  BookOpenText,
  CircleCheck,
  Clapperboard,
  Copy,
  Download,
  FolderOpen,
  FileVideo,
  FolderPlus,
  Globe,
  Link2,
  Package,
  RefreshCw,
  Users,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, errorMessage } from "../api/client";
import type { ImportResult, PackageView, ProjectSummary } from "../api/types";
import { DiagnosticList } from "../components/Diagnostics";
import { Button, Callout, cx, EmptyState, Stepper } from "../components/ui";
import { paths, useNavigation } from "../navigation";
import { formatSeconds } from "../lib/time";
import { useResource } from "../lib/useResource";
import { LinkFlow, VideoFlow } from "./newProject/VideoFlows";

type Origin = { kind: "package"; packageId: string } | { kind: "empty" } | { kind: "video" } | { kind: "link" };
type Result = { kind: "import"; value: ImportResult } | { kind: "created"; project: ProjectSummary };

interface Props {
  targetProjectId?: string;
  initialPackageId?: string;
  onOpen: (projectId: string) => void;
}

function sourceLabel(url?: string | null): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    const first = parsed.pathname.split("/").filter(Boolean)[0];
    return `${parsed.hostname.replace(/^www\./, "")}${first ? `/${first}` : ""}`;
  } catch {
    return url;
  }
}

function contentChips(pkg: PackageView): string[] {
  return [
    pkg.duration_us ? `${formatSeconds(pkg.duration_us, 1)} s` : null,
    pkg.scene_count != null ? `${pkg.scene_count} blocos` : null,
    pkg.segment_count != null ? `${pkg.segment_count} falas` : null,
    pkg.frame_count != null ? `${pkg.frame_count} frames` : null,
  ].filter((chip): chip is string => chip !== null);
}

export function NewProject({ targetProjectId, initialPackageId, onOpen }: Props) {
  const packages = useResource(() => api.listPackages(), "packages");
  const target = useResource(
    () => (targetProjectId ? api.getProject(targetProjectId) : Promise.resolve(null)),
    targetProjectId ?? "sem-destino",
  );
  const { navigate } = useNavigation();
  const [step, setStep] = useState(0);
  const [origin, setOrigin] = useState<Origin | null>(
    initialPackageId ? { kind: "package", packageId: initialPackageId } : null,
  );
  const [mode, setMode] = useState<"copy" | "link">("copy");
  const [name, setName] = useState<string | null>(null);
  const [duplicate, setDuplicate] = useState(false);
  const [form, setForm] = useState({ name: "", language: "pt-BR", aspect: "9:16" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  const list = packages.data ?? [];
  const pkg = origin?.kind === "package" ? list.find((item) => item.package_id === origin.packageId) : undefined;
  const already = Boolean(pkg && pkg.imported_projects.length > 0 && !targetProjectId);
  const tools = useResource(() => api.tools(), "ferramentas");
  const steps =
    origin?.kind === "empty"
      ? ["Origem", "Dados do projeto", "Pronto"]
      : origin?.kind === "video"
        ? ["Origem", "Vídeo e análise", "Confirmar", "Acompanhar"]
        : origin?.kind === "link"
          ? ["Origem", "Link e análise", "Confirmar", "Acompanhar"]
          : ["Origem", "Como importar", "Confirmar", "Pronto"];
  const flow = origin?.kind === "video" || origin?.kind === "link";
  const lastStep = steps.length - 1;
  const projectName = (name ?? pkg?.suggested_name ?? "").trim();
  const targetName = target.data?.project.name;

  useEffect(() => {
    heading.current?.focus();
  }, [step]);

  const goBack = () => {
    setError(null);
    if (step === 0) void navigate(targetProjectId ? paths.project(targetProjectId) : paths.projects);
    else setStep(step - 1);
  };

  async function runImport() {
    if (!pkg) return;
    setBusy(true);
    setError(null);
    try {
      const value = await api.importPilot({
        package_id: pkg.package_id,
        mode,
        name: targetProjectId ? undefined : projectName || undefined,
        allow_duplicate: duplicate,
        target_project_id: targetProjectId,
      });
      setResult({ kind: "import", value });
      setStep(lastStep);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function createEmpty(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const project = await api.createProject({ name: form.name, language: form.language, aspect_ratio: form.aspect });
      setResult({ kind: "created", project });
      setStep(lastStep);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const title = targetProjectId ? `Importar pacote em “${targetName ?? "projeto"}”` : "Novo projeto";

  return (
    <div className="page page--narrow">
      <header className="page-header">
        <div>
          <h1>{title}</h1>
          <p className="page-header__lead">
            {targetProjectId
              ? "O projeto está vazio. Escolha o pacote que vai preencher este projeto."
              : "Siga as etapas: escolha a origem (pacote, vídeo do computador, link público ou projeto vazio) e confirme."}
          </p>
        </div>
      </header>

      <Stepper steps={steps} current={result ? steps.length : flow && step === steps.length - 1 ? steps.length : step} />

      <div className="wizard card">
        {step === 0 && (
          <section aria-labelledby="wizard-step">
            <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
              De onde vem o projeto?
            </h2>
            {packages.loading && !packages.data ? (
              <p role="status">Procurando pacotes nas pastas configuradas…</p>
            ) : packages.error ? (
              <Callout tone="error" title="Não foi possível listar os pacotes." role="alert">
                <p>{errorMessage(packages.error)}</p>
                <Button size="sm" icon={RefreshCw} onClick={() => void packages.reload()}>
                  Tentar de novo
                </Button>
              </Callout>
            ) : (
              <div className="choices" role="radiogroup" aria-label="Origem do projeto">
                {list.length === 0 && (
                  <EmptyState icon={Package} title="Nenhum pacote encontrado">
                    O estúdio procura pacotes nas pastas configuradas (padrão: <code>pacote/piloto</code>). Veja e ajuste
                    em <a href={paths.environment}>Ambiente</a>.
                  </EmptyState>
                )}
                {list.map((item) => {
                  const selected = origin?.kind === "package" && origin.packageId === item.package_id;
                  const source = sourceLabel(item.source_url);
                  return (
                    <label key={item.package_id} className={cx("choice", selected && "is-selected", !item.readable && "is-disabled")} data-testid="package-card">
                      <input
                        type="radio"
                        name="origem"
                        className="choice__input"
                        checked={selected}
                        disabled={!item.readable}
                        onChange={() => {
                          setOrigin({ kind: "package", packageId: item.package_id });
                          setDuplicate(false);
                          setName(null);
                        }}
                      />
                      <span className="choice__icon" aria-hidden="true">
                        <Package size={20} strokeWidth={1.75} />
                      </span>
                      <span className="choice__body">
                        <span className="choice__title">Pacote “{item.name}”</span>
                        {item.readable ? (
                          <>
                            <span className="chips">
                              {contentChips(item).map((chip) => (
                                <span key={chip} className="chip">
                                  {chip}
                                </span>
                              ))}
                              {source && <span className="chip chip--quiet">{source}</span>}
                            </span>
                            <span className="choice__path mono">{item.display_path}</span>
                            {item.imported_projects.length > 0 && (
                              <span className="choice__note">
                                <CircleCheck aria-hidden="true" size={14} strokeWidth={2} /> Já importado como “
                                {item.imported_projects[0]?.name}”
                              </span>
                            )}
                          </>
                        ) : (
                          <span className="choice__text">Pacote ilegível: {item.problem}</span>
                        )}
                      </span>
                    </label>
                  );
                })}
                {!targetProjectId && (
                  <>
                    <label className={cx("choice", origin?.kind === "video" && "is-selected")}>
                      <input
                        type="radio"
                        name="origem"
                        className="choice__input"
                        checked={origin?.kind === "video"}
                        onChange={() => setOrigin({ kind: "video" })}
                      />
                      <span className="choice__icon" aria-hidden="true">
                        <FileVideo size={20} strokeWidth={1.75} />
                      </span>
                      <span className="choice__body">
                        <span className="choice__title">Vídeo do computador</span>
                        <span className="choice__text">
                          Envie um arquivo (MP4, MOV, MKV, WebM…). O original é guardado como está; a análise sugere blocos,
                          falas e frames para você revisar.
                        </span>
                      </span>
                    </label>
                    <label className={cx("choice", origin?.kind === "link" && "is-selected")}>
                      <input
                        type="radio"
                        name="origem"
                        className="choice__input"
                        checked={origin?.kind === "link"}
                        onChange={() => setOrigin({ kind: "link" })}
                      />
                      <span className="choice__icon" aria-hidden="true">
                        <Globe size={20} strokeWidth={1.75} />
                      </span>
                      <span className="choice__body">
                        <span className="choice__title">Link público</span>
                        <span className="choice__text">
                          Cole o link de um vídeo público. O estúdio baixa pelo vTower do seu computador, sem login nem cookies,
                          e analisa.
                        </span>
                      </span>
                    </label>
                  </>
                )}
                {!targetProjectId && (
                  <label className={cx("choice", origin?.kind === "empty" && "is-selected")}>
                    <input
                      type="radio"
                      name="origem"
                      className="choice__input"
                      checked={origin?.kind === "empty"}
                      onChange={() => setOrigin({ kind: "empty" })}
                    />
                    <span className="choice__icon" aria-hidden="true">
                      <FolderPlus size={20} strokeWidth={1.75} />
                    </span>
                    <span className="choice__body">
                      <span className="choice__title">Projeto vazio</span>
                      <span className="choice__text">
                        Defina agora nome, idioma e proporção; traga um pacote depois. A Biblioteca já pode ser cadastrada.
                      </span>
                    </span>
                  </label>
                )}
              </div>
            )}
            <div className="wizard__footer">
              <Button icon={ArrowLeft} onClick={goBack}>
                Cancelar
              </Button>
              <Button
                variant="primary"
                trailingIcon={ArrowRight}
                disabled={!origin || (origin.kind === "package" && !pkg)}
                onClick={() => setStep(1)}
              >
                Continuar
              </Button>
            </div>
          </section>
        )}

        {step > 0 && origin?.kind === "video" && (
          <VideoFlow step={step} setStep={setStep} goBack={goBack} heading={heading} tools={tools.data} onOpen={onOpen} />
        )}
        {step > 0 && origin?.kind === "link" && (
          <LinkFlow step={step} setStep={setStep} goBack={goBack} heading={heading} tools={tools.data} onOpen={onOpen} />
        )}

        {step === 1 && origin?.kind === "package" && pkg && (
          <section aria-labelledby="wizard-step">
            <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
              Como trazer os arquivos?
            </h2>
            {already && (
              <Callout tone="warning" title={`Este pacote já foi importado como “${pkg.imported_projects[0]?.name}”.`}>
                <p>Importar de novo não duplica nada, a menos que você peça uma cópia independente.</p>
                <div className="callout__actions">
                  <Button size="sm" icon={FolderOpen} onClick={() => pkg.imported_projects[0] && onOpen(pkg.imported_projects[0].id)}>
                    Abrir o projeto existente
                  </Button>
                </div>
                <label className="checkbox">
                  <input type="checkbox" checked={duplicate} onChange={(event) => setDuplicate(event.target.checked)} />
                  Criar outro projeto independente mesmo assim
                </label>
              </Callout>
            )}
            <div className="choices choices--two" role="radiogroup" aria-label="Modo de importação">
              <label className={cx("choice", mode === "copy" && "is-selected")}>
                <input type="radio" name="modo" className="choice__input" checked={mode === "copy"} onChange={() => setMode("copy")} />
                <span className="choice__icon" aria-hidden="true">
                  <Copy size={20} strokeWidth={1.75} />
                </span>
                <span className="choice__body">
                  <span className="choice__title">
                    Copiar para o estúdio <span className="tag">Recomendado</span>
                  </span>
                  <span className="choice__text">
                    Vídeo, frames e JSON vão para a pasta de dados do estúdio. O pacote original não é tocado e o
                    projeto continua funcionando se a pasta mudar de lugar.
                  </span>
                </span>
              </label>
              <label className={cx("choice", mode === "link" && "is-selected")}>
                <input type="radio" name="modo" className="choice__input" checked={mode === "link"} onChange={() => setMode("link")} />
                <span className="choice__icon" aria-hidden="true">
                  <Link2 size={20} strokeWidth={1.75} />
                </span>
                <span className="choice__body">
                  <span className="choice__title">Vincular (somente leitura)</span>
                  <span className="choice__text">
                    O estúdio lê os arquivos onde estão, sem copiar. Se a pasta do pacote mudar de lugar, vídeo e
                    frames aparecem como ausentes.
                  </span>
                </span>
              </label>
            </div>
            {!targetProjectId && (
              <label className="field">
                <span>Nome do projeto</span>
                <input value={name ?? pkg.suggested_name} onChange={(event) => setName(event.target.value)} maxLength={120} />
              </label>
            )}
            <div className="wizard__footer">
              <Button icon={ArrowLeft} onClick={goBack}>
                Voltar
              </Button>
              <Button
                variant="primary"
                trailingIcon={ArrowRight}
                disabled={(already && !duplicate) || (!targetProjectId && !projectName)}
                onClick={() => setStep(2)}
              >
                Continuar
              </Button>
            </div>
          </section>
        )}

        {step === 2 && origin?.kind === "package" && pkg && (
          <section aria-labelledby="wizard-step">
            <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
              Confirme a importação
            </h2>
            <dl className="summary">
              <div>
                <dt>Pacote</dt>
                <dd>
                  “{pkg.name}” <span className="mono muted small break">{pkg.display_path}</span>
                </dd>
              </div>
              {pkg.source_url && (
                <div>
                  <dt>Vídeo de origem</dt>
                  <dd className="break">{pkg.source_url}</dd>
                </div>
              )}
              <div>
                <dt>Conteúdo</dt>
                <dd>{contentChips(pkg).join(" · ")}</dd>
              </div>
              <div>
                <dt>Modo</dt>
                <dd>{mode === "copy" ? "Copiar para o estúdio" : "Vincular (somente leitura)"}</dd>
              </div>
              <div>
                <dt>{targetProjectId ? "Projeto de destino" : "Nome do projeto"}</dt>
                <dd>{targetProjectId ? targetName : projectName}</dd>
              </div>
            </dl>
            <ul className="checklist">
              <li>
                <CircleCheck aria-hidden="true" size={16} strokeWidth={2} /> O pacote original não é alterado.
              </li>
              <li>
                <CircleCheck aria-hidden="true" size={16} strokeWidth={2} /> Nada é aprovado automaticamente: blocos e
                falas entram como “Precisa revisar”.
              </li>
              <li>
                <CircleCheck aria-hidden="true" size={16} strokeWidth={2} /> As etiquetas de incerteza são preservadas:
                blocos aproximados, falas automáticas, frames observados.
              </li>
              <li>
                <CircleCheck aria-hidden="true" size={16} strokeWidth={2} /> Importar de novo não duplica o projeto.
              </li>
            </ul>
            {error && (
              <Callout tone="error" title="A importação não foi feita." role="alert">
                <p>{error}</p>
              </Callout>
            )}
            <div className="wizard__footer">
              <Button icon={ArrowLeft} onClick={goBack} disabled={busy}>
                Voltar
              </Button>
              <Button variant="primary" icon={Download} onClick={() => void runImport()} disabled={busy}>
                {busy ? "Importando…" : "Importar"}
              </Button>
            </div>
          </section>
        )}

        {step === 1 && origin?.kind === "empty" && (
          <form aria-labelledby="wizard-step" onSubmit={(event) => void createEmpty(event)}>
            <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
              Dados do projeto
            </h2>
            <label className="field">
              <span>Nome</span>
              <input
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                required
                maxLength={120}
                autoComplete="off"
              />
            </label>
            <div className="field-row">
              <label className="field">
                <span>Idioma das falas</span>
                <select value={form.language} onChange={(event) => setForm({ ...form, language: event.target.value })}>
                  <option value="pt-BR">Português (pt-BR)</option>
                  <option value="en">Inglês (en)</option>
                  <option value="es">Espanhol (es)</option>
                </select>
              </label>
              <label className="field">
                <span>Proporção</span>
                <select value={form.aspect} onChange={(event) => setForm({ ...form, aspect: event.target.value })}>
                  <option value="9:16">9:16 (vertical)</option>
                  <option value="16:9">16:9 (horizontal)</option>
                  <option value="1:1">1:1 (quadrado)</option>
                  <option value="4:5">4:5</option>
                </select>
              </label>
            </div>
            {error && (
              <Callout tone="error" title="O projeto não foi criado." role="alert">
                <p>{error}</p>
              </Callout>
            )}
            <div className="wizard__footer">
              <Button icon={ArrowLeft} onClick={goBack} disabled={busy}>
                Voltar
              </Button>
              <Button type="submit" variant="primary" icon={FolderPlus} disabled={busy || !form.name.trim()}>
                {busy ? "Criando…" : "Criar projeto"}
              </Button>
            </div>
          </form>
        )}

        {step === lastStep && result && (
          <section aria-labelledby="wizard-step" className="wizard__done">
            {result.kind === "import" ? (
              <>
                <span className="wizard__done-icon" aria-hidden="true">
                  <CircleCheck size={32} strokeWidth={1.75} />
                </span>
                <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
                  {result.value.created ? "Projeto pronto para revisão" : "Nada foi duplicado"}
                </h2>
                <p className="muted">
                  {result.value.created
                    ? "A importação terminou. Confira o diagnóstico abaixo e abra o estúdio para começar."
                    : "Este pacote já tinha sido importado; o projeto existente continua igual."}
                </p>
                <DiagnosticList diagnostics={result.value.diagnostics} />
                <div className="wizard__footer wizard__footer--center">
                  <Button onClick={() => void navigate(paths.projects)}>Ver projetos</Button>
                  <Button variant="primary" icon={Clapperboard} onClick={() => onOpen(result.value.project_id)}>
                    Abrir estúdio
                  </Button>
                </div>
              </>
            ) : (
              <>
                <span className="wizard__done-icon" aria-hidden="true">
                  <CircleCheck size={32} strokeWidth={1.75} />
                </span>
                <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
                  Projeto “{result.project.name}” criado
                </h2>
                <p className="muted">
                  Ele ainda está vazio. Para uma obra autoral (sem vídeo de origem), cadastre o elenco na Biblioteca e escreva o roteiro autoral; para
                  partir de um vídeo, importe um pacote.
                </p>
                <div className="wizard__footer wizard__footer--center">
                  <Button icon={Users} onClick={() => void navigate(paths.library(result.project.id))}>
                    Cadastrar a Biblioteca
                  </Button>
                  <Button variant="primary" icon={BookOpenText} onClick={() => void navigate(paths.script(result.project.id))}>
                    Começar o roteiro autoral
                  </Button>
                  <Button icon={Download} onClick={() => void navigate(paths.newProject({ targetProjectId: result.project.id }))}>
                    Importar um pacote agora
                  </Button>
                </div>
              </>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
