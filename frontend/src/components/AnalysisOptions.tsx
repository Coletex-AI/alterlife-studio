// Opções da análise escolhidas pela pessoa: transcrição (perfil) e idioma da fala.
// Mostra se o TVideo está disponível e quais modelos já estão no computador (nada é baixado sozinho).
import { CircleCheck, TriangleAlert } from "lucide-react";
import { useId } from "react";
import type { LocalToolsReport, TranscriptionProfile } from "../api/types";
import { NavLink, paths } from "../navigation";
import { cx } from "./ui";

export interface AnalysisChoice {
  transcription: TranscriptionProfile;
  speechLanguage: string;
  audioTrack: number;
}

export const DEFAULT_CHOICE: AnalysisChoice = { transcription: "basic", speechLanguage: "", audioTrack: 0 };

const LANGUAGES = [
  { value: "", label: "Detectar automaticamente" },
  { value: "pt", label: "Português (pt)" },
  { value: "en", label: "Inglês (en)" },
  { value: "es", label: "Espanhol (es)" },
];

function sizeText(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  if (mb < 1) return "menos de 1 MB";
  return mb >= 1024 ? `${(mb / 1024).toFixed(1).replace(".", ",")} GB` : `${Math.round(mb)} MB`;
}

export interface ProfileStatus {
  usable: boolean;
  model: string | null;
  /** O modelo é escolhido pela configuração do próprio TVideo (a função não recebe o modelo). */
  fromTool?: boolean;
  /** Por que o perfil não pode rodar (quando o TVideo está disponível). */
  reason: string | null;
}

/** Se um perfil de transcrição pode rodar: TVideo disponível, perfil aplicável à função dele e modelo no computador. */
export function profileStatus(tools: LocalToolsReport | null, profile: "basic" | "precise"): ProfileStatus {
  if (tools === null) return { usable: true, model: null, reason: null, fromTool: false }; // ainda verificando
  const tvideo = tools.tools.find((t) => t.name === "tvideo");
  if (tvideo?.state !== "available") return { usable: false, model: null, reason: null, fromTool: false };
  const info = tvideo.profiles?.find((p) => p.profile === profile);
  if (!info) return { usable: true, model: null, reason: null, fromTool: false };
  const fromTool = info.source === "TVideo";
  if (info.usable !== undefined) return { usable: info.usable, model: info.model, reason: info.reason ?? null, fromTool };
  if (info.model === null) {
    return { usable: false, model: null, reason: "Não configurado: defina tvideo_modelo_preciso no alterlife.toml com um modelo que já esteja no computador." };
  }
  if (!info.present) {
    return { usable: false, model: info.model, reason: `O modelo “${info.model}” não está no computador, e o estúdio não baixa modelos.` };
  }
  return { usable: true, model: info.model, reason: null };
}

/** Escolha inicial coerente com as ferramentas: sem o perfil básico disponível, "Sem transcrição" (dito na tela). */
export function adjustChoice(choice: AnalysisChoice, tools: LocalToolsReport): AnalysisChoice {
  if (choice.transcription === "basic" && !profileStatus(tools, "basic").usable) return { ...choice, transcription: "none" };
  return choice;
}

interface Props {
  value: AnalysisChoice;
  onChange: (next: AnalysisChoice) => void;
  tools: LocalToolsReport | null;
  /** Projeto que já tem falas: oferece "manter as falas atuais". */
  canKeep?: boolean;
  audioTracks?: { position: number; label: string }[];
  idPrefix: string;
}

export function AnalysisOptions({ value, onChange, tools, canKeep = false, audioTracks = [], idPrefix }: Props) {
  const tvideo = tools?.tools.find((t) => t.name === "tvideo");
  const available = tvideo?.state === "available";
  const basic = profileStatus(tools, "basic");
  const precise = profileStatus(tools, "precise");
  const options: { id: TranscriptionProfile; title: string; text: string; disabled?: boolean }[] = [
    {
      id: "basic",
      title: "Transcrever — perfil básico",
      text: [
        basic.fromTool
          ? `Whisper pelo TVideo, com o modelo da configuração dele${basic.model ? ` (${basic.model})` : ""}: o estúdio não escolhe o modelo. Roda no seu computador, sem custo de API.`
          : `Whisper ${basic.model ?? "base"} pelo TVideo, a mesma linha de base do piloto. Roda no seu computador, sem custo de API.`,
        basic.reason,
      ]
        .filter(Boolean)
        .join(" "),
      disabled: !basic.usable,
    },
    {
      id: "precise",
      title: "Transcrever — perfil preciso",
      text:
        precise.reason ??
        (precise.model
          ? `Modelo “${precise.model}” pelo TVideo, já no computador. Mais lento que o básico.`
          : "Modelo maior pelo TVideo, só se já estiver no computador (defina tvideo_modelo_preciso no alterlife.toml). Mais lento."),
      disabled: !precise.usable,
    },
    ...(canKeep
      ? [{ id: "keep" as const, title: "Manter as falas atuais", text: "Não transcreve de novo: usa as falas do projeto para sugerir blocos e comparar." }]
      : []),
    { id: "none", title: "Sem transcrição", text: "Blocos e frames saem só das imagens e do áudio. As falas podem ser acrescentadas depois." },
  ];
  const models = tvideo?.models ?? [];
  const ids = useId();
  return (
    <div className="analysis-options">
      <fieldset className="fieldset">
        <legend className="fieldset__legend">Falas</legend>
        {tools === null ? (
          <p className="muted small" role="status">
            Verificando o TVideo…
          </p>
        ) : available ? (
          <p className="tool-line tool-line--ok small">
            <CircleCheck aria-hidden="true" size={14} strokeWidth={2.25} /> TVideo disponível
            {tvideo?.origin === "detectado" ? " (pasta detectada na Área de Trabalho)" : ""}
            {models.length > 0 ? ` · modelos no computador: ${models.map((m) => `${m.name} (${sizeText(m.size_bytes)})`).join(", ")}` : ""}
            {tvideo?.capabilities && tvideo.capabilities.word_timestamps === false ? " · sem tempos por palavra (a função do TVideo não oferece)" : ""}
          </p>
        ) : (
          <p className="tool-line tool-line--warn small">
            <TriangleAlert aria-hidden="true" size={14} strokeWidth={2.25} /> TVideo indisponível: {tvideo?.problem ?? "não verificado"}{" "}
            <NavLink to={paths.environment}>Ver em Ambiente</NavLink>. A análise segue sem transcrição.
          </p>
        )}
        <div className="choices choices--compact" role="radiogroup" aria-label="Transcrição">
          {options.map((option) => (
            <label key={option.id} className={cx("choice", value.transcription === option.id && "is-selected", option.disabled && "is-disabled")}>
              <input
                type="radio"
                name={`${idPrefix}-transcricao`}
                className="choice__input"
                checked={value.transcription === option.id}
                disabled={option.disabled}
                onChange={() => onChange({ ...value, transcription: option.id })}
              />
              <span className="choice__body">
                <span className="choice__title">{option.title}</span>
                <span className="choice__text">{option.text}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="field-row">
        <div className="field">
          <label htmlFor={`${ids}-idioma`}>Idioma da fala</label>
          <select
            id={`${ids}-idioma`}
            aria-describedby={`${ids}-idioma-dica`}
            value={value.speechLanguage}
            disabled={value.transcription === "none" || value.transcription === "keep"}
            onChange={(event) => onChange({ ...value, speechLanguage: event.target.value })}
          >
            {LANGUAGES.map((language) => (
              <option key={language.value} value={language.value}>
                {language.label}
              </option>
            ))}
          </select>
          <span className="field__hint" id={`${ids}-idioma-dica`}>
            É o idioma de quem fala no vídeo, não o do projeto nem o de uma tradução.
          </span>
        </div>
        {audioTracks.length > 1 && (
          <div className="field">
            <label htmlFor={`${ids}-trilha`}>Trilha de áudio</label>
            <select
              id={`${ids}-trilha`}
              aria-describedby={`${ids}-trilha-dica`}
              value={value.audioTrack}
              onChange={(event) => onChange({ ...value, audioTrack: Number(event.target.value) })}
            >
              {audioTracks.map((track) => (
                <option key={track.position} value={track.position}>
                  {track.label}
                </option>
              ))}
            </select>
            <span className="field__hint" id={`${ids}-trilha-dica`}>
              O estúdio não presume que uma trilha seja dublagem.
            </span>
          </div>
        )}
      </div>
    </div>
  );
}

export function choiceToParams(choice: AnalysisChoice) {
  return {
    transcription: choice.transcription,
    speech_language: choice.speechLanguage || null,
    audio_track: choice.audioTrack,
  };
}

export function choiceToProfile(choice: AnalysisChoice): "basico" | "preciso" | "nenhum" {
  return choice.transcription === "precise" ? "preciso" : choice.transcription === "none" || choice.transcription === "keep" ? "nenhum" : "basico";
}
