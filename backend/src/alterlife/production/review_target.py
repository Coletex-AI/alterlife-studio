"""R1d — alvo exato da revisão de uma tentativa da fila (regra pura: sem banco, sem HTTP, sem arquivos).

Quem revisa o vídeo de uma tentativa recebe o resultado VINCULADO àquela tentativa (``asset_attempt_options.result_id``,
exposto em ``AssetResultView.result_id``), nunca "o vídeo mais recente da cena". O envelope (fila, item, tentativa) e a
lista de resultados vêm das rotas existentes; esta função só confere identidades e escolhe — ou recusa, com o motivo.

Primeiro recorte: só vídeo de cena (``source == "scene_video"``), modo ``unico``. Biblioteca e imagens importam em outra
tabela (``asset_results``) e ficam fora de escopo. Nada aqui aprova, rejeita ou avalia qualidade.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..domain.asset_queue import AssetRunView
from ..domain.production import GenerationResultView

CONTRACT_VERSION = "r1d/1"
_SHA = re.compile(r"[0-9a-f]{64}")

RefusalCode = Literal[
    "fora_de_escopo",
    "run_divergente",
    "item_ausente",
    "item_duplicado",
    "tentativa_ausente",
    "tentativa_duplicada",
    "tentativa_nao_concluida",
    "sem_resultado",
    "opcoes_incompletas",
    "ambiguo",
    "resultado_ausente",
    "resultado_duplicado",
    "vinculo_divergente",
    "hash_invalido",
    "hash_divergente",
]


class ReviewTask(BaseModel):
    """O que a revisão pede, congelado antes de olhar a fila (ids completos)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: str = CONTRACT_VERSION
    task_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    export_id: str = Field(min_length=1)
    export_code: str = Field(min_length=1)
    item_code: str = Field(min_length=1)
    block_id: str = Field(min_length=1)
    attempt_id: str = Field(min_length=1)
    mode: Literal["unico", "conjunto"] = "unico"
    expected_result_id: str | None = None
    expected_sha256: str | None = None


@dataclass(frozen=True)
class ReviewTarget:
    contract_version: str
    task: ReviewTask
    result_id: str
    sha256: str
    size_bytes: int
    media_kind: str


@dataclass(frozen=True)
class ReviewRefusal:
    code: RefusalCode
    message: str


def _sha_ok(value: str | None) -> bool:
    return isinstance(value, str) and _SHA.fullmatch(value) is not None


def select_review_target(
    task: ReviewTask, run: AssetRunView, results: list[GenerationResultView]
) -> ReviewTarget | ReviewRefusal:
    """Alvo exato ou recusa com o motivo — em ordem: escopo, fila, item, tentativa, opções, resultado e hashes."""
    if task.contract_version != CONTRACT_VERSION:
        return ReviewRefusal("fora_de_escopo", f"contrato {task.contract_version} ≠ {CONTRACT_VERSION}")
    if run.source != "scene_video" or task.mode != "unico":
        return ReviewRefusal(
            "fora_de_escopo",
            f"só vídeo de cena em modo único neste recorte (fila {run.source}, modo {task.mode})",
        )
    if task.expected_sha256 is not None and not _sha_ok(task.expected_sha256):
        return ReviewRefusal("hash_invalido", "SHA-256 esperado da tarefa malformado")
    for name, got, want in (
        ("fila", run.id, task.run_id),
        ("projeto", run.project_id, task.project_id),
        ("pacote", run.export_id, task.export_id),
        ("código do pacote", run.export_code, task.export_code),
    ):
        if got != want:
            return ReviewRefusal("run_divergente", f"{name} da fila {got} ≠ {want} da tarefa")
    items = [i for i in run.items if i.item_code == task.item_code]
    if not items:
        return ReviewRefusal("item_ausente", f"item {task.item_code} não está na fila {run.id}")
    if len(items) > 1:
        return ReviewRefusal("item_duplicado", f"item {task.item_code} aparece {len(items)} vezes na fila")
    item = items[0]
    if item.block_id != task.block_id:
        return ReviewRefusal(
            "vinculo_divergente", f"item {task.item_code} é do bloco {item.block_id}, não {task.block_id}"
        )
    attempts = [a for a in item.attempts if a.id == task.attempt_id]
    if not attempts:
        return ReviewRefusal(
            "tentativa_ausente", f"tentativa {task.attempt_id} não está no item {task.item_code}"
        )
    if len(attempts) > 1:
        return ReviewRefusal("tentativa_duplicada", f"tentativa {task.attempt_id} repetida no item")
    attempt = attempts[0]
    if attempt.state != "done":
        return ReviewRefusal("tentativa_nao_concluida", f"tentativa {attempt.id} em {attempt.state}")
    options = attempt.results
    if not options:
        return ReviewRefusal("sem_resultado", "a tentativa não trouxe resultado")
    linked = [o for o in options if o.result_id]
    if not linked:
        return ReviewRefusal("opcoes_incompletas", "nenhuma opção da tentativa tem resultado importado")
    if any(not _sha_ok(o.sha256) for o in linked):
        return ReviewRefusal("opcoes_incompletas", "opção vinculada sem SHA-256 válido")
    by_id: dict[str, str] = {}
    for option in linked:
        rid, sha = str(option.result_id), str(option.sha256)
        if by_id.get(rid, sha) != sha:  # nunca sobrescrever: o mesmo id com dois SHA é contradição
            return ReviewRefusal("resultado_duplicado", f"resultado {rid} com SHA contraditório nas opções")
        by_id[rid] = sha
    unlinked = len(options) - len(linked)
    if task.expected_result_id is not None:
        if task.expected_result_id not in by_id:
            return ReviewRefusal(
                "vinculo_divergente", f"resultado esperado {task.expected_result_id} não é desta tentativa"
            )
        chosen = task.expected_result_id
    elif len(by_id) > 1:
        return ReviewRefusal("ambiguo", f"{len(by_id)} resultados distintos na tentativa, sem id esperado")
    elif unlinked:  # a opção sem vínculo pode ser a verdadeira: não reduzir em silêncio a um alvo
        return ReviewRefusal(
            "opcoes_incompletas", f"{unlinked} opção(ões) sem resultado importado ao lado do único"
        )
    else:
        chosen = next(iter(by_id))
    option_sha = by_id[chosen]
    rows = [r for r in results if r.id == chosen]
    if not rows:
        return ReviewRefusal("resultado_ausente", f"resultado {chosen} não está na lista do projeto")
    if len(rows) > 1:
        return ReviewRefusal("resultado_duplicado", f"resultado {chosen} aparece {len(rows)} vezes na lista")
    row = rows[0]
    for name, got, want in (
        ("projeto", row.project_id, task.project_id),
        ("pacote", row.export_id, task.export_id),
        ("código do pacote", row.export_code, task.export_code),
        ("item", row.item_code, task.item_code),
        ("bloco", row.block_id, task.block_id),
        ("tipo de mídia", row.media_kind, "video"),
    ):
        if got != want:
            return ReviewRefusal("vinculo_divergente", f"{name} do resultado {got} ≠ {want}")
    if not _sha_ok(row.sha256) or not _sha_ok(option_sha):
        return ReviewRefusal("hash_invalido", "SHA-256 do resultado ou da opção malformado")
    if row.sha256 != option_sha:
        return ReviewRefusal("hash_divergente", "SHA-256 do resultado ≠ o da opção da tentativa")
    if task.expected_sha256 is not None and row.sha256 != task.expected_sha256:
        return ReviewRefusal("hash_divergente", "SHA-256 do resultado ≠ o esperado pela tarefa")
    return ReviewTarget(CONTRACT_VERSION, task, row.id, row.sha256, row.size_bytes, row.media_kind)
