"""F2-34 — “continuar deste vídeo”: a cena B continua do último quadro nítido do vídeo da cena A.

- **Origem**: um resultado de VÍDEO da cena, aprovado — revisão concluída ou uso provisório escolhido pelo revisor
  (pessoa ou agente). Nada é gerado: o quadro é extraído do arquivo que já está no estúdio.
- **Quadro**: o mais nítido dos últimos 0,5 s (``continuation_media``); o instante, a nitidez de cada candidato e o
  escolhido ficam registrados.
- **Cena B**: a indicada, ou — na obra autoral — uma cena nova logo depois de A no roteiro autoral (mesmo elenco,
  cenário, objetos e aparências; Ação vazia, para o roteiro dizer o que acontece a seguir; mesma duração planejada).
- **Quadro inicial aprovado de B**: pelo caminho de sempre — um pacote de QUADRO da cena (``flow_exports.frame =
  'inicio'``) registrado pelo estúdio (não vai ao Flow: o manifesto traz ``continuation``) e o resultado de imagem
  aprovado ligado a ele, em uso provisório (a conferência de identidade de cada personagem, F2-24, continua pedida).
  Assim o pacote de vídeo, a fila, a trava do envio e a rotina usam o quadro sem cadastro paralelo.
- **Proveniência e emenda**: ``scene_continuations`` (resultado de origem, instante e sha256 do quadro, como foi
  escolhido; corte seco ou fusão de 2–4 quadros na montagem).
"""

from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import uuid
import zipfile
from pathlib import Path
from typing import Any

from .. import __version__
from ..authored.origin import project_origin
from ..config import Settings
from ..domain.authored import MAX_SCENE_US, MIN_SCENE_US, PlannedScene
from ..domain.continuation import (
    CONTINUATION_TITLE_SUFFIX,
    JUMP_SMOOTH,
    JUMP_WARN,
    ChainLink,
    ClipJoin,
    ContinuationChain,
    ContinuationCreate,
    ContinuationCreated,
    ContinuationJunction,
    ContinuationsView,
    ContinuationView,
    FrameSelectionView,
    JoinChoice,
    JoinView,
    JunctionMeasure,
    SceneContinuation,
    join_label,
)
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict, ToolUnavailable
from ..domain.production import FLOW_EXPORT_FORMAT, FlowExportItem
from ..domain.timecode import format_seconds_ptbr
from ..library.images import inspect_image
from ..media.probe import find_ffmpeg
from ..prompts.service import prompt_view_in
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from . import continuation_media as media
from .flow import _check_project, _export_view, _new_code, _positions, _supersede_older, approved_results

NOT_TO_GENERATE = (
    "Quadro de continuação extraído do vídeo aprovado de outra cena: não vai ao Flow, nada a gerar."
)
README = """Quadro de continuação — {name}

Registrado pelo AlterLife Studio {version} em {when} (“continuar deste vídeo”, F2-34). NADA A GERAR.

O arquivo {frame} é o último quadro nítido ({time}) do vídeo aprovado da cena {source:02d} (resultado {result},
sha256 {sha}). Ele é o QUADRO INICIAL APROVADO da cena {target:02d}: o vídeo dela continua exatamente desta pose,
sem corte. Escolha: {how}
"""


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def _code(position: int | None) -> str:
    return f"C{position:02d}" if position else "C??"


# ------------------------------------------------------------------ leitura


def _rows(conn: sqlite3.Connection, project_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM scene_continuations WHERE project_id = ? ORDER BY created_at, rowid", (project_id,)
    ).fetchall()


def _blocks(conn: sqlite3.Connection, project_id: str) -> dict[str, sqlite3.Row]:
    return {
        r["id"]: r
        for r in conn.execute(
            "SELECT id, title, scene_key, deleted FROM storyboard_blocks WHERE project_id = ?", (project_id,)
        )
    }


def _start_frame(conn: sqlite3.Connection, block_id: str) -> sqlite3.Row | None:
    from .queue_sources import approved_frame  # noqa: PLC0415 - queue_sources importa flow

    return approved_frame(conn, block_id, "inicio")


def _inactive_reason(conn: sqlite3.Connection, row: sqlite3.Row, start: sqlite3.Row | None) -> str | None:
    if start is not None and start["id"] == row["frame_result_id"]:
        return None
    frame = conn.execute(
        "SELECT status FROM generation_results WHERE id = ?", (row["frame_result_id"],)
    ).fetchone()
    if frame is not None and frame["status"] == "rejected":
        return "o quadro de continuação foi rejeitado"
    if frame is not None and frame["status"] == "superseded":
        return "o quadro de continuação foi substituído por outro quadro inicial"
    return "outro quadro inicial foi aprovado depois: a cena não continua mais deste vídeo"


def _view(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    positions: dict[str, int],
    blocks: dict[str, sqlite3.Row],
    approved: dict[str, sqlite3.Row],
) -> ContinuationView:
    start = _start_frame(conn, row["block_id"])
    reason = _inactive_reason(conn, row, start)
    if row["block_id"] not in positions and reason is None:
        reason = "a cena não existe mais"
    a_now = approved.get(row["source_block_id"])
    return ContinuationView(
        id=row["id"], project_id=row["project_id"], block_id=row["block_id"],
        block_position=positions.get(row["block_id"]),
        block_title=blocks[row["block_id"]]["title"] if row["block_id"] in blocks else "",
        source_block_id=row["source_block_id"], source_position=positions.get(row["source_block_id"]),
        source_title=blocks[row["source_block_id"]]["title"] if row["source_block_id"] in blocks else "",
        source_result_id=row["source_result_id"], source_sha256=row["source_sha256"],
        source_current=a_now is not None and a_now["id"] == row["source_result_id"],
        frame_result_id=row["frame_result_id"], frame_sha256=row["frame_sha256"], frame_time_us=row["frame_time_us"],
        selection=FrameSelectionView(**json.loads(row["selection_json"])),
        frame_url=f"/api/flow-results/{row['frame_result_id']}/content",
        created_scene=bool(row["created_scene"]), active=reason is None, inactive_reason=reason,
        join=JoinView(mode=row["join_mode"], frames=row["join_frames"],
                      label=join_label(row["join_mode"], row["join_frames"]), actor=row["join_actor"],
                      at=row["join_at"]),
        actor=row["actor"], actor_kind=row["actor_kind"], created_at=row["created_at"],
    )  # fmt: skip


def active_rows(conn: sqlite3.Connection, project_id: str) -> dict[str, sqlite3.Row]:
    """Cena B → a continuação vigente (o quadro dela ainda é o quadro inicial aprovado de B)."""
    out: dict[str, sqlite3.Row] = {}
    for row in _rows(conn, project_id):
        start = _start_frame(conn, row["block_id"])
        if start is not None and start["id"] == row["frame_result_id"]:
            out[row["block_id"]] = row
    return out


def clip_joins(conn: sqlite3.Connection, project_id: str) -> dict[str, ClipJoin]:
    """Para a montagem: cena B → como ela entra depois de A (corte seco ou fusão) e se o vídeo de A é o de origem."""
    rows = active_rows(conn, project_id)
    if not rows:
        return {}
    approved = approved_results(conn, project_id, include_stale=True)
    return {
        block_id: ClipJoin(
            continuation_id=row["id"],
            from_block_id=row["source_block_id"],
            mode=row["join_mode"],
            frames=row["join_frames"],
            label=join_label(row["join_mode"], row["join_frames"]),
            exact=(a := approved.get(row["source_block_id"])) is not None
            and a["id"] == row["source_result_id"],
        )  # fmt: skip
        for block_id, row in rows.items()
    }


def _chains(active: dict[str, sqlite3.Row], positions: dict[str, int], blocks: dict[str, sqlite3.Row]):
    prev = {b: r["source_block_id"] for b, r in active.items()}
    nexts: dict[str, list[str]] = {}
    for b, a in prev.items():
        nexts.setdefault(a, []).append(b)

    def link(block_id: str) -> ChainLink:
        position = positions.get(block_id) or 0
        return ChainLink(block_id=block_id, position=position, code=_code(position),
                         title=blocks[block_id]["title"] if block_id in blocks else "")  # fmt: skip

    def chain(path: list[str]) -> ContinuationChain:
        links = [link(b) for b in path]
        return ContinuationChain(links=links, label="continua de " + " → ".join(x.code for x in links))

    return prev, nexts, chain


def chains(conn: sqlite3.Connection, project_id: str) -> list[ContinuationChain]:
    """Correntes do projeto: da primeira cena até cada última (cada uma continua da anterior)."""
    active = active_rows(conn, project_id)
    positions, blocks = _positions(conn, project_id), _blocks(conn, project_id)
    prev, nexts, chain = _chains(active, positions, blocks)
    out: list[ContinuationChain] = []
    roots = sorted({a for a in nexts if a not in prev} or set(), key=lambda b: positions.get(b, 0))

    def walk(path: list[str]) -> None:
        children = [c for c in nexts.get(path[-1], []) if c not in path]
        if not children:
            out.append(chain(path))
        for c in sorted(children, key=lambda b: positions.get(b, 0)):
            walk([*path, c])

    for root in roots:
        walk([root])
    return out


def chain_of(conn: sqlite3.Connection, project_id: str, block_id: str) -> ContinuationChain | None:
    """A corrente que passa pela cena: para trás até a primeira; para a frente enquanto houver uma só seguinte."""
    active = active_rows(conn, project_id)
    positions, blocks = _positions(conn, project_id), _blocks(conn, project_id)
    prev, nexts, chain = _chains(active, positions, blocks)
    path = [block_id]
    while path[0] in prev and prev[path[0]] not in path:
        path.insert(0, prev[path[0]])
    while len(nexts.get(path[-1], [])) == 1 and nexts[path[-1]][0] not in path:
        path.append(nexts[path[-1]][0])
    return chain(path) if len(path) > 1 else None


def list_continuations(
    db: Database, store: MediaStore, project_id: str, settings: Settings | None = None
) -> ContinuationsView:
    """Continuações do projeto (vigentes e históricas), as correntes e as emendas na montagem. Com ``settings``, mede o
    salto de cada emenda (FFmpeg); sem, só o resto."""
    from ..timeline.service import get_timeline  # noqa: PLC0415 - a linha do tempo importa este módulo

    with db.read() as conn:
        _check_project(conn, project_id)
        positions, blocks = _positions(conn, project_id), _blocks(conn, project_id)
        approved = approved_results(conn, project_id, include_stale=True)
        views = [_view(conn, r, positions, blocks, approved) for r in _rows(conn, project_id)]
        found = chains(conn, project_id)
    junctions = _junctions(db, store, project_id, [v for v in views if v.active], settings, get_timeline)
    return ContinuationsView(project_id=project_id, continuations=views, chains=found, junctions=junctions)


def _measure(
    store: MediaStore,
    settings: Settings | None,
    project_id: str,
    a: Any,
    b: Any,
    rows: dict[str, sqlite3.Row],
) -> JunctionMeasure:
    a_end, b_start = a.source_out_us, b.source_in_us
    if settings is None:
        return JunctionMeasure(jump=None, level="nao_medido", a_time_us=a_end, b_time_us=b_start,
                               reason="medida só na leitura completa")  # fmt: skip
    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        return JunctionMeasure(jump=None, level="nao_medido", a_time_us=a_end, b_time_us=b_start,
                               reason="FFmpeg não encontrado")  # fmt: skip
    ra, rb = rows.get(a.result_id or ""), rows.get(b.result_id or "")
    if ra is None or rb is None or a.media_kind != "video" or b.media_kind != "video":
        return JunctionMeasure(
            jump=None, level="nao_medido", reason="as duas cenas precisam de vídeo aprovado"
        )
    pa = store.resolve(
        project_id=project_id, storage="project", relative_path=ra["relative_path"], linked_root=None
    )
    pb = store.resolve(
        project_id=project_id, storage="project", relative_path=rb["relative_path"], linked_root=None
    )
    if not pa.is_file() or not pb.is_file():
        return JunctionMeasure(jump=None, level="nao_medido", reason="arquivo de vídeo ausente")
    size = media.jump_size(ra["width"], ra["height"])
    try:
        last = media.last_frame_before(ffmpeg, pa, ra["sha256"], a_end, size)
        first = media.frame_at(ffmpeg, pb, rb["sha256"], b_start, size)
        jump = media.difference(last, first)
    except Exception as exc:  # noqa: BLE001 - a medida é uma pista; a falha vira o motivo, nada é gravado
        return JunctionMeasure(jump=None, level="nao_medido", a_time_us=a_end, b_time_us=b_start,
                               reason=f"não foi possível medir: {getattr(exc, 'message', exc)}")  # fmt: skip
    level = "suave" if jump <= JUMP_SMOOTH else "visivel" if jump <= JUMP_WARN else "grande"
    return JunctionMeasure(jump=round(jump, 4), level=level, a_time_us=a_end, b_time_us=b_start)  # type: ignore[arg-type]


def _junctions(db, store, project_id, active: list[ContinuationView], settings, get_timeline):
    if not active:
        return []
    timeline = get_timeline(db, store, project_id)
    ordered = sorted(timeline.clips, key=lambda c: c.timeline_start_us)
    index = {c.block_id: i for i, c in enumerate(ordered)}
    ids = sorted({c.result_id for c in ordered if c.result_id})
    with db.read() as conn:
        marks = ",".join("?" for _ in ids)
        rows = {
            r["id"]: r
            for r in conn.execute(f"SELECT * FROM generation_results WHERE id IN ({marks})", ids)  # noqa: S608
        } if ids else {}  # fmt: skip
    out: list[ContinuationJunction] = []
    for v in active:
        ia, ib = index.get(v.source_block_id), index.get(v.block_id)
        if ia is None or ib is None:
            continue
        a, b = ordered[ia], ordered[ib]
        adjacent = ib == ia + 1
        exact = a.result_id == v.source_result_id
        measure = (
            _measure(store, settings, project_id, a, b, rows)
            if adjacent
            else JunctionMeasure(
                jump=None, level="nao_medido", reason="as cenas não estão vizinhas na montagem"
            )
        )
        warnings = []
        if not adjacent:
            warnings.append(
                f"{_code(v.block_position)} continua de {_code(v.source_position)}, mas as duas não estão vizinhas na "
                "montagem: a emenda não acontece."
            )
        if not exact:
            warnings.append(
                f"O vídeo aprovado de {_code(v.source_position)} não é mais o de onde o quadro saiu: a pose de "
                f"{_code(v.block_position)} pode não bater. Continue de novo a partir do vídeo novo."
            )
        if measure.level == "grande":
            warnings.append(
                f"Salto grande na emenda {_code(v.source_position)} → {_code(v.block_position)} (diferença "
                f"{measure.jump:.0%} entre o último quadro de {_code(v.source_position)} e o primeiro de "
                f"{_code(v.block_position)}): assista à passagem; uma fusão de 2 a 4 quadros suaviza, mas não "
                "corrige pose diferente."
            )
        hint = None
        if adjacent and exact and a.media_kind == "video" and v.frame_time_us + 34_000 < a.source_out_us:
            hint = (
                f"O quadro saiu de {_s(v.frame_time_us)} e {_code(v.source_position)} vai até "
                f"{_s(a.source_out_us)} na montagem: cortar a saída de {_code(v.source_position)} em "
                f"{_s(v.frame_time_us + 33_334)} (montagem fina) emenda exatamente na pose do quadro."
            )
        out.append(ContinuationJunction(
            continuation_id=v.id, before_block_id=v.source_block_id, after_block_id=v.block_id,
            before_position=v.source_position or 0, after_position=v.block_position or 0, adjacent=adjacent,
            exact=exact, join=v.join, measure=measure, warning=" ".join(warnings) or None, cut_hint=hint,
        ))  # fmt: skip
    return out


def scene_continuation(db: Database, store: MediaStore, project_id: str, block_id: str) -> SceneContinuation:
    """Tela da cena: a continuação vigente da cena (de onde ela continua), as que continuam dela e a corrente."""
    with db.read() as conn:
        _check_project(conn, project_id)
        block = conn.execute(
            "SELECT 1 FROM storyboard_blocks WHERE id = ? AND project_id = ?", (block_id, project_id)
        ).fetchone()
        if block is None:
            raise NotFound("Cena não encontrada neste projeto.", block_id=block_id)
        positions, blocks = _positions(conn, project_id), _blocks(conn, project_id)
        approved = approved_results(conn, project_id, include_stale=True)
        active = active_rows(conn, project_id)
        here = active.get(block_id)
        following = [r for b, r in active.items() if r["source_block_id"] == block_id]
        return SceneContinuation(
            continues_from=_view(conn, here, positions, blocks, approved) if here is not None else None,
            continued_by=[_view(conn, r, positions, blocks, approved) for r in following],
            chain=chain_of(conn, project_id, block_id),
        )


# ------------------------------------------------------------------ criar


def _source(conn: sqlite3.Connection, result_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT r.*, i.block_id, i.prompt_id, e.code AS export_code, e.frame AS export_frame "
        "FROM generation_results r LEFT JOIN flow_export_items i ON i.export_id = r.export_id "
        "AND i.item_code = r.item_code LEFT JOIN flow_exports e ON e.id = r.export_id WHERE r.id = ?",
        (result_id,),
    ).fetchone()
    if row is None:
        raise NotFound("Resultado não encontrado.", result_id=result_id)
    if row["media_kind"] != "video" or row["export_frame"]:
        raise InvalidOperation(
            "Só um vídeo da cena pode ser continuado (não um quadro).", code="not_scene_video"
        )
    if row["status"] != "approved":
        state = {"needs_review": "a revisar", "rejected": "rejeitado", "superseded": "substituído"}[
            row["status"]
        ]
        raise InvalidOperation(
            f"Continue de um vídeo aprovado ou em uso provisório escolhido pelo revisor: este está {state}.",
            code="result_not_chosen",
        )
    if row["block_id"] is None:
        raise InvalidOperation("O vídeo não está ligado a uma cena.", code="unassigned")
    if row["media_check"] != "ok" or not row["duration_us"]:
        raise InvalidOperation(
            "O vídeo não foi conferido (FFmpeg): confira antes de continuar.", code="unchecked_media"
        )
    return row


def _new_scene(
    conn: sqlite3.Connection, project_id: str, source_block: sqlite3.Row
) -> tuple[PlannedScene, str]:
    from ..authored.script import approved_revisions  # noqa: PLC0415 - evita ciclo com prompts

    key = source_block["scene_key"]
    if project_origin(conn, project_id) != "autoral" or not key:
        raise InvalidOperation(
            "Projeto com vídeo de origem: indique a cena que continua (o estúdio só cria cenas pelo roteiro autoral).",
            code="continuation_target_required",
        )
    approved = next(iter(approved_revisions(conn, project_id)), None)
    scene = next((s for s in approved.scenes if s.key == key), None) if approved else None
    if scene is None:
        raise InvalidOperation(
            f"A cena {key} não está no roteiro autoral aprovado.", code="scene_key_invalid"
        )
    base = scene.title.removesuffix(CONTINUATION_TITLE_SUFFIX)  # na corrente, o sufixo não se repete
    title = base[: 160 - len(CONTINUATION_TITLE_SUFFIX)] + CONTINUATION_TITLE_SUFFIX
    new = PlannedScene(
        key=None, title=title,
        planned_duration_us=min(MAX_SCENE_US, max(MIN_SCENE_US, scene.planned_duration_us)),
        cast=scene.cast, setting=scene.setting, props=scene.props,
        camera=scene.camera,  # câmera contínua entre os clipes; o roteiro pode mudar
    )  # fmt: skip
    return new, key


def create_continuation(
    db: Database,
    store: MediaStore,
    settings: Settings,
    result_id: str,
    data: ContinuationCreate,
    actor: str,
    actor_kind: str = "human",
    agent: str | None = None,
) -> ContinuationCreated:
    """Continuar deste vídeo: extrai o último quadro nítido, cria (ou usa) a cena seguinte e grava o quadro como quadro
    inicial aprovado dela, com a proveniência. Nada é gerado nem enviado."""
    if not actor or not actor.strip():
        raise InvalidOperation("Identifique quem pede a continuação.", code="actor_required")
    kind = "agent" if actor_kind == "agent" else "human"
    new_scene: PlannedScene | None = None
    after_key = ""
    with db.read() as conn:
        src = _source(conn, result_id)
        if src["revision"] != data.expected_revision:
            raise RevisionConflict(
                f"O resultado mudou (revisão atual {src['revision']}, esperada {data.expected_revision}). "
                "Nada foi gravado.",
                current_revision=src["revision"],
            )
        project_id = src["project_id"]
        positions = _positions(conn, project_id)
        if src["block_id"] not in positions:
            raise InvalidOperation("A cena deste vídeo não existe mais.", code="block_missing")
        source_block = conn.execute(
            "SELECT * FROM storyboard_blocks WHERE id = ?", (src["block_id"],)
        ).fetchone()
        if data.target_block_id:
            if data.target_block_id == src["block_id"]:
                raise InvalidOperation("A cena não continua dela mesma: indique outra.", code="same_block")
            if data.target_block_id not in positions:
                raise NotFound("Cena indicada não encontrada neste projeto.", block_id=data.target_block_id)
            _target_prompt(conn, data.target_block_id)
            existing = _start_frame(conn, data.target_block_id)
            if existing is not None and not data.replace:
                raise InvalidOperation(
                    "A cena indicada já tem quadro inicial aprovado. Confirme a troca para usar o último quadro deste "
                    "vídeo no lugar (o anterior vira substituído).",
                    code="start_frame_exists", approved=[existing["id"]],
                )  # fmt: skip
        else:
            new_scene, after_key = _new_scene(conn, project_id, source_block)
        path = store.resolve(project_id=project_id, storage="project", relative_path=src["relative_path"],
                             linked_root=None)  # fmt: skip
    if not path.is_file():
        raise InvalidOperation("O arquivo do vídeo sumiu da pasta do estúdio.", code="file_missing")
    if hashlib.sha256(path.read_bytes()).hexdigest() != src["sha256"]:
        raise InvalidOperation("O arquivo do vídeo mudou depois da importação.", code="file_changed")
    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        raise ToolUnavailable(
            "FFmpeg não encontrado: sem ele o estúdio não extrai o quadro. Nada foi gravado."
        )
    selection = media.pick_last_sharp_frame(ffmpeg, path, src["duration_us"], src["width"], src["height"])
    png = media.extract_png(ffmpeg, path, selection.chosen.time_us)
    info = inspect_image(png)
    frame_sha = hashlib.sha256(png).hexdigest()

    written: list[Path] = []
    now = utc_now()
    note = data.note or ""
    try:
        with db.transaction() as conn:
            again = _source(conn, result_id)
            if again["revision"] != src["revision"]:
                raise RevisionConflict("O resultado mudou durante a extração. Nada foi gravado.")
            created = not data.target_block_id
            if created:
                from ..authored.script import insert_scene_after  # noqa: PLC0415 - evita ciclo com prompts

                why = f"continuar deste vídeo: cena seguinte à {after_key}, do último quadro do resultado {result_id[:8]}"
                new_key = insert_scene_after(conn, project_id, after_key, new_scene, actor=actor, actor_kind=kind,
                                             note=why + (f" — {note}" if note else ""), now=now)  # fmt: skip
                target_id = conn.execute(
                    "SELECT id FROM storyboard_blocks WHERE project_id = ? AND scene_key = ? AND deleted = 0",
                    (project_id, new_key),
                ).fetchone()["id"]
            else:
                target_id = data.target_block_id or ""
            positions = _positions(conn, project_id)
            target = conn.execute("SELECT * FROM storyboard_blocks WHERE id = ?", (target_id,)).fetchone()
            prompt = _target_prompt(conn, target_id)
            replaced = []
            existing = _start_frame(conn, target_id)
            if existing is not None:
                if not data.replace:
                    raise InvalidOperation(
                        "A cena indicada já tem quadro inicial aprovado.", code="start_frame_exists"
                    )
                replaced.append(existing["id"])
            provenance = {
                "source_block_id": src["block_id"], "source_position": positions[src["block_id"]],
                "source_title": source_block["title"], "source_result_id": result_id,
                "source_sha256": src["sha256"], "source_export_code": src["export_code"],
                "source_item_code": src["item_code"], "frame_time_us": selection.chosen.time_us,
                "frame_sha256": frame_sha, "selection": selection.to_json(), "created_scene": created,
                "by": actor, "kind": kind, "at": now,
            }  # fmt: skip
            frame_id, export = _record_frame(
                conn, store, project_id, target, positions[target_id], prompt, png, info, frame_sha, provenance,
                actor=actor, kind=kind, agent=agent, now=now, written=written,
            )  # fmt: skip
            for old in replaced:
                conn.execute(
                    "UPDATE generation_results SET status = 'superseded', revision = revision + 1, updated_at = ?, "
                    "decision_note = ? WHERE id = ?",
                    (now, f"Substituído pelo quadro de continuação, por {actor}.", old),
                )
            continuation_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO scene_continuations (id, project_id, block_id, source_block_id, source_result_id, "
                "source_sha256, frame_result_id, frame_sha256, frame_time_us, selection_json, created_scene, "
                "join_mode, join_frames, actor, actor_kind, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "'cut', NULL, ?, ?, ?)",
                (continuation_id, project_id, target_id, src["block_id"], result_id, src["sha256"], frame_id,
                 frame_sha, selection.chosen.time_us, dumps(selection.to_json()), int(created), actor, kind, now),
            )  # fmt: skip
            a_code, b_code = _code(positions[src["block_id"]]), _code(positions[target_id])
            chosen = selection.chosen
            message = (
                f"{b_code} continua de {a_code}: quadro inicial aprovado = último quadro nítido do vídeo de {a_code} "
                f"({_s(chosen.time_us)}; "
                + ("o último quadro" if chosen.frames_from_end == 0
                   else f"{chosen.frames_from_end} quadro(s) antes do fim, o mais nítido dos últimos 0,5 s")
                + ")."
                + (f" Cena {b_code} criada no roteiro autoral com o mesmo elenco, cenário e aparências; a Ação está "
                   "vazia para o roteiro dizer o que acontece a seguir." if created else "")
                + " Nada foi gerado."
            )  # fmt: skip
            record_history(
                conn, project_id, "scene_continuation_created", message, actor, subject_type="storyboard_block",
                subject_id=target_id,
                details={"continuation_id": continuation_id, "frame_result_id": frame_id, "export": export,
                         "replaced": replaced, "actor_kind": kind, "agent": agent, **provenance},
                now=now,
            )  # fmt: skip
            approved = approved_results(conn, project_id, include_stale=True)
            row = conn.execute(
                "SELECT * FROM scene_continuations WHERE id = ?", (continuation_id,)
            ).fetchone()
            view = _view(conn, row, positions, _blocks(conn, project_id), approved)
            chain = chain_of(conn, project_id, target_id)
    except BaseException:
        for f in written:
            f.unlink(missing_ok=True)
        raise
    warnings = []
    if positions[target_id] != positions[src["block_id"]] + 1:
        warnings.append(
            f"{_code(positions[target_id])} não vem logo depois de {_code(positions[src['block_id']])}: a emenda só "
            "acontece na montagem se as duas ficarem vizinhas."
        )
    warnings.append(
        "Identidade de cada personagem do quadro não é herdada do vídeo: confira lado a lado na tela da cena (F2-24) "
        "antes de mandar o vídeo à fila."
    )
    return ContinuationCreated(continuation=view, chain=chain, message=message, warnings=warnings)


def _target_prompt(conn: sqlite3.Connection, block_id: str):
    row = conn.execute("SELECT id FROM prompts WHERE block_id = ?", (block_id,)).fetchone()
    if row is None:
        raise InvalidOperation(
            "A cena indicada ainda não tem roteiro de produção: crie-o antes de continuar para ela.",
            code="target_without_prompt",
        )
    return prompt_view_in(conn, row["id"])


def _record_frame(
    conn: sqlite3.Connection,
    store: MediaStore,
    project_id: str,
    target: sqlite3.Row,
    position: int,
    prompt,
    png: bytes,
    info,
    frame_sha: str,
    provenance: dict[str, Any],
    *,
    actor: str,
    kind: str,
    agent: str | None,
    now: str,
    written: list[Path],
) -> tuple[str, str]:
    """Pacote de QUADRO inicial da cena B registrado pelo estúdio (não vai ao Flow) e o resultado aprovado ligado a
    ele. Devolve (id do resultado, código do pacote)."""
    project = conn.execute("SELECT name, aspect_ratio FROM projects WHERE id = ?", (project_id,)).fetchone()
    code = _new_code(conn)
    export_id, result_id = str(uuid.uuid4()), str(uuid.uuid4())
    item_code = f"B{position:02d}"
    frame_name = f"referencias/{item_code}/00-quadro-de-continuacao{info.extension}"
    text = (
        f"Quadro de continuação da cena {position:02d} — {target['title']}: último quadro nítido "
        f"({_s(provenance['frame_time_us'])}) do vídeo aprovado da cena {provenance['source_position']:02d} "
        f"(resultado {provenance['source_result_id']}, sha256 {provenance['source_sha256'][:12]}…). Nada a gerar."
    )
    item = FlowExportItem(
        code=item_code, file_prefix=f"AL-{code}-{item_code}", block_id=target["id"], block_position=position,
        block_revision=target["revision"], block_title=target["title"], prompt_id=prompt.id,
        prompt_revision=prompt.revision, planned_duration_us=prompt.fields.planned_duration_us, text=text,
        reference_versions=[], reference_mode="sem_personagens", text_changes=[NOT_TO_GENERATE],
    )  # fmt: skip
    manifest = {
        "format": FLOW_EXPORT_FORMAT, "export_id": export_id, "export_code": code, "project_id": project_id,
        "project_name": project["name"], "aspect_ratio": project["aspect_ratio"], "media_kind": "image",
        "frame": "inicio", "mode": "reconstruction", "flow_model": None, "created_at": now,
        "studio_version": __version__, "generated": False, "note": NOT_TO_GENERATE, "continuation": provenance,
        "items": [item.model_dump(mode="json")], "skipped": [],
    }  # fmt: skip
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifesto.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        archive.writestr(f"prompts/{item.file_prefix}.txt", text + "\n")
        archive.writestr(frame_name, png, compress_type=zipfile.ZIP_STORED)
        archive.writestr("LEIA-ME.txt", README.format(
            name=project["name"], version=__version__, when=now, frame=frame_name,
            time=_s(provenance["frame_time_us"]), source=provenance["source_position"],
            result=provenance["source_result_id"], sha=provenance["source_sha256"], target=position,
            how=provenance["selection"]["method"],
        ))  # fmt: skip
    package = buffer.getvalue()
    relative = f"flow/exportacoes/{code}.zip"
    frame_relative = f"flow/resultados/{result_id}{info.extension}"
    for rel, content in ((relative, package), (frame_relative, png)):
        out = store.resolve(project_id=project_id, storage="project", relative_path=rel, linked_root=None)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(content)
        written.append(out)
    conn.execute(
        "INSERT INTO flow_exports (id, project_id, code, media_kind, manifest_json, package_relative_path, "
        "package_sha256, actor, created_at, frame, video_mode, video_mode_origin) "
        "VALUES (?, ?, ?, 'image', ?, ?, ?, ?, ?, 'inicio', NULL, NULL)",
        (
            export_id,
            project_id,
            code,
            dumps(manifest),
            relative,
            hashlib.sha256(package).hexdigest(),
            actor,
            now,
        ),
    )
    conn.execute(
        "INSERT INTO flow_export_items (export_id, item_code, block_id, block_revision, prompt_id, prompt_revision, "
        "planned_duration_us, reference_versions_json, prompt_text_sha256) VALUES (?, ?, ?, ?, ?, ?, ?, '[]', ?)",
        (export_id, item_code, target["id"], target["revision"], prompt.id, prompt.revision,
         prompt.fields.planned_duration_us, hashlib.sha256(text.encode("utf-8")).hexdigest()),
    )  # fmt: skip
    origin = (
        f"Quadro de continuação: último quadro nítido ({_s(provenance['frame_time_us'])}) do vídeo "
        f"{provenance['source_result_id'][:8]} da cena {provenance['source_position']:02d}."
    )
    review = {
        "mode": "provisorio",
        "criteria": {k: {"status": "nao_avaliado", "note": ""} for k in
                     ("identidade", "enquadramento", "acabamento", "sem_texto")},
        "author": {"by": actor, "kind": kind, "agent": agent, "at": now},
        "continuation": {k: provenance[k] for k in ("source_result_id", "source_sha256", "frame_time_us")},
    }  # fmt: skip
    conn.execute(
        "INSERT INTO generation_results (id, project_id, media_kind, relative_path, original_name, mime_type, sha256, "
        "size_bytes, width, height, media_check, export_id, item_code, association, association_note, status, "
        "decided_by, decided_at, decision_note, revision, created_at, updated_at, review_json, decided_kind) "
        "VALUES (?, ?, 'image', ?, ?, ?, ?, ?, ?, ?, 'ok', ?, ?, 'chosen', ?, 'approved', ?, ?, ?, 1, ?, ?, ?, ?)",
        (result_id, project_id, frame_relative, f"{item.file_prefix}-continuacao{info.extension}", info.mime_type,
         frame_sha, len(png), info.width, info.height, export_id, item_code, origin, actor, now,
         origin + " Aprovado como quadro inicial pelo “continuar deste vídeo” (uso provisório: confira a identidade "
         "de cada personagem).", now, now, dumps(review), kind),
    )  # fmt: skip
    view = _export_view(conn.execute("SELECT * FROM flow_exports WHERE id = ?", (export_id,)).fetchone())
    _supersede_older(conn, project_id, view, actor, now)
    return result_id, code


# ------------------------------------------------------------------ emenda


def set_join(
    db: Database,
    store: MediaStore,
    continuation_id: str,
    data: JoinChoice,
    actor: str,
    actor_kind: str = "human",
) -> ContinuationView:
    """Corte seco ou fusão de 2 a 4 quadros na emenda de A para B. Confere a montagem vista (``expected_timeline``)."""
    from ..projects.service import get_workspace  # noqa: PLC0415
    from ..timeline.service import build_timeline  # noqa: PLC0415 - a linha do tempo importa este módulo

    if not actor or not actor.strip():
        raise InvalidOperation("Identifique quem decide a emenda.", code="actor_required")
    with db.read() as conn:
        row = conn.execute("SELECT * FROM scene_continuations WHERE id = ?", (continuation_id,)).fetchone()
    if row is None:
        raise NotFound("Continuação não encontrada.", continuation_id=continuation_id)
    project_id = row["project_id"]
    ws = get_workspace(db, store, project_id)
    now = utc_now()
    with db.transaction() as conn:
        timeline = build_timeline(conn, ws, store)
        if timeline.timeline_sha256 != data.expected_timeline_sha256:
            raise RevisionConflict(
                "A montagem mudou desde que você a viu. Nada foi gravado; confira de novo."
            )
        if row["block_id"] not in active_rows(conn, project_id):
            raise InvalidOperation(
                "Esta continuação não vale mais (o quadro inicial da cena mudou): a emenda não se aplica.",
                code="continuation_inactive",
            )
        conn.execute(
            "UPDATE scene_continuations SET join_mode = ?, join_frames = ?, join_actor = ?, join_at = ? WHERE id = ?",
            (data.mode, data.frames, actor, now, continuation_id),
        )
        positions = _positions(conn, project_id)
        label = join_label(data.mode, data.frames)
        record_history(
            conn, project_id, "scene_continuation_join",
            f"Emenda {_code(positions.get(row['source_block_id']))} → {_code(positions.get(row['block_id']))}: "
            f"{label} (antes: {join_label(row['join_mode'], row['join_frames'])}).",
            actor, subject_type="storyboard_block", subject_id=row["block_id"],
            details={"continuation_id": continuation_id, "mode": data.mode, "frames": data.frames,
                     "actor_kind": "agent" if actor_kind == "agent" else "human"},
            now=now,
        )  # fmt: skip
        fresh = conn.execute("SELECT * FROM scene_continuations WHERE id = ?", (continuation_id,)).fetchone()
        return _view(conn, fresh, positions, _blocks(conn, project_id),
                     approved_results(conn, project_id, include_stale=True))  # fmt: skip
