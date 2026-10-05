"""Projeto derivado: a adaptação vive num projeto próprio, criado a partir de outro, sem mudar nada na origem.

- Mídia e frames: reaproveitados por VÍNCULO aos arquivos do projeto de origem (nenhum arquivo é copiado). Cada raiz
  usada vira um registro de importação “derived_project” no projeto novo.
- Copiados com ids novos: falas e cenas (na revisão atual), a análise mais recente (cortes de imagem) e a leitura
  aceita de cada cena e o contexto, numa única leitura “copiada da origem”, aceita, com a origem de cada cena.
- Não copiados: aprovações (a decisão é de cada projeto), Biblioteca (o elenco da adaptação é decidido por papel),
  prompts, pacotes e resultados.
- O projeto de origem não é escrito (nem no histórico); o derivado registra de onde veio e as versões usadas.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid

from pydantic import BaseModel, ConfigDict, Field

from ..authored.origin import project_origin
from ..domain.errors import InvalidOperation
from ..narrative.service import narrative_view
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from ..storyboard.queries import project_row

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class DeriveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)


class DeriveResult(BaseModel):
    project_id: str
    source_project_id: str
    blocks: int
    segments: int
    frames: int
    readings: int
    message: str


def _remap(value, ids: dict[str, str]):
    if isinstance(value, str):
        return UUID_RE.sub(lambda m: ids.get(m.group(0), m.group(0)), value)
    return value


def _insert(conn: sqlite3.Connection, table: str, row: dict) -> None:
    cols = list(row)
    conn.execute(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",  # noqa: S608 - colunas do próprio banco
        [row[c] for c in cols],
    )


def derive_project(
    db: Database, store: MediaStore, source_id: str, data: DeriveRequest, actor: str, actor_kind: str
) -> DeriveResult:
    if actor_kind not in ("human", "agent"):
        raise InvalidOperation("Tipo de ator inválido.", code="invalid_actor_kind")
    with db.read() as conn:
        if project_origin(conn, source_id) == "autoral":
            raise InvalidOperation(
                "Uma obra autoral não é origem de adaptação: a adaptação parte da leitura de um vídeo. Nada foi criado.",
                code="project_is_authored",
            )
    view = narrative_view(db, source_id)  # leitura aceita da origem (lida antes de escrever no projeto novo)
    new_id = str(uuid.uuid4())
    now = utc_now()
    with db.transaction() as conn:
        src = dict(project_row(conn, source_id))
        ids: dict[str, str] = {source_id: new_id}
        media = [
            dict(r) for r in conn.execute("SELECT * FROM source_media WHERE project_id = ?", (source_id,))
        ]
        frames = [dict(r) for r in conn.execute(
            "SELECT * FROM assets WHERE project_id = ? AND kind = 'observed_frame'", (source_id,))]  # fmt: skip
        segments = [dict(r) for r in conn.execute(
            "SELECT * FROM transcript_segments WHERE project_id = ? AND deleted = 0", (source_id,))]  # fmt: skip
        blocks = [dict(r) for r in conn.execute(
            "SELECT * FROM storyboard_blocks WHERE project_id = ? AND deleted = 0", (source_id,))]  # fmt: skip
        runs = []
        for m in media:
            run = conn.execute(
                "SELECT * FROM analysis_runs WHERE project_id = ? AND source_media_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (source_id, m["id"]),
            ).fetchone()
            if run is not None:
                runs.append(dict(run))
        for row in [*media, *frames, *segments, *blocks, *runs]:
            ids[row["id"]] = str(uuid.uuid4())
        imports = {
            r["id"]: dict(r) for r in conn.execute("SELECT * FROM imports WHERE project_id = ?", (source_id,))
        }

        _insert(conn, "projects", {
            "id": new_id, "name": data.name.strip(), "language": src["language"], "aspect_ratio": src["aspect_ratio"],
            "revision": 1, "storyboard_revision": src["storyboard_revision"],
            "transcript_revision": src["transcript_revision"], "created_at": now, "updated_at": now,
            "derived_from_project_id": source_id,
            "derived_json": dumps({
                "source_project_id": source_id, "source_name": src["name"],
                "storyboard_revision": src["storyboard_revision"], "transcript_revision": src["transcript_revision"],
                "readings": {e.block_id and ids.get(e.block_id, e.block_id): e.proposal_id for e in view.blocks if e.proposal_id},
                "context_proposal_id": view.context_proposal_id, "actor": actor, "actor_kind": actor_kind,
                "derived_at": now,
            }),
        })  # fmt: skip

        # Raízes dos arquivos da origem → importações por vínculo no projeto novo (nada é copiado).
        roots: dict[str | None, str] = {}

        def link(source_import: str | None) -> str:
            if source_import in roots:
                return roots[source_import]
            root = (
                str(store.project_dir(source_id).resolve())
                if source_import is None
                else imports[source_import]["package_root"]
            )
            import_id = str(uuid.uuid4())
            _insert(conn, "imports", {
                "id": import_id, "project_id": new_id, "package_kind": "derived_project",
                "fingerprint": f"derived:{new_id}:{source_import or 'project'}", "package_root": root, "mode": "link",
                "source_url": None, "method": f"reaproveitado do projeto “{src['name']}” (sem copiar arquivos)",
                "flags_json": dumps({"derived_from_project_id": source_id}),
                "notes_json": dumps([
                    "Projeto derivado: a mídia e os frames são os arquivos do projeto de origem, por vínculo.",
                    "Apagar ou mover o projeto de origem deixa estes arquivos indisponíveis aqui.",
                ]),
                "files_json": "[]", "diagnostics_json": "[]", "created_at": now,
            })  # fmt: skip
            roots[source_import] = import_id
            return import_id

        def linked(row: dict) -> dict:
            out = {k: _remap(v, ids) for k, v in row.items()}
            out["id"] = ids[row["id"]]
            out["project_id"] = new_id
            out["import_id"] = link(row["import_id"] if row["storage"] == "linked" else None)
            out["storage"] = "linked"
            out["created_at"] = now
            return out

        for m in sorted(media, key=lambda r: r["derived_from_id"] is not None):
            _insert(conn, "source_media", linked(m))
        for f in frames:
            _insert(conn, "assets", linked(f))
        for table, rows, rev_table, key in (
            ("transcript_segments", segments, "transcript_segment_revisions", "segment_id"),
            ("storyboard_blocks", blocks, "storyboard_block_revisions", "block_id"),
        ):
            for row in rows:
                out = {k: _remap(v, ids) for k, v in row.items()}
                out.update(id=ids[row["id"]], project_id=new_id, created_at=now, updated_at=now)
                _insert(conn, table, out)
                rev = conn.execute(
                    f"SELECT * FROM {rev_table} WHERE {key} = ? AND revision = ?",  # noqa: S608 - nomes fixos
                    (row["id"], row["revision"]),
                ).fetchone()
                if rev is not None:
                    copy = {k: _remap(v, ids) for k, v in dict(rev).items()}
                    copy.update(
                        {
                            key: ids[row["id"]],
                            "note": f"Copiada do projeto “{src['name']}” (revisão {row['revision']}).",
                        }
                    )
                    _insert(conn, rev_table, copy)
        for run in runs:
            out = {k: _remap(v, ids) for k, v in run.items()}
            out.update(id=ids[run["id"]], project_id=new_id, job_id=None)
            _insert(conn, "analysis_runs", out)
            for b in conn.execute(
                "SELECT * FROM analysis_boundaries WHERE run_id = ?", (run["id"],)
            ).fetchall():
                bound = {k: _remap(v, ids) for k, v in dict(b).items()}
                bound["run_id"] = ids[run["id"]]
                _insert(conn, "analysis_boundaries", bound)

        # Leitura aceita (cenas + contexto) numa leitura só, copiada e aceita, com a origem de cada cena.
        readings = [e for e in view.blocks if e.reading is not None and e.block_id in ids]
        if readings or view.context is not None:
            doc = {
                "format": "alterlife.narrative-reading/1",
                "project_id": new_id,
                "agent": f"Leitura aceita copiada de “{src['name']}”",
                "context": view.context.model_dump(mode="json") if view.context else None,
                "blocks": [e.reading.model_dump(mode="json") for e in readings],
                "notes": "Cópia da leitura aceita no projeto de origem (cada cena com a proposta de origem em derived_json).",
            }
            canonical = _remap(json.dumps(doc, ensure_ascii=False), ids)
            proposal_id = str(uuid.uuid4())
            _insert(conn, "narrative_proposals", {
                "id": proposal_id, "project_id": new_id,
                "fingerprint": hashlib.sha256(canonical.encode("utf-8")).hexdigest(), "agent": doc["agent"],
                "via": "arquivo", "document_json": canonical, "warnings_json": "[]", "status": "accepted",
                "created_at": now, "created_by": actor, "resolved_at": now, "resolved_by": actor,
                "resolved_actor_kind": actor_kind, "package_id": None, "version_warnings_json": "[]",
                "context_decision_json": None, "resolution_note": None,
            })  # fmt: skip
            for e in readings:
                _insert(conn, "narrative_acceptances", {
                    "proposal_id": proposal_id, "project_id": new_id, "block_id": ids[e.block_id], "accepted_at": now,
                    "accepted_by": actor, "actor_kind": actor_kind,
                    "note": f"Copiada da leitura aceita {e.proposal_id} (aceita por {e.accepted_by}) no projeto de origem.",
                    "context_json": None, "context_changes_json": None,
                })  # fmt: skip
            if view.context is not None:
                _insert(conn, "narrative_acceptances", {
                    "proposal_id": proposal_id, "project_id": new_id, "block_id": None, "accepted_at": now,
                    "accepted_by": actor, "actor_kind": actor_kind,
                    "note": f"Contexto copiado do projeto de origem ({view.context_proposal_id}).",
                    "context_json": _remap(view.context.model_dump_json(), ids), "context_changes_json": None,
                })  # fmt: skip
        who = "agente" if actor_kind == "agent" else "usuário"
        message = (
            f"Projeto derivado de “{src['name']}” por {actor} ({who}): {len(blocks)} cena(s), {len(segments)} fala(s), "
            f"{len(frames)} frame(s) por vínculo e {len(readings)} leitura(s) aceita(s) copiadas. Nada mudou na origem."
        )
        record_history(
            conn, new_id, "project_derived", message, actor, subject_type="project", subject_id=new_id,
            details={"actor_kind": actor_kind, "source_project_id": source_id}, now=now,
        )  # fmt: skip
    return DeriveResult(
        project_id=new_id, source_project_id=source_id, blocks=len(blocks), segments=len(segments), frames=len(frames),
        readings=len(readings), message=message,
    )  # fmt: skip
