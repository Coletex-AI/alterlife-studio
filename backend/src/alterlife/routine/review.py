"""Material de revisão do resultado EXATO da tentativa (consumo local do R1d).

O alvo vem de ``production.review_target.select_review_target`` (regra pura do produto, sem cópia aqui). Depois:
- pasta = digest completo de ``task_id`` + ``result_id`` dentro da raiz própria (nada de id truncado ou texto livre
  no caminho; os valores completos ficam no manifesto); raiz resolvida, sem ligação para fora;
- reserva exclusiva ``<pasta>.parcial`` ANTES do download (duas execuções da mesma tarefa não escrevem juntas);
- download só ali, com teto de bytes; tamanho e SHA-256 conferidos com o alvo antes de publicar;
- publicação = renomear a ``.parcial`` para a pasta final, com o manifesto completo;
- falha preserva a ``.parcial`` com diagnóstico, sem saída aceita; nada é sobrescrito sozinho;
- repetição com a pasta final íntegra (manifesto estável e hashes atuais iguais) é releitura, sem reescrever.
Não decide nada e não extrai quadros (fora deste recorte)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..production import review_target
from ..production.review_target import ReviewTarget
from .client import StudioApi

MAX_BYTES = 500 * 1024 * 1024  # o mesmo teto da importação de resultados do produto (MAX_RESULT_BYTES)
VIDEO = "video.mp4"


class ReviewStop(Exception):
    def __init__(self, code: str, message: str, path: str | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.path = code, message, path


@dataclass
class ReviewMaterial:
    folder: str
    manifest: dict
    reread: bool


def module_origin() -> dict:
    path = Path(review_target.__file__).resolve()
    head = None
    try:
        out = subprocess.run(  # noqa: S603 - argumentos fixos, sem shell
            ["git", "-C", str(path.parent), "rev-parse", "HEAD"],  # noqa: S607 - git do PATH, só leitura
            capture_output=True, text=True, timeout=10, check=False,
        )  # fmt: skip
        head = out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        head = None
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "git_head": head,
            "contract_version": review_target.CONTRACT_VERSION}  # fmt: skip


def _sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_root(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    resolved = root.resolve()
    if Path(os.path.abspath(root)) != resolved:
        raise ReviewStop("raiz_invalida", f"a raiz da revisão passa por ligação (junction/symlink): {root}")
    return resolved


def _stable(target: ReviewTarget, origin: dict) -> dict:
    return {
        "contract_version": target.contract_version,
        "task": target.task.model_dump(mode="json"),
        "target": {
            "result_id": target.result_id,
            "sha256": target.sha256,
            "size_bytes": target.size_bytes,
            "media_kind": target.media_kind,
        },  # fmt: skip
        "module": {k: origin[k] for k in ("sha256", "contract_version")},
        "output": {"files": [VIDEO], "max_bytes": MAX_BYTES},
    }


def _check_final(final: Path, stable: dict) -> ReviewMaterial:
    manifest_path = final / "manifesto.json"
    for child in final.iterdir():
        if child.is_symlink() or Path(os.path.abspath(child)) != child.resolve():
            raise ReviewStop("saida_adulterada", f"arquivo por ligação na saída: {child}", str(final))
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReviewStop("saida_adulterada", f"manifesto ausente ou ilegível ({exc})", str(final)) from None
    if manifest.get("stable") != stable:
        raise ReviewStop("saida_divergente", "a saída existente é de outra entrada/alvo", str(final))
    video = final / VIDEO
    if not video.is_file() or _sha_file(video) != stable["target"]["sha256"]:
        raise ReviewStop(
            "saida_adulterada", "arquivo da saída ausente ou com bytes diferentes do alvo", str(final)
        )
    return ReviewMaterial(str(final), manifest, reread=True)


def materialize(
    api: StudioApi, target: ReviewTarget, root: Path, *, created_by: str, now: str
) -> ReviewMaterial:
    origin = module_origin()
    stable = _stable(target, origin)
    base = _safe_root(root)
    name = hashlib.sha256(f"{target.task.task_id}\0{target.result_id}".encode()).hexdigest()
    final, partial = base / name, base / f"{name}.parcial"
    if final.exists():
        return _check_final(final, stable)
    if target.size_bytes > MAX_BYTES:
        raise ReviewStop(
            "bytes_excedidos", f"resultado declarado com {target.size_bytes} bytes (teto {MAX_BYTES})"
        )
    try:
        os.mkdir(partial)  # reserva exclusiva antes do download
    except FileExistsError:
        raise ReviewStop("em_andamento_ou_parcial",
                         "já existe uma reserva desta tarefa (outra execução em curso ou parcial preservada)",
                         str(partial)) from None  # fmt: skip
    video = partial / VIDEO
    got = api.download_result(target.result_id, video, MAX_BYTES)
    problem = None
    if got < 0:
        problem = ("bytes_excedidos", f"o download passou do teto de {MAX_BYTES} bytes")
    elif got != target.size_bytes:
        problem = ("bytes_divergentes", f"recebidos {got} bytes, declarados {target.size_bytes}")
    elif _sha_file(video) != target.sha256:
        problem = ("bytes_divergentes", "SHA-256 dos bytes recebidos ≠ o do resultado da tentativa")
    if problem:
        (partial / "DIAGNOSTICO.json").write_text(json.dumps({"code": problem[0], "message": problem[1], "at": now},
                                                             ensure_ascii=False, indent=1), encoding="utf-8")  # fmt: skip
        raise ReviewStop(problem[0], problem[1], str(partial))
    manifest = {"stable": stable, "module": origin, "created_by": created_by, "created_at": now,
                "files": [{"name": VIDEO, "sha256": target.sha256, "size_bytes": got}]}  # fmt: skip
    (partial / "manifesto.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    os.rename(partial, final)  # publica só o conjunto completo
    return ReviewMaterial(str(final), manifest, reread=False)
