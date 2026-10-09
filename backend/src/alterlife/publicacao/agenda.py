"""Agenda da semana (T36-R1): uma vaga por dia, agendamento humano no TikTok Studio e dias seguidos com post.

Nada é enviado pelo Estúdio. “Agendado” registra que a PESSOA agendou no TikTok Studio; o estado da ficha
(rascunho → pronto_para_postar → postado) não muda aqui. Datas e horas são de Brasília.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path

from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.publicacao import (
    AgendaDay,
    AgendaFill,
    AgendaView,
    PostedOnDay,
    PublicationDraft,
    PublicationFile,
    SlotDecision,
    SlotPlan,
    SlotView,
    TikTokStudioFill,
)
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from ..storyboard.queries import project_row
from .service import BRASILIA, HumanRequired, _intact, _row, human_only, identity, slot_row, slot_view

CHANNEL = "tiktok_studio"
WINDOW = 7
READY = ("pronto_para_postar", "postado")


def _moment(now: datetime | None) -> datetime:
    return (now or datetime.now(BRASILIA)).astimezone(BRASILIA)


def _when(day: date, hhmm: str) -> datetime:
    hour, minute = (int(part) for part in hhmm.split(":"))
    return datetime.combine(day, time(hour, minute), BRASILIA)


def _label(day: date, hhmm: str | None = None) -> str:
    return day.strftime("%d/%m") + (f" às {hhmm}" if hhmm else "")


def _posted_day(posted_at: str) -> date:
    return datetime.fromisoformat(posted_at.replace("Z", "+00:00")).astimezone(BRASILIA).date()


def _slot_revision(slot: sqlite3.Row | None, expected: int) -> None:
    current = slot["revision"] if slot else 0
    if current != expected:
        raise RevisionConflict("A vaga mudou: releia a agenda antes de gravar.", current_revision=current)


def _day_taken(conn: sqlite3.Connection, day: date, project_id: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT p.series, p.episode FROM publication_slots s JOIN publications p ON p.project_id = s.project_id "
        "WHERE s.planned_date = ? AND s.state <> 'cancelado' AND s.project_id <> ?",
        (day.isoformat(), project_id),
    ).fetchone()


def _write_plan(
    conn: sqlite3.Connection,
    slot: sqlite3.Row | None,
    project_id: str,
    day: date,
    hhmm: str,
    actor: str,
    kind: str,
    stamp: str,
) -> int:
    if slot is None:
        conn.execute(
            "INSERT INTO publication_slots (project_id, channel, planned_date, planned_time, state, revision, planned_by, "
            "planned_kind, created_at, updated_at) VALUES (?, ?, ?, ?, 'planejado', 1, ?, ?, ?, ?)",
            (project_id, CHANNEL, day.isoformat(), hhmm, actor, kind, stamp, stamp),
        )
        return 1
    conn.execute(
        "UPDATE publication_slots SET planned_date=?, planned_time=?, state='planejado', revision=revision+1, "
        "planned_by=?, planned_kind=?, scheduled_by=NULL, scheduled_at=NULL, updated_at=? WHERE project_id=?",
        (day.isoformat(), hhmm, actor, kind, stamp, project_id),
    )
    return slot["revision"] + 1


def _history(
    conn: sqlite3.Connection,
    project_id: str,
    kind: str,
    summary: str,
    actor: str,
    revision: int,
    details: dict,
    now: str,
) -> None:
    record_history(
        conn,
        project_id,
        kind,
        summary,
        actor,
        subject_type="publication_slot",
        subject_id=project_id,
        subject_revision=revision,
        details=details,
        now=now,
    )


def plan_slot(
    db: Database,
    store: MediaStore,
    project_id: str,
    body: SlotPlan,
    actor: str,
    actor_kind: str,
    *,
    now: datetime | None = None,
) -> SlotView:
    """Planeja ou replaneja a vaga. Pessoa ou agente; replanejar uma vaga agendada é só da pessoa e desfaz o agendado."""
    actor, kind = identity(actor, actor_kind)
    moment, stamp = _moment(now), utc_now()
    with db.transaction() as conn:
        publication = _row(conn, project_id)
        slot = slot_row(conn, project_id)
        _slot_revision(slot, body.expected_revision)
        if publication["status"] == "postado":
            raise InvalidOperation(
                "Episódio já postado: a vaga fica só como registro.", code="publication_locked"
            )
        if slot is not None and slot["state"] == "agendado" and kind == "agent":
            raise HumanRequired("A pessoa agendou esta vaga no TikTok Studio; só ela replaneja.")
        if _when(body.planned_date, body.planned_time) <= moment:
            raise InvalidOperation("Escolha data e hora futuras (Brasília).", code="slot_past")
        if clash := _day_taken(conn, body.planned_date, project_id):
            raise InvalidOperation(
                f"{_label(body.planned_date)} já tem a vaga do ep. {clash['episode']} ({clash['series']}).",
                code="slot_day_taken",
            )
        undone = slot is not None and slot["state"] == "agendado"
        revision = _write_plan(
            conn, slot, project_id, body.planned_date, body.planned_time, actor, kind, stamp
        )
        _history(
            conn,
            project_id,
            "publication_slot_planned",
            f"Vaga planejada para {_label(body.planned_date, body.planned_time)}."
            + (" O agendado foi desfeito: ajuste também o TikTok Studio." if undone else ""),
            actor,
            revision,
            {"actor_kind": kind, "planned_date": body.planned_date.isoformat(), "planned_time": body.planned_time,
             "undid_scheduled": undone},
            stamp,
        )  # fmt: skip
        return slot_view(conn, slot_row(conn, project_id), publication)


def schedule_slot(
    db: Database,
    store: MediaStore,
    project_id: str,
    body: SlotDecision,
    actor: str,
    actor_kind: str,
    *,
    now: datetime | None = None,
) -> SlotView:
    """A pessoa agendou no TikTok Studio. Exige ficha pronta, MP4 congelado intacto e vaga ainda no futuro."""
    human_only(actor_kind)
    moment, stamp = _moment(now), utc_now()
    with db.transaction() as conn:
        publication = _row(conn, project_id)
        slot = slot_row(conn, project_id)
        if slot is None:
            raise NotFound("Esta ficha não tem vaga na agenda.")
        _slot_revision(slot, body.expected_revision)
        if slot["state"] != "planejado":
            raise InvalidOperation("Só vaga planejada passa para agendada.", code="slot_transition")
        if publication["status"] != "pronto_para_postar":
            raise InvalidOperation(
                "Marque a ficha como pronta para postar antes de agendar.", code="publication_not_ready"
            )
        _intact(PublicationFile.model_validate_json(publication["file_json"]))
        day = date.fromisoformat(slot["planned_date"])
        if _when(day, slot["planned_time"]) <= moment:
            raise InvalidOperation(
                "A vaga já passou: replaneje ou registre o post com a URL.", code="slot_past"
            )
        conn.execute(
            "UPDATE publication_slots SET state='agendado', revision=revision+1, scheduled_by=?, scheduled_at=?, "
            "updated_at=? WHERE project_id=?",
            (actor, stamp, stamp, project_id),
        )
        _history(
            conn,
            project_id,
            "publication_slot_scheduled",
            f"Pessoa agendou no TikTok Studio para {_label(day, slot['planned_time'])} (nada foi enviado pelo Estúdio).",
            actor,
            slot["revision"] + 1,
            {
                "planned_date": slot["planned_date"],
                "planned_time": slot["planned_time"],
                "channel": slot["channel"],
            },
            stamp,
        )
        return slot_view(conn, slot_row(conn, project_id), publication)


def cancel_slot(
    db: Database, store: MediaStore, project_id: str, body: SlotDecision, actor: str, actor_kind: str
) -> SlotView:
    """Tira a ficha da agenda. Agente só cancela vaga planejada; a agendada é decisão da pessoa."""
    actor, kind = identity(actor, actor_kind)
    stamp = utc_now()
    with db.transaction() as conn:
        publication = _row(conn, project_id)
        slot = slot_row(conn, project_id)
        if slot is None:
            raise NotFound("Esta ficha não tem vaga na agenda.")
        _slot_revision(slot, body.expected_revision)
        if slot["state"] == "cancelado":
            raise InvalidOperation("A vaga já está cancelada.", code="slot_transition")
        if publication["status"] == "postado":
            raise InvalidOperation(
                "Episódio já postado: a vaga fica só como registro.", code="publication_locked"
            )
        if slot["state"] == "agendado" and kind == "agent":
            raise HumanRequired("A pessoa agendou esta vaga no TikTok Studio; só ela cancela.")
        was_scheduled = slot["state"] == "agendado"
        conn.execute(
            "UPDATE publication_slots SET state='cancelado', revision=revision+1, scheduled_by=NULL, scheduled_at=NULL, "
            "updated_at=? WHERE project_id=?",
            (stamp, project_id),
        )
        _history(
            conn,
            project_id,
            "publication_slot_cancelled",
            "Vaga cancelada."
            + (" Estava agendada: cancele também no TikTok Studio." if was_scheduled else ""),
            actor,
            slot["revision"] + 1,
            {"actor_kind": kind, "was": slot["state"], "planned_date": slot["planned_date"]},
            stamp,
        )
        return slot_view(conn, slot_row(conn, project_id), publication)


def _taken_days(conn: sqlite3.Connection) -> set[date]:
    days = {
        date.fromisoformat(row[0])
        for row in conn.execute("SELECT planned_date FROM publication_slots WHERE state <> 'cancelado'")
    }
    days |= {
        _posted_day(row[0])
        for row in conn.execute("SELECT posted_at FROM publications WHERE status = 'postado'")
    }
    return days


def fill_week(
    db: Database,
    store: MediaStore,
    body: AgendaFill,
    actor: str,
    actor_kind: str,
    *,
    now: datetime | None = None,
) -> AgendaView:
    """Fichas prontas sem vaga ganham, na ordem série/episódio, os dias livres a partir do início (1 por dia).

    Dia livre = sem vaga ativa e sem post. A hora é a sugerida na ficha; um dia cuja hora já passou fica livre.
    """
    actor, kind = identity(actor, actor_kind)
    moment, stamp = _moment(now), utc_now()
    start = body.start_date or moment.date()
    if start < moment.date():
        raise InvalidOperation("Comece hoje ou depois.", code="slot_past")
    end = start + timedelta(days=body.days)
    with db.transaction() as conn:
        candidates = conn.execute(
            "SELECT p.* FROM publications p LEFT JOIN publication_slots s ON s.project_id = p.project_id "
            "WHERE p.status = 'pronto_para_postar' AND (s.project_id IS NULL OR s.state = 'cancelado') "
            "ORDER BY p.series COLLATE NOCASE, p.episode, p.created_at, p.project_id"
        ).fetchall()
        taken = _taken_days(conn)
        day = start
        for publication in candidates:
            hhmm = PublicationDraft.model_validate_json(publication["draft_json"]).suggested_time
            while day < end and (day in taken or _when(day, hhmm) <= moment):
                day += timedelta(days=1)
            if day >= end:
                break
            pid = publication["project_id"]
            revision = _write_plan(conn, slot_row(conn, pid), pid, day, hhmm, actor, kind, stamp)
            _history(
                conn,
                pid,
                "publication_slot_planned",
                f"Vaga planejada automaticamente para {_label(day, hhmm)}.",
                actor,
                revision,
                {"actor_kind": kind, "planned_date": day.isoformat(), "planned_time": hhmm, "fill": True},
                stamp,
            )
            taken.add(day)
    return agenda(db, store, now=moment)


def agenda(db: Database, store: MediaStore, *, now: datetime | None = None) -> AgendaView:
    """Próximos 7 dias (a partir de hoje), dias seguidos com post e avisos de cobertura e de vagas vencidas."""
    moment = _moment(now)
    today = moment.date()
    with db.read() as conn:
        publications = {row["project_id"]: row for row in conn.execute("SELECT * FROM publications")}
        slots = [
            slot_view(conn, row, publications[row["project_id"]])
            for row in conn.execute(
                "SELECT * FROM publication_slots WHERE state <> 'cancelado' ORDER BY planned_date, planned_time"
            )
        ]
        with_slot = {view.project_id for view in slots}
        posts: dict[date, list[PostedOnDay]] = {}
        for row in sorted(
            (r for r in publications.values() if r["status"] == "postado"), key=lambda r: r["posted_at"]
        ):
            posts.setdefault(_posted_day(row["posted_at"]), []).append(
                PostedOnDay(
                    project_id=row["project_id"],
                    project_name=project_row(conn, row["project_id"])["name"],
                    series=row["series"],
                    episode=row["episode"],
                    posted_at=row["posted_at"],
                    posted_url=row["posted_url"],
                )
            )
    days = []
    for offset in range(WINDOW):
        day = today + timedelta(days=offset)
        day_slots = [view for view in slots if view.planned_date == day]
        day_posts = posts.get(day, [])
        covered = bool(day_posts) or any(view.publication_status in READY for view in day_slots)
        days.append(AgendaDay(day=day, slots=day_slots, posts=day_posts, covered=covered))

    # Sequência: termina hoje se hoje já teve post; senão, ontem (o dia de hoje ainda pode ter post).
    last = today if today in posts else today - timedelta(days=1)
    streak, cursor = 0, last
    while cursor in posts:
        streak, cursor = streak + 1, cursor - timedelta(days=1)

    covered_until = None
    for item in days:
        if not item.covered:
            break
        covered_until = item.day
    missing = sum(not item.covered for item in days)
    ready_without = sum(
        1
        for pid, row in publications.items()
        if row["status"] == "pronto_para_postar" and pid not in with_slot
    )

    warnings = []
    for view in slots:
        if view.publication_status == "postado":
            continue
        name = f"Ep. {view.episode} ({view.series})"
        when = _label(view.planned_date, view.planned_time)
        if _when(view.planned_date, view.planned_time) <= moment:
            warnings.append(
                f"{name} estava agendado para {when}: confirme o post no TikTok e registre a URL."
                if view.state == "agendado"
                else f"{name}: a vaga de {when} passou sem ser agendada. Replaneje ou registre o post."
            )
        elif view.publication_status == "rascunho":
            warnings.append(
                f"{name}: a vaga de {when} é de uma ficha em rascunho; marque pronta antes de agendar."
            )
    if missing:
        warnings.append(
            f"A agenda cobre até {_label(covered_until)}, sem buraco a partir de hoje."
            if covered_until
            else "Hoje ainda não tem post nem vaga de ficha pronta."
        )
        if (needed := missing - ready_without) > 0:
            warnings.append(f"Faltam {needed} episódio(s) pronto(s) para completar os próximos 7 dias.")
    if ready_without:
        warnings.append(f"{ready_without} ficha(s) pronta(s) sem vaga: use “Preencher a semana”.")
    return AgendaView(
        today=today,
        days=days,
        streak_days=streak,
        streak_last_day=last if streak else None,
        covered_until=covered_until,
        missing_days=missing,
        ready_without_slot=ready_without,
        warnings=warnings,
    )


def tiktok_studio_fill(db: Database, store: MediaStore, project_id: str) -> TikTokStudioFill:
    """Tudo o que se preenche no TikTok Studio para a vaga, para uma futura extensão própria. Só leitura."""
    with db.read() as conn:
        publication = _row(conn, project_id)
        slot = slot_row(conn, project_id)
    if slot is None or slot["state"] == "cancelado":
        raise NotFound("Esta ficha não tem vaga ativa na agenda.")
    if publication["status"] != "pronto_para_postar":
        raise InvalidOperation(
            "Só ficha pronta para postar (MP4 congelado) vai para o TikTok Studio.",
            code="publication_not_ready",
        )
    draft = PublicationDraft.model_validate_json(publication["draft_json"])
    file = PublicationFile.model_validate_json(publication["file_json"])
    file.available = Path(file.path).is_file()
    return TikTokStudioFill(
        project_id=project_id,
        channel=slot["channel"],
        slot_state=slot["state"],
        slot_revision=slot["revision"],
        file=file,
        description=f"{draft.caption.strip()}\n\n{' '.join(draft.tags)}".strip(),
        caption=draft.caption,
        tags=draft.tags,
        hook=draft.hook,
        ai_generated=True,
        scheduled_for=_when(date.fromisoformat(slot["planned_date"]), slot["planned_time"]),
        cover_seconds=draft.cover_seconds,
    )
