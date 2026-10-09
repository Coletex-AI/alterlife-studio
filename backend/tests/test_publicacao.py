"""F2-31: banco temporário, importação por arquivos, estados humanos e janela de métricas."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.models import ProjectCreate
from alterlife.domain.publicacao import DraftSave, PostedRequest, ReadingCreate
from alterlife.mcp.server import build_server
from alterlife.projects.service import create_project
from alterlife.publicacao import service
from alterlife.publicacao.importing import import_folder
from alterlife.storage.database import Database, available_migrations
from test_migracao_0035 import _connect, _insert, _todas


@pytest.fixture
def source(tmp_path):
    production = tmp_path / "producao"
    root = production / "heranca-seu-abacaxi"
    root.mkdir(parents=True)
    (root / "FILA-DE-EPISODIOS.md").write_text(
        "# A Herança do Seu Abacaxi — fila de episódios\n\n| Ep. | Título | Estado | Arquivo |\n|---|---|---|---|\n"
        "| 1 | O disfarce | Postado | ep01/final/…mp4 |\n| 3 | A vingança | Pronto | ep03/final/…mp4 |\n"
        "| 2 | O troco | Pronto | ep02/final/…mp4 |\n",
        encoding="utf-8",
    )
    for n in (1, 2, 3):
        ep = root / f"ep{n:02d}"
        (ep / "final").mkdir(parents=True)
        (ep / "final" / "master.mp4").write_bytes(b"mp4 sintetico de teste")
        (ep / "POSTAGEM.md").write_text(
            "**Arquivo:** `final/master.mp4`\n\n**Texto na tela (gancho TikTok):**\nEla escondeu a coroa!\n\n"
            "**Legenda:**\nA coroa entregou o disfarce.\n\n**Tags (5):**\n#historias #frutas #drama #serie #familia\n\n"
            "**Horário:** 19h (Brasília).\n\n**Capa sugerida:** A coroa (C06, aos 32–34 s).\n",
            encoding="utf-8",
        )
    folder = production / "edicao" / "ep03"
    folder.mkdir(parents=True)
    (folder / "EP03-edicao-pro.mp4").write_bytes(b"edicao pro sintetica de teste")
    return root


@pytest.fixture
def publication(db, store, source):
    import_folder(db, store, source)
    return {p.draft.episode: p for s in service.queue(db, store).series for p in s.episodes}


def test_0040_sobre_v39_preserva_dados_backup_e_chaves(tmp_path):
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:39]).migrate(tmp_path / "backups")
    conn = _connect(path)
    _insert(conn, "projects", id="p1", name="Projeto preservado")
    before = _todas(conn)
    conn.commit()
    conn.close()
    report = Database(path, migrations=available_migrations()[:40]).migrate(tmp_path / "backups")
    assert report.from_version == 39 and report.to_version == 40
    assert report.backup_path.is_file()
    backup = _connect(report.backup_path)
    assert _todas(backup) == before
    assert backup.execute("PRAGMA user_version").fetchone()[0] == 39
    backup.close()
    conn = _connect(path)
    after = _todas(conn)
    assert set(after) - set(before) == {"publications", "publication_readings"}
    assert all(after[t] == data for t, data in before.items())
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO publications (project_id, series, episode, revision, draft_json, status, actor, actor_kind, created_at, updated_at) "
            "VALUES ('p1','S',1,1,'{}','pronto_para_postar','x','human','x','x')"
        )
    conn.close()


def test_importacao_idempotente_prefere_pro_preserva_edicao_e_historico(db, store, source):
    first = import_folder(db, store, source)
    q = service.queue(db, store, today=date(2026, 10, 9))
    episodes = q.series[0].episodes
    assert [e.draft.episode for e in episodes] == [1, 2, 3]
    one, two, three = episodes
    assert one.status == "postado" and one.posted_at == "2026-10-08T14:01:00Z"
    assert one.posted_url is None  # não inventar uma URL histórica que não foi fornecida
    assert one.readings[0].views == 229
    assert one.readings[0].completion_pct == 9.2 and one.readings[0].average_seconds == 20.9
    assert one.readings[0].likes is None and one.readings[0].followers is None
    assert two.status == three.status == "rascunho"  # Markdown não decide pelo humano no Estúdio
    assert q.series[0].next_project_id == two.project_id
    assert three.file.kind == "edicao_pro" and three.file.path.endswith("EP03-edicao-pro.mp4")
    assert two.file.kind == "final" and two.file.path.endswith("master.mp4")
    assert three.draft.cover_seconds == 32 and three.draft.suggested_time == "19:00"
    changed = service.save_draft(
        db,
        store,
        three.project_id,
        DraftSave(
            expected_revision=1, draft=three.draft.model_copy(update={"caption": "Edição de Coletex."})
        ),
        "Coletex",
        "human",
    )
    (source / "ep03" / "POSTAGEM.md").write_text("Arquivo mudou", encoding="utf-8")
    second = import_folder(db, store, source)
    assert second["created"] == [] and set(second["skipped"]) == set(first["created"])
    assert service.get_publication(db, store, three.project_id).draft.caption == "Edição de Coletex."
    assert service.get_publication(db, store, three.project_id).revision == changed.revision
    assert service.get_publication(db, store, one.project_id).readings == one.readings
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM projects").fetchone()[0] == 3
        assert conn.execute("SELECT count(*) FROM storyboard_blocks").fetchone()[0] == 0


def test_importador_reutiliza_projeto_e_nao_toca_ficha_existente(db, store, source):
    project = create_project(db, ProjectCreate(name="A vingança"), "Coletex")
    draft = service.suggestion(db, store, project.id).draft
    saved = service.save_draft(
        db, store, project.id, DraftSave(expected_revision=0, draft=draft), "Coletex", "human"
    )
    imported = import_folder(db, store, source)
    assert project.id in imported["skipped"]
    assert service.get_publication(db, store, project.id) == saved


def test_estados_permissao_agente_humano_e_conflito(settings, publication):
    pid = publication[3].project_id
    human = TestClient(create_app(settings), base_url="http://127.0.0.1")
    agent = TestClient(
        create_app(settings.with_overrides(reviewer_kind="agent")), base_url="http://127.0.0.1"
    )
    body = {"expected_revision": 1, "draft": publication[3].draft.model_dump()}
    body["draft"]["caption"] = "Rascunho do agente."
    changed = agent.put(f"/api/projects/{pid}/publicacao", json=body)
    assert changed.status_code == 200 and changed.json()["actor_kind"] == "agent"
    route = f"/api/projects/{pid}/publicacao"
    assert agent.post(route + "/pronto", json={"expected_revision": 2}).status_code == 403
    assert (
        human.post(
            route + "/pronto", json={"expected_revision": 2}, headers={"X-Alterlife-Agente": "Codex"}
        ).status_code
        == 403
    )
    posting = {
        "expected_revision": 2,
        "url": "https://www.tiktok.com/@teste/video/123",
        "posted_at": "2020-01-01T11:01:00-03:00",
    }
    assert human.post(route + "/postado", json=posting).status_code == 422
    assert human.post(route + "/pronto", json={"expected_revision": 1}).status_code == 409
    ready = human.post(route + "/pronto", json={"expected_revision": 2})
    assert ready.status_code == 200 and ready.json()["status"] == "pronto_para_postar"
    assert ready.json()["ready_by"] == settings.reviewer_name
    body["expected_revision"] = 3
    assert agent.put(route, json=body).status_code == 422  # não retira decisão humana
    # Humano editar retira pronto; tem que conferir novamente.
    assert human.put(route, json=body).json()["status"] == "rascunho"
    assert human.post(route + "/pronto", json={"expected_revision": 4}).status_code == 200
    posting["expected_revision"] = 5
    assert agent.post(route + "/postado", json=posting).status_code == 403
    bad = {**posting, "url": "https://tiktok.com.evil.invalid/video/123"}
    assert human.post(route + "/postado", json=bad).status_code == 422
    posted = human.post(route + "/postado", json=posting)
    assert posted.status_code == 200 and posted.json()["posted_at"] == "2020-01-01T14:01:00Z"
    body["expected_revision"] = 6
    assert human.put(route, json=body).status_code == 422
    assert (
        agent.post(route + "/leituras", json={"reading_date": "2020-01-02", "views": 10}).status_code == 403
    )
    reading = human.post(route + "/leituras", json={"reading_date": "2020-01-02", "views": 10})
    assert reading.status_code == 201 and reading.json()["readings"][0]["views"] == 10
    assert (
        human.post(route + "/leituras", json={"reading_date": "2019-12-31", "views": 20}).status_code == 422
    )
    assert (
        human.post(
            route + "/leituras", json={"reading_date": "2020-01-03", "views": 20, "completion_pct": 101}
        ).status_code
        == 422
    )
    assert human.get("/api/publicacao").status_code == 200
    assert human.get(route).json()["readings"][0]["views"] == 10


def test_mp4_congelado_na_aprovacao_nao_troca_e_recusa_bytes_alterados(db, store, publication, source):
    two = publication[2]
    approved = service.mark_ready(db, store, two.project_id, 1, "Coletex", "human")
    pro = source.parent / "edicao" / "ep02" / "EP02-edicao-pro.mp4"
    pro.parent.mkdir()
    pro.write_bytes(b"edicao posterior")
    assert service.get_publication(db, store, two.project_id).file.path == approved.file.path
    Path(approved.file.path).write_bytes(b"troca depois de revisar")
    with pytest.raises(InvalidOperation) as refused:
        service.mark_posted(
            db,
            store,
            two.project_id,
            PostedRequest(
                expected_revision=2,
                url="https://www.tiktok.com/@teste/video/123",
                posted_at="2020-01-01T11:01:00-03:00",
            ),
            "Coletex",
            "human",
        )
    assert refused.value.code == "file_changed"
    assert service.get_publication(db, store, two.project_id).status == "pronto_para_postar"


def test_leituras_historico_ordem_e_views30_por_delta_sem_dupla_contagem(db, store, publication):
    two, three = publication[2], publication[3]
    for post, day in ((two, "2019-12-10"), (three, "2020-01-10")):
        service.mark_ready(db, store, post.project_id, 1, "Coletex", "human")
        service.mark_posted(
            db,
            store,
            post.project_id,
            PostedRequest(
                expected_revision=2,
                url="https://www.tiktok.com/@teste/video/123",
                posted_at=day + "T11:01:00-03:00",
            ),
            "Coletex",
            "human",
        )
    for day, views, followers in (
        ("2020-01-02", 100, 500),
        ("2020-01-15", 140, 600),
        ("2020-02-01", 180, 800),
    ):
        service.add_reading(
            db,
            store,
            two.project_id,
            ReadingCreate(reading_date=day, views=views, followers=followers),
            "Coletex",
            "human",
        )
    service.add_reading(
        db,
        store,
        three.project_id,
        ReadingCreate(reading_date="2020-02-01", views=70, followers=900),
        "Coletex",
        "human",
    )
    # Leitura lançada depois, mas com data antiga: não vira a última da conta ou do episódio.
    service.add_reading(
        db,
        store,
        two.project_id,
        ReadingCreate(reading_date="2020-01-03", views=110, followers=550),
        "Coletex",
        "human",
    )
    q = service.queue(db, store, today=date(2020, 2, 1))
    assert q.goal.start_date == date(2020, 1, 3)
    assert q.goal.views_30_days == (180 - 100) + 70
    assert q.goal.followers == 900 and q.goal.followers_date == date(2020, 2, 1)
    assert [r.views for r in service.get_publication(db, store, two.project_id).readings] == [
        180,
        140,
        110,
        100,
    ]
    # Sem base para um post antigo, não atribuir todo o acumulado aos 30 dias.
    with db.transaction() as conn:
        conn.execute(
            "DELETE FROM publication_readings WHERE project_id=? AND reading_date < '2020-01-03'",
            (two.project_id,),
        )
    partial = service.queue(db, store, today=date(2020, 2, 1))
    assert partial.goal.views_30_days == 70 and partial.goal.incomplete


def test_mcp_rascunho_sem_decisao_e_nao_desfaz_pronto(settings, db, store, publication):
    pid = publication[3].project_id
    server = build_server(settings, db=db, store=store)

    async def scenario():
        async with Client(server) as client:
            read = await client.call_tool("get_publication", {"project_id": pid})
            assert not read.is_error and read.structured_content["status"] == "rascunho"
            draft = publication[3].draft.model_dump()
            draft["caption"] = "Texto do MCP."
            saved = await client.call_tool(
                "propose_publication_draft",
                {"project_id": pid, "agent": "Codex", "expected_revision": 1, "draft": draft},
            )
            assert not saved.is_error and saved.structured_content["actor_kind"] == "agent"
            service.mark_ready(db, store, pid, 2, "Coletex", "human")
            refused = await client.call_tool(
                "propose_publication_draft",
                {"project_id": pid, "agent": "Codex", "expected_revision": 3, "draft": draft},
            )
            assert refused.is_error
            queue = await client.call_tool("get_publication_queue", {})
            assert not queue.is_error
            assert (
                next(
                    p
                    for s in queue.structured_content["series"]
                    for p in s["episodes"]
                    if p["project_id"] == pid
                )["status"]
                == "pronto_para_postar"
            )

    asyncio.run(scenario())


def test_rascunho_usa_gancho_do_plano_e_roteiro_sem_gravar(db, store):
    project = create_project(db, ProjectCreate(name="O golpe da coroa"), "Coletex")
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO edit_plans VALUES (?, 1, ?, 'Coletex', 'human', NULL, '2020-01-01T00:00:00Z')",
            (project.id, json.dumps({"gancho": {"texto": "Ela trocou\\Na coroa!"}})),
        )
        conn.execute(
            "INSERT INTO authored_scripts (project_id, revision, story_json, scenes_json, sources_json, author, author_kind, created_at, status) "
            "VALUES (?, 1, ?, '[]', '[]', 'Coletex', 'human', '2020-01-01T00:00:00Z', 'approved')",
            (project.id, json.dumps({"title": "O golpe da coroa", "synopsis": "A coroa revela a herdeira."})),
        )
    draft = service.suggestion(db, store, project.id)
    assert draft.draft.hook == "Ela trocou\na coroa!"
    assert "A coroa revela a herdeira." in draft.draft.caption
    with db.read() as conn:
        assert conn.execute("SELECT * FROM publications WHERE project_id=?", (project.id,)).fetchone() is None


def test_importa_capa_minuto_segundo_e_fonte_final_quando_indica_edicao_pro(db, store, source):
    ep = source / "ep03"
    (ep / "final" / "outro.mp4").write_bytes(b"master antigo")
    (ep / "POSTAGEM.md").write_text(
        "**Arquivo para postar:** `producao/edicao/ep03/EP03-edicao-pro.mp4`\n\n"
        "**Fonte:** `final/master.mp4`\n\n**Capa sugerida:** O tesouro (C09, por volta de 1:07).\n",
        encoding="utf-8",
    )
    import_folder(db, store, source)
    post = next(e for s in service.queue(db, store).series for e in s.episodes if e.draft.episode == 3)
    assert post.draft.cover_seconds == 67
    Path(post.file.path).unlink()
    assert service.get_publication(db, store, post.project_id).file.path.endswith("master.mp4")


def test_download_pronto_revision_hash_e_sem_escrita(settings, db, store, publication):
    p = publication[3]
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    route = f"/api/projects/{p.project_id}/publicacao/arquivo"
    response = client.get(route, params={"expected_revision": p.revision})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "publication_not_ready"
    ready = service.mark_ready(db, store, p.project_id, p.revision, "Pessoa", "human")
    response = client.get(route, params={"expected_revision": ready.revision})
    assert response.status_code == 200
    assert response.headers["content-type"] == "video/mp4"
    assert response.content == Path(ready.file.path).read_bytes()
    assert response.headers["cache-control"] == "no-store"
    assert service.get_publication(db, store, p.project_id) == ready
    assert client.get(route, params={"expected_revision": p.revision}).status_code == 409
    Path(ready.file.path).write_bytes(b"MP4 trocado depois da conferencia humana")
    response = client.get(route, params={"expected_revision": ready.revision})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "file_changed"
    Path(ready.file.path).unlink()
    response = client.get(route, params={"expected_revision": ready.revision})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "file_missing"


def test_download_sem_ficha_ou_revisao_e_origem_extensao(settings):
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    route = "/api/projects/inexistente/publicacao/arquivo"
    assert client.get(route, params={"expected_revision": 1}).status_code == 404
    assert client.get(route).status_code == 422
    assert client.get(route, params={"expected_revision": 0}).status_code == 422
    assert client.get(
        route, params={"expected_revision": 1}, headers={"Origin": "chrome-extension://" + "a" * 32}
    ).status_code == 403
