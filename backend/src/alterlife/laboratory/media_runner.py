"""Quadros densos com PTS de origem + faster-whisper estritamente local. Python do laboratório."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

STEP_S = 0.2


def salvar(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def extrair(video: Path, out: Path, ffmpeg: str, ffprobe: str) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    frames_dir = out / "quadros"
    frames_dir.mkdir(exist_ok=True)
    # Apenas artefatos deste extrator; uma retomada não mistura quadros antigos com os novos.
    for old in frames_dir.glob("q*.jpg"):
        old.unlink()
    probe = json.loads(subprocess.check_output([  # noqa: S603 - executável configurado, argumentos separados, sem shell
        ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(video),
    ], text=True, encoding="utf-8"))
    stream = next(s for s in probe["streams"] if s["codec_type"] == "video")
    duracao = float(stream.get("duration") or probe["format"]["duration"])
    started = time.perf_counter()
    # Seleciona o primeiro frame de cada intervalo de 0,2 s. Não usa fps (que cria PTS artificiais).
    filtro = "select='isnan(prev_selected_t)+gt(floor((t-start_t)/0.2),floor((prev_selected_t-start_t)/0.2))',showinfo"
    with (out / "pts.log").open("w", encoding="utf-8") as log:
        subprocess.run([  # noqa: S603 - executável configurado, argumentos separados, sem shell
            ffmpeg, "-hide_banner", "-loglevel", "info", "-y", "-i", str(video),
            "-map", "0:v:0", "-an", "-vf", filtro, "-fps_mode", "vfr", "-q:v", "2",
            str(frames_dir / "q%06d.jpg"),
        ], stdout=subprocess.DEVNULL, stderr=log, check=True)
    pts = [float(t) for t in re.findall(r"\bn:\s*\d+\s+pts:\s*\S+\s+pts_time:([-\d.e+]+)",
                                      (out / "pts.log").read_text(encoding="utf-8"))]
    files = sorted(frames_dir.glob("q*.jpg"))
    if not pts or len(pts) != len(files):
        raise RuntimeError("Quadros e PTS não conferem; ficha não será montada.")
    origem = pts[0]
    frames = []
    for i, (p, t) in enumerate(zip(files, pts, strict=True)):
        tempo = round(t - origem, 6)
        nome = f"q{i:06d}_{tempo:.6f}s.jpg"
        p.rename(frames_dir / nome)
        frames.append({"id": f"q{i}", "tempo_s": tempo, "pts_s": t, "arquivo": "quadros/" + nome})
    material = {"video": str(video), "duracao_s": duracao, "step_s": STEP_S,
                "metodo_tempo": "PTS showinfo do quadro de origem, relativo ao primeiro quadro; duração ffprobe",
                "pts_origem_s": origem, "frames": frames,
                "extracao_s": round(time.perf_counter() - started, 3)}
    salvar(out / "quadros.json", material)
    return material


def alinhar_segmento(segment, offset_s: float, index: int) -> dict:
    """WAV inicia em zero; a faixa de áudio pode começar depois/antes do primeiro quadro."""
    return {
        "id": f"a{index}", "start": max(0.0, segment.start + offset_s),
        "end": max(0.0, segment.end + offset_s), "text": segment.text.strip(),
        "avg_logprob": segment.avg_logprob, "no_speech_prob": segment.no_speech_prob,
        "words": [{"start": max(0.0, w.start + offset_s), "end": max(0.0, w.end + offset_s),
                   "word": w.word, "probability": w.probability} for w in (segment.words or [])
                  if w.end + offset_s > 0],
    }


def transcrever(video: Path, out: Path, model_name: str, ffmpeg: str, ffprobe: str) -> dict:
    started = time.perf_counter()
    probe = json.loads(subprocess.check_output([  # noqa: S603 - executável configurado, argumentos separados, sem shell
        ffprobe, "-v", "error", "-show_streams", "-of", "json", str(video),
    ], text=True, encoding="utf-8"))
    audio_stream = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
    if audio_stream is None:
        result = {"language": "und", "segments": [], "sem_audio": True}
    else:
        from faster_whisper import WhisperModel
        video_stream = next(s for s in probe["streams"] if s["codec_type"] == "video")
        offset_s = float(audio_stream.get("start_time", 0)) - float(video_stream.get("start_time", 0))
        audio = out / "audio.wav"
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",  # noqa: S603
                        str(audio)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        # Modelo ausente é erro: nunca baixar nem trocar modelo silenciosamente.
        model = WhisperModel(model_name, device="cpu", compute_type="int8", local_files_only=True)
        segments, info = model.transcribe(str(audio), vad_filter=True, word_timestamps=True)
        result = {"language": info.language, "probability": info.language_probability,
                  "audio_offset_s": offset_s, "segments": [
            alinhar_segmento(s, offset_s, i) for i, s in enumerate(segments)
            if s.text.strip() and s.end + offset_s > 0
        ]}
    result.update(model=model_name, ferramenta="faster-whisper local CPU/int8", asr_s=round(time.perf_counter() - started, 3))
    salvar(out / "transcricao.json", result)
    return result


def main():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    video, pasta, modelo, ffmpeg, ffprobe = sys.argv[1:]
    out = Path(pasta)
    material = extrair(Path(video), out, ffmpeg, ffprobe)
    transcript = transcrever(Path(video), out, modelo, ffmpeg, ffprobe)
    material.update(total_quadros=len(material["frames"]), total_segmentos=len(transcript["segments"]),
                    asr_s=transcript["asr_s"], modelo_whisper=modelo)
    salvar(out / "material_info.json", material)


if __name__ == "__main__":
    main()
