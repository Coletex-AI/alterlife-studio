"""T36-R1: agenda da semana da Publicação (vagas, agendado humano, dias seguidos, cobertura, preenchimento do TikTok
Studio). Banco temporário; nenhum envio."""

from __future__ import annotations

import asyncio
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.domain.errors import DomainError
from alterlife.domain.publicacao import AgendaFill, DraftSave, PostedRequest, SlotDecision, SlotPlan
from alterlife.mcp.server import build_server
from alterlife.publicacao import agenda, service
from alterlife.publicacao.importing import import_folder
from alterlife.publicacao.service import BRASILIA
from alterlife.storage.database import Database, available_migrations
from test_migracao_0035 import _connect, _insert, _todas

EPISODES = 6


@pytest.fixture
def episodes(db, store, tmp_path):
    """Fila da Herança com 6 episódios: o 1 é o post histórico (08/10); 2–6 ficam prontos para postar."""
    root = tmp_path / "producao" / "heranca-seu-abacaxi"
    root.mkdir(parents=True)
    rows = "".join(
        f"| {n} | Episódio {n} | Pronto | ep{n:02d}/final/master.mp4 |\n" for n in range(1, EPISODES + 1)
    )
    (root / "FILA-DE-EPISODIOS.md").write_text(
        "# A Herança do Seu Abacaxi — fila de episódios\n\n| Ep. | Título | Estado | Arquivo |\n|---|---|---|---|\n"
        + rows,
        encoding="utf-8",
    )
    for n in range(1, EPISODES + 1):
        ep = root / f"ep{n:02d}"
        (ep / "final").mkdir(parents=True)
        (ep / "final" / "master.mp4").write_bytes(f"mp4 sintetico {n}".encode())
        (ep / "POSTAGEM.md").write_text(
            "**Arquivo:** `final/master.mp4`\n\n**Texto na tela (gancho TikTok):**\nO herdeiro chegou!\n\n"
            f"**Legenda:**\nEpisódio {n} da herança.\n\n**Tags (5):**\n#historias #frutas #drama #serie #familia\n\n"
            "**Capa sugerida:** O cofre (C06, aos 32 s).\n",
            encoding="utf-8",
        )
    import_folder(db, store, root)
    posts = {p.draft.episode: p for s in service.queue(db, store).series for p in s.episodes}
    for n in range(2, EPISODES + 1):
        service.mark_ready(db, store, posts[n].project_id, 1, "Coletex", "human")
    return {n: service.get_publication(db, store, p.project_id) for n, p in posts.items()}


def _post(db, store, publication, when: str) -> None:
    service.mark_posted(
        db,
        store,
        publication.project_id,
        PostedRequest(
            expected_revision=service.get_publication(db, store, publication.project_id).revision,
            url="https://www.tiktok.com/@teste/video/1",
            posted_at=when,
        ),
        "Coletex",
        "human",
    )


def _at(day: date, hhmm: str = "09:00") -> datetime:
    return datetime.fromisoformat(f"{day.isoformat()}T{hhmm}:00-03:00")


def test_0043_sobre_v41_preserva_dados_backup_e_regras_da_vaga(tmp_path: Path) -> None:
    path = tmp_path / "studio.sqlite3"
    migrations = available_migrations()
    Database(path, migrations=migrations[:41]).migrate(tmp_path / "backups")
    with sqlite3.connect(path) as conn:
        _insert(conn, "projects", id="p1", name="Preservar")
        _insert(conn, "projects", id="p2", name="Outro")
        for pid, ep in (("p1", 1), ("p2", 2)):
            _insert(
                conn, "publications", project_id=pid, series="S", episode=ep, revision=1, draft_json="{}",
                status="rascunho", actor="x", actor_kind="human",
            )  # fmt: skip
        before = _todas(conn)
    report = Database(path, migrations=migrations[:43]).migrate(tmp_path / "backups")
    # Integração INT4: a reserva vazia 0042 deu lugar à migração real da F2-35; v41 → v43 sem buracos.
    assert report.applied == ["0042_trocar_pessoa.sql", "0043_agenda_publicacao.sql"]
    conn = _connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 43
    after = _todas(conn)
    novas = {"influencer_swap_config", "influencer_swaps", "publication_slots"}
    assert set(after) - set(before) == novas
    assert all(after[t][1] == [] for t in novas)
    assert all(after[t] == data for t, data in before.items())
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    insert = (
        "INSERT INTO publication_slots (project_id, channel, planned_date, planned_time, state, revision, planned_by, "
        "planned_kind, created_at, updated_at) VALUES (?, 'tiktok_studio', ?, '11:00', ?, 1, 'x', 'human', 'x', 'x')"
    )
    with pytest.raises(sqlite3.IntegrityError):  # agendado exige quem agendou e quando
        conn.execute(insert, ("p1", "2026-10-10", "agendado"))
    conn.execute(insert, ("p1", "2026-10-10", "planejado"))
    with pytest.raises(sqlite3.IntegrityError):  # uma vaga ativa por dia
        conn.execute(insert, ("p2", "2026-10-10", "planejado"))
    conn.execute(insert, ("p2", "2026-10-10", "cancelado"))  # cancelada não ocupa o dia
    with pytest.raises(sqlite3.IntegrityError):  # só a ficha existente
        conn.execute(insert, ("p-sem-ficha", "2026-10-11", "planejado"))
    conn.rollback()
    conn.close()
    backups = list((tmp_path / "backups").glob("studio-v41-*.sqlite3"))
    assert len(backups) == 1
    with _connect(backups[0]) as backup:
        assert backup.execute("PRAGMA user_version").fetchone()[0] == 41
        assert _todas(backup) == before


def test_preencher_cinco_prontas_em_cinco_dias_e_avisar_o_que_falta(db, store, episodes):
    today = date(2026, 10, 9)
    filled = agenda.fill_week(db, store, AgendaFill(), "GeminiOMP", "agent", now=_at(today))
    planned = [(s.episode, s.planned_date, s.state, s.planned_kind) for d in filled.days for s in d.slots]
    assert planned == [(n, today + timedelta(days=n - 2), "planejado", "agent") for n in range(2, 7)]
    assert [d.covered for d in filled.days] == [True] * 5 + [False] * 2
    assert filled.covered_until == date(2026, 10, 13) and filled.missing_days == 2
    assert filled.ready_without_slot == 0
    assert "A agenda cobre até 13/10, sem buraco a partir de hoje." in filled.warnings
    assert "Faltam 2 episódio(s) pronto(s) para completar os próximos 7 dias." in filled.warnings
    # O post histórico do ep. 1 (08/10, 11:01) conta como 1 dia seguido; hoje ainda não teve post.
    assert filled.streak_days == 1 and filled.streak_last_day == date(2026, 10, 8)
    # Repetir não duplica nem move vagas.
    again = agenda.fill_week(db, store, AgendaFill(), "GeminiOMP", "agent", now=_at(today))
    assert again.days == filled.days
    # A ficha mostra a vaga dela.
    assert service.get_publication(db, store, episodes[2].project_id).slot.planned_date == today


def test_preencher_pula_dia_ocupado_e_hoje_quando_a_hora_ja_passou(db, store, episodes):
    today = date(2026, 10, 9)
    hhmm = episodes[2].draft.suggested_time
    late = _at(today, "23:59")
    agenda.plan_slot(
        db, store, episodes[6].project_id, SlotPlan(expected_revision=0, planned_date=date(2026, 10, 11),
                                                    planned_time="20:00"), "Coletex", "human", now=late,
    )  # fmt: skip
    filled = agenda.fill_week(db, store, AgendaFill(days=7), "Coletex", "human", now=late)
    dates = {s.episode: s.planned_date for d in filled.days for s in d.slots}
    assert dates == {
        6: date(2026, 10, 11),
        2: date(2026, 10, 10),
        3: date(2026, 10, 12),
        4: date(2026, 10, 13),
        5: date(2026, 10, 14),
    }
    assert all(s.planned_time == hhmm for d in filled.days for s in d.slots if s.episode != 6)
    assert "Hoje ainda não tem post nem vaga de ficha pronta." in filled.warnings


def test_dias_seguidos_com_lacuna_retroativo_e_virada_do_dia(db, store, episodes):
    d = date(2026, 10, 1)
    for n, offset in ((2, 0), (3, 1), (4, 3)):
        _post(db, store, episodes[n], f"{(d + timedelta(days=offset)).isoformat()}T11:00:00-03:00")
    assert agenda.agenda(db, store, now=_at(d + timedelta(days=3))).streak_days == 1
    _post(
        db, store, episodes[5], f"{(d + timedelta(days=2)).isoformat()}T23:30:00-03:00"
    )  # retroativo, Brasília
    assert agenda.agenda(db, store, now=_at(d + timedelta(days=3))).streak_days == 4
    # Na manhã seguinte, sem post ainda, a sequência continua contando até ontem; depois de um dia vazio, zera.
    morning = agenda.agenda(db, store, now=_at(d + timedelta(days=4)))
    assert (morning.streak_days, morning.streak_last_day) == (4, d + timedelta(days=3))
    assert agenda.agenda(db, store, now=_at(d + timedelta(days=5))).streak_days == 0


def test_agendado_e_humano_trava_ficha_e_aviso_de_vaga_vencida(settings, db, store, episodes):
    human = TestClient(create_app(settings), base_url="http://127.0.0.1")
    agent = TestClient(
        create_app(settings.with_overrides(reviewer_kind="agent")), base_url="http://127.0.0.1"
    )
    day = datetime.now(BRASILIA).date() + timedelta(days=2)
    three, route = episodes[3], f"/api/projects/{episodes[3].project_id}/publicacao"
    plan = {"expected_revision": 0, "planned_date": day.isoformat(), "planned_time": "11:00"}
    assert agent.put(route + "/vaga", json=plan).json()["planned_kind"] == "agent"
    clash = agent.put(f"/api/projects/{episodes[4].project_id}/publicacao/vaga", json=plan)
    assert clash.status_code == 422 and clash.json()["detail"]["code"] == "slot_day_taken"
    assert agent.post(route + "/vaga/agendado", json={"expected_revision": 1}).status_code == 403
    assert (
        human.post(
            route + "/vaga/agendado", json={"expected_revision": 1}, headers={"X-Alterlife-Agente": "Codex"}
        )
    ).status_code == 403
    assert human.post(route + "/vaga/agendado", json={"expected_revision": 9}).status_code == 409
    scheduled = human.post(route + "/vaga/agendado", json={"expected_revision": 1})
    assert scheduled.status_code == 200 and scheduled.json()["state"] == "agendado"
    assert scheduled.json()["scheduled_by"] == settings.reviewer_name
    # Agendada: agente não replaneja nem cancela; a ficha não volta a rascunho sem cancelar a vaga.
    assert agent.put(route + "/vaga", json={**plan, "expected_revision": 2}).status_code == 403
    assert agent.post(route + "/vaga/cancelar", json={"expected_revision": 2}).status_code == 403
    edit = {"expected_revision": three.revision, "draft": three.draft.model_dump()}
    locked = human.put(route, json=edit)
    assert locked.status_code == 422 and locked.json()["detail"]["code"] == "publication_scheduled"
    # Na hora marcada, sem post: aviso para confirmar e registrar a URL.
    late = agenda.agenda(db, store, now=_at(day, "11:30"))
    expected = f"Ep. 3 (A Herança do Seu Abacaxi) estava agendado para {day:%d/%m} às 11:00: confirme o post no TikTok e registre a URL."
    assert expected in late.warnings
    cancelled = human.post(route + "/vaga/cancelar", json={"expected_revision": 2})
    assert cancelled.json()["state"] == "cancelado" and cancelled.json()["scheduled_by"] is None
    assert human.put(route, json=edit).status_code == 200  # cancelada: editar volta a ficha a rascunho
    # Ficha em rascunho: vaga planejada avisa e não agenda.
    replanned = agent.put(route + "/vaga", json={**plan, "expected_revision": 3})
    assert replanned.status_code == 200 and replanned.json()["publication_status"] == "rascunho"
    refused = human.post(route + "/vaga/agendado", json={"expected_revision": 4})
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "publication_not_ready"
    view = agenda.agenda(db, store, now=_at(day - timedelta(days=1)))
    assert any("ficha em rascunho" in w for w in view.warnings)
    assert not next(d for d in view.days if d.day == day).covered
    # Passado e MP4 trocado são recusados.
    past = human.put(f"/api/projects/{episodes[5].project_id}/publicacao/vaga",
                     json={**plan, "planned_date": "2020-01-01"})  # fmt: skip
    assert past.status_code == 422 and past.json()["detail"]["code"] == "slot_past"
    five = episodes[5]
    human.put(f"/api/projects/{five.project_id}/publicacao/vaga",
              json={**plan, "planned_date": (day + timedelta(days=1)).isoformat()})  # fmt: skip
    Path(five.file.path).write_bytes(b"trocado depois de revisar")
    changed = human.post(
        f"/api/projects/{five.project_id}/publicacao/vaga/agendado", json={"expected_revision": 1}
    )
    assert changed.status_code == 422 and changed.json()["detail"]["code"] == "file_changed"


def test_preenchimento_do_tiktok_studio_so_leitura(settings, db, store, episodes):
    human = TestClient(create_app(settings), base_url="http://127.0.0.1")
    day = datetime.now(BRASILIA).date() + timedelta(days=3)
    two, three = episodes[2], episodes[3]
    route = f"/api/projects/{two.project_id}/publicacao/vaga"
    assert human.get(route + "/tiktok-studio").status_code == 404
    human.put(route, json={"expected_revision": 0, "planned_date": day.isoformat(), "planned_time": "19:30"})
    with db.read() as conn:
        before = _snapshot(conn)
    fill = human.get(route + "/tiktok-studio")
    assert fill.status_code == 200
    body = fill.json()
    assert body["channel"] == "tiktok_studio" and body["ai_generated"] is True
    assert body["description"] == "Episódio 2 da herança.\n\n#historias #frutas #drama #serie #familia"
    assert body["scheduled_for"] == f"{day.isoformat()}T19:30:00-03:00"
    assert body["file"]["path"] == two.file.path and body["file"]["sha256"] == two.file.sha256
    assert body["slot_state"] == "planejado" and body["cover_seconds"] == 32
    with db.read() as conn:
        assert _snapshot(conn) == before
    # Ficha em rascunho não vai para o TikTok Studio.
    service.save_draft(
        db, store, three.project_id,
        DraftSave(expected_revision=three.revision, draft=three.draft), "Coletex", "human",
    )  # fmt: skip
    agenda.plan_slot(
        db, store, three.project_id,
        SlotPlan(expected_revision=0, planned_date=day + timedelta(days=1), planned_time="11:00"), "Coletex", "human",
    )  # fmt: skip
    refused = human.get(f"/api/projects/{three.project_id}/publicacao/vaga/tiktok-studio")
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "publication_not_ready"


def _snapshot(conn: sqlite3.Connection) -> list:
    return [
        tuple(row)
        for table in ("publications", "publication_slots", "history")
        for row in conn.execute(f"SELECT * FROM {table} ORDER BY 1")  # noqa: S608
    ]


def test_mcp_planeja_e_preenche_mas_nao_mexe_em_vaga_agendada(settings, db, store, episodes):
    server = build_server(settings, db=db, store=store)
    day = datetime.now(BRASILIA).date() + timedelta(days=1)
    pid = episodes[2].project_id

    async def scenario():
        async with Client(server) as client:
            proposed = await client.call_tool(
                "propose_publication_slot",
                {"project_id": pid, "agent": "GeminiOMP", "expected_revision": 0,
                 "planned_date": day.isoformat(), "planned_time": "11:00"},
            )  # fmt: skip
            assert not proposed.is_error and proposed.structured_content["planned_kind"] == "agent"
            agenda.schedule_slot(db, store, pid, SlotDecision(expected_revision=1), "Coletex", "human")
            refused = await client.call_tool(
                "propose_publication_slot",
                {"project_id": pid, "agent": "GeminiOMP", "expected_revision": 2,
                 "planned_date": (day + timedelta(days=1)).isoformat(), "planned_time": "11:00"},
            )  # fmt: skip
            assert refused.is_error
            filled = await client.call_tool("fill_publication_agenda", {"agent": "GeminiOMP"})
            assert not filled.is_error
            slots = [s for d in filled.structured_content["days"] for s in d["slots"]]
            assert sorted(s["episode"] for s in slots) == [2, 3, 4, 5, 6]
            assert next(s for s in slots if s["episode"] == 2)["state"] == "agendado"
            read = await client.call_tool("get_tiktok_studio_fill", {"project_id": pid})
            assert not read.is_error and read.structured_content["slot_state"] == "agendado"
            week = await client.call_tool("get_publication_agenda", {})
            assert not week.is_error and len(week.structured_content["days"]) == 7

    asyncio.run(scenario())
    with pytest.raises(DomainError):
        agenda.schedule_slot(db, store, pid, SlotDecision(expected_revision=2), "GeminiOMP", "agent")
