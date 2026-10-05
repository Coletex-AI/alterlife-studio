"""Ficha dramática do personagem (D2, 04/10/2026): registro próprio ao lado do item da Biblioteca, com revisões,
autoria, decisão e as versões exatas das fontes (identidade, aparências, roteiros das cenas, papel da adaptação,
sinopse aprovada). As fontes são conferidas ao propor (o que quem escreveu leu) e de novo ao aprovar. Identidade,
aparências, roteiros, aprovações e pacotes não mudam."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.dramatic_profile import ProfileDecision, ProfilePropose
from alterlife.domain.errors import InvalidOperation, NotFound, RevisionConflict
from alterlife.domain.library import VariantPatch
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.library import dramatic_profiles as profiles
from alterlife.library.service import update_variant
from alterlife.prompts.service import get_prompt, update_prompt
from test_fila_flow import BASE
from test_prompts import _criar, _criar_aprovado, _entidade, piloto  # noqa: F401 - fixture

FIELDS = {
    "role": "Rival que vira aliado: o que provoca a transformação do herói.",
    "wants": "Ser reconhecido como o mais elegante da festa.",
    "fear_secret": "Medo de ser visto como comum.",
    "contradiction": "Despreza o luxo dos outros, mas não abre mão do próprio.",
    "voice": "Frases curtas, irônicas, sempre com um elogio a si mesmo.",
    "relationships": "Provoca o 6 verde; precisa da aprovação do público.",
    "visual_note": "",
}


def _refs(view):
    return [{"kind": s.kind, "ref_id": s.ref_id, "revision": s.revision} for s in view.current_sources]


def _propose(db, entity_id, actor="Claude Code", kind="agent", **over):
    view = profiles.profile_view(db, entity_id)
    data = {
        "expected_revision": view.current.revision if view.current else 0,
        "fields": FIELDS,
        "sources_read": _refs(view),
        "field_sources": [{"field": "voice", "positions": [2, 3], "note": "falas das cenas 02 e 03"}],
        "note": "a partir da leitura e dos roteiros",
    }
    data.update(over)
    return profiles.propose_profile(db, entity_id, ProfilePropose.model_validate(data), actor, kind)


def _decide(db, entity_id, revision, decision="approved", actor="Coletex", kind="human"):
    return profiles.decide_profile(
        db, entity_id, ProfileDecision(expected_revision=revision, decision=decision), actor, kind
    )


TABLES = (
    "library_entities",
    "library_entity_revisions",
    "library_variants",
    "library_variant_revisions",
    "library_references",
    "library_reference_revisions",
    "block_library_links",
    "approvals",
    "prompts",
    "prompt_revisions",
    "flow_exports",
    "flow_export_items",
    "story_synopses",
    "adaptation_roles",
)


def _snapshot(db):
    with db.read() as conn:
        return {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t} ORDER BY rowid")] for t in TABLES}


def test_sem_ficha_mostra_as_fontes_atuais(db, store, piloto):  # noqa: F811
    prompt = _criar_aprovado(db, store, piloto, 2)
    dourado = _entidade(db, store, piloto, "7 dourado")
    view = profiles.profile_view(db, dourado.id)
    assert view.current is None and view.shown is None and view.revisions == []
    kinds = {(s.kind, s.ref_id): s for s in view.current_sources}
    assert kinds[("identidade", dourado.id)].revision == dourado.revision
    assert {v.id for v in dourado.variants} <= {ref for kind, ref in kinds if kind == "aparencia"}
    assert (
        kinds[("roteiro", prompt.id)].revision == prompt.revision
        and kinds[("roteiro", prompt.id)].position == 2
    )


def test_proposta_grava_autoria_e_fontes_e_nao_aprova(db, store, piloto):  # noqa: F811
    _criar_aprovado(db, store, piloto, 2)
    dourado = _entidade(db, store, piloto, "7 dourado")
    view = _propose(db, dourado.id)
    current = view.current
    assert current.revision == 1 and current.status == "proposed" and view.approved is None
    assert current.author == "Claude Code" and current.author_kind == "agent"
    assert current.fields.role == FIELDS["role"] and current.field_sources[0].positions == [2, 3]
    assert {(s.kind, s.ref_id, s.revision) for s in current.sources} == {
        (s["kind"], s["ref_id"], s["revision"]) for s in _refs(view)
    }
    assert not view.needs_review
    with db.read() as conn:
        events = [r["event_kind"] for r in conn.execute("SELECT event_kind FROM history ORDER BY id")]
    assert events[-1] == "dramatic_profile_proposed"


def test_fonte_que_mudou_depois_da_leitura_recusa_a_proposta(db, store, piloto):  # noqa: F811
    prompt = _criar_aprovado(db, store, piloto, 2)
    dourado = _entidade(db, store, piloto, "7 dourado")
    lida = profiles.profile_view(db, dourado.id)  # o que quem escreve leu
    update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(camera="Plano aberto, câmera parada."))
    with pytest.raises(InvalidOperation) as caught:
        _propose(db, dourado.id, sources_read=_refs(lida))
    assert caught.value.code == "profile_sources_changed"
    assert any(c["kind"] == "revisao" and c["ref_id"] == prompt.id for c in caught.value.details["changes"])
    assert profiles.profile_view(db, dourado.id).current is None  # nada gravado


def test_revisao_da_ficha_antiga_recusa_a_proposta(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    with pytest.raises(RevisionConflict):
        _propose(db, dourado.id, expected_revision=0)
    assert len(profiles.profile_view(db, dourado.id).revisions) == 1


def test_aprovar_confere_as_fontes_de_novo(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    variant = dourado.variants[0]
    update_variant(
        db, store, variant.id, variant.revision, VariantPatch(variant_spec="Smoking azul-marinho.")
    )
    with pytest.raises(InvalidOperation) as caught:
        _decide(db, dourado.id, 1)
    assert caught.value.code == "profile_sources_changed"
    assert any(c["kind"] == "revisao" and c["ref_id"] == variant.id for c in caught.value.details["changes"])
    view = _decide(db, dourado.id, 1, decision="rejected")  # recusar continua possível
    assert view.current.status == "rejected" and view.current.decided_by == "Coletex"


def test_aprovada_e_depois_fonte_muda_continua_mostrada_com_aviso(db, store, piloto):  # noqa: F811
    prompt = _criar_aprovado(db, store, piloto, 2)
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    view = _decide(db, dourado.id, 1)
    assert (
        view.approved.revision == 1 and view.approved.decided_kind == "human" and not view.shown_needs_review
    )
    update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(camera="Plano aberto, câmera parada."))
    view = profiles.profile_view(db, dourado.id)
    assert view.shown.revision == 1 and view.shown_needs_review and view.needs_review
    assert any("Cena 02" in c.message for c in view.shown_changes)


def test_recusada_mostra_a_aprovada_anterior_pelas_fontes_dela(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    _decide(db, dourado.id, 1)
    _propose(db, dourado.id, fields={**FIELDS, "wants": "Outra vontade."})
    view = _decide(db, dourado.id, 2, decision="rejected")
    assert view.current.revision == 2 and view.shown.revision == 1 and view.shown.status == "approved"
    assert view.shown.fields.wants == FIELDS["wants"] and not view.shown_needs_review


def test_agente_pode_decidir_quando_a_instancia_e_dele_e_fica_registrado(db, store, piloto):  # noqa: F811
    """Autonomia em tarefa delegada (direção registrada): a decisão pela instância do agente aparece como dele."""
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    view = _decide(db, dourado.id, 1, actor="Claude Code — agente", kind="agent")
    assert view.approved.decided_by == "Claude Code — agente" and view.approved.decided_kind == "agent"


def test_so_personagem_tem_ficha(db, store, piloto):  # noqa: F811
    cartaz = _entidade(db, store, piloto, "Cartaz WANTED")
    with pytest.raises(InvalidOperation) as caught:
        profiles.profile_view(db, cartaz.id)
    assert caught.value.code == "not_a_character"
    with pytest.raises(NotFound):
        profiles.profile_view(db, "nao-existe")


def test_lista_do_projeto_traz_todos_os_personagens(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    listing = profiles.project_profiles(db, piloto)
    names = {p.entity_name: p for p in listing.profiles}
    assert set(names) == {"6 verde", "7 dourado"}
    assert names["7 dourado"].current.revision == 1 and names["6 verde"].current is None


def test_nada_existente_muda(db, store, piloto):  # noqa: F811
    prompt = _criar_aprovado(db, store, piloto, 2)
    _criar(db, store, piloto, 3)
    dourado = _entidade(db, store, piloto, "7 dourado")
    verde = _entidade(db, store, piloto, "6 verde")
    before = _snapshot(db)
    _propose(db, dourado.id)
    _decide(db, dourado.id, 1)
    _propose(db, verde.id)
    _decide(db, verde.id, 1, decision="rejected")
    assert _snapshot(db) == before
    after = get_prompt(db, prompt.id)
    assert after.revision == prompt.revision and after.review.state == prompt.review.state
    assert _entidade(db, store, piloto, "7 dourado").review == dourado.review


def test_rest(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    dourado = _entidade(db, store, piloto, "7 dourado")
    url = f"/api/library/entities/{dourado.id}/dramatic-profile"
    read = client.get(url)
    assert read.status_code == 200 and read.json()["current"] is None
    sources = [{k: s[k] for k in ("kind", "ref_id", "revision")} for s in read.json()["current_sources"]]
    body = {"expected_revision": 0, "fields": FIELDS, "sources_read": sources}
    created = client.post(url, json=body)
    assert created.status_code == 201, created.text
    assert created.json()["current"]["author"] == "Revisor de teste"
    assert client.post(url, json=body).status_code == 409  # revisão da ficha antiga
    stale = client.post(url, json={**body, "expected_revision": 1, "sources_read": sources[1:]})
    assert stale.status_code == 422 and stale.json()["detail"]["code"] == "profile_sources_changed"
    decided = client.post(f"{url}/decision", json={"expected_revision": 1, "decision": "approved"})
    assert decided.status_code == 200 and decided.json()["approved"]["decided_by"] == "Revisor de teste"
    listing = client.get(f"/api/projects/{piloto}/dramatic-profiles")
    assert listing.status_code == 200 and len(listing.json()["profiles"]) == 2
    cartaz = _entidade(db, store, piloto, "Cartaz WANTED")
    assert client.get(f"/api/library/entities/{cartaz.id}/dramatic-profile").status_code == 422
