"""T68 — pedido por voz até a fila: contrato com limites, uma correção, fala preservada e confirmação ligada à fala.

Caso real (12/10): "dinossauro infantil chamado Jorginho" falhou porque o agente escreveu o estilo com mais de 120
caracteres (7 de 12 respostas reproduzidas com o mesmo modelo e contexto, pesquisa/voz-jorginho-1210).
"""
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from alterlife import voice_conversation as voice
from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation

SERIES = voice.Place(page="projects", area="projects", route='{"page":"projects"}', url="#/")
JORGINHO = {"name": "Jorginho", "kind": "character", "style": "Animação 3D infantil, cores suaves",
            "description": "Dinossauro infantil amigável, verde-claro, olhos grandes e sorriso simpático."}
LONGO = JORGINHO | {"style": "Animação 3D infantil lúdica e colorida, traços arredondados e amigáveis, iluminação suave "
                             "de estúdio, fundo neutro e limpo."}


def answer(**fields):
    return json.dumps({"resposta": "ok"} | fields, ensure_ascii=False)


@pytest.fixture
def model(monkeypatch):
    state = SimpleNamespace(replies=[], seen=[])

    def respond(system, context, image):
        state.seen.append(json.loads(context))
        return state.replies.pop(0)
    monkeypatch.setattr(voice, "model_for", lambda db, actor: SimpleNamespace(responder=respond, nome="google-antigravity/gemini-3.8-flash"))
    return state


def counts(db):
    with db.read() as conn:
        return tuple(conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                     for t in ("gemini_web_sheets", "gemini_web_requests", "library_candidates"))


def test_contract_tells_the_agent_the_limits():
    assert "até 90 caracteres" in voice.SYSTEM and "confirmar_ficha" in voice.SYSTEM
    assert len(LONGO["style"]) > 120


def test_style_too_long_is_corrected_once_by_the_same_model(settings, db, model):
    model.replies = [answer(ficha_gemini=LONGO), answer(ficha_gemini=JORGINHO)]
    turn = voice.converse_text(settings, db, SERIES, "Cria um dinossauro infantil chamado Jorginho")
    assert turn["prepared"]["type"] == "ficha_gemini" and turn["prepared"]["fields"]["name"] == "Jorginho"
    assert turn["prepared"]["sheet_id"] is None and isinstance(turn["id"], int)
    assert model.seen[1]["sua_resposta_anterior_foi_recusada"] == ["ficha_gemini.style: String should have at most 120 characters"]
    assert counts(db) == (0, 0, 0)


def test_twice_invalid_keeps_the_speech_and_creates_nothing(settings, db, model):
    model.replies = [answer(ficha_gemini=LONGO), "Claro! Vou criar o Jorginho."]
    with pytest.raises(InvalidOperation) as caught:
        voice.converse_text(settings, db, SERIES, "Cria um dinossauro infantil chamado Jorginho")
    assert caught.value.code == "voice_answer_invalid"
    assert caught.value.details["said"] == "Cria um dinossauro infantil chamado Jorginho"
    assert caught.value.details["problems"] == ["resposta não é JSON"]
    assert counts(db) == (0, 0, 0) and voice.history(db, SERIES) == []


def test_two_actions_are_never_split_into_one(settings, db, model):
    model.replies = [answer(ficha_gemini=JORGINHO, confirmar_ficha=True)] * 2
    with pytest.raises(InvalidOperation) as caught:
        voice.converse_text(settings, db, SERIES, "Cria e já gera o Jorginho")
    assert caught.value.details["problems"] == ["mais de uma ação na mesma resposta"]
    assert counts(db) == (0, 0, 0)


def test_spoken_confirmation_creates_the_prepared_sheet_once(settings, db, model):
    model.replies = [answer(ficha_gemini=JORGINHO), answer(confirmar_ficha=True), answer(confirmar_ficha=True)]
    prepared = voice.converse_text(settings, db, SERIES, "Cria um dinossauro infantil chamado Jorginho")
    done = voice.converse_text(settings, db, SERIES, "Pode criar")
    assert done["prepared"]["type"] == "ficha_gemini_criada" and done["prepared"]["turn_id"] == prepared["id"]
    sheet = voice.gemini_web.get_sheet(db, done["prepared"]["sheet_id"])
    assert sheet["name"] == "Jorginho" and sheet["state"] == "queued"
    assert sheet["style"] == JORGINHO["style"]  # os campos que a pessoa viu, não outros
    first = next(t for t in voice.history(db, SERIES) if t["id"] == prepared["id"])
    assert first["prepared"]["sheet_id"] == sheet["id"]
    again = voice.converse_text(settings, db, SERIES, "Pode criar")
    assert again["prepared"] is None and "Não há ficha preparada" in again["answer"]
    assert counts(db)[0] == 1


def test_confirmation_without_preparation_creates_nothing(settings, db, model):
    model.replies = [answer(confirmar_ficha=True)]
    turn = voice.converse_text(settings, db, SERIES, "Pode criar")
    assert turn["prepared"] is None and counts(db) == (0, 0, 0)


def test_button_confirms_by_turn_id_once_and_only_in_its_page(settings, db, model):
    model.replies = [answer(ficha_gemini=JORGINHO)]
    turn = voice.converse_text(settings, db, SERIES, "Cria um dinossauro infantil chamado Jorginho")
    place = SERIES.model_dump()
    with TestClient(create_app(settings), base_url="http://127.0.0.1") as client:
        other = client.post(f"/api/voice-conversation/ficha/{turn['id']}/confirmar", json={"place": place | {"page": "inbox", "area": "inbox"}})
        assert other.status_code == 404
        one = client.post(f"/api/voice-conversation/ficha/{turn['id']}/confirmar", json={"place": place, "name": "Jorginho"})
        two = client.post(f"/api/voice-conversation/ficha/{turn['id']}/confirmar", json={"place": place})
    assert one.status_code == 200 and two.status_code == 200 and one.json()["id"] == two.json()["id"]
    assert counts(db)[0] == 1


def test_agent_instance_cannot_confirm(settings, db, model):
    agent = replace(settings, reviewer_kind="agent")
    model.replies = [answer(ficha_gemini=JORGINHO), answer(confirmar_ficha=True)]
    voice.converse_text(agent, db, SERIES, "Cria um dinossauro infantil chamado Jorginho")
    turn = voice.converse_text(agent, db, SERIES, "Pode criar")
    assert turn["prepared"] is None and counts(db) == (0, 0, 0)


def test_person_fixes_the_misheard_name_before_creating(settings, db, model):
    model.replies = [answer(ficha_gemini=JORGINHO | {"name": "Georginho"})]
    turn = voice.converse_text(settings, db, SERIES, "o nome é Jorginho")
    sheet = voice.confirm_sheet(settings, db, SERIES, turn["id"], name="Jorginho")
    assert sheet["name"] == "Jorginho"
    stored = next(t for t in voice.history(db, SERIES) if t["id"] == turn["id"])
    assert stored["prepared"]["fields"]["name"] == "Jorginho" and stored["prepared"]["name_fixed_by_person"] is True
