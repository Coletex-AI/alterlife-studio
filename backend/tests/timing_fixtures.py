"""Fixtures persistidas de cronologia: nenhum serviço ou arquivo real."""

import uuid
from datetime import UTC, datetime, timedelta

from alterlife.routine.records import write_json_atomic
from alterlife.storage.history import record_history

BASE = datetime(2026, 10, 1, 8, tzinfo=UTC)


def at(minutes: float) -> str:
    return (BASE + timedelta(minutes=minutes)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def project(db, name="Série temporária — Ep. 6", created=0):
    pid = str(uuid.uuid4())
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id,name,language,aspect_ratio,revision,storyboard_revision,transcript_revision,created_at,updated_at) VALUES (?,?,'pt-BR','9:16',1,0,0,?,?)",
            (pid, name, at(created), at(created)),
        )
    return pid


def queue(conn, pid, run_id, source, created):
    conn.execute(
        "INSERT INTO asset_runs (id,project_id,export_id,status,max_attempts,expected_settings_json,actor,created_at,updated_at,source) VALUES (?,?,'pacote','paused',3,'{}','Operador temporário',?,?,?)",
        (run_id, pid, at(created), at(created), source),
    )
    item = run_id + "-item"
    conn.execute(
        "INSERT INTO asset_run_items (id,run_id,item_code,position,state) VALUES (?,?,'B01',1,'finished')",
        (item, run_id),
    )
    return item


def attempt(conn, item, number, created, sent, result):
    conn.execute(
        "INSERT INTO asset_attempts (id,run_item_id,number,state,text_sha256,references_json,created_at,updated_at,submitted_at,first_result_at,results_done_at) VALUES (?,?,?,'done','hash','[]',?,?,?,?,?)",
        (item + str(number), item, number, at(created), at(result), at(sent), at(sent + 0.01), at(result)),
    )


def publication(db, pid, episode, posted, created=0):
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO publications (project_id,series,episode,revision,draft_json,status,ready_by,ready_at,posted_at,actor,actor_kind,created_at,updated_at) VALUES (?,'Série temporária',?,1,'{}','postado','Pessoa',?,?, 'Pessoa','human',?,?)",
            (pid, episode, at(posted), at(posted), at(created), at(posted)),
        )


def episode(db, store):
    pid = project(db)
    result_id = str(uuid.uuid4())
    with db.transaction() as conn:
        item = queue(conn, pid, "fila-video", "scene_video", 15)
        attempt(conn, item, 1, 15, 120, 130)  # pausa não é provedor: 08:15–10:00
        attempt(conn, item, 2, 180, 185, 195)  # refação 11:00–11:05; provedor 11:05–11:15
        queue(conn, pid, "fila-quadro", "scene_image", 30)
        queue(conn, pid, "fila-biblioteca", "asset", 20)
        conn.execute(
            "INSERT INTO generation_results (id,project_id,media_kind,relative_path,mime_type,sha256,size_bytes,association,status,decided_by,decided_kind,decided_at,created_at,updated_at) VALUES (?,?,'video','temporario.mp4','video/mp4','hash',1,'unassigned','rejected','Pessoa','human',?,?,?)",
            (result_id, pid, at(1500), at(200), at(1500)),
        )
        conn.execute(
            "INSERT INTO asset_attempt_options (attempt_id,option_key,ordinal,result_id,created_at,delivered_at) VALUES (?,'option',1,?,?,?)",
            (item + "2", result_id, at(195), at(200)),
        )
        record_history(
            conn,
            pid,
            "generation_result_imported",
            "Importação temporária",
            "Operador",
            subject_type="generation_result",
            subject_id=result_id,
            now=at(200),
        )
        record_history(
            conn,
            pid,
            "generation_result_rejected",
            "Decisão no dia seguinte",
            "Pessoa",
            subject_type="generation_result",
            subject_id=result_id,
            details={"actor_kind": "human", "decision": "rejected"},
            now=at(1500),
        )
        for minute, stage in (
            (15, "roteiro"),
            (20, "objetos"),
            (30, "quadros"),
            (200, "videos"),
            (1500, "videos"),
            (1510, "final"),
        ):
            state = {
                "stage": stage,
                "redos": [{"scene": "C01", "kind": "video"}] if minute >= 200 else [],
                "decisions": {"videos": {"actor_kind": "human"}} if minute >= 1500 else {},
                "waiting": {"gate": "videos"} if minute == 200 else None,
            }
            record_history(
                conn,
                pid,
                "episode_checkpoint",
                "Etapa temporária",
                "Operador",
                details={"state": state},
                now=at(minute),
            )
    steps = [
        {
            "step": "preparo",
            "actor": "agent",
            "wait": None,
            "started_at": at(0),
            "ended_at": at(10),
            "ids": {},
        },
        {
            "step": "preparo",
            "actor": "rotina",
            "wait": "testes",
            "started_at": at(10),
            "ended_at": at(15),
            "ids": {},
        },
        {
            "step": "acompanhamento",
            "actor": "provedor",
            "wait": "provedor",
            "started_at": at(15),
            "ended_at": at(200),
            "ids": {"run_id": "fila-video"},
        },
        {
            "step": "recuperacao",
            "actor": "rotina",
            "wait": "recuperacao",
            "started_at": at(195),
            "ended_at": at(200),
            "ids": {"run_id": "fila-video"},
        },
    ]
    write_json_atomic(
        store.project_dir(pid) / "rotina" / "execucoes" / "temporario.json",
        {"task": {"project_id": pid}, "steps": steps},
    )
    return pid
