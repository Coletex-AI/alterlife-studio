"""rclone atras de um runner injetavel.

Todo o comportamento — classificacao de erro, verificacao, leitura de
remotes — e testavel sem o binario instalado. So os testes marcados
`rclone` exigem a ferramenta de verdade.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vtower.config import encontrar_binario
from vtower.states import FailureKind

# Ordem importa: o Google devolve 403 tanto para credencial invalida quanto
# para quota estourada, e so a segunda e um problema de espaco. Quota primeiro.
_PISTAS: tuple[tuple[FailureKind, tuple[str, ...]], ...] = (
    (FailureKind.DISK, ("quota", "no space left", "insufficient storage", "storage full")),
    (
        FailureKind.AUTH,
        (
            "401",
            "invalid credentials",
            "unauthorized",
            "oauth",
            "token expired",
            "permission denied",
            "authentication",
        ),
    ),
    (
        FailureKind.NETWORK,
        (
            "dial tcp",
            "no such host",
            "timeout",
            "timed out",
            "connection",
            "temporarily",
            "429",
            "502",
            "503",
            "504",
        ),
    ),
)


class FalhaUpload(Exception):
    def __init__(self, kind: FailureKind, mensagem: str) -> None:
        super().__init__(mensagem)
        self.kind = kind
        self.mensagem = mensagem


@dataclass(frozen=True)
class ResultadoUpload:
    remote_path: str
    bytes: int
    hash_md5: str | None


Runner = Callable[..., subprocess.CompletedProcess]


def executar_rclone(args: list[str], *, timeout: int = 3600) -> subprocess.CompletedProcess:
    binario = encontrar_binario("rclone")
    if binario is None:
        raise FalhaUpload(
            FailureKind.UNKNOWN,
            "rclone nao encontrado no PATH — instale e rode 'rclone config' antes de subir",
        )
    return subprocess.run(  # noqa: S603
        [binario, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
    )


def classificar_erro_rclone(stderr: str) -> FailureKind:
    texto = stderr.lower()
    for kind, pistas in _PISTAS:
        if any(p in texto for p in pistas):
            return kind
    return FailureKind.UNKNOWN


def md5_do_arquivo(caminho: Path) -> str:
    h = hashlib.md5()  # noqa: S324 — integridade de transferencia, nao seguranca
    with caminho.open("rb") as f:
        for pedaco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(pedaco)
    return h.hexdigest()


def verificar(
    local: Path, remote_path: str, *, runner: Runner = executar_rclone
) -> ResultadoUpload:
    """Confere tamanho sempre, e hash quando o remoto oferecer.

    Divergencia e falha de upload, nao sucesso parcial: e esta checagem que
    torna seguro apagar a copia local depois.
    """
    proc = runner(["lsjson", "--hash", remote_path])
    if proc.returncode != 0:
        raise FalhaUpload(
            classificar_erro_rclone(proc.stderr),
            proc.stderr.strip() or f"rclone lsjson saiu com codigo {proc.returncode}",
        )

    try:
        entradas = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise FalhaUpload(FailureKind.UNKNOWN, f"resposta ilegivel do rclone: {exc}") from exc

    if not entradas:
        raise FalhaUpload(
            FailureKind.UNKNOWN, f"nada encontrado em {remote_path} depois do upload"
        )

    entrada = entradas[0]
    tamanho_local = local.stat().st_size
    tamanho_remoto = entrada.get("Size")
    if tamanho_remoto != tamanho_local:
        raise FalhaUpload(
            FailureKind.UNKNOWN,
            f"tamanho divergente: local {tamanho_local} bytes, remoto {tamanho_remoto} bytes",
        )

    md5_remoto = (entrada.get("Hashes") or {}).get("md5")
    md5_local: str | None = None
    if md5_remoto:
        md5_local = md5_do_arquivo(local)
        if md5_local != md5_remoto:
            raise FalhaUpload(
                FailureKind.UNKNOWN,
                f"hash divergente: local {md5_local}, remoto {md5_remoto}",
            )

    return ResultadoUpload(remote_path=remote_path, bytes=tamanho_local, hash_md5=md5_local)


def enviar(local: Path, remote_path: str, *, runner: Runner = executar_rclone) -> ResultadoUpload:
    """Copia e verifica. So retorna se o remoto bateu com o local."""
    proc = runner(["copyto", str(local), remote_path])
    if proc.returncode != 0:
        raise FalhaUpload(
            classificar_erro_rclone(proc.stderr),
            proc.stderr.strip() or f"rclone copyto saiu com codigo {proc.returncode}",
        )
    return verificar(local, remote_path, runner=runner)


def remotes_configurados(*, runner: Runner = executar_rclone) -> list[str]:
    """Nomes dos remotes do 'rclone config', sem os dois-pontos. Vazio se nao der."""
    try:
        proc = runner(["listremotes"])
    except FalhaUpload:
        return []
    if proc.returncode != 0:
        return []
    return [linha.strip().rstrip(":") for linha in proc.stdout.splitlines() if linha.strip()]
