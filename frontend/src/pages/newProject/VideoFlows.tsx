// Assistente de novo projeto — vídeo do computador e link público (etapa 3).
// O vídeo vai pelo navegador (nunca um caminho de arquivo); o link é baixado pelo vTower do computador.
import { ArrowLeft, ArrowRight, CircleCheck, CloudDownload, FileVideo, FolderOpen, TriangleAlert, Upload, X } from "lucide-react";
import { useEffect, useId, useRef, useState, type RefObject } from "react";
import { api, errorMessage } from "../../api/client";
import type { JobView, LocalToolsReport, VideoImportView } from "../../api/types";
import { AnalysisOptions, DEFAULT_CHOICE, choiceToParams, choiceToProfile, type AnalysisChoice } from "../../components/AnalysisOptions";
import { DiagnosticList } from "../../components/Diagnostics";
import { JobProgress } from "../../components/JobProgress";
import { Button, Callout } from "../../components/ui";
import { NavLink, paths } from "../../navigation";

interface FlowProps {
  step: number;
  setStep: (step: number) => void;
  goBack: () => void;
  heading: RefObject<HTMLHeadingElement | null>;
  tools: LocalToolsReport | null;
  onOpen: (projectId: string) => void;
}

function sizeText(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  return mb >= 1024 ? `${(mb / 1024).toFixed(2).replace(".", ",")} GB` : `${mb.toFixed(1).replace(".", ",")} MB`;
}

function useChoice(tools: LocalToolsReport | null): [AnalysisChoice, (next: AnalysisChoice) => void] {
  const [choice, setChoice] = useState<AnalysisChoice>(DEFAULT_CHOICE);
  const adjusted = useRef(false);
  useEffect(() => {
    // Sem TVideo, a opção padrão passa a "Sem transcrição" (dita na tela), em vez de uma opção desabilitada marcada.
    if (!tools || adjusted.current) return;
    adjusted.current = true;
    const tvideo = tools.tools.find((t) => t.name === "tvideo");
    if (tvideo?.state !== "available") setChoice((current) => ({ ...current, transcription: "none" }));
  }, [tools]);
  return [choice, setChoice];
}

function Checklist({ items }: { items: string[] }) {
  return (
    <ul className="checklist">
      {items.map((item) => (
        <li key={item}>
          <CircleCheck aria-hidden="true" size={16} strokeWidth={2} /> {item}
        </li>
      ))}
    </ul>
  );
}

function transcriptionText(choice: AnalysisChoice): string {
  return choice.transcription === "none"
    ? "Sem transcrição: blocos e frames saem só das imagens e do áudio."
    : `Transcrição pelo TVideo no seu computador (${choice.transcription === "precise" ? "perfil preciso" : "perfil básico, Whisper base"}${choice.speechLanguage ? `, idioma ${choice.speechLanguage}` : ", idioma detectado"}); nenhum serviço pago.`;
}

// ------------------------------------------------------------------ vídeo do computador

export function VideoFlow({ step, setStep, goBack, heading, tools, onOpen }: FlowProps) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [choice, setChoice] = useChoice(tools);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VideoImportView | null>(null);
  const abort = useRef<AbortController | null>(null);
  const ids = useId();

  async function send(allowDuplicate = false) {
    if (!file) return;
    setError(null);
    setProgress(0);
    abort.current = new AbortController();
    try {
      const value = await api.uploadVideo(
        file,
        { name: name.trim() || undefined, profile: choiceToProfile(choice), speechLanguage: choice.speechLanguage || null, allowDuplicate },
        setProgress,
        abort.current.signal,
      );
      setResult(value);
      setStep(3);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setProgress(null);
      abort.current = null;
    }
  }

  if (step === 1) {
    return (
      <section aria-labelledby="wizard-step">
        <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
          Vídeo e análise
        </h2>
        <div className="field">
          <label htmlFor={`${ids}-arquivo`}>Arquivo de vídeo</label>
          <input
            id={`${ids}-arquivo`}
            type="file"
            accept="video/*,.mp4,.m4v,.mov,.mkv,.webm,.avi"
            data-testid="video-file"
            aria-describedby={`${ids}-arquivo-dica`}
            onChange={(event) => {
              const chosen = event.target.files?.[0] ?? null;
              setFile(chosen);
              if (chosen && !name) setName(chosen.name.replace(/\.[^.]+$/, ""));
            }}
          />
          <span className="field__hint" id={`${ids}-arquivo-dica`}>
            {file ? (
              <>
                <FileVideo aria-hidden="true" size={14} strokeWidth={2} /> {file.name} · {sizeText(file.size)}
              </>
            ) : (
              "MP4, MOV, MKV, WebM… O arquivo é copiado para o estúdio; o original no seu computador não muda."
            )}
          </span>
        </div>
        <label className="field">
          <span>Nome do projeto</span>
          <input value={name} onChange={(event) => setName(event.target.value)} maxLength={120} placeholder="O nome do arquivo, se ficar vazio" />
        </label>
        <AnalysisOptions value={choice} onChange={setChoice} tools={tools} idPrefix="video" />
        <div className="wizard__footer">
          <Button icon={ArrowLeft} onClick={goBack}>
            Voltar
          </Button>
          <Button variant="primary" trailingIcon={ArrowRight} disabled={!file} onClick={() => setStep(2)}>
            Continuar
          </Button>
        </div>
      </section>
    );
  }

  if (step === 2 && file) {
    const sending = progress !== null;
    const percent = Math.round((progress ?? 0) * 100);
    return (
      <section aria-labelledby="wizard-step">
        <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
          Confirme o envio
        </h2>
        <dl className="summary">
          <div>
            <dt>Arquivo</dt>
            <dd className="break">
              {file.name} · {sizeText(file.size)}
            </dd>
          </div>
          <div>
            <dt>Nome do projeto</dt>
            <dd>{name.trim() || file.name.replace(/\.[^.]+$/, "")}</dd>
          </div>
          <div>
            <dt>Falas</dt>
            <dd>{transcriptionText(choice)}</dd>
          </div>
        </dl>
        <Checklist
          items={[
            "O vídeo original é guardado sem alteração; a análise trabalha sobre ele.",
            "Nada é aprovado: blocos, falas e frames entram como “Precisa revisar”.",
            "A análise roda em segundo plano: você pode sair desta tela e acompanhar em Projetos.",
            "O mesmo vídeo não vira um segundo projeto sem você pedir.",
          ]}
        />
        {sending && (
          <div className="job__bar" role="progressbar" aria-label="Envio do vídeo" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}>
            <span className="job__fill" style={{ width: `${percent}%` }} />
          </div>
        )}
        {error && (
          <Callout tone="error" title="O vídeo não foi enviado." role="alert">
            <p>{error}</p>
          </Callout>
        )}
        <div className="wizard__footer">
          {sending ? (
            <Button icon={X} onClick={() => abort.current?.abort()}>
              Cancelar envio
            </Button>
          ) : (
            <Button icon={ArrowLeft} onClick={goBack}>
              Voltar
            </Button>
          )}
          <Button variant="primary" icon={Upload} disabled={sending} onClick={() => void send()}>
            {sending ? `Enviando… ${percent}%` : "Enviar e analisar"}
          </Button>
        </div>
      </section>
    );
  }

  if (step === 3 && result) {
    return (
      <section aria-labelledby="wizard-step" className="wizard__done">
        <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
          {result.created ? "Vídeo recebido: análise em andamento" : "Este vídeo já estava num projeto"}
        </h2>
        <DiagnosticList diagnostics={result.diagnostics} />
        {result.job ? (
          <JobProgress jobId={result.job.id} initial={result.job} onOpenProject={onOpen} />
        ) : (
          <div className="wizard__footer wizard__footer--center">
            <Button icon={FolderOpen} variant="primary" onClick={() => onOpen(result.project_id)}>
              Abrir o projeto existente
            </Button>
            <Button onClick={() => void send(true)}>Criar outro projeto mesmo assim</Button>
          </div>
        )}
        {error && (
          <Callout tone="error" role="alert">
            <p>{error}</p>
          </Callout>
        )}
      </section>
    );
  }
  return null;
}

// ------------------------------------------------------------------ link público

export function LinkFlow({ step, setStep, goBack, heading, tools, onOpen }: FlowProps) {
  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  const [choice, setChoice] = useChoice(tools);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<JobView | null>(null);
  const vtower = tools?.tools.find((t) => t.name === "vtower");
  const ready = vtower?.state === "available";
  const looksLikeUrl = /^https?:\/\/\S+\.\S+/i.test(url.trim());
  const ids = useId();

  async function start() {
    setBusy(true);
    setError(null);
    try {
      const value = await api.importUrl({ url: url.trim(), name: name.trim() || undefined, analysis: choiceToParams(choice) });
      setJob(value);
      setStep(3);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  if (step === 1) {
    return (
      <section aria-labelledby="wizard-step">
        <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
          Link e análise
        </h2>
        {tools === null ? (
          <p className="muted small" role="status">
            Verificando o vTower…
          </p>
        ) : ready ? (
          <p className="tool-line tool-line--ok small">
            <CircleCheck aria-hidden="true" size={14} strokeWidth={2.25} /> vTower disponível
            {vtower?.origin === "detectado" ? " (pasta detectada na Área de Trabalho)" : ""}
            {vtower?.versions["yt-dlp"] ? ` · yt-dlp ${vtower.versions["yt-dlp"]}` : ""}
          </p>
        ) : (
          <Callout tone="warning" title="O vTower não está disponível, então links não podem ser baixados agora.">
            <p>{vtower?.problem}</p>
            {vtower?.next_action && <p className="small">{vtower.next_action}</p>}
            <p className="small">
              Veja os detalhes em <NavLink to={paths.environment}>Ambiente</NavLink>, ou baixe o vídeo por conta própria e use
              “Vídeo do computador”.
            </p>
          </Callout>
        )}
        <div className="field">
          <label htmlFor={`${ids}-link`}>Link do vídeo</label>
          <input
            id={`${ids}-link`}
            type="url"
            inputMode="url"
            value={url}
            placeholder="https://…"
            onChange={(event) => setUrl(event.target.value)}
            maxLength={2000}
            autoComplete="off"
            spellCheck={false}
            aria-describedby={`${ids}-link-dica`}
          />
          <span className="field__hint" id={`${ids}-link-dica`}>
            Só links públicos. O estúdio não usa login nem cookies e não contorna restrições.
          </span>
        </div>
        <label className="field">
          <span>Nome do projeto (opcional)</span>
          <input value={name} onChange={(event) => setName(event.target.value)} maxLength={120} placeholder="O título do vídeo, se ficar vazio" />
        </label>
        <AnalysisOptions value={choice} onChange={setChoice} tools={tools} idPrefix="link" />
        <div className="wizard__footer">
          <Button icon={ArrowLeft} onClick={goBack}>
            Voltar
          </Button>
          <Button variant="primary" trailingIcon={ArrowRight} disabled={!ready || !looksLikeUrl} onClick={() => setStep(2)}>
            Continuar
          </Button>
        </div>
      </section>
    );
  }

  if (step === 2) {
    return (
      <section aria-labelledby="wizard-step">
        <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
          Confirme o download
        </h2>
        <dl className="summary">
          <div>
            <dt>Link</dt>
            <dd className="break">{url.trim()}</dd>
          </div>
          <div>
            <dt>Nome do projeto</dt>
            <dd>{name.trim() || "o título do vídeo"}</dd>
          </div>
          <div>
            <dt>Falas</dt>
            <dd>{transcriptionText(choice)}</dd>
          </div>
        </dl>
        <Checklist
          items={[
            "O vTower baixa o vídeo pela internet, no seu computador. Se a plataforma pedir login ou cookies, o estúdio para e explica; não contorna.",
            "Se o estúdio for fechado durante o download, ele não baixa de novo sozinho: você decide retomar.",
            "O vídeo baixado é guardado sem alteração; nada é aprovado automaticamente.",
          ]}
        />
        {error && (
          <Callout tone="error" title="O download não começou." role="alert">
            <p>{error}</p>
          </Callout>
        )}
        <div className="wizard__footer">
          <Button icon={ArrowLeft} onClick={goBack} disabled={busy}>
            Voltar
          </Button>
          <Button variant="primary" icon={CloudDownload} disabled={busy} onClick={() => void start()}>
            {busy ? "Começando…" : "Baixar e analisar"}
          </Button>
        </div>
      </section>
    );
  }

  if (step === 3 && job) {
    return (
      <section aria-labelledby="wizard-step" className="wizard__done">
        <h2 id="wizard-step" ref={heading} tabIndex={-1} className="wizard__title">
          Baixando e analisando
        </h2>
        <p className="muted">
          Pode sair desta tela: a tarefa continua e aparece em <NavLink to={paths.projects}>Projetos</NavLink>.
        </p>
        <JobProgress jobId={job.id} initial={job} onOpenProject={onOpen} />
        {job.status === "succeeded" && !job.outputs.project_id && (
          <p className="tool-line tool-line--warn small">
            <TriangleAlert aria-hidden="true" size={14} strokeWidth={2.25} /> A tarefa terminou sem projeto.
          </p>
        )}
      </section>
    );
  }
  return null;
}
