"""T67: arquivar pela tela. Arquivar só tira das listas (e de Para aprovar), nada é apagado; só a pessoa arquiva ou
restaura; item em andamento não sai. Banco temporário e dados sintéticos."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from alterlife import arquivo
from alterlife.api.app import create_app
from alterlife.caixa import service as caixa
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import EntityCreate
from alterlife.domain.models import ProjectCreate
from alterlife.influencer import hub, motions, posts, swaps
from alterlife.library.service import create_entity
from alterlife.projects.service import create_project, list_projects
from alterlife.publicacao import service as publicacao
from alterlife.storage.database import Database
from test_biblioteca_vozes import wav
from test_caixa import serie  # noqa: F401 - fixture da série com ep. 1 postado e eps. 2 e 3 em rascunho
from test_gemini_web import setup, sheet  # noqa: F401 - fixture do Gemini web com extensão simulada
from test_trocar_pessoa import context  # noqa: F401 - fixture do "Trocar a pessoa"

PESSOA = "Revisor de teste"


def _client(settings, kind="human"):
    return TestClient(create_app(replace(settings, reviewer_kind=kind)), base_url="http://127.0.0.1")


def _keys(db, store, settings):
    return {item.key for item in caixa.pending(db, store, settings).items}


def test_projeto_sai_da_lista_e_volta_pela_api_so_pela_pessoa(db, store, settings):
    pid = create_project(db, ProjectCreate(name="Ensaio velho"), PESSOA).id
    client = _client(settings)
    agent = _client(settings, "agent")
    refused = agent.post("/api/arquivados", json={"kind": "projeto", "item_id": pid})
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "archive_human_required"

    done = client.post("/api/arquivados", json={"kind": "projeto", "item_id": pid})
    assert done.status_code == 200 and done.json()["label"] == "Ensaio velho"
    assert pid not in {p.id for p in list_projects(db)}
    assert pid in {p.id for p in list_projects(db, include_archived=True)}
    assert client.get(f"/api/projects/{pid}").status_code == 200  # abrir pelo endereço continua
    listed = client.get("/api/arquivados").json()
    assert [(i["kind"], i["item_id"], i["kind_label"]) for i in listed] == [
        ("projeto", pid, "Projeto/episódio")
    ]
    again = client.post("/api/arquivados", json={"kind": "projeto", "item_id": pid})
    assert again.json()["detail"]["code"] == "archive_already"

    assert (
        agent.post("/api/arquivados/restaurar", json={"kind": "projeto", "item_id": pid}).status_code == 422
    )
    assert (
        client.post("/api/arquivados/restaurar", json={"kind": "projeto", "item_id": pid}).json()["state"]
        == "restored"
    )
    assert pid in {p.id for p in list_projects(db)} and client.get("/api/arquivados").json() == []
    with db.read() as conn:
        events = [
            r[0]
            for r in conn.execute(
                "SELECT event_kind FROM history WHERE project_id = ? ORDER BY rowid", (pid,)
            )
        ]
    assert events[-2:] == ["item_archived", "item_restored"]
    # Arquivar de novo depois de restaurar cria outro registro (o índice só vale para o ativo).
    assert client.post("/api/arquivados", json={"kind": "projeto", "item_id": pid}).status_code == 200


def test_tipo_desconhecido_e_item_inexistente(db, settings):
    client = _client(settings)
    assert client.post("/api/arquivados", json={"kind": "cena", "item_id": "x"}).status_code == 422
    assert (
        client.post("/api/arquivados", json={"kind": "projeto", "item_id": "nao-existe"}).status_code == 404
    )
    assert (
        client.post(
            "/api/arquivados/restaurar", json={"kind": "projeto", "item_id": "nao-existe"}
        ).status_code
        == 404
    )


def test_fila_do_flow_andando_impede_arquivar_o_projeto(db, settings):
    pid = create_project(db, ProjectCreate(name="Com fila"), PESSOA).id
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO asset_runs (id, project_id, export_id, status, max_attempts, expected_settings_json, actor, "
            "created_at, updated_at, source) VALUES ('r1', ?, 'x', 'running', 1, '{}', 'T', 'x', 'x', 'asset')",
            (pid,),
        )
    with pytest.raises(InvalidOperation, match="fila do Flow"):
        arquivo.archive(db, "projeto", pid, PESSOA)
    with db.transaction() as conn:
        conn.execute("UPDATE asset_runs SET status = 'paused' WHERE id = 'r1'")
    assert arquivo.archive(db, "projeto", pid, PESSOA)["state"] == "archived"


def test_influencer_video_post_e_pedido_saem_das_listas_e_de_para_aprovar(db, store, settings, context):  # noqa: F811
    project, entity, motion, post, intent = context
    paid = intent("genjutsu")
    swaps.propose(db, store, settings, project, paid, "MCP", "agent")
    assert f"trocar_pessoa:{paid.id}:confirmar" in _keys(db, store, settings)

    arquivo.archive(db, "pedido_video", paid.id, PESSOA)
    assert paid.id not in {r["id"] for r in swaps.overview(db, project)["requests"]}
    assert f"trocar_pessoa:{paid.id}:confirmar" not in _keys(db, store, settings)

    arquivo.archive(db, "post", post.id, PESSOA)
    assert post.id not in {p.id for p in posts.list_posts(db, store, project)}
    arquivo.archive(db, "movimento", motion.id, PESSOA)
    assert motion.id not in {m.id for m in hub.hub(db, store).motions}
    arquivo.archive(db, "influencer", entity, PESSOA)
    assert entity not in {i.entity_id for i in hub.hub(db, store).influencers}
    assert entity not in {i.entity_id for i in posts.list_influencers(db, store, project).influencers}
    assert motion.id not in {m.id for m in motions.list_motions(db, project)}

    for kind, item_id in (
        ("influencer", entity),
        ("movimento", motion.id),
        ("post", post.id),
        ("pedido_video", paid.id),
    ):
        arquivo.restore(db, kind, item_id, PESSOA)
    assert paid.id in {r["id"] for r in swaps.overview(db, project)["requests"]}
    assert post.id in {p.id for p in posts.list_posts(db, store, project)}
    assert f"trocar_pessoa:{paid.id}:confirmar" in _keys(db, store, settings)


def test_pedido_enviado_ao_flow_impede_arquivar_tudo_que_ele_usa(db, store, settings, context):  # noqa: F811
    project, entity, motion, post, intent = context
    free = intent("simulado")
    swaps.propose(db, store, settings, project, free, "MCP", "agent")
    swaps.send(db, store, settings, free.id, PESSOA, "human")
    for kind, item_id in (("pedido_video", free.id), ("projeto", project), ("influencer", entity),
                          ("movimento", motion.id), ("post", post.id)):  # fmt: skip
        with pytest.raises(InvalidOperation) as blocked:
            arquivo.archive(db, kind, item_id, PESSOA)
        assert blocked.value.code == "archive_blocked" and "Espere voltar" in str(blocked.value)
    assert swaps.process(Database(db.path), store, settings, free.id)["state"] == "ready"
    reserved = swaps.overview(db, project)["reserved_cents"]
    arquivo.archive(db, "pedido_video", free.id, PESSOA)
    assert swaps.overview(db, project)["reserved_cents"] == reserved  # arquivar não mexe nas reservas


def test_rascunho_de_publicacao_sai_da_fila_e_postado_nao_arquiva(db, store, settings, serie):  # noqa: F811
    draft, posted = serie[2], serie[1]
    assert any(k.startswith(f"publicacao:{draft}:") for k in _keys(db, store, settings))
    with pytest.raises(InvalidOperation, match="postado"):
        arquivo.archive(db, "publicacao", posted, PESSOA)
    arquivo.archive(db, "publicacao", draft, PESSOA)
    shown = {p.project_id for s in publicacao.queue(db, store).series for p in s.episodes}
    assert draft not in shown and posted in shown and serie[3] in shown
    assert not any(k.startswith(f"publicacao:{draft}:") for k in _keys(db, store, settings))


def test_voz_escolhida_para_personagem_nao_arquiva_e_livre_sai_da_biblioteca(db, store, settings):
    client = _client(settings)
    query = "name=Minha&origin=gravação+própria&license=consentimento+de+teste"
    voice = client.post(f"/api/voices/reference?{query}", content=wav(3)).json()["id"]
    pid = create_project(db, ProjectCreate(name="Vozes"), PESSOA).id
    entity = create_entity(db, store, pid, EntityCreate(kind="character", name="Dona Voz"), PESSOA).id
    with db.transaction() as conn:
        conn.execute("INSERT INTO character_voices VALUES (?, ?, ?, 'x')", (entity, voice, PESSOA))
    blocked = client.post("/api/arquivados", json={"kind": "voz", "item_id": voice})
    assert blocked.status_code == 422 and "Dona Voz" in blocked.json()["detail"]["message"]
    with db.transaction() as conn:
        conn.execute("DELETE FROM character_voices")
    assert client.post("/api/arquivados", json={"kind": "voz", "item_id": voice}).status_code == 200
    assert voice not in {v["id"] for v in client.get("/api/voices").json()}
    assert client.get(f"/api/voices/{voice}/takes").status_code == 200


def test_ficha_do_gemini_na_fila_nao_arquiva_e_cancelada_sai_da_lista(db, settings, setup):  # noqa: F811
    client, _ = setup
    made = sheet(client)
    blocked = client.post("/api/arquivados", json={"kind": "ficha_gemini", "item_id": made["id"]})
    assert blocked.status_code == 422 and "Cancele primeiro" in blocked.json()["detail"]["message"]
    assert client.post(f"/api/gemini-web/fichas/{made['id']}/cancelar").status_code == 200
    assert (
        client.post("/api/arquivados", json={"kind": "ficha_gemini", "item_id": made["id"]}).status_code
        == 200
    )
    assert made["id"] not in {s["id"] for s in client.get("/api/gemini-web/fichas").json()["sheets"]}
    assert client.get(f"/api/gemini-web/fichas/{made['id']}").status_code == 200
