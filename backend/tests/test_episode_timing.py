import asyncio
import hashlib
import sqlite3

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.domain.errors import NotFound
from alterlife.mcp.server import build_server
from alterlife.routine.records import write_json_atomic
from alterlife.routine.timing import Interval, episode_timing, instant, partition, recent_average, snapshot
from timing_fixtures import at, episode, project, publication


def parts(span):
    return {p.key: p.seconds for p in span.parts}


def test_pause_redo_and_next_day_approval(db, store):
    pid = episode(db, store)
    timing = episode_timing(db, store, pid)
    stages = {s.key: s for s in timing.stages}
    assert parts(stages["videos"]) == {
        "agente": None,
        "provedor": 1200,
        "recuperacao": 600,
        "humano": 78000,
        "testes": None,
    }
    assert parts(stages["preparo"]) == {
        "agente": 600,
        "provedor": None,
        "recuperacao": None,
        "humano": None,
        "testes": 300,
    }
    assert timing.elapsed_seconds == 90600
    assert timing.measured_seconds == 80700
    assert timing.unmeasured_seconds == 9900
    assert timing.slowest_stage == "videos"
    assert not timing.completed
    assert timing.finished_at == at(1510)
    assert any("Refação registrada" in missing for missing in stages["videos"].missing)
    # Gate e resultado descrevem a mesma espera humana: união, nunca 2× a duração.
    assert sum(p.seconds or 0 for p in timing.parts) == timing.measured_seconds


def test_parallel_work_unions_same_category_but_does_not_assign_conflicts():
    a = instant(at(0))
    b = instant(at(10))
    intervals = [
        Interval("videos", "provedor", a, b),
        Interval("quadros", "provedor", a, b),
        Interval("videos", "agente", instant(at(5)), b),
    ]
    result = partition(a, b, intervals)
    assert result["elapsed_seconds"] == 600
    assert result["measured_seconds"] == 300
    assert result["unmeasured_seconds"] == 300
    assert {p.key: p.seconds for p in result["parts"]}["provedor"] == 300
    assert {p.key: p.seconds for p in result["parts"]}["agente"] == 0


def test_unknown_actor_open_interval_and_local_routine_are_not_model_time(db, store):
    pid = project(db)
    write_json_atomic(
        store.project_dir(pid) / "rotina" / "execucoes" / "unknown.json",
        {
            "task": {"project_id": pid, "actor": "Claude — agente"},
            "steps": [
                {"step": "roteiro", "actor": "rotina", "wait": None, "started_at": at(0), "ended_at": at(10)},
                {"step": "roteiro", "actor": "agent", "wait": None, "started_at": at(10), "ended_at": None},
                {"step": "roteiro", "actor": "agent", "wait": None, "started_at": at(20), "ended_at": at(15)},
            ],
        },
    )
    result = episode_timing(db, store, pid)
    assert parts(result)["agente"] is None
    assert result.unmeasured_seconds == 1200
    assert result.elapsed_seconds == 1200


def test_publication_average_requires_last_five_valid_completions_and_ignores_late_updates(db, store):
    ids = [project(db, created=n * 1440) for n in range(6)]
    for n, pid in enumerate(ids):
        publication(db, pid, n + 1, n * 1440 + (n + 1) * 60, created=n * 1440)
    # Média das 5 mais recentes = (2+3+4+5+6) h, não inclui o primeiro.
    avg = recent_average(db, store)
    assert avg.mean_elapsed_seconds == 4 * 3600
    assert avg.count == 5 and ids[0] not in avg.episode_ids
    with db.transaction() as conn:
        conn.execute("UPDATE publications SET updated_at=? WHERE project_id=?", (at(20000), ids[-1]))
        # Primeiro/último registro de Publicação pode ser posterior ao post; conclusão não muda.
        conn.execute("UPDATE publications SET created_at=? WHERE project_id=?", (at(20000), ids[-1]))
    assert episode_timing(db, store, ids[-1]).elapsed_seconds == 6 * 3600
    assert recent_average(db, store).mean_elapsed_seconds == 4 * 3600
    with db.transaction() as conn:
        conn.execute("UPDATE projects SET created_at=? WHERE id=?", (at(19000), ids[-1]))
    assert recent_average(db, store).mean_elapsed_seconds == 3.5 * 3600
    assert recent_average(db, store).missing_episode_ids == [ids[-1]]


def test_read_only_snapshot_and_not_found_never_create_or_write(db, store, tmp_path):
    pid = episode(db, store)
    before = hashlib.sha256(db.path.read_bytes()).hexdigest()
    with snapshot(db) as conn, pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("DELETE FROM projects")
    episode_timing(db, store, pid)
    recent_average(db, store)
    assert hashlib.sha256(db.path.read_bytes()).hexdigest() == before
    with pytest.raises(NotFound):
        episode_timing(db, store, "missing")
    from alterlife.storage.database import Database

    absent = tmp_path / "absent.sqlite3"
    with pytest.raises(sqlite3.OperationalError):
        episode_timing(Database(absent), store, pid)
    assert not absent.exists()


def test_api_and_mcp_read_only_contract_exposes_real_intervals(settings, db, store):
    pid = episode(db, store)
    before = hashlib.sha256(db.path.read_bytes()).hexdigest()
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:18647")
    response = client.get(f"/api/projects/{pid}/episode/timing")
    assert response.status_code == 200
    assert {p["key"]: p["seconds"] for p in response.json()["parts"]}["provedor"] == 1200
    assert client.get("/api/episodes/timing/average").json()["mean_elapsed_seconds"] is None
    assert client.post(f"/api/projects/{pid}/episode/timing", json={}).status_code == 405
    assert client.get("/api/projects/missing/episode/timing").status_code == 404

    async def query():
        async with Client(build_server(settings, db=db, store=store)) as mcp:
            result = await mcp.call_tool("get_episode_timing", {"project_id": pid})
            assert not result.is_error
            assert result.structured_content["elapsed_seconds"] == 90600
            average = await mcp.call_tool("get_episode_timing_average", {})
            assert average.structured_content["count"] == 0

    asyncio.run(query())
    assert hashlib.sha256(db.path.read_bytes()).hexdigest() == before


def test_generating_marker_is_not_completion_and_recheck_is_not_provider_time(db, store):
    pid = episode(db, store)
    with db.transaction() as conn:
        conn.execute("UPDATE asset_attempts SET results_done_at=NULL WHERE number=2")
    assert parts(episode_timing(db, store, pid))["provedor"] == 600
    with db.transaction() as conn:
        conn.execute("UPDATE asset_attempts SET results_done_at=? WHERE number=2", (at(201),))
    result = episode_timing(db, store, pid)
    assert parts(result)["provedor"] == 600
    assert any("Conclusão posterior à entrega" in item for stage in result.stages for item in stage.missing)


def test_partial_average_reports_sample_without_fabricating_five_episodes(db, store):
    pid = project(db)
    publication(db, pid, 1, 60)
    result = recent_average(db, store)
    assert result.mean_elapsed_seconds == 3600
    assert result.count == 1 and result.window == 5
    assert result.episode_ids == [pid]
