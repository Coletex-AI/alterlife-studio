"""Detecção e execução do FFmpeg local.

FFmpeg é opcional na etapa 1: só serve para a cópia de compatibilidade, quando o navegador não
reproduz o original. Ausência é um diagnóstico legítimo ("ferramenta indisponível"), nunca um
sucesso simulado. Execução sempre por lista de argumentos, sem shell, com tempo limite.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

PROBE_TIMEOUT_S = 15
REQUIRED_ENCODERS = ("libx264", "aac", "libvpx-vp9", "libopus")


@dataclass
class ToolStatus:
    name: str
    available: bool
    path: str | None = None
    version: str | None = None
    origin: str = "não encontrado"  # configurado | PATH | não encontrado
    problem: str | None = None
    encoders: dict[str, bool] = field(default_factory=dict)


def _unavailable(problem: str, path: str | None = None, origin: str = "não encontrado") -> ToolStatus:
    return ToolStatus(name="ffmpeg", available=False, path=path, origin=origin, problem=problem)


def probe_ffmpeg(configured: str | None) -> ToolStatus:
    """Localiza o FFmpeg (caminho configurado ou PATH) e confere versão e codificadores."""
    if configured:
        candidate = Path(configured).expanduser()
        if not candidate.is_file():
            return _unavailable(
                f"O caminho configurado para o FFmpeg não existe: {candidate}", str(candidate), "configurado"
            )
        executable, origin = str(candidate), "configurado"
    else:
        found = shutil.which("ffmpeg")
        if not found:
            return _unavailable(
                "FFmpeg não encontrado no PATH. Instale-o (ex.: winget install Gyan.FFmpeg) ou informe o "
                "caminho em alterlife.toml ([ferramentas] ffmpeg) ou na variável ALTERLIFE_FFMPEG."
            )
        executable, origin = found, "PATH"
    try:
        version_run = subprocess.run(  # noqa: S603 - executável localizado, argumentos fixos
            [executable, "-hide_banner", "-version"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=PROBE_TIMEOUT_S,
            check=False,
        )
        encoders_run = subprocess.run(  # noqa: S603
            [executable, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=PROBE_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return _unavailable(f"Não foi possível executar o FFmpeg: {exc}", executable, origin)
    if version_run.returncode != 0:
        return _unavailable(
            f"FFmpeg retornou código {version_run.returncode} ao informar a versão.", executable, origin
        )
    first_line = (version_run.stdout.splitlines() or [""])[0]
    version = first_line.removeprefix("ffmpeg version ").split(" Copyright")[0].strip() or None
    listed = set()
    for line in encoders_run.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 6:
            listed.add(parts[1])
    encoders = {name: name in listed for name in REQUIRED_ENCODERS}
    return ToolStatus(
        name="ffmpeg", available=True, path=executable, version=version, origin=origin, encoders=encoders
    )


@dataclass
class RunResult:
    returncode: int
    stderr_tail: str


class ToolTimeout(RuntimeError):
    pass


def run_ffmpeg(executable: str, args: list[str], timeout_s: int) -> RunResult:
    """Executa o FFmpeg com argumentos separados. Em tempo esgotado, o processo é encerrado."""
    try:
        completed = subprocess.run(  # noqa: S603 - lista de argumentos montada pelo estúdio, sem shell
            [executable, *args],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ToolTimeout(f"FFmpeg excedeu o tempo limite de {timeout_s} s.") from exc
    tail = "\n".join(completed.stderr.strip().splitlines()[-8:])
    return RunResult(returncode=completed.returncode, stderr_tail=tail)
