"""U08: referências fora da ficha, snapshot exato e decisões humanas individuais."""
from dataclasses import replace
from datetime import datetime

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.caixa.service import pending
from alterlife.domain.library import ReferencePatch
from alterlife.library.service import update_reference
from alterlife.publicacao.service import BRASILIA
from influencer_apoio import approved_influencer, character, reference, save


def test_referencias_novas_sem_rascunho_e_falha_parcial_preserva_historico(db, store, settings):
    pid, entity, _ = approved_influencer(db, store)
    refs = [reference(db, store, pid, entity, view, (i * 30, 80, 90), approve=False)
            for i, view in enumerate(("frente nova", "três-quartos", "perfil novo", "costas", "close"))]
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    snapshot = [item for item in client.get("/api/para-aprovar").json()["items"] if item["entity_id"] == entity]
    assert {item["action"]["subject_id"] for item in snapshot} == set(refs)
    assert all(item["entity_name"] == "Zeca Bigode" and item["thumbnail_asset_id"] for item in snapshot)
    # A pessoa viu revisão 1. Uma edição posterior não entra no lote; as outras quatro continuam.
    update_reference(db, store, refs[2], 1, ReferencePatch(caption="perfil editado"), "Teste")
    codes = []
    for item in snapshot:
        action = item["action"]
        response = client.post("/api/approvals", json={"subject_type": action["subject_type"],
            "subject_id": action["subject_id"], "subject_revision": action["revision"], "decision": "approved"})
        codes.append(response.status_code)
    assert codes.count(200) == 4 and codes.count(409) == 1
    after = pending(db, store, settings, now=datetime.now(BRASILIA))
    remaining = [item for item in after.items if item.entity_id == entity]
    assert [(item.action.subject_id, item.action.revision) for item in remaining] == [(refs[2], 2)]
    with db.read() as conn:
        decisions = conn.execute("SELECT subject_id, subject_revision FROM approvals WHERE subject_id IN (?, ?, ?, ?, ?)", refs).fetchall()
        history = conn.execute("SELECT subject_id FROM history WHERE event_kind = 'decision_recorded' AND subject_id IN (?, ?, ?, ?, ?)", refs).fetchall()
    assert {(r["subject_id"], r["subject_revision"]) for r in decisions} == {(r, 1) for r in refs if r != refs[2]}
    assert {r["subject_id"] for r in history} == set(refs) - {refs[2]}


def test_fontes_da_ficha_nao_duplicam_e_agente_nao_decide(db, store, settings):
    pid, entity = character(db, store)
    master = reference(db, store, pid, entity, "frente", (10, 20, 30), approve=False)
    save(db, store, entity, {"master_reference_id": master})
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    snapshot = client.get("/api/para-aprovar").json()["items"]
    assert len(snapshot) == 3
    assert {item["action"]["subject_id"] for item in snapshot if item["action"]["kind"] == "biblioteca"} == {entity, master}
    for path, body in (("/api/approvals", {"subject_type": "library_reference", "subject_id": master, "subject_revision": 1, "decision": "approved"}),
                       (f"/api/library/entities/{entity}/influencer/decision", {"expected_revision": 1, "decision": "approved"})):
        response = client.post(path, json=body, headers={"X-Alterlife-Agente": "Agente de teste"})
        assert response.status_code == 403
        assert response.json()["detail"]["code"] == "delegation_denied"
    assert client.get("/api/para-aprovar").json()["decided_today"] == []
    # Instância configurada como agente também não ganha aprovação omitindo o cabeçalho.
    agent = TestClient(create_app(replace(settings, reviewer_kind="agent")), base_url="http://127.0.0.1")
    assert agent.post("/api/approvals", json={"subject_type": "library_entity", "subject_id": entity, "subject_revision": 1, "decision": "approved"}).status_code == 403
