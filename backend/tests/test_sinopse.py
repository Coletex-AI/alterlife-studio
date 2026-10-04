"""Sinopse da adaptação (04/10/2026): gravada com autoria, revisão, decisão e as versões exatas dos roteiros de
produção usados; se um deles mudar, a sinopse é sinalizada para revisão e não pode ser aprovada como está. Nada
muda nos roteiros nem nas aprovações."""

from __future__ import annotations

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.prompts.service import get_prompt, update_prompt
from test_fila_flow import BASE
from test_prompts import _criar, _criar_aprovado, piloto  # noqa: F401 - fixture

TEXT = {
    "logline": "Duas irmãs deixadas bebês na porta de um casal de frutas comuns.",
    "synopsis": "Numa noite de chuva, uma figura encapuzada deixa duas bebês na porta.",
    "source_map": [{"excerpt": "figura encapuzada deixa duas bebês", "positions": [1, 2]}],
}


def _client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def test_sem_roteiros_nao_ha_o_que_resumir(settings, db, store, piloto):  # noqa: F811
    client = _client(settings)
    assert client.get(f"/api/projects/{piloto}/story-synopsis").json()["current"] is None
    answer = client.post(f"/api/projects/{piloto}/story-synopsis", json={"expected_revision": 0, **TEXT})
    assert answer.status_code == 422 and answer.json()["detail"]["code"] == "no_scripts"


def test_proposta_grava_autoria_e_versoes_exatas_e_a_aprovacao_registra_quem_decidiu(
    settings,
    db,
    store,
    piloto,  # noqa: F811
):
    one = _criar_aprovado(db, store, piloto, 1)
    two = _criar(db, store, piloto, 2)  # roteiro ainda sem aprovação: entra com o estado dele
    client = _client(settings)
    view = client.post(
        f"/api/projects/{piloto}/story-synopsis",
        json={"expected_revision": 0, **TEXT, "note": "a partir dos roteiros"},
    )
    assert view.status_code == 201, view.text
    current = view.json()["current"]
    assert (
        current["revision"] == 1
        and current["status"] == "proposed"
        and current["author"] == "Revisor de teste"
    )
    assert current["logline"] == TEXT["logline"] and current["source_map"] == TEXT["source_map"]
    sources = {s["prompt_id"]: s for s in current["sources"]}
    assert (
        sources[one.id]["prompt_revision"] == one.revision and sources[one.id]["review_state"] == "approved"
    )
    assert (
        sources[two.id]["prompt_revision"] == two.revision and sources[two.id]["review_state"] != "approved"
    )
    assert len(sources[one.id]["text_sha256"]) == 64 and sources[one.id]["position"] == 1
    assert view.json()["needs_review"] is False and view.json()["approved"] is None

    decided = client.post(f"/api/projects/{piloto}/story-synopsis/decision",
                          json={"expected_revision": 1, "decision": "approved", "note": "texto aprovado"})  # fmt: skip
    assert decided.status_code == 200, decided.text
    approved = decided.json()["approved"]
    assert (
        approved["revision"] == 1
        and approved["decided_by"] == "Revisor de teste"
        and approved["decision_note"] == "texto aprovado"
    )
    # Decidida não se decide de novo; os roteiros e as aprovações não mudaram.
    again = client.post(
        f"/api/projects/{piloto}/story-synopsis/decision",
        json={"expected_revision": 1, "decision": "rejected"},
    )
    assert again.status_code == 422 and again.json()["detail"]["code"] == "synopsis_decided"
    assert (
        get_prompt(db, one.id).revision == one.revision and get_prompt(db, one.id).review.state == "approved"
    )
    with db.read() as conn:
        kinds = [
            r[0]
            for r in conn.execute(
                "SELECT event_kind FROM history WHERE subject_type = 'story_synopsis' ORDER BY id"
            )
        ]
    assert kinds == ["story_synopsis_proposed", "story_synopsis_decided"]


def test_roteiro_usado_que_muda_sinaliza_revisao_e_bloqueia_aprovar_a_revisao_antiga(
    settings,
    db,
    store,
    piloto,  # noqa: F811
):
    one = _criar_aprovado(db, store, piloto, 1)
    client = _client(settings)
    assert (
        client.post(
            f"/api/projects/{piloto}/story-synopsis", json={"expected_revision": 0, **TEXT}
        ).status_code
        == 201
    )
    update_prompt(db, one.id, one.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    view = client.get(f"/api/projects/{piloto}/story-synopsis").json()
    assert view["needs_review"] is True
    assert [
        (c["kind"], c["position"], c["recorded_revision"], c["current_revision"]) for c in view["changes"]
    ] == [("revisao", 1, one.revision, one.revision + 1)]
    blocked = client.post(
        f"/api/projects/{piloto}/story-synopsis/decision",
        json={"expected_revision": 1, "decision": "approved"},
    )
    assert blocked.status_code == 422 and blocked.json()["detail"]["code"] == "synopsis_sources_changed"
    # Cena nova com roteiro também conta; uma revisão nova com os roteiros atuais deixa a sinopse em dia.
    _criar(db, store, piloto, 2)
    kinds = [c["kind"] for c in client.get(f"/api/projects/{piloto}/story-synopsis").json()["changes"]]
    assert kinds == ["revisao", "novo"]
    fresh = client.post(
        f"/api/projects/{piloto}/story-synopsis", json={"expected_revision": 1, **TEXT}
    ).json()
    assert fresh["current"]["revision"] == 2 and fresh["needs_review"] is False
    assert [r["revision"] for r in fresh["revisions"]] == [2, 1]
    assert (
        client.post(
            f"/api/projects/{piloto}/story-synopsis/decision",
            json={"expected_revision": 2, "decision": "approved"},
        ).status_code
        == 200
    )


def test_revisao_esperada_errada_nao_grava(settings, db, store, piloto):  # noqa: F811
    _criar_aprovado(db, store, piloto, 1)
    client = _client(settings)
    assert (
        client.post(
            f"/api/projects/{piloto}/story-synopsis", json={"expected_revision": 0, **TEXT}
        ).status_code
        == 201
    )
    stale = client.post(f"/api/projects/{piloto}/story-synopsis", json={"expected_revision": 0, **TEXT})
    assert stale.status_code == 409
    assert [
        r["revision"] for r in client.get(f"/api/projects/{piloto}/story-synopsis").json()["revisions"]
    ] == [1]


# ------------------------------------------------------------------ S1 (revisão do Codex de 03d3a04): o que é mostrado


def _propor(client, project, expected, **extra):
    answer = client.post(
        f"/api/projects/{project}/story-synopsis", json={"expected_revision": expected, **TEXT, **extra}
    )
    assert answer.status_code == 201, answer.text
    return answer.json()


def _decidir(client, project, revision, decision, note=None):
    answer = client.post(f"/api/projects/{project}/story-synopsis/decision",
                         json={"expected_revision": revision, "decision": decision, "note": note})  # fmt: skip
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_s1_recusada_mostra_a_aprovada_anterior_e_confere_as_fontes_dela(settings, db, store, piloto):  # noqa: F811
    """Aprovada 1 sobre o roteiro rev. N; o roteiro muda; a 2 (com as fontes atuais) é recusada. A abertura mostra a 1
    — e a 1 precisa de revisão, embora a 2 (mais nova) esteja em dia com os roteiros."""
    one = _criar_aprovado(db, store, piloto, 1)
    client = _client(settings)
    _propor(client, piloto, 0)
    _decidir(client, piloto, 1, "approved", "texto aprovado")
    update_prompt(db, one.id, one.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    _propor(client, piloto, 1, synopsis="Outra sinopse, recusada.")
    view = _decidir(client, piloto, 2, "rejected", "não serve")
    # A mais nova (recusada) foi feita sobre os roteiros atuais: ela não precisa de revisão...
    assert (
        view["current"]["revision"] == 2
        and view["current"]["status"] == "rejected"
        and view["needs_review"] is False
    )
    # ...mas o texto mostrado é o da aprovada 1, e as fontes DELA mudaram.
    assert (
        view["shown"]["revision"] == 1
        and view["shown"]["status"] == "approved"
        and view["shown"]["synopsis"] == TEXT["synopsis"]
    )
    assert view["shown_needs_review"] is True
    assert [
        (c["kind"], c["position"], c["recorded_revision"], c["current_revision"])
        for c in view["shown_changes"]
    ] == [("revisao", 1, one.revision, one.revision + 1)]
    # Nada aprovado sozinho; autoria, recusa e histórico preservados; a recusada não se decide de novo.
    assert view["approved"]["revision"] == 1 and view["approved"]["decision_note"] == "texto aprovado"
    assert [(r["revision"], r["status"], r["author"], r["decided_by"]) for r in view["revisions"]] == [
        (2, "rejected", "Revisor de teste", "Revisor de teste"),
        (1, "approved", "Revisor de teste", "Revisor de teste"),
    ]
    again = client.post(
        f"/api/projects/{piloto}/story-synopsis/decision",
        json={"expected_revision": 2, "decision": "approved"},
    )
    assert again.status_code == 422 and again.json()["detail"]["code"] == "synopsis_decided"


def test_s1_controle_aprovada_anterior_ainda_valida(settings, db, store, piloto):  # noqa: F811
    _criar_aprovado(db, store, piloto, 1)
    client = _client(settings)
    _propor(client, piloto, 0)
    _decidir(client, piloto, 1, "approved")
    _propor(client, piloto, 1, synopsis="Outra sinopse, recusada.")
    view = _decidir(client, piloto, 2, "rejected")
    assert (
        view["shown"]["revision"] == 1 and view["shown_needs_review"] is False and view["shown_changes"] == []
    )
    assert view["current"]["revision"] == 2 and view["needs_review"] is False


def test_s1_recusada_sem_aprovada_anterior_nao_mostra_texto(settings, db, store, piloto):  # noqa: F811
    one = _criar_aprovado(db, store, piloto, 1)
    client = _client(settings)
    _propor(client, piloto, 0)
    view = _decidir(client, piloto, 1, "rejected")
    assert view["shown"] is None and view["approved"] is None
    assert view["shown_changes"] == [] and view["shown_needs_review"] is False
    # Mesmo com o roteiro mudando depois, nada é mostrado como válido nem aprovado.
    update_prompt(db, one.id, one.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    later = client.get(f"/api/projects/{piloto}/story-synopsis").json()
    assert (
        later["shown"] is None and later["needs_review"] is True and later["current"]["status"] == "rejected"
    )
