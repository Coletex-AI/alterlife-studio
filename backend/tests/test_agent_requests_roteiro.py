"""A02: pedido de roteiro de episódio ao agente; concluir exige o roteiro proposto, nunca aprovado."""
import pytest

from alterlife import agent_requests as requests
from alterlife.domain.errors import DomainError, InvalidOperation
from alterlife.domain.publicacao import DraftSave, PublicationDraft
from alterlife.publicacao.service import save_draft
from test_esteira_preparo import _prepare, episode_input  # noqa: F401 - fixture compartilhada

TAGS = ["#Dramatika", "#Novela", "#Historia", "#Serie", "#Episodio"]


@pytest.fixture
def series(episode_input, db, store):  # noqa: F811
    client, body = episode_input
    save_draft(db, store, body["source_project_id"], DraftSave(expected_revision=0, draft=PublicationDraft(
        series="Série de ensaio", episode=6, tags=TAGS)), "Coletex", "human")
    return client, body


def ask(db, body, target="  série   de ENSAIO ", idea=""):
    return requests.create_request(db, requests.RequestCreate(
        type="episode_script", target_id=target, source_project_id=body["source_project_id"], instruction=idea), "Coletex")


def script(client, project_id):
    return client.get(f"/api/projects/{project_id}/authored-script").json()


def test_request_completes_only_with_new_proposed_episode(series, db):
    client, body = series
    request = ask(db, body, idea="Morango tenta vender a mansão")
    # Alvo = série com o nome da Publicação; base = último episódio; ideia vira dado.
    assert (request["state"], request["target_id"], request["baseline_revision"]) == ("aberto", "Série de ensaio", 6)
    assert "episódio 7" in request["instruction"] and request["instruction"].endswith("Morango tenta vender a mansão")
    assert ask(db, body, target="Série de ensaio")["id"] == request["id"]
    requests.claim_request(db, request["id"], "Claude")
    for result in ("sem-separador", f"{body['source_project_id']}:1", "inexistente:1"):
        with pytest.raises(InvalidOperation):
            requests.complete_request(db, request["id"], result, "Claude")
    out = _prepare(client, body)
    ref = f"{out['project_id']}:{out['script_revision']}"
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, request["id"], ref, "Gemini")
    done = requests.complete_request(db, request["id"], ref, "Claude")
    assert done["state"] == "respondido" and done["result_ref"] == ref
    view = script(client, out["project_id"])
    assert view["current"]["status"] == "proposed" and view["approved"] is None


def test_approved_or_previous_episode_cannot_complete(series, db):
    client, body = series
    early = _prepare(client, body)  # ep. 7 preparado antes do pedido
    request = ask(db, body)
    assert request["baseline_revision"] == 7
    requests.claim_request(db, request["id"], "Claude")
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, request["id"], f"{early['project_id']}:1", "Claude")
    late = _prepare(client, {**body, "episode": 8})
    approved = client.post(f"/api/projects/{late['project_id']}/authored-script/decision",
                           json={"expected_revision": 1, "decision": "approved"})
    assert approved.status_code == 200, approved.text
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, request["id"], f"{late['project_id']}:1", "Claude")
    assert requests.list_requests(db, "Série de ensaio")[0]["state"] == "em_andamento"


@pytest.mark.parametrize("claimed", [False, True])
def test_cancel_frees_series_for_new_request(series, db, claimed):
    client, body = series
    first = ask(db, body)
    if claimed:
        requests.claim_request(db, first["id"], "Claude")
    assert requests.cancel_request(db, first["id"])["state"] == "cancelado"
    out = _prepare(client, body)
    with pytest.raises(InvalidOperation):
        requests.claim_request(db, first["id"], "Claude")
    with pytest.raises(InvalidOperation):
        requests.complete_request(db, first["id"], f"{out['project_id']}:1", "Claude")
    second = ask(db, body)
    assert second["id"] != first["id"] and second["state"] == "aberto"
    assert [r["id"] for r in requests.list_requests(db, "Série de ensaio")] == [second["id"], first["id"]]


def test_request_needs_previous_episode_of_same_series(series, db):
    _, body = series
    with pytest.raises(InvalidOperation):
        ask(db, body, target="Outra série")
    with pytest.raises(DomainError):
        requests.create_request(db, requests.RequestCreate(type="episode_script", target_id="Série de ensaio"), "Coletex")
    with pytest.raises(DomainError):
        requests.create_request(db, requests.RequestCreate(
            type="episode_script", target_id="Série de ensaio", source_project_id="inexistente"), "Coletex")
    with pytest.raises(InvalidOperation):
        requests.create_request(db, requests.RequestCreate(
            target_id="qualquer", source_project_id=body["source_project_id"]), "Coletex")
