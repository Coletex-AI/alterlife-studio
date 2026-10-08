# -*- coding: utf-8 -*-
"""Gerador de Material de Leitura para o Laboratório Narrativo.

Extrai evidências brutas de vídeos locais para estudo dramatúrgico e de retenção:
- Quadros a cada 0,5 s (permite inspeção minuciosa dos 2 primeiros segundos).
- Folhas de contato catalogadas com timestamps explícitos.
- Transcrição ASR automática com marcas de início e fim por segmento.
- Detecção e destaque específico do trecho inicial (0 s a 2 s) para estudo de ganchos e abandono.

O Estúdio e o Laboratório NÃO dependem de APIs pagas para análise; o material
bruto serve de insumo de evidências para o agente propor a ficha dramática.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

# Detecta interpretador Python com faster_whisper e PIL (venv-lab de pesquisa ou atual)
CANDIDATOS_PYTHON_LAB = [
    Path("C:/Users/Coletex/Desktop/AlterLife Studio/pesquisa/roteiro-metodos-2026-10-04/.venv-lab/Scripts/python.exe"),
    Path(sys.executable),
]


def _obter_python_extrator() -> str:
    for cand in CANDIDATOS_PYTHON_LAB:
        if cand.is_file():
            return str(cand)
    return sys.executable


def _obter_caminho_ffmpeg() -> str:
    candidatos = [
        "ffmpeg",
        r"C:\Users\Coletex\miniconda3\Library\bin\ffmpeg.exe",
        r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
    ]
    for c in candidatos:
        found = shutil.which(c)
        if found:
            return found
        if Path(c).is_file():
            return c
    return "ffmpeg"


SCRIPT_EXTRATOR_INTERNO = """# -*- coding: utf-8 -*-
import json
import subprocess
import sys
from pathlib import Path

video_path = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
step_s = float(sys.argv[3])
ffmpeg_bin = sys.argv[4]
max_s = float(sys.argv[5]) if len(sys.argv) > 5 and sys.argv[5] and sys.argv[5] != "None" else 0.0
trans_in = Path(sys.argv[6]) if len(sys.argv) > 6 and sys.argv[6] and sys.argv[6] != "None" else None

quadros_dir = out_dir / "quadros"
folhas_dir = out_dir / "folhas"
quadros_dir.mkdir(parents=True, exist_ok=True)
folhas_dir.mkdir(parents=True, exist_ok=True)

# 1. Extração de quadros com ffmpeg
fps_val = f"fps=1/{step_s},scale=240:-2"
cmd_ffmpeg = [
    ffmpeg_bin, "-loglevel", "error", "-y",
]
if max_s > 0:
    cmd_ffmpeg.extend(["-t", str(max_s)])
cmd_ffmpeg.extend([
    "-i", str(video_path),
    "-vf", fps_val,
    str(quadros_dir / "q%04d.jpg"),
])
subprocess.run(cmd_ffmpeg, check=True)

# 2. Folhas de contato via PIL
from PIL import Image, ImageDraw

files = sorted(quadros_dir.glob("q*.jpg"))
if files:
    thumbs = [Image.open(f) for f in files]
    w, h = thumbs[0].size
    cols = 3 if len(thumbs) <= 9 else 6
    chunk_size = len(thumbs) if len(thumbs) <= 9 else 24
    for page in range(0, len(thumbs), chunk_size):
        chunk = thumbs[page : page + chunk_size]
        rows = (len(chunk) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * w, rows * (h + 18)), (20, 20, 20))
        draw = ImageDraw.Draw(sheet)
        for i, im in enumerate(chunk):
            x = (i % cols) * w
            y = (i // cols) * (h + 18)
            sheet.paste(im, (x, y + 18))
            t_sec = (page + i) * step_s
            draw.text((x + 4, y + 2), f"{t_sec:.2f}s", fill=(255, 220, 120))
        sheet.save(folhas_dir / f"folha-{page // chunk_size + 1:02d}.jpg", quality=85)

# 3. Transcrição
transcricao_info = {"language": "und", "probability": 0.0, "segments": []}
if trans_in and trans_in.is_file():
    try:
        t_data = json.loads(trans_in.read_text(encoding="utf-8"))
        segs = t_data.get("segments", [])
        norm_segs = []
        for s in segs:
            ini = s.get("start", s.get("inicio_s", 0.0))
            fim = s.get("end", s.get("fim_s", 0.0))
            txt = s.get("text", s.get("texto", "")).strip()
            norm_segs.append({"inicio_s": round(float(ini), 2), "fim_s": round(float(fim), 2), "texto": txt})
        transcricao_info = {
            "language": t_data.get("language", "und"),
            "probability": round(float(t_data.get("probability", 1.0)), 2),
            "segments": norm_segs,
        }
    except Exception as e:
        transcricao_info["erro_leitura_transcricao"] = str(e)
else:
    try:
        from faster_whisper import WhisperModel
        try:
            model = WhisperModel("base", device="cuda", compute_type="float16")
        except Exception:
            model = WhisperModel("base", device="cpu", compute_type="int8")

        segments, info = model.transcribe(str(video_path), vad_filter=False, word_timestamps=False)
        lines = [
            {"inicio_s": round(s.start, 2), "fim_s": round(s.end, 2), "texto": s.text.strip()}
            for s in segments
        ]
        transcricao_info = {
            "language": getattr(info, "language", "und"),
            "probability": round(getattr(info, "language_probability", 0.0), 2),
            "segments": lines,
        }
    except Exception as e:
        transcricao_info["erro_asr"] = str(e)

(out_dir / "transcricao.json").write_text(
    json.dumps(transcricao_info, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

# 4. Material Info (Resumo)
first_2s_frames = [
    {"tempo_s": round(i * step_s, 2), "arquivo": f.name}
    for i, f in enumerate(files)
    if (i * step_s) <= 2.05
]
first_2s_segs = [
    s for s in transcricao_info.get("segments", [])
    if s.get("inicio_s", 999.0) <= 2.05
]

duracao_est = len(files) * step_s
resumo = {
    "video": video_path.name,
    "step_s": step_s,
    "total_quadros": len(files),
    "duracao_estimada_s": duracao_est,
    "total_segmentos": len(transcricao_info.get("segments", [])),
    "quadros_primeiros_2s": first_2s_frames,
    "segmentos_primeiros_2s": first_2s_segs,
}
(out_dir / "material_info.json").write_text(
    json.dumps(resumo, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print("EXTRACAO_CONCLUIDA")
"""


def gerar_material_leitura(
    video_path: Path,
    output_dir: Path,
    step_s: float = 0.5,
    max_s: float | None = None,
    transcricao_path: Path | None = None,
) -> dict[str, Any]:
    """Processa um arquivo .mp4 local e gera o material de leitura completo."""
    if not video_path.exists() or not video_path.is_file():
        raise FileNotFoundError(f"Arquivo de vídeo não encontrado: {video_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = _obter_caminho_ffmpeg()
    python_bin = _obter_python_extrator()

    script_tmp = output_dir / "_run_extrator.py"
    script_tmp.write_text(SCRIPT_EXTRATOR_INTERNO, encoding="utf-8")

    cmd = [
        python_bin,
        str(script_tmp),
        str(video_path),
        str(output_dir),
        str(step_s),
        ffmpeg_bin,
        str(max_s if max_s is not None else 0.0),
        str(transcricao_path if transcricao_path is not None else ""),
    ]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
        )
    finally:
        if script_tmp.exists():
            script_tmp.unlink()

    info_path = output_dir / "material_info.json"
    if not info_path.exists():
        raise RuntimeError(f"Falha ao gerar material: {proc.stderr}")

    return json.loads(info_path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Gerador de Material de Leitura para o Laboratório")
    parser.add_argument("video", type=str, help="Caminho do arquivo de vídeo .mp4")
    parser.add_argument("output", type=str, nargs="?", default="", help="Diretório de saída para o material")
    parser.add_argument("--step", type=float, default=0.5, help="Intervalo entre quadros em segundos (padrão: 0.5s)")
    parser.add_argument("--max-s", type=float, default=None, help="Duração máxima em segundos a extrair (ex: 2.0)")
    parser.add_argument("--transcription", type=str, default=None, help="Caminho de arquivo de transcrição pré-existente JSON")
    args = parser.parse_args()

    v_path = Path(args.video).resolve()
    if not args.output:
        out_dir = v_path.parent / f"{v_path.stem}-leitura"
    else:
        out_dir = Path(args.output).resolve()

    t_path = Path(args.transcription).resolve() if args.transcription else None
    res = gerar_material_leitura(v_path, out_dir, step_s=args.step, max_s=args.max_s, transcricao_path=t_path)
    print(json.dumps(res, indent=2, ensure_ascii=False))
if __name__ == "__main__":
    main()
