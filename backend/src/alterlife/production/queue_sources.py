"""Origem dos itens da fila do Flow (modo direto): de onde vêm o texto, as imagens anexadas e o motivo de bloqueio.

Três origens, com o mesmo caminho de envio (leitura da caixa, anexos conferidos, Enter confiável, pertencimento pelo
histórico, download do arquivo exibido):

- ``asset``: pacote de imagens da Biblioteca (personagem, aparência, cenário, objeto) — o resultado vira tentativa do
  item, ligada à ficha;
- ``scene_image``: pacote de imagens das CENAS — em especial o QUADRO inicial (ou final) da cena, montado do roteiro de
  produção aprovado (o instante de “Começa:”, quem aparece, o cenário e o enquadramento) com as imagens aprovadas do
  elenco como apoio. O resultado volta como resultado da cena (revisão na tela da cena) e, aprovado, é o Início do vídeo;
- ``scene_video``: pacote de vídeo das cenas. Em **Frames** (o padrão), anexa o quadro inicial APROVADO da cena como
  Início (e o final aprovado como Fim, se houver); em **Elementos**, as imagens do elenco do pacote.

Nada aqui envia: só lê o que já foi exportado e aprovado. Cadastro paralelo nenhum — o quadro é um pacote de imagem
da cena (``flow_exports.frame``) e o resultado aprovado é um resultado da cena.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from ..domain.errors import NotFound
from ..exports.storyboard import slugify
from ..library.asset_prompts import list_asset_exports
from ..prompts.package_text import INPUTS_PREFIX
from ..storage.database import Database
from ..storage.media import MediaStore
from .flow import list_flow_exports
from .queue import _asset_bytes, _assets

SOURCES = ("asset", "scene_image", "scene_video")
SOURCE_LABELS = {
    "asset": "pacote de imagens da Biblioteca",
    "scene_image": "quadros das cenas (imagem)",
    "scene_video": "vídeo das cenas",
}
FRAME_SLOTS = {"inicio": "Início", "fim": "Fim"}


@dataclass
class SourceRef:
    index: int
    entity_name: str
    variant_name: str | None
    role_label: str
    sha256: str
    upload_name: str
    asset_id: str | None = None  # imagem da Biblioteca (assets)
    result_id: str | None = None  # quadro aprovado (generation_results)
    slot: str | None = None  # Frames: "inicio" | "fim"
    pinned: bool = False  # quadro fixado no pacote (versão exata)
    frame: str | None = None  # quadro fixado: "inicio" (Quadro A) | "fim" (Quadro B)

    def as_dict(self) -> dict:
        return {
            "index": self.index, "entity_name": self.entity_name, "variant_name": self.variant_name,
            "role_label": self.role_label, "sha256": self.sha256, "upload_name": self.upload_name,
            "asset_id": self.asset_id, "result_id": self.result_id, "slot": self.slot, "pinned": self.pinned,
            "frame": self.frame,
        }  # fmt: skip


@dataclass
class SourceItem:
    code: str
    file_prefix: str
    label: str
    text: str
    entity_name: str
    variant_name: str | None = None
    entity_id: str | None = None
    variant_id: str | None = None
    block_id: str | None = None
    block_position: int | None = None
    planned_duration_us: int | None = None
    refs: list[SourceRef] = field(default_factory=list)
    problem: str | None = None  # por que não pode ir agora (desatualizado, substituído, sem quadro aprovado…)


@dataclass
class Source:
    kind: str
    export_id: str
    code: str
    items: dict[str, SourceItem]
    frame: str | None = None
    video_mode: str | None = None  # vídeo: o modo do pacote (ou o escolhido na fila, para pacote sem modo)


def _upload(who: str, sha256: str, file: str | None) -> str:
    """Nome do arquivo no Flow: inclui o hash do conteúdo (reaproveitar pelo nome sem trocar uma imagem por outra)."""
    suffix = (PurePosixPath(file or "x.jpg").suffix or ".jpg").lower()
    return f"alterlife-{slugify(who) or 'apoio'}-{sha256[:10]}{suffix}"


def _cap(text: str) -> str:
    return f"{text[:1].upper()}{text[1:]}"


def _asset_source(db: Database, store: MediaStore, project_id: str, export_id: str) -> Source:
    export = next((x for x in list_asset_exports(db, store, project_id) if x.id == export_id), None)
    if export is None:
        raise NotFound("Pacote de imagens não encontrado neste projeto.", export_id=export_id)
    items: dict[str, SourceItem] = {}
    for item in export.items:
        problem = None
        if export.superseded_by and item.replaced_by:
            problem = f"O pacote foi substituído pelo {export.superseded_by_code}: gere por ele."
        elif item.stale_reason:
            problem = f"{_cap(item.stale_reason)}. Monte um pacote novo."
        refs = [
            SourceRef(
                index=n, entity_name=s.entity_name, variant_name=s.variant_name, role_label=s.role_label,
                sha256=s.sha256, asset_id=s.asset_id,
                upload_name=_upload(f"{s.entity_name} {s.variant_name or 'principal'}", s.sha256, s.file),
            )
            for n, s in enumerate(item.support)
        ]  # fmt: skip
        items[item.code] = SourceItem(
            code=item.code, file_prefix=item.file_prefix, label=item.label, text=item.text,
            entity_name=item.entity_name, variant_name=item.variant_name, entity_id=item.entity_id,
            variant_id=item.variant_id, refs=refs, problem=problem,
        )  # fmt: skip
    return Source("asset", export.id, export.code, items)


def approved_frame(conn: sqlite3.Connection, block_id: str, which: str) -> sqlite3.Row | None:
    """O quadro (início ou fim) APROVADO mais recente da cena: resultado de imagem de um pacote de quadro. A coluna
    ``continuation_json`` traz a proveniência quando o quadro veio do “continuar deste vídeo” (F2-34)."""
    return conn.execute(
        "SELECT r.*, e.code AS export_code, i.prompt_id, i.prompt_revision, "
        "json_extract(e.manifest_json, '$.continuation') AS continuation_json FROM generation_results r "
        "JOIN flow_export_items i ON i.export_id = r.export_id AND i.item_code = r.item_code "
        "JOIN flow_exports e ON e.id = r.export_id "
        "WHERE i.block_id = ? AND e.frame = ? AND r.status = 'approved' AND r.media_kind = 'image' "
        "ORDER BY r.decided_at DESC LIMIT 1",
        (block_id, which),
    ).fetchone()


# F2-24, trava no envio: um item de VÍDEO só vai ao Flow com o quadro anexado aprovado AGORA (C02, ep. 4: o quadro
# foi rejeitado depois de o pacote ser montado e o vídeo foi enviado com ele).
FRAME_LOCK_CODE = "start_frame_not_approved"
FRAME_LOCK_PREFIX = "Quadro não aprovado agora"
FRAME_NAMES = {"inicio": "Quadro A (inicial)", "fim": "Quadro B (final)"}


def frame_now_problem(
    conn: sqlite3.Connection, result_id: str, block_id: str | None, role: str
) -> str | None:
    """Por que o quadro fixado não está aprovado AGORA (None = está): rejeitado, substituído, de volta à revisão, ou
    desatualizado (outro quadro foi aprovado depois e o vigente da cena é outro)."""
    row = conn.execute("SELECT * FROM generation_results WHERE id = ?", (result_id,)).fetchone()
    if row is None:
        return "não existe mais no estúdio"
    if row["status"] == "rejected":
        author = (json.loads(row["review_json"] or "{}").get("author") or {}) if row["review_json"] else {}
        who = row["decided_by"] or "um revisor"
        if author.get("agent"):
            who += f" (agente: {author['agent']})"
        return f"foi rejeitado por {who}" + (f" — “{row['decision_note']}”" if row["decision_note"] else "")
    if row["status"] == "superseded":
        return "foi substituído por outro quadro"
    if row["status"] != "approved":
        return "voltou para a revisão (não está aprovado)"
    current = approved_frame(conn, block_id, role) if block_id else None
    if current is None or current["id"] != result_id:
        return "está desatualizado: outro quadro foi aprovado depois e é ele o vigente da cena"
    return None


def frame_lock(conn: sqlite3.Connection, item: SourceItem | None) -> str | None:
    """Trava no envio (vídeo): o motivo, começando por ``FRAME_LOCK_PREFIX``, ou None. Nada é enviado com ela."""
    if item is None:
        return None
    for ref in item.refs:
        if not ref.frame or not ref.result_id:
            continue
        if problem := frame_now_problem(conn, ref.result_id, item.block_id, ref.frame):
            return (
                f"{FRAME_LOCK_PREFIX}: o {FRAME_NAMES.get(ref.frame, 'quadro')} anexado ao item {item.code} "
                f"(sha256 {ref.sha256[:10]}…) {problem}. Nada foi enviado: aprove um quadro NOVO na tela da cena e "
                "monte um pacote novo."
            )
    return None


def lock_code(reason: str | None) -> str | None:
    """Código próprio do motivo de bloqueio (o motivo fica gravado como texto no item da fila)."""
    return FRAME_LOCK_CODE if (reason or "").startswith(FRAME_LOCK_PREFIX) else None


def _scene_source(db: Database, project_id: str, export_id: str, kind: str, video_mode: str | None) -> Source:
    export = next((x for x in list_flow_exports(db, project_id) if x.id == export_id), None)
    if export is None:
        raise NotFound("Pacote das cenas não encontrado neste projeto.", export_id=export_id)
    want = "image" if kind == "scene_image" else "video"
    if export.media_kind != want:
        raise NotFound(f"O pacote {export.code} não é de {'imagem' if want == 'image' else 'vídeo'}.",
                       export_id=export_id)  # fmt: skip
    items: dict[str, SourceItem] = {}
    with db.read() as conn:
        for item in export.items:
            problem = None
            if export.continuation:
                problem = (
                    "Quadro de continuação: foi extraído do vídeo aprovado de outra cena (“continuar deste vídeo”) e já "
                    "está aprovado. Não vai ao Flow: nada a gerar."
                )
            elif export.superseded_by:
                problem = f"O pacote foi substituído pelo {export.superseded_by_code}: gere por ele."
            elif item.stale_reason:
                problem = f"{_cap(item.stale_reason)}."
            what = (
                f"{'Quadro inicial' if export.frame == 'inicio' else 'Quadro final'} da cena"
                if export.frame
                else ("Imagem da cena" if want == "image" else "Vídeo da cena")
            )
            label = f"{what} {item.block_position:02d} — {item.block_title}"
            refs: list[SourceRef] = []
            mode = export.video_mode or video_mode
            if kind == "scene_video":
                # O vídeo usa SÓ os quadros fixados no pacote (versão exata): nada é escolhido na hora da fila.
                if not item.pinned_frames and problem is None:
                    problem = (
                        "Pacote anterior a 04/10/2026, sem versões fixadas dos quadros: monte um pacote novo (o quadro "
                        "aprovado não é escolhido na hora, para não trocar a imagem em silêncio)."
                    )
                for pin in item.pinned_frames:
                    if mode == "Elementos" and pin.role != "inicio":
                        continue
                    refs.append(SourceRef(
                        index=len(refs), entity_name=f"{FRAME_SLOTS[pin.role]} da cena {item.block_position:02d}",
                        variant_name=None,
                        role_label=(
                            "Último quadro do vídeo da cena anterior (continua desta pose, sem corte)"
                            if pin.continuation and pin.role == "inicio"
                            else "Quadro inicial aprovado (referência principal)" if mode == "Elementos"
                            else f"{FRAME_SLOTS[pin.role]} (Frames)"
                        ),
                        sha256=pin.sha256,
                        upload_name=_upload(f"quadro {pin.role} cena {item.block_position:02d}", pin.sha256, None),
                        result_id=pin.result_id, slot=pin.role if mode == "Frames" else None, pinned=True,
                        frame=pin.role,
                    ))  # fmt: skip
                if mode == "Elementos":
                    for r in item.reference_versions:
                        refs.append(SourceRef(
                            index=len(refs), entity_name=r.entity_name, variant_name=r.variant_name,
                            role_label=r.role_label, sha256=r.sha256, asset_id=r.asset_id,
                            upload_name=_upload(f"{r.entity_name} {r.variant_name or 'principal'}", r.sha256, r.file),
                        ))  # fmt: skip
            else:
                pinned_start = next((p for p in item.pinned_frames if p.role == "inicio"), None)
                start = None
                if pinned_start is not None:
                    refs.append(SourceRef(
                        index=0, entity_name=f"Quadro inicial aprovado da cena {item.block_position:02d}",
                        variant_name=None, role_label="Quadro inicial aprovado (o final parte dele)",
                        sha256=pinned_start.sha256,
                        upload_name=_upload(f"quadro inicio cena {item.block_position:02d}", pinned_start.sha256, None),
                        result_id=pinned_start.result_id, pinned=True, frame="inicio",
                    ))  # fmt: skip
                elif (
                    export.frame == "fim" and INPUTS_PREFIX not in item.text
                ):  # pacote de quadro final anterior a 04/10/2026: como era (com o aviso). Desde a F2-25 o texto lista os
                    # anexos (INPUTS): o que ele não lista não é anexado.
                    start = approved_frame(conn, item.block_id, "inicio")
                if start is not None:
                    # Quadro final: o inicial aprovado vai primeiro (o texto do pacote diz “a primeira imagem anexada”).
                    refs.append(SourceRef(
                        index=0, entity_name=f"Quadro inicial aprovado da cena {item.block_position:02d}",
                        variant_name=None, role_label="Quadro inicial aprovado (o final parte dele)",
                        sha256=start["sha256"],
                        upload_name=_upload(f"quadro inicio cena {item.block_position:02d}", start["sha256"],
                                            start["relative_path"]),
                        result_id=start["id"],
                    ))  # fmt: skip
                for r in item.reference_versions:
                    refs.append(SourceRef(
                        index=len(refs), entity_name=r.entity_name, variant_name=r.variant_name, role_label=r.role_label,
                        sha256=r.sha256, asset_id=r.asset_id,
                        upload_name=_upload(f"{r.entity_name} {r.variant_name or 'principal'}", r.sha256, r.file),
                    ))  # fmt: skip
            items[item.code] = SourceItem(
                code=item.code, file_prefix=item.file_prefix, label=label, text=item.text,
                entity_name=item.block_title, block_id=item.block_id, block_position=item.block_position,
                planned_duration_us=item.planned_duration_us, refs=refs, problem=problem,
            )  # fmt: skip
    return Source(
        kind, export.id, export.code, items, frame=export.frame, video_mode=export.video_mode or video_mode
    )


def load_source(
    db: Database, store: MediaStore, project_id: str, kind: str, export_id: str, video_mode: str | None = None
) -> Source:
    if kind == "asset":
        return _asset_source(db, store, project_id, export_id)
    return _scene_source(db, project_id, export_id, kind, video_mode)


def ref_bytes(conn: sqlite3.Connection, store: MediaStore, project_id: str, ref: dict) -> bytes | None:
    """Os bytes de uma imagem anexada: da Biblioteca (asset) ou de um quadro aprovado (resultado da cena)."""
    if ref.get("result_id"):
        row = conn.execute(
            "SELECT relative_path FROM generation_results WHERE id = ?", (ref["result_id"],)
        ).fetchone()
        if row is None:
            return None
        path = store.resolve(project_id=project_id, storage="project", relative_path=row["relative_path"],
                             linked_root=None)  # fmt: skip
        return path.read_bytes() if path.is_file() else None
    assets, roots = _assets(conn, project_id)
    return _asset_bytes(store, assets, roots, ref.get("asset_id") or "")


def ref_problem(conn: sqlite3.Connection, store: MediaStore, project_id: str, item: SourceItem) -> str | None:
    """A imagem anexada sumiu ou mudou depois do pacote (ou do quadro aprovado)?"""
    for ref in item.refs:
        data = ref_bytes(conn, store, project_id, ref.as_dict())
        if data is None:
            return f"A imagem “{ref.entity_name}” sumiu da pasta do projeto."
        if hashlib.sha256(data).hexdigest() != ref.sha256:
            return f"A imagem “{ref.entity_name}” mudou depois do pacote. Monte um pacote novo."
    return None


def manifest_text(conn: sqlite3.Connection, kind: str, export_id: str, code: str) -> dict:
    """O item como foi gravado no pacote (texto exato que vai ao Flow e o que identifica o item)."""
    table = "asset_exports" if kind == "asset" else "flow_exports"
    row = conn.execute(f"SELECT manifest_json FROM {table} WHERE id = ?", (export_id,)).fetchone()  # noqa: S608
    items = {i["code"]: i for i in json.loads(row["manifest_json"]).get("items", [])} if row else {}
    return items.get(code, {})


def export_code(conn: sqlite3.Connection, kind: str, export_id: str) -> str:
    table = "asset_exports" if kind == "asset" else "flow_exports"
    row = conn.execute(f"SELECT code FROM {table} WHERE id = ?", (export_id,)).fetchone()  # noqa: S608
    return row["code"] if row else "?"
