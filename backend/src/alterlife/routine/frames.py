"""Folha densa para a revisão de cena (passo seguinte ao material do R1d em ``review.py``).

A partir do vídeo exato da tentativa:
- folha densa: um quadro a cada 0,2 s, com o tempo escrito em cada quadro, cobrindo o clipe INTEIRO;
- visão geral: um quadro a cada 0,5 s, também cobrindo o clipe inteiro;
- lista obrigatória de 6 itens (``REVISAO-DENSA-<cena>.md``), criada só se ainda não existir (nunca apaga o que o
  revisor escreveu).

Origem (ep. 2 da Herança, 08/10/2026): a folha de 0,5 s com 12 quadros fixos escondeu os óculos que caíam e voltavam
(C09), o corpo dentro da mesa (C10), e cortava os 2 últimos segundos de uma cena de 8 s (C12). Não decide nada: a
decisão continua sendo do revisor, com a lista preenchida."""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

DENSE_FPS = 5
OVERVIEW_FPS = 2
COLUMNS = 6
TILE_WIDTH = 240
WINDOWS_FONT = Path(r"C:\Windows\Fonts\arial.ttf")

CHECKLIST_ITEMS = (
    "1. Objeto que muda de estado",
    "2. Corpo × móvel",
    "3. Figurino e acessórios",
    "4. Forma de fruta e cor",
    "5. Contagem",
    "6. Último 0,5 s",
)
_QUESTIONS = (
    "acontece uma vez só? depois de sair, nunca volta? onde está em cada segundo?",
    "alguém atravessa, se funde ou some dentro de mesa, cadeira ou parede? objetos na frente de quem está atrás? alguém em cima de móvel?",
    "cada peça presente em todos os quadros, sem piscar nem trocar?",
    "todos os quadros sem rosto, pele ou cabelo humanos, na cor da variante?",
    "número de personagens, mãos, braços e olhos constante?",
    "bate com o “Termina” e com o quadro A da cena seguinte?",
)


@dataclass(frozen=True)
class DenseMaterial:
    dense_path: Path
    overview_path: Path
    checklist_path: Path
    frames: int
    rows: int
    overview_frames: int
    tile_width: int
    tile_height: int
    duration_s: float
    timestamps: bool


def _probe(ffprobe: str, video: Path) -> tuple[float, int, int]:
    out = subprocess.run(  # noqa: S603 - argumentos fixos, sem shell
        [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
         "-of", "default=noprint_wrappers=1", str(video)],
        capture_output=True, text=True, check=True, timeout=60,
    ).stdout  # fmt: skip
    values = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    return float(values["duration"]), int(values["width"]), int(values["height"])


def _frame_count(duration_s: float, fps: int) -> int:
    # quadros nos instantes 0, 1/fps, 2/fps… estritamente antes do fim (o filtro fps do FFmpeg faz o mesmo)
    return max(1, math.ceil(round(duration_s * fps, 6)))


def _font_arg(font: Path) -> str:
    # dentro do filtro do FFmpeg, “:” separa opções: o “C:” do Windows precisa de escape
    return str(font).replace("\\", "/").replace(":", "\\:")


def _sheet(
    ffmpeg: str, video: Path, dest: Path, *, fps: int, rows: int, label: str, font: Path | None
) -> bool:
    base = f"fps={fps},scale={TILE_WIDTH}:-2"
    tile = f"tile={COLUMNS}x{rows}"
    if font is not None and font.is_file():
        stamp = (f"drawtext=fontfile='{_font_arg(font)}':text='{label} %{{pts\\:hms}}':x=4:y=4:fontsize=16:"
                 "fontcolor=yellow:box=1:boxcolor=black@0.6")  # fmt: skip
        try:
            _run(ffmpeg, video, dest, f"{base},{stamp},{tile}")
            return True
        except subprocess.CalledProcessError:
            pass  # sem drawtext neste FFmpeg: a folha sai sem o tempo, e o resultado avisa
    _run(ffmpeg, video, dest, f"{base},{tile}")
    return False


def _run(ffmpeg: str, video: Path, dest: Path, vf: str) -> None:
    subprocess.run(  # noqa: S603 - argumentos fixos, sem shell
        [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", str(video), "-vf", vf,
         "-frames:v", "1", str(dest)],
        capture_output=True, check=True, timeout=300,
    )  # fmt: skip


def _checklist(scene: str, dense: Path, overview: Path, duration_s: float, timestamps: bool) -> str:
    lines = [
        f"# Revisão densa — {scene}",
        "",
        f"- Folha densa (0,2 s): `{dense.name}`{'' if timestamps else ' — SEM o tempo nos quadros: conte 0,2 s por quadro'}",
        f"- Visão geral (0,5 s): `{overview.name}`",
        f"- Duração: {duration_s:.2f} s",
        "",
        "Escreva cada item com os segundos. Se um item falhar, a cena NÃO vai para uso provisório: cite a frase",
        "culpada do texto do pacote e corrija pela tabela 3d de `dramatika-revisao-de-cena`.",
        "",
    ]
    for item, question in zip(CHECKLIST_ITEMS, _QUESTIONS, strict=True):
        lines += [f"## {item}", f"_{question}_", "", "- ", ""]
    lines += ["## Resultado", "- APROVADO / REPROVADO (item, segundos, frase culpada, correção)", ""]
    return "\n".join(lines)


def dense_review_material(
    video: Path,
    out_dir: Path,
    *,
    scene: str,
    ffmpeg: str,
    ffprobe: str,
    font: Path | None = WINDOWS_FONT,
) -> DenseMaterial:
    out_dir.mkdir(parents=True, exist_ok=True)
    duration_s, width, height = _probe(ffprobe, video)
    tile_height = round(height * TILE_WIDTH / width / 2) * 2
    frames = _frame_count(duration_s, DENSE_FPS)
    rows = math.ceil(frames / COLUMNS)
    overview_frames = _frame_count(duration_s, OVERVIEW_FPS)
    dense = out_dir / f"{scene}-densa.jpg"
    overview = out_dir / f"{scene}-visao-geral.jpg"
    timestamps = _sheet(ffmpeg, video, dense, fps=DENSE_FPS, rows=rows, label=scene, font=font)
    _sheet(
        ffmpeg,
        video,
        overview,
        fps=OVERVIEW_FPS,
        rows=math.ceil(overview_frames / COLUMNS),
        label=scene,
        font=font,
    )
    checklist = out_dir / f"REVISAO-DENSA-{scene}.md"
    if not checklist.exists():
        checklist.write_text(_checklist(scene, dense, overview, duration_s, timestamps), encoding="utf-8")
    return DenseMaterial(dense, overview, checklist, frames, rows, overview_frames, TILE_WIDTH, tile_height,
                         duration_s, timestamps)  # fmt: skip
