"""Ficha, fonte preferida, decisões humanas e histórico de leituras cumulativas."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

from ..arquivo import archived_ids
from ..domain.errors import DomainError, InvalidOperation, NotFound, RevisionConflict, ToolUnavailable
from ..domain.publicacao import (
    DraftSave,
    GoalView,
    PostedRequest,
    PublicationDraft,
    PublicationFile,
    PublicationQueue,
    PublicationSuggestion,
    PublicationView,
    ReadingCreate,
    ReadingView,
    SeriesQueue,
    SlotView,
)
from ..request_agent import current_agent
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, UnsafePath, safe_join, sha256_file
from ..storyboard.queries import project_row

DEFAULT_TAGS = ["#historias", "#frutas", "#drama", "#serie", "#familia"]


BRASILIA = timezone(timedelta(hours=-3))


class HumanRequired(DomainError):
    code = "human_required"
    http_status = 403


def human_only(actor_kind: str) -> None:
    if actor_kind != "human" or current_agent():
        raise HumanRequired("Só o revisor humano pode decidir a publicação.")


def identity(actor: str, actor_kind: str) -> tuple[str, str]:
    agent = current_agent()
    return (agent or actor, "agent" if agent or actor_kind == "agent" else "human")


def _row(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM publications WHERE project_id = ?", (project_id,)).fetchone()
    if row is None:
        raise NotFound("Este projeto ainda não tem ficha de publicação.")
    return row


def slot_row(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM publication_slots WHERE project_id = ?", (project_id,)).fetchone()


def slot_view(conn: sqlite3.Connection, slot: sqlite3.Row, publication: sqlite3.Row) -> SlotView:
    return SlotView(
        project_id=slot["project_id"],
        project_name=project_row(conn, slot["project_id"])["name"],
        series=publication["series"],
        episode=publication["episode"],
        channel=slot["channel"],
        planned_date=date.fromisoformat(slot["planned_date"]),
        planned_time=slot["planned_time"],
        state=slot["state"],
        revision=slot["revision"],
        planned_by=slot["planned_by"],
        planned_kind=slot["planned_kind"],
        scheduled_by=slot["scheduled_by"],
        scheduled_at=slot["scheduled_at"],
        publication_status=publication["status"],
        posted_at=publication["posted_at"],
        updated_at=slot["updated_at"],
    )


def _revision(row: sqlite3.Row | None, expected: int) -> None:
    current = row["revision"] if row else 0
    if current != expected:
        raise RevisionConflict("A ficha mudou: releia antes de gravar.", current_revision=current)


def _native_file(store: MediaStore, row: sqlite3.Row, kind: str) -> PublicationFile | None:
    try:
        path = store.resolve(
            project_id=row["project_id"],
            storage="project",
            relative_path=row["relative_path"],
            linked_root=None,
        )
    except (UnsafePath, TypeError):
        return None
    if not path.is_file():
        return None
    duration = row["duration_us"] / 1e6 if kind == "edicao_pro" else None
    return PublicationFile(path=str(path), kind=kind, sha256=row["sha256"], duration_seconds=duration)


def _source(
    conn: sqlite3.Connection, store: MediaStore, project_id: str, imported: dict | None
) -> PublicationFile | None:
    # Edição pro sempre ganha do final, inclusive quando importado por referência local.
    for row in conn.execute(
        "SELECT * FROM edit_renders WHERE project_id = ? ORDER BY created_at DESC, id DESC", (project_id,)
    ):
        if file := _native_file(store, row, "edicao_pro"):
            return file
    if imported:
        try:
            path = safe_join(Path(imported["media_root"]), imported["pro_relative"])
            if path.is_file():
                return PublicationFile(path=str(path), kind="edicao_pro")
        except (UnsafePath, KeyError):
            pass
    for row in conn.execute(
        "SELECT * FROM assembly_outputs WHERE project_id = ? AND kind = 'final_mp4' "
        "ORDER BY created_at DESC, id DESC",
        (project_id,),
    ):
        if file := _native_file(store, row, "final"):
            return file
    if imported and imported.get("final_relative"):
        try:
            path = safe_join(Path(imported["episode_root"]), imported["final_relative"])
            if path.is_file():
                return PublicationFile(path=str(path), kind="final")
        except UnsafePath:
            pass
    return None


def suggestion(db: Database, store: MediaStore, project_id: str) -> PublicationSuggestion:
    with db.read() as conn:
        project = project_row(conn, project_id)
        plan = conn.execute(
            "SELECT plan_json FROM edit_plans WHERE project_id = ? ORDER BY revision DESC LIMIT 1",
            (project_id,),
        ).fetchone()
        script = conn.execute(
            "SELECT story_json, scenes_json FROM authored_scripts WHERE project_id = ? "
            "ORDER BY (status = 'approved') DESC, revision DESC LIMIT 1",
            (project_id,),
        ).fetchone()
        hook = (
            ((json.loads(plan[0]).get("gancho") or {}).get("texto") or "").replace("\\N", "\n")
            if plan
            else ""
        )
        synopsis = ""
        if script:
            story = json.loads(script["story_json"])
            synopsis = story.get("synopsis") or story.get("premise") or ""
            if not synopsis:
                scenes = json.loads(script["scenes_json"])
                synopsis = next(
                    (line["text"] for scene in scenes for line in scene.get("lines", []) if line.get("text")),
                    "",
                )
        if not synopsis:
            line = conn.execute(
                "SELECT text FROM transcript_segments WHERE project_id = ? AND deleted = 0 "
                "ORDER BY start_us LIMIT 1",
                (project_id,),
            ).fetchone()
            synopsis = line[0] if line else ""
        existing = conn.execute(
            "SELECT import_json FROM publications WHERE project_id = ?", (project_id,)
        ).fetchone()
        file = _source(conn, store, project_id, json.loads(existing[0]) if existing and existing[0] else None)
    title = project["name"]
    return PublicationSuggestion(
        draft=PublicationDraft(
            series=title[:200],
            episode=1,
            hook=(hook or title)[:500],
            caption=(title + ("\n" + synopsis if synopsis else ""))[:4000],
            tags=DEFAULT_TAGS,
            cover="Quadro do gancho: conferir se está legível e não cobre a prova.",
            cover_seconds=0,
        ),
        file=file,
        notes=[
            "Gancho do plano de edição; na ausência, título. Legenda: título e roteiro disponível.",
            "11:00 (Brasília), 5 tags e capa em 0 s são sugestões editáveis, não previsão de desempenho.",
        ],
    )


def _readings(conn: sqlite3.Connection, project_id: str) -> list[ReadingView]:
    return [
        ReadingView.model_validate({key: value for key, value in dict(row).items() if key != "project_id"})
        for row in conn.execute(
            "SELECT * FROM publication_readings WHERE project_id = ? ORDER BY reading_date DESC, id DESC",
            (project_id,),
        )
    ]


def _view(conn: sqlite3.Connection, store: MediaStore, row: sqlite3.Row) -> PublicationView:
    warnings = []
    frozen = json.loads(row["file_json"]) if row["file_json"] else None
    file = (
        PublicationFile.model_validate(frozen)
        if frozen
        else _source(
            conn, store, row["project_id"], json.loads(row["import_json"]) if row["import_json"] else None
        )
    )
    if file:
        file.available = Path(file.path).is_file()
        if file.duration_seconds is not None and file.duration_seconds <= 60:
            warnings.append("Este vídeo não tem mais de 1 minuto. A meta exige vídeos com mais de 1 minuto.")
    if not file or not file.available:
        warnings.append("MP4 indisponível: finalize a edição/montagem ou restaure o arquivo local.")
    if row["status"] == "postado" and not row["posted_url"]:
        warnings.append("Postagem histórica importada sem URL: o humano deve completar o registro.")
    return PublicationView(
        project_id=row["project_id"],
        project_name=project_row(conn, row["project_id"])["name"],
        revision=row["revision"],
        draft=PublicationDraft.model_validate_json(row["draft_json"]),
        status=row["status"],
        file=file,
        ready_by=row["ready_by"],
        ready_at=row["ready_at"],
        posted_url=row["posted_url"],
        posted_at=row["posted_at"],
        actor=row["actor"],
        actor_kind=row["actor_kind"],
        updated_at=row["updated_at"],
        readings=_readings(conn, row["project_id"]),
        warnings=warnings,
        slot=slot_view(conn, slot, row) if (slot := slot_row(conn, row["project_id"])) else None,
    )


def get_publication(db: Database, store: MediaStore, project_id: str) -> PublicationView:
    with db.read() as conn:
        return _view(conn, store, _row(conn, project_id))


def save_draft(
    db: Database, store: MediaStore, project_id: str, body: DraftSave, actor: str, actor_kind: str
) -> PublicationView:
    actor, kind = identity(actor, actor_kind)
    now = utc_now()
    with db.transaction() as conn:
        project_row(conn, project_id)
        row = conn.execute("SELECT * FROM publications WHERE project_id = ?", (project_id,)).fetchone()
        _revision(row, body.expected_revision)
        if row and (row["status"] == "postado" or (row["status"] != "rascunho" and kind == "agent")):
            raise InvalidOperation(
                "Esta ficha não é rascunho editável. Agente não altera decisão humana; postado fica preservado.",
                code="publication_locked",
            )
        if row and (slot := slot_row(conn, project_id)) and slot["state"] == "agendado":
            raise InvalidOperation(
                "Esta ficha está agendada no TikTok Studio: cancele a vaga (e o agendamento lá) antes de editar.",
                code="publication_scheduled",
            )
        draft = body.draft
        conn.execute(
            "INSERT INTO publications (project_id, series, episode, revision, draft_json, status, actor, actor_kind, created_at, updated_at) "
            "VALUES (?, ?, ?, 1, ?, 'rascunho', ?, ?, ?, ?) ON CONFLICT(project_id) DO UPDATE SET "
            "series=excluded.series, episode=excluded.episode, revision=publications.revision+1, draft_json=excluded.draft_json, "
            "status='rascunho', file_json=NULL, ready_by=NULL, ready_at=NULL, actor=excluded.actor, actor_kind=excluded.actor_kind, updated_at=excluded.updated_at",
            (project_id, draft.series, draft.episode, draft.model_dump_json(), actor, kind, now, now),
        )
        record_history(
            conn,
            project_id,
            "publication_draft_saved",
            "Ficha de publicação salva em rascunho.",
            actor,
            subject_type="publication",
            subject_id=project_id,
            subject_revision=body.expected_revision + 1,
            details={"actor_kind": kind, "draft": draft.model_dump(mode="json")},
            now=now,
        )
    return get_publication(db, store, project_id)


def _intact(file: PublicationFile | None) -> PublicationFile:
    if file is None or not Path(file.path).is_file():
        raise InvalidOperation("O MP4 para postar não está disponível.", code="file_missing")
    digest, size = sha256_file(Path(file.path))
    if size == 0 or (file.sha256 and digest != file.sha256):
        raise InvalidOperation(
            "O MP4 mudou ou está vazio. Revise o arquivo antes de postar.", code="file_changed"
        )
    return file.model_copy(update={"sha256": digest})


def mark_ready(
    db: Database, store: MediaStore, project_id: str, expected: int, actor: str, actor_kind: str
) -> PublicationView:
    human_only(actor_kind)
    now = utc_now()
    with db.transaction() as conn:
        row = _row(conn, project_id)
        _revision(row, expected)
        if row["status"] != "rascunho":
            raise InvalidOperation(
                "Só rascunho passa para pronto para postar.", code="publication_transition"
            )
        draft = PublicationDraft.model_validate_json(row["draft_json"])
        if not all((draft.hook.strip(), draft.caption.strip(), draft.cover.strip())):
            raise InvalidOperation("Confira o gancho, a legenda e a capa antes de marcar pronto.")
        file = _intact(
            _source(conn, store, project_id, json.loads(row["import_json"]) if row["import_json"] else None)
        )
        conn.execute(
            "UPDATE publications SET status='pronto_para_postar', revision=revision+1, file_json=?, ready_by=?, ready_at=?, "
            "actor=?, actor_kind='human', updated_at=? WHERE project_id=?",
            (file.model_dump_json(), actor, now, actor, now, project_id),
        )
        record_history(
            conn,
            project_id,
            "publication_ready",
            "Humano marcou pronto para postar (nada foi enviado).",
            actor,
            subject_type="publication",
            subject_id=project_id,
            subject_revision=expected + 1,
            details={"file": file.model_dump()},
            now=now,
        )
    return get_publication(db, store, project_id)


def mark_posted(
    db: Database,
    store: MediaStore,
    project_id: str,
    body: PostedRequest,
    actor: str,
    actor_kind: str,
    *,
    complete_record: bool = False,
) -> PublicationView:
    human_only(actor_kind)
    now = utc_now()
    with db.transaction() as conn:
        row = _row(conn, project_id)
        _revision(row, body.expected_revision)
        required = "postado" if complete_record else "pronto_para_postar"
        if row["status"] != required:
            raise InvalidOperation(
                "Postado exige pronto para postar; completar registro exige postado.",
                code="publication_transition",
            )
        if not complete_record:
            _intact(PublicationFile.model_validate_json(row["file_json"]))
        posted = body.posted_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
        readings = _readings(conn, project_id)
        if any(r.reading_date < body.posted_at.astimezone(BRASILIA).date() for r in readings):
            raise InvalidOperation("A data do post não pode ficar depois das leituras existentes.")
        conn.execute(
            "UPDATE publications SET status='postado', revision=revision+1, posted_url=?, posted_at=?, actor=?, "
            "actor_kind='human', updated_at=? WHERE project_id=?",
            (body.url, posted, actor, now, project_id),
        )
        record_history(
            conn,
            project_id,
            "publication_posted",
            "Humano registrou URL e data do post.",
            actor,
            subject_type="publication",
            subject_id=project_id,
            subject_revision=body.expected_revision + 1,
            details={"url": body.url, "posted_at": posted},
            now=now,
        )
    return get_publication(db, store, project_id)


def add_reading(
    db: Database, store: MediaStore, project_id: str, body: ReadingCreate, actor: str, actor_kind: str
) -> PublicationView:
    human_only(actor_kind)
    today = datetime.now(UTC).astimezone(BRASILIA).date()
    with db.transaction() as conn:
        row = _row(conn, project_id)
        if row["status"] != "postado":
            raise InvalidOperation(
                "Registre o post antes de lançar os números.", code="publication_transition"
            )
        posted_day = (
            datetime.fromisoformat(row["posted_at"].replace("Z", "+00:00")).astimezone(BRASILIA).date()
        )
        if not posted_day <= body.reading_date <= today:
            raise InvalidOperation("A leitura deve estar entre a data do post e hoje.", code="reading_date")
        _insert_reading(conn, project_id, body, actor)
        record_history(
            conn,
            project_id,
            "publication_reading_added",
            f"Leitura manual: {body.views} views em {body.reading_date}.",
            actor,
            subject_type="publication",
            subject_id=project_id,
            details=body.model_dump(mode="json"),
        )
    return get_publication(db, store, project_id)


def _insert_reading(conn: sqlite3.Connection, project_id: str, body: ReadingCreate, actor: str) -> None:
    conn.execute(
        "INSERT INTO publication_readings (project_id, reading_date, views, likes, comments, shares, "
        "completion_pct, average_seconds, exit_2s_pct, followers, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            project_id,
            body.reading_date.isoformat(),
            body.views,
            body.likes,
            body.comments,
            body.shares,
            body.completion_pct,
            body.average_seconds,
            body.exit_2s_pct,
            body.followers,
            actor,
            utc_now(),
        ),
    )


def queue(db: Database, store: MediaStore, *, today: date | None = None) -> PublicationQueue:
    today = today or datetime.now(BRASILIA).date()
    start = today - timedelta(days=29)
    groups: dict[str, list[PublicationView]] = {}
    total, incomplete, notes = 0, False, []
    follower_reading = None
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM publications ORDER BY series COLLATE NOCASE, episode, created_at, project_id"
        ).fetchall()
        # T67: rascunho arquivado sai da fila (só rascunho se arquiva; postado continua contando).
        hidden = archived_ids(conn, "publicacao")
        for row in rows:
            if row["project_id"] in hidden:
                continue
            view = _view(conn, store, row)
            groups.setdefault(view.draft.series, []).append(view)
            valid = [r for r in view.readings if r.reading_date <= today]
            for reading in valid:
                if reading.followers is not None and (
                    follower_reading is None
                    or (reading.reading_date, reading.id)
                    > (follower_reading.reading_date, follower_reading.id)
                ):
                    follower_reading = reading
            if view.status != "postado":
                continue
            recent = next((r for r in valid if r.reading_date >= start), None)
            baseline = next((r for r in valid if r.reading_date < start), None)
            posted_day = (
                datetime.fromisoformat(view.posted_at.replace("Z", "+00:00")).astimezone(BRASILIA).date()
            )
            if not recent or (posted_day < start and not baseline):
                incomplete = True
                notes.append(
                    f"Ep. {view.draft.episode} ({view.draft.series}): falta leitura no período ou base anterior; não somado."
                )
                continue
            delta = recent.views - (baseline.views if baseline else 0)
            if delta < 0:
                incomplete = True
                notes.append(f"Ep. {view.draft.episode}: contador diminuiu; conferir leituras. Não somado.")
                continue
            total += delta
            if recent.reading_date != today or (
                posted_day < start and baseline.reading_date != start - timedelta(days=1)
            ):
                incomplete = True
    notes.insert(
        0,
        "Views são diferenças de contadores cumulativos: última leitura no período menos base anterior (zero para posts novos). "
        "Sem leituras diárias nas bordas, a janela é aproximada; não comprova elegibilidade no TikTok.",
    )
    return PublicationQueue(
        series=[
            SeriesQueue(
                series=name,
                episodes=episodes,
                next_project_id=next((v.project_id for v in episodes if v.status != "postado"), None),
            )
            for name, episodes in groups.items()
        ],
        goal=GoalView(
            start_date=start,
            end_date=today,
            followers=follower_reading.followers if follower_reading else None,
            followers_date=follower_reading.reading_date if follower_reading else None,
            views_30_days=total,
            incomplete=incomplete,
            notes=notes,
        ),
    )


def open_folder(db: Database, store: MediaStore, project_id: str, actor_kind: str) -> str:
    human_only(actor_kind)
    file = get_publication(db, store, project_id).file
    if file is None or not Path(file.path).is_file():
        raise NotFound("MP4 indisponível: não há pasta para abrir.")
    folder = str(Path(file.path).parent)
    try:
        if sys.platform == "win32":
            os.startfile(folder)  # noqa: S606 - pasta de fonte registrada, decisão humana; nunca comando do navegador.
        else:
            executable = shutil.which("open" if sys.platform == "darwin" else "xdg-open")
            if executable is None:
                raise ToolUnavailable("O abridor de pastas não está instalado.")
            subprocess.Popen([executable, folder])  # noqa: S603 - argumentos separados, pasta registrada, sem shell.
    except OSError as exc:
        raise ToolUnavailable("Não foi possível abrir a pasta no computador do servidor.") from exc
    return folder
