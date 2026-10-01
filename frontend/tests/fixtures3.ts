// Dados de exemplo da etapa 3 (tarefas, ferramentas e análise), no formato da API.
import type { AnalysisRunSummary, AnalysisRunView, JobView, LocalToolsReport, ToolReport } from "../src/api/types";

export const PROJECT = "11111111-1111-4111-8111-111111111111";
export const RUN = "22222222-2222-4222-8222-222222222222";

export function job(extra: Partial<JobView> = {}): JobView {
  return {
    id: "33333333-3333-4333-8333-333333333333",
    kind: "analyze",
    project_id: PROJECT,
    idempotency_key: "k",
    input_revision: 1,
    params: { analysis: { transcription: "basic" } },
    status: "running",
    attempt: 1,
    progress: 0.4,
    step: "scan",
    step_label: "Ler as imagens (mudanças, exposição, nitidez)",
    message: null,
    lease_until: null,
    cancel_requested: false,
    needs_confirmation: false,
    outputs: {},
    error_code: null,
    error_detail: null,
    created_at: "2026-10-01T12:00:00.000Z",
    started_at: "2026-10-01T12:00:01.000Z",
    finished_at: null,
    updated_at: "2026-10-01T12:00:02.000Z",
    steps: [
      { step: "prepare", position: 0, label: "Preparar a mídia", status: "done", message: null, attempt: 1, network: false, output: {}, started_at: "", finished_at: "", duration_ms: 1200 },
      { step: "audio", position: 1, label: "Medir o áudio", status: "done", message: null, attempt: 1, network: false, output: {}, started_at: "", finished_at: "", duration_ms: 300 },
      { step: "transcribe", position: 2, label: "Transcrever as falas (TVideo)", status: "unavailable", message: "TVideo (transcrever) não está configurado.", attempt: 1, network: false, output: {}, started_at: "", finished_at: "", duration_ms: 5 },
      { step: "scan", position: 3, label: "Ler as imagens", status: "running", message: null, attempt: 1, network: false, output: {}, started_at: "", finished_at: null, duration_ms: null },
    ],
    ...extra,
  };
}

export function tool(name: "vtower" | "tvideo", extra: Partial<ToolReport> = {}): ToolReport {
  return {
    name,
    label: name === "vtower" ? "vTower (baixar link)" : "TVideo (transcrever)",
    state: "available",
    origin: "configurado",
    folder: name === "vtower" ? "C:\\Users\\Coletex\\Desktop\\vtower" : "C:\\Users\\Coletex\\Desktop\\Tvideo",
    python: "C:\\x\\.venv\\Scripts\\python.exe",
    python_version: "3.11.9",
    module: name === "vtower" ? "vtower.downloader" : "app.transcricao",
    function: name === "vtower" ? "baixar" : "transcribe_audio",
    signature: name === "vtower" ? "(url, destino)" : "(audio_path, model='base')",
    parameters: [],
    versions: name === "vtower" ? { "yt-dlp": "2026.8.19" } : { "openai-whisper": "20250625" },
    models: name === "tvideo" ? [{ name: "base", file: "base.pt", folder: "C:\\cache", size_bytes: 145_000_000 }] : [],
    gpu: name === "tvideo" ? "GPU com CUDA: NVIDIA" : null,
    problem: null,
    next_action: null,
    elapsed_ms: 900,
    ...extra,
  };
}

export function tools(vtower: Partial<ToolReport> = {}, tvideo: Partial<ToolReport> = {}): LocalToolsReport {
  return { tools: [tool("vtower", vtower), tool("tvideo", tvideo)], checked_at: 0 };
}

/** Contratos reais relatados na revisão Windows de 7509e66. */
export const REAL_VTOWER: Partial<ToolReport> = {
  signature: "(url: 'str', destino: 'Path', formato: 'str' = 'bv*+ba/b', *, cookiefile: 'Path | None' = None, referer: 'str | None' = None, on_progress=None, ydl_factory=None)",
  capabilities: { destination: "arquivo", destination_parameter: "destino", destination_type: "Path", cookies_parameter: "cookiefile", cookies_controllable: true },
};

export const REAL_TVIDEO: Partial<ToolReport> = {
  module: "tvideo.core.transcriber",
  signature: "(audio_path: 'Union[str, Path]', language: 'Optional[str]' = None)",
  capabilities: { model: false, language: true, word_timestamps: false },
  config_model: "base",
  config_model_source: "tvideo.config.whisper_model",
  models: [{ name: "base", file: "models--Systran--faster-whisper-base", folder: "C:\\cache", size_bytes: 145_000_000, kind: "Hugging Face" }],
  profiles: [
    { profile: "basic", model: "base", present: true, usable: true, reason: null, source: "TVideo" },
    {
      profile: "precise",
      model: null,
      present: null,
      usable: false,
      reason: "O TVideo instalado não recebe o modelo: ele usa o da própria configuração (base). O estúdio não consegue aplicar outro modelo, então o perfil preciso fica indisponível com este TVideo.",
      source: "TVideo",
    },
  ],
  gpu: "CTranslate2 vê 1 GPU(s) CUDA (detecção; o dispositivo usado é escolhido pelo TVideo e não é medido pelo estúdio)",
};

export const UNCONFIGURED: Partial<ToolReport> = {
  state: "not_configured",
  origin: null,
  folder: null,
  python: null,
  module: null,
  function: null,
  signature: null,
  versions: {},
  models: [],
  gpu: null,
  problem: "Não configurado e não encontrado na Área de Trabalho.",
  next_action: "Informe a pasta em alterlife.toml, seção [ferramentas].",
};

export function runSummary(extra: Partial<AnalysisRunSummary> = {}): AnalysisRunSummary {
  return {
    id: RUN,
    project_id: PROJECT,
    job_id: null,
    source_media_id: "m1",
    mode: "proposal",
    params: { transcription: "keep" },
    created_at: "2026-10-01T12:05:00.000Z",
    counts: { segments: 1, frames: 2, boundaries: 2, points: 2, blocks: 3, attention: 1 },
    speech_available: true,
    speech_method: { tool: "falas atuais do projeto" },
    has_comparison: true,
    ...extra,
  };
}

export function run(extra: Partial<AnalysisRunView> = {}): AnalysisRunView {
  return {
    ...runSummary(),
    media: {
      duration_us: 10_000_000,
      container: "mov,mp4",
      width: 576,
      height: 1024,
      fps: "30",
      video_codec: "hevc",
      audio_tracks: [{ position: 0, stream_index: 0, codec: "aac", channels: 2, sample_rate: 44100, language: "und", title: null, default: true }],
      audio_track: 0,
    },
    speech: { available: true, profile: "keep", method: { tool: "falas atuais do projeto" }, notes: [] },
    audio: { available: true, params: {}, pauses: [{ start_us: 1_500_000, end_us: 2_000_000, mean_db: -40 }], sounds_without_speech: [] },
    visual: {
      params: {},
      stats: { frames: 40 },
      changes: [
        { time_us: 4_100_000, kind: "gradual", window_start_us: 3_900_000, window_end_us: 4_300_000, strength: 12 },
        { time_us: 7_000_000, kind: "cut", window_start_us: 6_966_667, window_end_us: 7_000_000, strength: 20 },
      ],
      analysis_fps: 4,
      selection: {},
      weak_blocks: [],
    },
    blocks: [
      [0, 4_100_000],
      [4_100_000, 7_000_000],
      [7_000_000, 10_000_000],
    ],
    limitations: ["Há transições graduais (dissolução ou fade): o instante exato do limite é uma escolha; os quadros de mistura ficam marcados."],
    timings: { prepare: 300, scan: 1200 },
    comparison: {
      reference: { kind: "automatic", label: "Dados automáticos do projeto (nada aprovado): não é referência humana.", blocks: 3, approved_blocks: 0, segments: 4, approved_segments: 0 },
      boundaries: {
        reference: [
          { time_us: 4_000_000, nearest_us: 4_100_000, delta_us: 100_000, nearest_method: "visual_change" },
          { time_us: 7_000_000, nearest_us: 7_000_000, delta_us: 0, nearest_method: "visual_change" },
        ],
        proposed_count: 2,
        reference_count: 2,
        within_500ms: 2,
        within_1s: 2,
        median_abs_delta_us: 50_000,
        max_abs_delta_us: 100_000,
        unmatched_proposed_us: [],
      },
      frames: { reference_blocks: 3, blocks_with_good_frame: 3, blocks_without_good_frame: [], candidates: 2, groups: 2, similar_extra: 0, dark: 0, blurry: 0, in_transition: 0 },
      speech: { compared: true, reference_words: 9, analysis_words: 9, word_difference: 0, word_difference_rate: 0, matched_segments: 4, median_start_delta_us: 0, median_end_delta_us: 0, note: "Diferença de palavras contra as falas atuais do projeto (não são todas aprovadas): não é taxa de erro." },
      inspection: [{ id: "limite_02_03", title: "Limite aproximado entre os blocos 02 e 03 (16,50 s)", finding: "Referência em 16,50 s; limite sugerido mais perto em 16,53 s." }],
      proposed_blocks: 3,
      notes: ["Mais frames ou mais blocos não é sinal de qualidade maior."],
    },
    segments: [{ position: 1, start_us: 0, end_us: 2_000_000, text: "Primeira fala.", words: null, quality: {}, segment_id: null }],
    frames: [
      { id: "af1", time_us: 2_000_000, reasons: ["amostra regular", "representativo do bloco 01"], measures: { exposure: 120, contrast: 40, sharpness: 10, sharpness_relative: 1.1, dark: false, blurry: false, in_transition: false, scan_time_us: 2_000_000 }, group: 1, block_position: 1, width: 576, height: 1024, asset_id: null },
      { id: "af2", time_us: 4_000_000, reasons: ["antes da mudança em 4,10 s"], measures: { exposure: 20, contrast: 10, sharpness: 2, sharpness_relative: 0.2, dark: true, blurry: false, in_transition: false, scan_time_us: 4_000_000 }, group: 2, block_position: null, width: 576, height: 1024, asset_id: "f9" },
    ],
    boundaries: [
      {
        position: 1,
        time_us: 4_100_000,
        method: "visual_change",
        crosses_speech: true,
        evidence: [
          { kind: "visual_change", time_us: 4_100_000, transition: "gradual", window_us: [3_900_000, 4_300_000], strength: 12, score: 0.2 },
          { kind: "crosses_speech", speech_index: 1, speech_us: [3_000_000, 5_000_000] },
        ],
      },
      { position: 2, time_us: 7_000_000, method: "visual_change", crosses_speech: false, evidence: [{ kind: "visual_change", time_us: 7_000_000, transition: "cut", window_us: [6_966_667, 7_000_000], strength: 20, score: 0.4 }] },
    ],
    points: [
      { position: 1, kind: "speech_crosses_boundary", level: "attention", start_us: 3_000_000, end_us: 5_000_000, message: "Fala atravessa o limite entre os blocos 01 e 02 (4,10 s): ela continua uma fala só; confira se o limite está no lugar certo.", details: {} },
      { position: 2, kind: "transcription_unavailable", level: "info", start_us: 0, end_us: 10_000_000, message: "Sem falas desta análise: TVideo não configurado.", details: {} },
    ],
    ...extra,
  };
}
