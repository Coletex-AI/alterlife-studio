"""P12: “Enviar imagem e preencher” — item em rascunho com a imagem, pedido entity_from_image ao agente, atendente com
o modelo simulado e o MCP do estúdio em processo (banco temporário). Nada é aprovado."""

from __future__ import annotations

import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from alterlife import agent_requests as requests
from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import EntityKind, EntityPatch
from alterlife.domain.models import Decision, ProjectCreate, SubjectType
from alterlife.library.service import (
    get_entity,
    record_library_decision,
    update_entity,
    upload_reference_image,
)
from alterlife.projects.service import create_project
from test_atendente import AGENTE, Modelo, estado, novo, rodar
from test_biblioteca import png
from test_mcp_edicao_influencer import call, err, ok

RESPOSTA = {
    "name": "Ruiva da jaqueta verde",
    "physical_description": "Mulher adulta, uns 30 anos, rosto oval, cabelo ruivo curto, pele clara com sardas.",
    "traits": "Sardas no nariz e franja reta.",
    "clothing": "Jaqueta verde de couro sobre camiseta branca.",
    "role": "Sugestão: vizinha curiosa que puxa a trama.",
}


def enviar(db, store, kind=EntityKind.CHARACTER, instruction=""):  # noqa: ANN001
    pid = create_project(db, ProjectCreate(name="P12 — teste"), "Coletex").id
    asset = upload_reference_image(db, store, pid, png(9, 16, (200, 90, 40)), "ruiva.png", "Coletex").asset
    feito = requests.create_entity_from_image(
        db,
        store,
        pid,
        requests.EntityFromImage(asset_id=asset.id, kind=kind, instruction=instruction),
        "Coletex",
    )
    return pid, asset, feito


def test_enviar_imagem_cria_rascunho_com_a_imagem_e_o_pedido_pela_rota(settings, db, store):
    pid = create_project(db, ProjectCreate(name="P12 — rota"), "Coletex").id
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8868") as client:
        enviado = client.post(f"/api/projects/{pid}/library/uploads", content=png(9, 16),
                              headers={"Content-Type": "image/png", "X-Nome-Arquivo": "ruiva.png"})  # fmt: skip
        assert enviado.status_code in (200, 201), enviado.text
        asset_id = enviado.json()["asset"]["id"]
        r = client.post(
            f"/api/projects/{pid}/library/from-image", json={"asset_id": asset_id, "kind": "prop"}
        )
        assert r.status_code == 201, r.text
        entity, pedido = r.json()["entity"], r.json()["request"]
        assert entity["kind"] == "prop" and entity["review"]["state"] == "draft"
        assert [ref["asset"]["id"] for ref in entity["references"]] == [asset_id]
        assert pedido["type"] == "entity_from_image" and pedido["state"] == "aberto"
        assert pedido["target_id"] == entity["id"] and pedido["reference_id"] == entity["references"][0]["id"]
        # Imagem de outro projeto: nada é criado (tudo ou nada).
        outro = create_project(db, ProjectCreate(name="P12 — outro"), "Coletex").id
        recusa = client.post(f"/api/projects/{outro}/library/from-image", json={"asset_id": asset_id})
        assert (
            recusa.status_code in (400, 409, 422)
            and client.get(f"/api/projects/{outro}/library").json()["entities"] == []
        )


def test_atendente_preenche_os_campos_pela_imagem_sem_aprovar(settings, db, store):
    _, asset, feito = enviar(db, store, instruction="Personagem da série de vizinhos")
    eid, rid = feito["entity"]["id"], feito["request"]["id"]
    modelo = Modelo(RESPOSTA)
    assert rodar(novo(settings, db, store, modelo), db) == 1

    imagem = modelo.chamadas[0]["imagem"]
    assert hashlib.sha256(imagem[0]).hexdigest() == asset.sha256
    assert "vizinhos" in modelo.chamadas[0]["contexto"]["pedido"]["instrucao_do_estudio"]
    e = get_entity(db, store, eid)
    assert e.name == RESPOSTA["name"]
    assert (
        RESPOSTA["physical_description"] in e.identity_spec and "Traços marcantes: Sardas" in e.identity_spec
    )
    assert e.notes == f"Papel sugerido: {RESPOSTA['role']}"
    assert [(v.name, v.variant_spec) for v in e.variants] == [("Roupa da imagem", RESPOSTA["clothing"])]
    assert e.review.state.value == "draft" and all(v.review.state.value == "draft" for v in e.variants)
    pedido = estado(db, rid)
    assert pedido["state"] == "respondido" and pedido["result_ref"] == f"{eid}:{e.revision}"
    assert pedido["claimed_by"] == f"agente via MCP ({AGENTE})"


def test_o_que_coletex_escreveu_depois_do_pedido_fica(settings, db, store):
    _, _, feito = enviar(db, store)
    eid = feito["entity"]["id"]
    update_entity(db, store, eid, 1, EntityPatch(name="Dona Célia"), "Coletex")
    assert rodar(novo(settings, db, store, Modelo(RESPOSTA)), db) == 1
    e = get_entity(db, store, eid)
    assert e.name == "Dona Célia"  # o nome escrito por Coletex não é trocado
    assert e.identity_spec.startswith(RESPOSTA["physical_description"])  # vazio: completado


@pytest.mark.parametrize("resposta", [
    "Não consegui ver a imagem.",
    json.dumps({k: v for k, v in RESPOSTA.items() if k != "clothing"}),
    json.dumps({**RESPOSTA, "physical_description": "Garota adolescente de cabelo ruivo."}),
], ids=["sem-json", "sem-roupa", "menor"])  # fmt: skip
def test_resposta_invalida_deixa_o_pedido_aberto_e_nada_gravado(settings, db, store, resposta):
    _, _, feito = enviar(db, store)
    assert rodar(novo(settings, db, store, Modelo(resposta)), db) == 0
    assert estado(db, feito["request"]["id"])["state"] == "aberto"
    assert get_entity(db, store, feito["entity"]["id"]).revision == 1


def test_concluir_exige_revisao_de_quem_pegou_e_em_rascunho(settings, db, store):
    _, _, feito = enviar(db, store)
    eid, rid = feito["entity"]["id"], feito["request"]["id"]
    requests.claim_request(db, rid, "agente via MCP (Claude)")
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, rid, f"{eid}:1", "agente via MCP (Claude)")  # revisão do próprio pedido
    update_entity(db, store, eid, 1, EntityPatch(identity_spec="Escrito por Coletex."), "Coletex")
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, rid, f"{eid}:2", "agente via MCP (Claude)")  # revisão de outra pessoa
    gravada = ok(call(settings, db, store, "propose_library_entity_edit",
                      {"entity_id": eid, "agent": "Claude", "expected_revision": 2, "name": "Ruiva"}))  # fmt: skip
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, eid, gravada["revision"], Decision.APPROVED, "Coletex"
    )
    with pytest.raises(InvalidOperation):
        requests.complete_request(
            db, rid, f"{eid}:{gravada['revision']}", "agente via MCP (Claude)"
        )  # aprovada


def test_retomada_conclui_com_a_revisao_ja_gravada_sem_chamar_o_modelo(settings, db, store):
    _, _, feito = enviar(db, store)
    eid, rid = feito["entity"]["id"], feito["request"]["id"]
    requests.claim_request(db, rid, f"agente via MCP ({AGENTE})")  # gravou e caiu antes de concluir
    ok(call(settings, db, store, "propose_library_entity_edit",
            {"entity_id": eid, "agent": AGENTE, "expected_revision": 1, "name": "Ruiva"}))  # fmt: skip
    modelo = Modelo(RESPOSTA)
    assert rodar(novo(settings, db, store, modelo), db) == 1
    assert modelo.chamadas == [] and estado(db, rid)["result_ref"] == f"{eid}:2"


def test_proposta_pelo_mcp_confere_revisao_e_imagem_e_desatualiza_aprovacao(settings, db, store):
    _, asset, feito = enviar(db, store)
    eid = feito["entity"]["id"]
    update_entity(db, store, eid, 1, EntityPatch(identity_spec="Ruiva adulta."), "Coletex")
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, eid, 2, Decision.APPROVED, "Coletex")
    base = {"entity_id": eid, "agent": "Claude", "expected_revision": 2, "name": "Ruiva"}
    assert "image_not_received" in err(call(settings, db, store, "propose_library_entity_edit",
                                            {**base, "images_viewed": [asset.id]}))  # fmt: skip
    assert "revisão atual" in err(call(settings, db, store, "propose_library_entity_edit",
                                       {**base, "expected_revision": 7}))  # fmt: skip
    assert "kind" in err(call(settings, db, store, "propose_library_entity_edit", {**base, "kind": "prop"}))
    assert get_entity(db, store, eid).revision == 2  # nada gravado nas recusas
    feito = ok(call(settings, db, store, "propose_library_entity_edit", base))
    e = get_entity(db, store, eid)
    assert feito["revision"] == 3 and e.name == "Ruiva" and e.review.state.value != "approved"
