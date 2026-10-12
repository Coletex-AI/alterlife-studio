"""T38: caixa “Para aprovar”. Banco e Laboratório temporários; só leitura, nada enviado."""

from __future__ import annotations

import asyncio
import hashlib
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.caixa import service as caixa
from alterlife.domain.models import ProjectCreate
from alterlife.domain.publicacao import DraftSave, PublicationDraft, ReadingCreate, SlotDecision, SlotPlan
from alterlife.influencer import swaps
from alterlife.laboratory.service import get_connection, init_laboratory_db, obter_estatisticas
from alterlife.mcp.server import build_server
from alterlife.projects.service import create_project
from alterlife.publicacao import agenda, service
from alterlife.publicacao.importing import import_folder
from alterlife.publicacao.service import BRASILIA
from alterlife.routine import episode_state
from alterlife.storage.database import Database
from influencer_apoio import FFMPEG, character, reference, save
from test_trocar_pessoa import context  # noqa: F401 - fixture do “Trocar a pessoa” (F2-35)

NOW = datetime(2026, 10, 11, 10, 0, tzinfo=BRASILIA)


def _items(db, store, settings, now=NOW) -> dict[str, caixa.PendingItem]:
    return {item.key: item for item in caixa.pending(db, store, settings, now=now).items}


def _wait_frames(db, store, project_id: str, revision: int = 0, waiting: dict | None = None) -> None:
    body = episode_state.Checkpoint(expected_revision=revision, stage="quadros", completed=["roteiro", "objetos"],
                                    waiting=waiting)  # fmt: skip
    episode_state.checkpoint(db, store, project_id, body, "Esteira (GeminiOMP)")


def _draft(db, store, project_id: str, episode: int) -> None:
    draft = PublicationDraft(series="Avulsa", episode=episode, tags=["#a", "#b", "#c", "#d", "#e"])
    service.save_draft(
        db, store, project_id, DraftSave(expected_revision=0, draft=draft), "GeminiOMP", "agent"
    )


@pytest.fixture
def serie(db, store, tmp_path) -> dict[int, str]:
    """Ep. 1 postado (histórico de 08/10, sem URL, leitura em 08/10); eps. 2 e 3 em rascunho com MP4."""
    root = tmp_path / "producao" / "heranca-seu-abacaxi"  # o ep. 1 desta série entra como post histórico
    root.mkdir(parents=True)
    (root / "FILA-DE-EPISODIOS.md").write_text(
        "# A Herança — fila de episódios\n\n| Ep. | Título | Estado | Arquivo |\n|---|---|---|---|\n"
        "| 1 | Um | Postado | ep01/final/master.mp4 |\n| 2 | Dois | Pronto | ep02/final/master.mp4 |\n"
        "| 3 | Três | Pronto | ep03/final/master.mp4 |\n",
        encoding="utf-8",
    )
    for n in (1, 2, 3):
        ep = root / f"ep{n:02d}"
        (ep / "final").mkdir(parents=True)
        (ep / "final" / "master.mp4").write_bytes(f"mp4 sintetico {n}".encode())
        (ep / "POSTAGEM.md").write_text(
            "**Arquivo:** `final/master.mp4`\n\n**Texto na tela (gancho TikTok):**\nO herdeiro chegou!\n\n"
            f"**Legenda:**\nEpisódio {n}.\n\n**Tags (5):**\n#historias #frutas #drama #serie #familia\n\n"
            "**Capa sugerida:** O cofre.\n",
            encoding="utf-8",
        )
    import_folder(db, store, root)
    return {p.draft.episode: p.project_id for s in service.queue(db, store).series for p in s.episodes}


def test_tres_projetos_com_link_e_quem_decide_e_somem_depois_da_decisao(db, store, settings, serie):
    esteira = create_project(db, ProjectCreate(name="Ep. parado nos quadros"), "Teste").id
    _wait_frames(
        db,
        store,
        esteira,
        waiting={"gate": "quadros", "code": "aprovar_quadros", "message": "Aprove os quadros A."},
    )
    items = _items(db, store, settings)

    stop = items[f"esteira:{esteira}"]
    assert (stop.title, stop.open, stop.decider) == ("Esteira: Aprovação dos quadros A", "esteira", "revisor")
    assert stop.requested_by == "Esteira (GeminiOMP)" and stop.project_name == "Ep. parado nos quadros"
    draft = items[f"publicacao:{serie[2]}:pronto"]
    assert (draft.open, draft.decider, draft.episode) == ("publicacao", "pessoa", "Ep. 2 · A Herança")
    reading = items[f"publicacao:{serie[1]}:leitura"]
    assert (reading.open, reading.decider) == ("publicacao", "pessoa")
    assert f"publicacao:{serie[1]}:url" in items

    # Decisões nas telas/rotas que já existem: o item some ao reler.
    _wait_frames(db, store, esteira, revision=1)
    service.mark_ready(db, store, serie[2], 1, "Coletex", "human")
    service.add_reading(
        db, store, serie[1], ReadingCreate(reading_date=date(2026, 10, 9), views=300), "Coletex", "human"
    )
    after = _items(db, store, settings)
    assert not {
        f"esteira:{esteira}",
        f"publicacao:{serie[2]}:pronto",
        f"publicacao:{serie[1]}:leitura",
    } & set(after)
    assert f"publicacao:{serie[3]}:pronto" in after
    # Post fora da janela de 30 dias não pede leitura.
    assert f"publicacao:{serie[1]}:leitura" not in _items(
        db, store, settings, datetime(2026, 11, 20, 9, tzinfo=BRASILIA)
    )


def test_agenda_so_hoje_e_amanha_nao_agendadas_e_agendado_vencido(db, store, settings, serie):
    service.mark_ready(db, store, serie[2], 1, "Coletex", "human")
    other = create_project(db, ProjectCreate(name="Avulso"), "Teste").id
    _draft(db, store, other, 9)
    plans = {
        serie[2]: (date(2026, 10, 11), "23:00"),
        serie[3]: (date(2026, 10, 12), "11:00"),
        other: (date(2026, 10, 13), "11:00"),
    }
    for pid, (day, hhmm) in plans.items():
        agenda.plan_slot(db, store, pid, SlotPlan(expected_revision=0, planned_date=day, planned_time=hhmm), "GeminiOMP",
                         "agent", now=NOW)  # fmt: skip
    items = _items(db, store, settings)
    today, tomorrow = items[f"agenda:{serie[2]}:agendar"], items[f"agenda:{serie[3]}:agendar"]
    assert today.title == "Vaga de hoje, 11/10 às 23:00, ainda não agendada" and today.decider == "pessoa"
    assert today.requested_by == "GeminiOMP (agente)"
    assert "rascunho" in tomorrow.detail and tomorrow.title.startswith("Vaga de amanhã, 12/10")
    assert f"agenda:{other}:agendar" not in items  # 13/10 fica fora

    agenda.schedule_slot(db, store, serie[2], SlotDecision(expected_revision=1), "Coletex", "human", now=NOW)
    assert f"agenda:{serie[2]}:agendar" not in _items(db, store, settings)
    late = _items(db, store, settings, datetime(2026, 10, 12, 8, 0, tzinfo=BRASILIA))
    assert (
        late[f"agenda:{serie[2]}:postado"].title
        == "Agendado para 11/10 às 23:00: confirmar o post e colar a URL"
    )
    assert late[f"agenda:{serie[3]}:agendar"].title.startswith("Vaga de hoje, 12/10")


def test_laboratorio_conta_propostas_sem_criar_o_banco(db, store, settings):
    path = settings.laboratory_db_path
    assert not path.exists()
    result = caixa.pending(db, store, settings, now=NOW)
    assert not path.exists() and not result.items and result.notes
    init_laboratory_db(path)
    with get_connection(path) as conn:
        proposed = obter_estatisticas(conn).ficha_proposta
    assert proposed > 0
    item = _items(db, store, settings)["laboratorio:fichas"]
    assert (item.count, item.open, item.decider) == (proposed, "laboratorio", "pessoa")


def test_fila_do_flow_pausada_nao_iniciada_e_espera_da_pessoa(db, store, settings):
    pid = create_project(db, ProjectCreate(name="Fila"), "Teste").id
    runs = {
        "pausada": ("paused", "Na vez, a caixa do Flow não conferiu.", None),
        "pronta": ("ready", None, None),
        "direitos": (
            "running",
            None,
            '{"human_wait": "espera humano: aceite de direitos de imagem na conta 2"}',
        ),
        "na_fila": ("queued", None, '{"requested_by": "GeminiOMP", "requested_kind": "agent"}'),
    }
    with db.transaction() as conn:
        for run_id, (status, reason, turn) in runs.items():
            conn.execute(
                "INSERT INTO asset_runs (id, project_id, export_id, status, pause_reason, max_attempts, "
                "expected_settings_json, actor, created_at, updated_at, source, turn_json, turn_requested_at) "
                "VALUES (?, ?, 'x', ?, ?, 1, '{}', 'GeminiOMP', '2026-10-09T10:00:00Z', '2026-10-09T10:00:00Z', 'asset', ?, ?)",
                (run_id, pid, status, reason, turn, turn and "2026-10-09T10:00:00Z"),
            )
    items = _items(db, store, settings)
    assert items["fila_flow:pausada"].detail == "Na vez, a caixa do Flow não conferiu."
    assert (items["fila_flow:pausada"].decider, items["fila_flow:pausada"].open) == ("revisor", "fila")
    assert items["fila_flow:pronta"].title.endswith("criada, não iniciada")
    assert items["fila_flow:direitos"].decider == "pessoa"
    assert "fila_flow:na_fila" not in items  # gasto já confirmado ao pedir a vez: espera, não decisão


def _fingerprint(path: Path) -> str:
    conn = sqlite3.connect(path)
    try:
        return hashlib.sha256("\n".join(conn.iterdump()).encode()).hexdigest()
    finally:
        conn.close()


def test_abrir_nao_grava_e_responde_rapido_com_16_projetos(db, store, settings, serie):
    for n in range(13):
        pid = create_project(db, ProjectCreate(name=f"Projeto {n}"), "Teste").id
        _wait_frames(
            db,
            store,
            pid,
            waiting={"gate": "videos", "code": "aprovar_videos", "message": "Aprove os vídeos."},
        )
        _draft(db, store, pid, 10 + n)
    init_laboratory_db(settings.laboratory_db_path)
    before = (_fingerprint(settings.db_path), _fingerprint(settings.laboratory_db_path))
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    started = time.perf_counter()
    response = client.get("/api/para-aprovar")
    elapsed = time.perf_counter() - started
    assert response.status_code == 200, response.text
    assert elapsed < 1.0, elapsed
    body = response.json()
    assert body["total"] == len(body["items"]) and body["by_decider"]["revisor"] == 13
    assert (_fingerprint(settings.db_path), _fingerprint(settings.laboratory_db_path)) == before

    async def scenario():
        async with Client(build_server(settings, db=Database(settings.db_path), store=store)) as mcp:
            read = await mcp.call_tool("get_inbox", {})
            assert not read.is_error and read.structured_content["total"] == body["total"]

    asyncio.run(scenario())
    assert (_fingerprint(settings.db_path), _fingerprint(settings.laboratory_db_path)) == before


@pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")
def test_trocar_pessoa_confirmacao_e_conferencia_quem_decide(db, store, settings, context):  # noqa: F811
    project, _, _, _, intent = context
    paid, free = intent("genjutsu"), intent("simulado")
    swaps.propose(db, store, settings, project, paid, "MCP", "agent")
    swaps.propose(db, store, settings, project, free, "MCP", "agent")
    items = _items(db, store, settings)
    assert items[f"trocar_pessoa:{paid.id}:confirmar"].decider == "pessoa"
    assert "USD 1.59" in items[f"trocar_pessoa:{paid.id}:confirmar"].title
    assert items[f"trocar_pessoa:{free.id}:enviar"].decider == "pessoa_ou_agente"

    sent = swaps.send(db, store, settings, free.id, "GeminiOMP", "agent")
    assert sent["sent_kind"] == "agent"  # envio do simulado, não confirmação humana
    assert swaps.process(Database(db.path), store, settings, free.id)["state"] == "ready"
    check = _items(db, store, settings)[f"trocar_pessoa:{free.id}:conferir"]
    assert check.decider == "pessoa" and "Enviado por GeminiOMP (agente)." in check.detail
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    response = client.post(f"/api/influencer-swaps/{free.id}/review", json={"decision": "approved"})
    assert response.status_code == 200 and response.json()["review"] == "approved"
    assert f"trocar_pessoa:{free.id}:conferir" not in _items(db, store, settings)


def test_ficha_de_influencer_e_fontes_aprovam_na_linha_em_ordem_e_ficam_em_aprovado_hoje(db, store, settings):
    """T42 (caso do Jonny): cadastro e imagem pendentes aparecem com nome claro e a ação exata, antes da ficha que
    espera por eles; aprovados pela rota que a tela usa, saem da lista e entram em “Aprovado hoje”."""
    project_id, entity_id = character(db, store, "Jonny")
    master = reference(db, store, project_id, entity_id, "frente", (200, 40, 40), approve=False)
    save(db, store, entity_id, {"master_reference_id": master})
    now = datetime.now(BRASILIA)
    box = caixa.pending(db, store, settings, now=now)
    mine = [i for i in box.items if i.source == "influencer"]
    assert [i.title for i in mine] == ["Cadastro de Jonny", "Imagem de Jonny", "Ficha de Jonny"]
    cadastro, imagem, ficha = mine
    assert ficha.waits_for == [cadastro.key, imagem.key] and ficha.blockers == []
    assert imagem.thumbnail_asset_id and ficha.thumbnail_asset_id == imagem.thumbnail_asset_id
    assert "imagem-mestra" in imagem.detail and ficha.entity_id == entity_id and ficha.decider == "pessoa"
    assert (imagem.action.subject_type, imagem.action.subject_id) == ("library_reference", master)
    assert (ficha.action.kind, ficha.action.revision) == ("ficha_influencer", 1)
    assert box.decided_today == []

    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    for item in (cadastro, imagem):
        response = client.post("/api/approvals", json={
            "subject_type": item.action.subject_type, "subject_id": item.action.subject_id,
            "subject_revision": item.action.revision, "decision": "approved",
        })  # fmt: skip
        assert response.status_code == 200, response.text
    after = [i for i in caixa.pending(db, store, settings, now=now).items if i.source == "influencer"]
    # A mesma revisão 1 da ficha continua aprovável (regra 1): nada a esperar, nada a regravar.
    assert [(i.title, i.waits_for, i.blockers, i.action.revision) for i in after] == [
        ("Ficha de Jonny", [], [], 1)
    ]
    response = client.post(
        f"/api/library/entities/{entity_id}/influencer/decision",
        json={"expected_revision": 1, "decision": "approved"},
    )
    assert response.status_code == 200, response.text

    done = caixa.pending(db, store, settings, now=now)
    assert not [i for i in done.items if i.source == "influencer"]
    assert [(d.title, d.decision) for d in done.decided_today] == [
        ("Ficha de Jonny", "approved"), ("Imagem de Jonny", "approved"), ("Cadastro de Jonny", "approved"),
    ]  # fmt: skip
    assert done.decided_today[0].project_name == "Influencer — teste"
    # “Hoje” é o dia de Brasília: amanhã a lista começa vazia.
    tomorrow = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), BRASILIA)
    assert caixa.pending(db, store, settings, now=tomorrow).decided_today == []


def test_ficha_incompleta_mostra_o_que_falta_na_propria_linha(db, store, settings):
    project_id, entity_id = character(db, store, "Jonny")
    master = reference(db, store, project_id, entity_id, "frente", (200, 40, 40))
    save(db, store, entity_id, {"master_reference_id": master}, fields={"adult_age": "30 anos"})
    items = [i for i in caixa.pending(db, store, settings, now=NOW).items if i.source == "influencer"]
    assert [i.title for i in items] == ["Cadastro de Jonny", "Ficha de Jonny"]  # a imagem já está aprovada
    assert "Escreva quem é o influencer (persona)." in items[-1].blockers
