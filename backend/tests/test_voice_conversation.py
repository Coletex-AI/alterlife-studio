import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from alterlife import agent_requests
from alterlife import voice_conversation as voice
from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation, NotFound, ToolUnavailable
from alterlife.domain.publicacao import DraftSave, PublicationDraft
from alterlife.publicacao.service import save_draft
from alterlife.storage.history import record_history
from influencer_apoio import character, reference
from test_esteira_preparo import _prepare, episode_input  # noqa: F401 - fixture compartilhada


@pytest.fixture
def fake(monkeypatch):
    state = SimpleNamespace(answer={"resposta": "Este projeto tem o personagem Jonny.", "pedido": None})
    def respond(system, context, image):
        return json.dumps(state.answer)
    monkeypatch.setattr(voice, "model_for", lambda agent: SimpleNamespace(responder=respond))
    monkeypatch.setattr(voice, "transcribe", lambda settings, audio: "Quem está neste projeto?")
    return state


def test_question_reads_current_place_without_editing_product(settings, db, store, fake):
    pid, eid = character(db, store, "Jonny")
    with db.read() as conn:
        before = dict(conn.execute("SELECT * FROM library_entities WHERE id = ?", (eid,)).fetchone())
    turn = voice.converse(settings, db, pid, voice.Place(entity_id=eid), b"fake")
    assert turn["request_id"] is None
    with db.read() as conn:
        assert dict(conn.execute("SELECT * FROM library_entities WHERE id = ?", (eid,)).fetchone()) == before
        assert conn.execute("SELECT count(*) FROM approvals").fetchone()[0] == 0
    assert agent_requests.list_requests(db) == []


@pytest.mark.parametrize("kind", ["influencer_profile", "influencer_appearance"])
def test_spoken_action_creates_only_pending_request(settings, db, store, fake, kind):
    pid, eid = character(db, store, "Jonny")
    ref = reference(db, store, pid, eid, "Jonny", (10, 20, 30)) if kind.endswith("appearance") else None
    fake.answer["pedido"] = {"type": kind, "target_id": eid, "reference_id": ref}
    turn = voice.converse(settings, db, pid, voice.Place(entity_id=eid, reference_id=ref), b"fake")
    request = agent_requests.list_requests(db)[0]
    assert request["id"] == turn["request_id"]
    assert request["state"] == "aberto" and request["result_ref"] is None
    assert "Para aprovar" in turn["answer"]
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM influencer_profiles").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


def test_unapproved_appearance_does_not_create_request(settings, db, store, fake):
    pid, eid = character(db, store)
    ref = reference(db, store, pid, eid, "rascunho", (10, 20, 30), approve=False)
    fake.answer["pedido"] = {"type": "influencer_appearance", "target_id": eid, "reference_id": ref}
    with pytest.raises(InvalidOperation, match="aprovada"):
        voice.converse(settings, db, pid, voice.Place(reference_id=ref), b"fake")
    assert agent_requests.list_requests(db) == []


def test_cross_project_target_and_context_are_rejected(settings, db, store, fake):
    pid, _ = character(db, store)
    _, foreign = character(db, store)
    with pytest.raises(NotFound):
        voice.converse(settings, db, pid, voice.Place(entity_id=foreign), b"fake")
    fake.answer["pedido"] = {"type": "influencer_profile", "target_id": foreign}
    with pytest.raises(InvalidOperation):
        voice.converse(settings, db, pid, voice.Place(), b"fake")
    assert agent_requests.list_requests(db) == []


@pytest.mark.parametrize("pedido", [{"type": "flow", "target_id": "x"}, {"type": "influencer_profile", "target_id": "x", "approve": True}])
def test_model_cannot_extend_action_contract(settings, db, store, fake, pedido):
    pid, _ = character(db, store)
    fake.answer["pedido"] = pedido
    with pytest.raises(InvalidOperation):
        voice.converse(settings, db, pid, voice.Place(), b"fake")
    assert agent_requests.list_requests(db) == []
    assert voice.history(db, pid) == []


def test_history_is_short_isolated_and_preserves_other_events(settings, db, store, fake):
    pid, _ = character(db, store)
    other, _ = character(db, store)
    with db.transaction() as conn:
        record_history(conn, pid, "other", "Preservar", "teste", details={"keep": True})
    for i in range(14):
        fake.answer["resposta"] = f"Resposta {i}"
        voice.converse(settings, db, pid, voice.Place(), b"fake")
    assert [t["answer"] for t in voice.history(db, pid)] == [f"Resposta {i}" for i in range(2, 14)]
    assert voice.history(db, other) == []
    with db.read() as conn:
        assert conn.execute("SELECT summary FROM history WHERE project_id = ? AND event_kind = 'other'", (pid,)).fetchone()[0] == "Preservar"


def test_model_failure_leaves_no_request(settings, db, store, fake, monkeypatch):
    pid, _ = character(db, store)
    def fail(*args):
        raise RuntimeError("offline")
    monkeypatch.setattr(voice, "model_for", fail)
    with pytest.raises(ToolUnavailable):
        voice.converse(settings, db, pid, voice.Place(), b"fake")
    assert agent_requests.list_requests(db) == []
    assert voice.history(db, pid) == []


def test_audio_route_and_persisted_history(settings, db, store, fake):
    pid, eid = character(db, store, "Jonny")
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        response = client.post(f"/api/projects/{pid}/voice-conversation?agent=claude&entity_id={eid}", content=b"fake")
        assert response.status_code == 200
        assert response.json()["agent"] == "claude"
        assert client.get(f"/api/projects/{pid}/voice-conversation").json() == [response.json()]
        assert client.post(f"/api/projects/{pid}/voice-conversation?agent=paid-api", content=b"fake").status_code == 422
        assert client.post(f"/api/projects/{pid}/voice-conversation", content=b"x" * (voice.MAX_AUDIO_BYTES + 1)).status_code == 413


def test_episode_request_finishes_as_proposal_only(settings, db, store, fake, episode_input):  # noqa: F811
    client, body = episode_input
    pid = body["source_project_id"]
    save_draft(db, store, pid, DraftSave(expected_revision=0, draft=PublicationDraft(
        series="Série de ensaio", episode=6, tags=["#Dramatika", "#Novela", "#Historia", "#Serie", "#Episodio"])),
        "Coletex", "human")
    fake.answer["pedido"] = {"type": "episode_script", "target_id": "Série de ensaio", "source_project_id": pid}
    turn = voice.converse(settings, db, pid, voice.Place(), b"fake")
    request = agent_requests.list_requests(db)[0]
    assert request["id"] == turn["request_id"] and request["baseline_revision"] == 6
    agent_requests.claim_request(db, request["id"], "Claude")
    with pytest.raises(InvalidOperation):
        agent_requests.complete_request(db, request["id"], f"{pid}:1", "Claude")
    out = _prepare(client, body)
    agent_requests.complete_request(db, request["id"], f"{out['project_id']}:{out['script_revision']}", "Claude")
    script = client.get(f"/api/projects/{out['project_id']}/authored-script").json()
    assert script["current"]["status"] == "proposed" and script["approved"] is None
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0
