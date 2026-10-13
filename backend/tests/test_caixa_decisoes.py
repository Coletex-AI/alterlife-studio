"""Para aprovar recebe as decisões que antes só existiam na própria página (Coletex, 12/10: "decidir só em Para
aprovar"): roteiro autoral, sinopse, prompt pronto para aprovar, ficha dramática e proposta de voz. Cada linha traz a
revisão exata; decidir pela rota que já existe tira o item da caixa. Banco temporário e dados sintéticos."""

from __future__ import annotations

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.caixa.service import pending
from alterlife.voices import service as voices
from obra_autoral_apoio import cena, decidir, elenco, projeto_vazio, propor
from test_biblioteca_vozes import wav
from test_ficha_dramatica import _propose as propor_ficha
from test_prompts import _criar, _criar_aprovado, _entidade, piloto  # noqa: F401 - fixture
from test_sinopse import TEXT

BASE = "http://127.0.0.1"


def _items(db, store, settings, source=None):
    return [i for i in pending(db, store, settings).items if source is None or i.source == source]


def test_roteiro_autoral_proposto_e_os_prompts_prontos_entram_e_saem_ao_decidir(db, store, settings):
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "Chegada com o bolo", 6), cena(e, "A professora prova", 5)], kind="agent")
    [item] = _items(db, store, settings, "roteiro")
    assert (item.decider, item.open, item.project_id) == ("revisor", "roteiro", e.project_id)
    assert item.action.kind == "roteiro_autoral" and item.action.revision == 1 and item.blockers == []
    assert "2 cenas" in item.detail and "Aprovar cria" in item.detail and "agente" in item.requested_by
    assert _items(db, store, settings, "prompt") == []  # antes de aprovar não há cenas nem prompts

    client = TestClient(create_app(settings), base_url=BASE)
    done = client.post(f"/api/projects/{e.project_id}/authored-script/decision",
                       json={"expected_revision": item.action.revision, "decision": "approved"})  # fmt: skip
    assert done.status_code == 200, done.text
    assert _items(db, store, settings, "roteiro") == []
    prompts = _items(db, store, settings, "prompt")
    assert [p.title.split(" · ")[0] for p in prompts] == ["Prompt da cena 01", "Prompt da cena 02"]
    first = prompts[0]
    assert first.action.kind == "prompt" and first.action.subject_type == "prompt" and first.block_id
    assert first.open == "prompts" and first.detail.startswith(f"Revisão {first.action.revision}.")
    approved = client.post("/api/approvals", json={"subject_type": "prompt", "subject_id": first.action.subject_id,
                                                   "subject_revision": first.action.revision, "decision": "approved"})  # fmt: skip
    assert approved.status_code == 200, approved.text
    assert [p.key for p in _items(db, store, settings, "prompt")] == [prompts[1].key]


def test_roteiro_recusado_sai_e_nova_proposta_volta(db, store, settings):
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "Chegada", 6)], kind="agent")
    decidir(db, e.project_id, "rejected")
    assert _items(db, store, settings, "roteiro") == []
    propor(db, e, [cena(e, "Chegada, de novo", 6)], kind="agent")
    [item] = _items(db, store, settings, "roteiro")
    assert item.action.revision == 2


def test_prompt_com_pendencia_nao_e_decisao(db, store, settings, piloto):  # noqa: F811
    prompt = _criar(db, store, piloto, 1)
    if prompt.can_approve:  # o piloto pode trazer o roteiro completo; então ele aparece pronto
        assert prompt.id in {i.action.subject_id for i in _items(db, store, settings, "prompt")}
    else:
        assert prompt.id not in {
            i.action.subject_id for i in _items(db, store, settings, "prompt") if i.action
        }


def test_sinopse_proposta_entra_e_sai_ao_decidir(db, store, settings, piloto):  # noqa: F811
    _criar_aprovado(db, store, piloto, 1)
    client = TestClient(create_app(settings), base_url=BASE)
    proposed = client.post(f"/api/projects/{piloto}/story-synopsis", json={"expected_revision": 0, **TEXT})
    assert proposed.status_code == 201, proposed.text
    [item] = [i for i in _items(db, store, settings, "roteiro") if i.key.endswith(":sinopse")]
    assert (
        item.action.kind == "sinopse" and item.action.subject_id == piloto and TEXT["logline"] in item.detail
    )
    done = client.post(f"/api/projects/{piloto}/story-synopsis/decision",
                       json={"expected_revision": item.action.revision, "decision": "approved"})  # fmt: skip
    assert done.status_code == 200, done.text
    assert not [i for i in _items(db, store, settings, "roteiro") if i.key.endswith(":sinopse")]


def test_ficha_dramatica_proposta_entra_e_sai_ao_decidir(db, store, settings, piloto):  # noqa: F811
    entity_id = _entidade(db, store, piloto, "7 dourado").id
    propor_ficha(db, entity_id)
    [item] = _items(db, store, settings, "ficha_dramatica")
    assert (item.action.kind, item.action.subject_id, item.entity_id) == (
        "ficha_dramatica",
        entity_id,
        entity_id,
    )
    assert item.open == "item_biblioteca" and item.decider == "revisor"
    client = TestClient(create_app(settings), base_url=BASE)
    done = client.post(f"/api/library/entities/{entity_id}/dramatic-profile/decision",
                       json={"expected_revision": item.action.revision, "decision": "rejected"})  # fmt: skip
    assert done.status_code == 200, done.text
    assert _items(db, store, settings, "ficha_dramatica") == []


def test_proposta_de_voz_e_so_da_pessoa_e_sai_ao_decidir(db, store, settings):
    e = elenco(db, store, projeto_vazio(db))
    client = TestClient(create_app(settings), base_url=BASE)
    query = "name=Narradora&origin=gravação+própria&license=consentimento+de+teste"
    voice = client.post(f"/api/voices/reference?{query}", content=wav(3)).json()["id"]
    voices.propose_character_voice(db, e.ids["framboesa"], voice, "jovem e ansiosa", "Claude")
    [item] = _items(db, store, settings, "voz")
    assert item.decider == "pessoa" and item.action.kind == "voz_personagem" and item.open == "vozes"
    assert item.title == "Voz “Narradora” para Framboesa" and "jovem e ansiosa" in item.detail
    done = client.post(
        f"/api/voices/proposals/{item.action.subject_id}/decision", json={"decision": "approved"}
    )
    assert done.status_code == 200, done.text
    assert _items(db, store, settings, "voz") == []


def test_cena_com_prompt_esperando_entra_e_sai_ao_aprovar(db, store, settings, piloto):  # noqa: F811
    from alterlife.storyboard.queries import active_blocks

    prompt = _criar(db, store, piloto, 2)
    client = TestClient(create_app(settings), base_url=BASE)
    with db.read() as conn:
        block = next(b for b in active_blocks(conn, piloto) if b["id"] == prompt.block_id)
        unprompted = [b["id"] for b in active_blocks(conn, piloto) if b["id"] != prompt.block_id]
    assert prompt.block_id not in {
        i.block_id for i in _items(db, store, settings, "cena")
    }  # aprovada: nada a decidir
    revoke = {
        "subject_type": "storyboard_block",
        "subject_id": block["id"],
        "subject_revision": block["revision"],
    }
    assert client.post("/api/approvals", json={**revoke, "decision": "revoked"}).status_code == 200
    [item] = [i for i in _items(db, store, settings, "cena") if i.block_id == prompt.block_id]
    assert (
        item.action.subject_type == "storyboard_block"
        and item.open == "estudio"
        and item.decider == "revisor"
    )
    assert item.title.startswith("Cena 02 · ")
    assert not {i.block_id for i in _items(db, store, settings, "cena")} & set(
        unprompted
    )  # sem prompt não entra
    assert client.post("/api/approvals", json={**revoke, "decision": "approved"}).status_code == 200
    assert prompt.block_id not in {i.block_id for i in _items(db, store, settings, "cena")}
