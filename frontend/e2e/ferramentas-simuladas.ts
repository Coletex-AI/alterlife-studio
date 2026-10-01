// vTower e TVideo SIMULADOS para o E2E: pastas falsas criadas na pasta de dados temporária do teste, rodando no
// Python do próprio backend. Não são as ferramentas reais do usuário; a análise (FFmpeg, ffprobe) é real.
// Configurados por um alterlife.toml só do E2E (ALTERLIFE_CONFIG), para nunca detectar as pastas reais da Área
// de Trabalho.
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

/** Falas fixas devolvidas pelo TVideo simulado (para o vídeo sintético de 9 s do E2E). */
export const SIMULATED_SEGMENTS = [
  { text: " Primeira fala.", start: 0.3, end: 2.6, speaker: null },
  { text: " Segunda fala.", start: 3.4, end: 5.5, speaker: null },
  { text: " Terceira fala.", start: 6.3, end: 8.6, speaker: null },
];

export function videosDir(dataDir: string): string {
  return join(dataDir, "videos-e2e");
}

export function prepareSimulatedTools(dataDir: string, python: string): string {
  const root = join(dataDir, "ferramentas-simuladas");
  const tvideo = join(root, "Tvideo");
  const vtower = join(root, "vtower");
  mkdirSync(join(tvideo, "tvideo", "core"), { recursive: true });
  mkdirSync(join(vtower, "vtower"), { recursive: true });
  // Contrato REAL do TVideo instalado (revisão Windows de 7509e66): transcribe_audio(audio_path, language=None); o
  // modelo vem da configuração do próprio TVideo; não há modelo nem tempos por palavra pela função.
  writeFileSync(join(tvideo, "tvideo", "__init__.py"), "");
  writeFileSync(join(tvideo, "tvideo", "core", "__init__.py"), "");
  writeFileSync(join(tvideo, "tvideo", "config.py"), "whisper_model = 'base'\n");
  writeFileSync(
    join(tvideo, "tvideo", "core", "transcriber.py"),
    [
      '"""TVideo SIMULADO (E2E) com o contrato real: devolve falas fixas; não roda Whisper."""',
      "from __future__ import annotations",
      "import json",
      "from dataclasses import dataclass, field",
      "from pathlib import Path",
      "from typing import List, Optional, Union",
      "from tvideo import config",
      "",
      "@dataclass",
      "class Segment:",
      "    text: str",
      "    start: float",
      "    end: float",
      "    speaker: Optional[str] = None",
      "",
      "@dataclass",
      "class Transcript:",
      "    segments: List[Segment] = field(default_factory=list)",
      "    language: Optional[str] = None",
      "    source: str = 'whisper'",
      "",
      `SEGMENTS = json.loads(${JSON.stringify(JSON.stringify(SIMULATED_SEGMENTS))})`,
      "",
      "def transcribe_audio(audio_path: Union[str, Path], language: Optional[str] = None) -> Transcript:",
      "    model_size = getattr(config, 'whisper_model', 'base')",
      "    if not Path(audio_path).exists():",
      "        raise FileNotFoundError(str(audio_path))",
      "    return Transcript(segments=[Segment(**s) for s in SEGMENTS], language=language or 'pt')",
      "",
    ].join("\n"),
  );
  // Modelo "presente" no formato do cache do Hugging Face (arquivo falso): o estúdio confere antes de chamar.
  const snapshot = join(tvideo, "models", "models--Systran--faster-whisper-base", "snapshots", "e2e");
  mkdirSync(snapshot, { recursive: true });
  writeFileSync(join(snapshot, "model.bin"), "modelo simulado");
  writeFileSync(join(vtower, "vtower", "__init__.py"), "");
  const linkVideo = join(videosDir(dataDir), "link.mp4");
  // Contrato REAL do vTower instalado (revisão Windows de 7509e66): destino é Path do ARQUIVO final; sem cookiefile,
  // o vTower real usaria ~/vTower/.vtower/cookies.txt. O simulado nunca lê esse arquivo: só registra qual seria usado.
  writeFileSync(
    join(vtower, "vtower", "downloader.py"),
    [
      '"""vTower SIMULADO (E2E) com o contrato real; "baixa" copiando um vídeo sintético local, sem internet."""',
      "from __future__ import annotations",
      "import shutil",
      "from dataclasses import dataclass",
      "from pathlib import Path",
      "",
      "FORMATO_PADRAO = 'bv*+ba/b'",
      "",
      "@dataclass",
      "class ResultadoDownload:",
      "    arquivo: Path",
      "    titulo: str | None",
      "    webpage_url: str",
      "",
      "def baixar(url: str, destino: Path, formato: str = FORMATO_PADRAO,",
      "           *, cookiefile: Path | None = None, referer: str | None = None,",
      "           on_progress=None, ydl_factory=None) -> ResultadoDownload:",
      "    destino.parent.mkdir(parents=True, exist_ok=True)",
      "    if cookiefile is None:",
      "        raise RuntimeError('E2E: o estúdio deveria passar um cookiefile vazio (o vTower real usaria o padrão)')",
      "    if 'login' in url:",
      "        raise RuntimeError('ERROR: This video requires login. Use --cookies for the authentication.')",
      "    produzido = destino.parent / (destino.stem + '.mp4')",
      `    shutil.copyfile(${JSON.stringify(linkVideo)}, produzido)`,
      "    if produzido != destino:",
      "        produzido.replace(destino)",
      "    return ResultadoDownload(arquivo=destino, titulo='Vídeo do link (simulado)', webpage_url=url)",
      "",
    ].join("\n"),
  );
  const pythonPath = resolve(python);
  const literal = (text: string) => `'${text}'`; // TOML literal: barras do Windows ficam como estão
  const config = join(root, "alterlife-e2e.toml");
  writeFileSync(
    config,
    [
      "# Só para o E2E: ferramentas SIMULADAS.",
      "[ferramentas]",
      "procurar_na_area_de_trabalho = false",
      "procurar_modelos_nos_caches = false",
      `vtower = ${literal(vtower)}`,
      `vtower_python = ${literal(pythonPath)}`,
      `tvideo = ${literal(tvideo)}`,
      `tvideo_python = ${literal(pythonPath)}`,
      "tempo_limite_transcricao_s = 120",
      "",
    ].join("\n"),
  );
  return config;
}
