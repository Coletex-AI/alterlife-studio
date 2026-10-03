"""Entrega 2.2: da leitura narrativa aceita para rascunhos na Biblioteca — prévia, reaproveitamento sem duplicar nem
sobrescrever ficha aprovada, identidade × aparências, emoção fora da ficha, repetição idempotente, revisão da
leitura com dependências marcadas e ator (usuário × agente)."""

from __future__ import annotations

import dataclasses
import json

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.library.service import library_view
from alterlife.projects.service import get_workspace
from test_prompts import piloto  # noqa: F401 - fixture (piloto com a Biblioteca aprovada)

BASE = "http://127.0.0.1:8742"
EMOCAO = "Encanto passageiro diante do cartaz"


def _post(client, project_id, doc):
    return client.post(
        f"/api/projects/{project_id}/narrative/proposals",
        content=json.dumps(doc, ensure_ascii=False).encode("utf-8"),
        headers={"content-type": "application/octet-stream"},
    )


def _doc(db, store, project_id, label="Antes da transformação", base=None, agent="Claude (teste)"):
    ws = get_workspace(db, store, project_id)
    b0, b1 = ws.blocks[0], ws.blocks[1]
    f0 = next(f for f in ws.frames if b0.source_start_us <= f.time_us < b0.source_end_us)
    claim = lambda text, basis="inferido", frames=(): {"text": text, "basis": basis, "evidence": {"frame_ids": list(frames)}}  # noqa: E731
    return {
        "project_id": project_id,
        "agent": agent,
        "base_proposal_id": base,
        "context": {
            "synopsis": "A 6 vê um cartaz e o 7 tem uma ideia.",
            "characters": [
                {"name": "6 verde", "description": "Protagonista.", "basis": "observado", "identity": "Cabeça em forma de 6, pele verde."},
                {"name": "vendedor da loja", "description": "Só citado nas falas.", "basis": "dito"},
            ],
        },
        "blocks": [
            {
                "block_id": b0.id,
                "title": "O cartaz",
                "setting_name": "rua de terra do vilarejo",
                "setting": claim("Rua de terra com casa de madeira.", "observado", [f0.id]),
                "characters": [
                    {"name": "6 verde", "appearance_label": label, "appearance": claim("Vestido marrom gasto.", "observado", [f0.id]),
                     "emotion": claim(EMOCAO)},
                    {"name": "7 dourado", "appearance_label": "de avental", "appearance": claim("Avental sujo por cima da camisa.")},
                ],
                "objects": [
                    {"name": "cartaz de procurada", "text": "Cartaz de papel velho.", "basis": "observado", "evidence": {"frame_ids": [f0.id]}},
                    {"text": "Algo brilhante ao fundo.", "basis": "inferido"},
                ],
                "uncertainties": ["O cartaz pode ser outro no bloco 2."],
            },
            {"block_id": b1.id, "title": "A ideia", "characters": [{"name": "6 verde", "emotion": claim("Animação.")}]},
        ],
    }


def _choices(plan):
    """Decisão explícita: onde o estúdio só sugeriu (decide), escolhe reaproveitar o item sugerido."""
    return [
        {"key": i["key"], "action": "reuse" if i["action"] == "decide" else i["action"], "entity_id": i["entity_id"]}
        for i in plan["items"]
    ]


def _accept(client, project_id, doc):
    proposal = _post(client, project_id, doc).json()["proposal"]
    out = client.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={})
    assert out.status_code == 200, out.text
    return proposal["id"]


def test_previa_reaproveita_sem_sobrescrever_e_deixa_emocao_fora(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    _accept(client, piloto, _doc(db, store, piloto))
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    items = {i["name"]: i for i in plan["items"]}
    six = items["6 verde"]
    # “6 verde” já está vinculado à cena 01 (vínculo confirmado): reaproveita sem pedir escolha de novo.
    assert six["action"] == "reuse" and six["entity_name"] == "6 verde" and six["entity_state"] == "approved"
    assert six["link_reason"] == "linked_scenes" and six["preselected"] is False
    assert six["suggestions"][0]["name"] == "6 verde" and "vínculo confirmado antes" in six["warnings"][0]
    assert "Ficha aprovada mantida" in six["identity_note"]
    assert [v["label"] for v in six["variants"]] == ["Antes da transformação"] and six["variants"][0]["action"] == "reuse"
    assert any("sem rótulo" not in w for w in six["warnings"]) or six["warnings"] == []
    assert items["rua de terra do vilarejo"]["action"] == "create" and items["rua de terra do vilarejo"]["kind"] == "setting"
    assert items["vendedor da loja"]["action"] == "skip" and "só no contexto" in items["vendedor da loja"]["warnings"][0]
    seven = items["7 dourado"]
    assert seven["action"] == "reuse" and seven["link_reason"] == "linked_scenes"
    assert seven["variants"][0] == {**seven["variants"][0], "label": "de avental", "action": "create"}
    assert any("objeto sem nome" in x for x in plan["left_out"])
    # Emoção momentânea não vira característica: nem identidade, nem aparência.
    for item in plan["items"]:
        assert EMOCAO not in (item["identity"] or "") and all(EMOCAO not in v["spec"] for v in item["variants"])
    assert "Emoções e intenções ficam na leitura" in items["rua de terra do vilarejo"]["notes"]
    assert "Dúvidas: Cena 01: O cartaz pode ser outro no bloco 2." in items["rua de terra do vilarejo"]["notes"]


def test_aplicar_em_lote_repetir_sem_duplicar_e_ficha_aprovada_intacta(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    _accept(client, piloto, _doc(db, store, piloto))
    before = {e.name: e for e in library_view(db, store, piloto).entities}
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    blind = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan["reading_version"],
              "choices": [{"key": i["key"], "action": i["action"], "entity_id": i["entity_id"]} for i in plan["items"]]},
    )  # fmt: skip
    # Nenhuma escolha repetida: os vínculos confirmados já vêm decididos, a prévia aplica como está.
    assert blind.status_code == 200, blind.text
    out = blind.json()
    assert set(out["created"]) == {"rua de terra do vilarejo", "cartaz de procurada"} or "rua de terra do vilarejo" in out["created"]
    assert out["variants_created"] == 1 and out["links_added"] >= 1 and out["errors"] == []
    after = {e.name: e for e in library_view(db, store, piloto).entities}
    six_before, six_after = before["6 verde"], after["6 verde"]
    assert (six_after.revision, six_after.identity_spec, six_after.review.state) == (
        six_before.revision, six_before.identity_spec, six_before.review.state
    )
    street = after["rua de terra do vilarejo"]
    assert street.review.state.value in ("draft", "needs_review") and "Proposto pela leitura narrativa" in street.notes
    assert street.identity_spec == "Rua de terra com casa de madeira."
    assert any(v.name == "de avental" for v in after["7 dourado"].variants)
    # Repetir: nada novo.
    plan2 = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    assert all(i["action"] in ("reuse", "skip") for i in plan2["items"])
    assert next(i for i in plan2["items"] if i["name"] == "rua de terra do vilarejo")["remembered"] is True
    again = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan2["reading_version"],
              "choices": [{"key": i["key"], "action": i["action"], "entity_id": i["entity_id"]} for i in plan2["items"]]},
    ).json()  # fmt: skip
    assert again["created"] == [] and again["variants_created"] == 0 and again["links_added"] == 0
    assert len(library_view(db, store, piloto).entities) == len(after)
    history = client.get(f"/api/projects/{piloto}/history?limit=30").json()
    assert any(e["event_kind"] == "narrative_library_applied" and "(usuário)" in e["summary"] for e in history)


def test_revisao_da_leitura_marca_dependencias_e_ator_agente(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    first = _accept(client, piloto, _doc(db, store, piloto))
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    agent = TestClient(
        create_app(dataclasses.replace(settings, reviewer_name="Claude Code — agente", reviewer_kind="agent")), base_url=BASE
    )
    applied = agent.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan["reading_version"],
              "choices": _choices(plan)},
    )  # fmt: skip
    assert applied.status_code == 200, applied.text
    history = client.get(f"/api/projects/{piloto}/history?limit=30").json()
    assert any(e["event_kind"] == "narrative_library_applied" and e["actor"] == "Claude Code — agente" and "(agente)" in e["summary"] for e in history)
    # Proposta pendente que ficará para trás.
    left_behind = _post(client, piloto, _doc(db, store, piloto, label="Outra", agent="Claude (antiga)")).json()["proposal"]
    # Nova revisão da leitura (corrige a primeira): muda a aparência do bloco 1.
    fixed = _post(client, piloto, _doc(db, store, piloto, label="Depois da transformação", base=first, agent="Claude (revisão)")).json()["proposal"]
    assert fixed["document"]["base_proposal_id"] == first
    client.post(f"/api/narrative-proposals/{fixed['id']}/accept", json={})
    view = client.get(f"/api/projects/{piloto}/narrative").json()
    b0 = view["blocks"][0]
    assert b0["versions"] == 2 and b0["previous_proposal_id"] == first and b0["proposal_id"] == fixed["id"]
    pending = next(p for p in view["proposals"] if p["id"] == left_behind["id"])
    assert b0["block_id"] in pending["stale_blocks"]
    # A prévia mostra o que dependia da versão anterior; a prévia antiga não aplica.
    plan2 = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    six = next(i for i in plan2["items"] if i["name"] == "6 verde")
    assert six["stale"] and "a leitura mudou depois da última aplicação" in six["stale"][0]
    old = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan["reading_version"], "choices": [{"key": six["key"], "action": "reuse", "entity_id": six["entity_id"]}]},
    )  # fmt: skip
    assert old.status_code == 422 and old.json()["detail"]["code"] == "reading_changed"
    # Base inválida é recusada.
    bad = _post(client, piloto, _doc(db, store, piloto, base="nao-existe"))
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "unknown_base"



def test_unico_candidato_pre_selecionado_e_ambiguidade_explicita(settings, db, store, piloto):  # noqa: F811
    """Nome igual sozinho não prova identidade: único candidato vem pré-selecionado (a conferir); dois ou mais ficam
    em “Escolha…” e aplicar sem escolher é recusado."""
    from alterlife.domain.library import EntityCreate
    from alterlife.library.service import create_entity

    client = TestClient(create_app(settings), base_url=BASE)
    create_entity(db, store, piloto, EntityCreate(kind="prop", name="Balde de lata", identity_spec="Balde."), "t")
    create_entity(db, store, piloto, EntityCreate(kind="setting", name="Praça do vilarejo", identity_spec="Praça."), "t")
    create_entity(db, store, piloto, EntityCreate(kind="setting", name="Praça da igreja", identity_spec="Praça."), "t")
    ws = get_workspace(db, store, piloto)
    b2 = ws.blocks[2]
    f2 = next(f for f in ws.frames if b2.source_start_us <= f.time_us < b2.source_end_us)
    _accept(client, piloto, {
        "project_id": piloto, "agent": "Claude (teste)",
        "blocks": [{
            "block_id": b2.id, "title": "Na praça", "setting_name": "praça",
            "setting": {"text": "Praça.", "basis": "observado", "evidence": {"frame_ids": [f2.id]}},
            "objects": [{"name": "balde de lata", "text": "Balde.", "basis": "observado", "evidence": {"frame_ids": [f2.id]}}],
        }],
    })  # fmt: skip
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    items = {i["name"]: i for i in plan["items"]}
    bucket = items["balde de lata"]
    assert bucket["action"] == "reuse" and bucket["preselected"] is True and bucket["link_reason"] == "single_candidate"
    assert "Pré-selecionado" in bucket["warnings"][0] and "não prova" in bucket["warnings"][0]
    square = items["praça"]
    assert square["action"] == "decide" and len(square["suggestions"]) == 2
    blind = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan["reading_version"],
              "choices": [{"key": i["key"], "action": i["action"], "entity_id": i["entity_id"]} for i in plan["items"]]},
    )  # fmt: skip
    assert blind.status_code == 422 and blind.json()["detail"]["code"] == "choice_required"
    chosen = _choices(plan)
    done = client.post(f"/api/projects/{piloto}/narrative/library-apply", json={"reading_version": plan["reading_version"], "choices": chosen})
    assert done.status_code == 200, done.text
    again = {i["name"]: i for i in client.get(f"/api/projects/{piloto}/narrative/library-plan").json()["items"]}
    assert again["balde de lata"]["link_reason"] == "remembered" and again["praça"]["action"] == "reuse"
