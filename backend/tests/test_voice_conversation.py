import base64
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
from test_trocar_pessoa import context as swap_context  # noqa: F401 - fixture sintética


@pytest.fixture
def fake(monkeypatch):
    state = SimpleNamespace(answer={"resposta": "Este projeto tem o personagem Jonny.", "pedido": None})
    def respond(system, context, image):
        return json.dumps(state.answer)
    monkeypatch.setattr(voice, "model_for", lambda db, actor: SimpleNamespace(responder=respond, nome="google-antigravity/gemini-3.8-flash"))
    monkeypatch.setattr(voice, "transcribe", lambda settings, audio: "Quem está neste projeto?")
    return state


def test_question_reads_current_place_without_editing_product(settings, db, store, fake):
    pid, eid = character(db, store, "Jonny")
    with db.read() as conn:
        before = dict(conn.execute("SELECT * FROM library_entities WHERE id = ?", (eid,)).fetchone())
    turn = voice.converse(settings, db, voice.Place(project_id=pid, entity_id=eid), b"fake")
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
    turn = voice.converse(settings, db, voice.Place(project_id=pid, entity_id=eid, reference_id=ref), b"fake")
    request = agent_requests.list_requests(db)[0]
    assert request["id"] == turn["request_id"]
    assert request["state"] == "aberto" and request["result_ref"] is None
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM influencer_profiles").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


def test_unapproved_appearance_does_not_create_request(settings, db, store, fake):
    pid, eid = character(db, store)
    ref = reference(db, store, pid, eid, "rascunho", (10, 20, 30), approve=False)
    fake.answer["pedido"] = {"type": "influencer_appearance", "target_id": eid, "reference_id": ref}
    with pytest.raises(InvalidOperation, match="aprovada"):
        voice.converse(settings, db, voice.Place(project_id=pid, reference_id=ref), b"fake")
    assert agent_requests.list_requests(db) == []


def test_cross_project_target_and_context_are_rejected(settings, db, store, fake):
    pid, _ = character(db, store)
    _, foreign = character(db, store)
    with pytest.raises(NotFound):
        voice.converse(settings, db, voice.Place(project_id=pid, entity_id=foreign), b"fake")
    fake.answer["pedido"] = {"type": "influencer_profile", "target_id": foreign}
    with pytest.raises(InvalidOperation):
        voice.converse(settings, db, voice.Place(project_id=pid), b"fake")
    assert agent_requests.list_requests(db) == []


@pytest.mark.parametrize("pedido", [{"type": "flow", "target_id": "x"}, {"type": "influencer_profile", "target_id": "x", "approve": True}])
def test_model_cannot_extend_action_contract(settings, db, store, fake, pedido):
    pid, _ = character(db, store)
    fake.answer["pedido"] = pedido
    with pytest.raises(InvalidOperation):
        voice.converse(settings, db, voice.Place(project_id=pid), b"fake")
    assert agent_requests.list_requests(db) == []
    assert voice.history(db, voice.Place(project_id=pid)) == []


def test_history_is_short_isolated_and_preserves_other_events(settings, db, store, fake):
    pid, _ = character(db, store)
    other, _ = character(db, store)
    with db.transaction() as conn:
        record_history(conn, pid, "other", "Preservar", "teste", details={"keep": True})
    for i in range(14):
        fake.answer["resposta"] = f"Resposta {i}"
        voice.converse(settings, db, voice.Place(project_id=pid), b"fake")
    assert [t["answer"] for t in voice.history(db, voice.Place(project_id=pid))] == [f"Resposta {i}" for i in range(2, 14)]
    assert voice.history(db, voice.Place(project_id=other)) == []
    with db.read() as conn:
        assert conn.execute("SELECT summary FROM history WHERE project_id = ? AND event_kind = 'other'", (pid,)).fetchone()[0] == "Preservar"


def test_model_failure_leaves_no_request(settings, db, store, fake, monkeypatch):
    pid, _ = character(db, store)
    def fail(*args):
        raise RuntimeError("offline")
    monkeypatch.setattr(voice, "model_for", fail)
    with pytest.raises(ToolUnavailable):
        voice.converse(settings, db, voice.Place(project_id=pid), b"fake")
    assert agent_requests.list_requests(db) == []
    assert voice.history(db, voice.Place(project_id=pid)) == []


def test_audio_route_and_persisted_history(settings, db, store, fake):
    pid, eid = character(db, store, "Jonny")
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        response = client.post("/api/voice-conversation", json={
            "place": {"project_id": pid, "entity_id": eid}, "audio_base64": base64.b64encode(b"fake").decode()})
        assert response.status_code == 200
        assert response.json()["agent"] == "gemini"
        assert client.get("/api/voice-conversation", params={"project_id": pid}).json() == [response.json()]
        assert client.post("/api/voice-conversation", content=b"x" * (voice.MAX_AUDIO_BODY_BYTES + 1)).status_code == 413


def test_episode_request_finishes_as_proposal_only(settings, db, store, fake, episode_input):  # noqa: F811
    client, body = episode_input
    pid = body["source_project_id"]
    save_draft(db, store, pid, DraftSave(expected_revision=0, draft=PublicationDraft(
        series="Série de ensaio", episode=6, tags=["#Dramatika", "#Novela", "#Historia", "#Serie", "#Episodio"])),
        "Coletex", "human")
    fake.answer["pedido"] = {"type": "episode_script", "target_id": "Série de ensaio", "source_project_id": pid}
    turn = voice.converse(settings, db, voice.Place(project_id=pid), b"fake")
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


@pytest.mark.parametrize("page", ["projects", "influencers", "inbox", "candidates"])
def test_global_text_route_does_not_need_project_or_microphone(settings, db, fake, monkeypatch, page):
    def no_audio(*args):
        pytest.fail("Texto não deve abrir a transcrição.")
    monkeypatch.setattr(voice, "transcribe", no_audio)
    place = {"page": page, "area": page, "route": page, "visible": "Página sem projeto"}
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    response = client.post("/api/voice-conversation/text", json={"place": place, "text": "O que está aberto?"})
    assert response.status_code == 200
    assert client.get("/api/voice-conversation", params={"page": page, "area": page, "route": page}).json() == [response.json()]
    assert agent_requests.list_requests(db) == []


def test_history_separates_pages_and_routes_not_visible_content(settings, db, store, fake):
    pid, _ = character(db, store)
    first = voice.Place(project_id=pid, area="biblioteca", route="ficha-a", visible="Primeira seleção")
    other = first.model_copy(update={"route": "ficha-b"})
    fake.answer["resposta"] = "Conversa da primeira ficha"
    turn = voice.converse_text(settings, db, first, "Explique esta ficha")
    fake.answer["resposta"] = "Conversa da segunda ficha"
    second = voice.converse_text(settings, db, other, "Explique a outra ficha")
    assert voice.history(db, first.model_copy(update={"visible": "Seleção atualizada"})) == [turn]
    assert voice.history(db, other) == [second]
    assert voice.history(db, first.model_copy(update={"area": "prompts"})) == []


def test_global_request_can_target_existing_character_only(settings, db, store, fake):
    _, eid = character(db, store)
    place = voice.Place(page="influencers", area="influencers", route="lista")
    fake.answer["pedido"] = {"type": "influencer_profile", "target_id": eid}
    turn = voice.converse_text(settings, db, place, "Prepare a ficha deste personagem")
    assert agent_requests.list_requests(db)[0]["id"] == turn["request_id"]
    fake.answer["pedido"]["target_id"] = "personagem-inventado"
    with pytest.raises(InvalidOperation):
        voice.converse_text(settings, db, place, "Prepare essa outra ficha")
    assert [r["id"] for r in agent_requests.list_requests(db)] == [turn["request_id"]]


def test_gemini_preparation_never_enqueues_images(settings, db, fake):
    fake.answer["ficha_gemini"] = {"name": "Lontra", "kind": "character",
                                 "style": "3D fofo, cores pastel", "description": "Lontra com casaco amarelo"}
    turn = voice.converse_text(settings, db, voice.Place(page="candidates", area="candidates"),
                               "Prepare uma ficha Gemini para uma lontra")
    prepared = turn["prepared"]
    assert prepared["fields"] == fake.answer["ficha_gemini"]
    assert {item["view"] for item in prepared["requests"]} == set(voice.gemini_web.DEFAULT_VIEWS)
    assert all(not item["problems"] for item in prepared["requests"])
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM gemini_web_sheets").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM gemini_web_requests").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM library_candidates").fetchone()[0] == 0


@pytest.mark.parametrize("action", ["aprovar", "gastar", "identidade", "excluir"])
def test_human_actions_only_return_navigation(settings, db, store, fake, action):
    pid, eid = character(db, store)
    place = voice.Place(project_id=pid, entity_id=eid, url=f"#/projeto/{pid}/biblioteca/{eid}")
    with db.read() as conn:
        before = dict(conn.execute("SELECT * FROM library_entities WHERE id = ?", (eid,)).fetchone())
    fake.answer["clique"] = action
    turn = voice.converse_text(settings, db, place, "Execute a decisão por mim")
    assert turn["request_id"] is None and turn["prepared"] is None
    assert turn["links"][0]["url"] == ("#/para-aprovar" if action == "aprovar" else place.url)
    with db.read() as conn:
        assert dict(conn.execute("SELECT * FROM library_entities WHERE id = ?", (eid,)).fetchone()) == before
        assert conn.execute("SELECT count(*) FROM approvals").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


@pytest.mark.parametrize("global_page", [False, True])
def test_swap_preparation_stops_before_confirmation_and_reservation(settings, db, fake, swap_context, global_page):  # noqa: F811
    pid, eid, motion, post, intent = swap_context
    fake.answer["troca"] = intent("genjutsu").model_dump(exclude={"id"}) | {"project_id": pid}
    place = voice.Place(project_id=None if global_page else pid, page="influencers", area="influencers")
    turn = voice.converse_text(settings, db, place, "Prepare a troca sem enviar")
    out = voice.swaps.get(db, turn["prepared"]["id"])
    assert out["state"] == "awaiting_confirmation"
    assert out["estimate_cents"] == 159
    assert out["reserved_cents"] == 0 and out["reserved_credits"] == 0
    assert out["author_kind"] == "agent"
    assert turn["links"][0]["url"] == f"#/projeto/{pid}/influencer"
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


def test_mixed_actions_do_not_leave_partial_request(settings, db, store, fake):
    pid, eid = character(db, store)
    fake.answer.update(pedido={"type": "influencer_profile", "target_id": eid}, clique="aprovar")
    with pytest.raises(InvalidOperation):
        voice.converse_text(settings, db, voice.Place(project_id=pid), "Prepare e aprove")
    assert agent_requests.list_requests(db) == []
    assert voice.history(db, voice.Place(project_id=pid)) == []


def test_existing_project_api_preserves_binary_audio_and_legacy_history(settings, db, store, fake):
    pid, _ = character(db, store)
    legacy = {"said": "Antes da A01", "answer": "Histórico preservado", "agent": "gemini",
              "request_id": None, "area": "estudio"}
    with db.transaction() as conn:
        record_history(conn, pid, "voice_conversation", "Conversa por voz", "teste", details=legacy)
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        path = f"/api/projects/{pid}/voice-conversation"
        assert client.get(path).json() == [legacy]
        response = client.post(path, content=b"fake", params={"area": "biblioteca"})
        assert response.status_code == 200
        assert client.get(path).json() == [legacy, response.json()]
        assert client.get("/api/projects/inexistente/voice-conversation").status_code == 404
