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
  { text: " Terceira fala.", start: 6.3, end: 8.6, speaker: null, avg_logprob: -1.3 },
];

export function videosDir(dataDir: string): string {
  return join(dataDir, "videos-e2e");
}

export function prepareSimulatedTools(dataDir: string, python: string): string {
  const root = join(dataDir, "ferramentas-simuladas");
  const tvideo = join(root, "Tvideo");
  const vtower = join(root, "vtower");
  mkdirSync(join(tvideo, "app"), { recursive: true });
  mkdirSync(join(vtower, "vtower"), { recursive: true });
  writeFileSync(join(tvideo, "app", "__init__.py"), "");
  writeFileSync(
    join(tvideo, "app", "transcricao.py"),
    [
      '"""TVideo SIMULADO (E2E): devolve falas fixas; não roda Whisper."""',
      "import json, os",
      `SEGMENTS = json.loads(${JSON.stringify(JSON.stringify(SIMULATED_SEGMENTS))})`,
      "",
      "def transcribe_audio(audio_path, model='base', language=None, word_timestamps=False):",
      "    if not os.path.exists(audio_path):",
      "        raise FileNotFoundError(audio_path)",
      "    return {'segments': [dict(s) for s in SEGMENTS], 'language': language or 'pt', 'source': 'whisper', 'full_text': ''}",
      "",
    ].join("\n"),
  );
  // Modelo "presente" (arquivo falso): o estúdio só chama o TVideo com o modelo no computador.
  mkdirSync(join(tvideo, "models"), { recursive: true });
  writeFileSync(join(tvideo, "models", "base.pt"), "modelo simulado");
  writeFileSync(join(vtower, "vtower", "__init__.py"), "");
  const linkVideo = join(videosDir(dataDir), "link.mp4");
  writeFileSync(
    join(vtower, "vtower", "downloader.py"),
    [
      '"""vTower SIMULADO (E2E): "baixa" copiando um vídeo sintético local; não acessa a internet."""',
      "import shutil",
      "from pathlib import Path",
      "",
      "def baixar(url, destino):",
      "    if 'login' in url:",
      "        raise RuntimeError('ERROR: This video requires login. Use --cookies for the authentication.')",
      "    alvo = Path(destino) / 'baixado.mp4'",
      `    shutil.copyfile(${JSON.stringify(linkVideo)}, alvo)`,
      "    return {'arquivo': str(alvo), 'title': 'Vídeo do link (simulado)', 'id': '1', 'webpage_url': url}",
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
