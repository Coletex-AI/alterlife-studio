"""Contexto da história aceito por mudança (revisão integrada da rodada 2).

Uma leitura de poucas cenas não pode apagar nem estreitar o contexto da história inteira sem que a pessoa veja e
escolha: "não informado" mantém, "remover" só com pedido explícito, substituição só com a mudança marcada."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.projects.service import get_workspace
from test_propostas import piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
OCTET = {"content-type": "application/octet-stream"}

GLOBAL = {
    "synopsis": "A história inteira: duas irmãs criadas de modo desigual até o baile do rei.",
    "premise": "A bondade escondida é reconhecida.",
    "conflict": "A irmã preferida contra a irmã que serve.",
    "characters": [
        {"name": "Alba", "description": "A irmã preferida.", "basis": "inferido"},
        {"name": "Luna", "description": "A irmã que serve a casa.", "basis": "inferido"},
    ],
    "main_events": [{"text": "O rei anuncia o baile.", "basis": "inferido"}],
}


def _send(client, project_id, doc):
    response = client.post(
        f"/api/projects/{project_id}/narrative/proposals", content=json.dumps(doc).encode(), headers=OCTET
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["proposal"]


def _accept(client, proposal_id, **body):
    return client.post(f"/api/narrative-proposals/{proposal_id}/accept", json=body)


def _global(client, piloto):  # noqa: F811
    first = _send(client, piloto, {"project_id": piloto, "agent": "Leitura inteira", "context": GLOBAL})
    assert first["context_plan"]["base_version"] is None
    assert {c["kind"] for c in first["context_plan"]["changes"]} == {"add"}
    done = _accept(client, first["id"])
    assert done.status_code == 200, done.text
    return client.get(f"/api/projects/{piloto}/narrative").json()


def test_leitura_parcial_nao_estreita_o_contexto_sem_escolha(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    before = _global(client, piloto)
    assert before["context"]["premise"] == GLOBAL["premise"]
    narrow = {
        "project_id": piloto,
        "agent": "Leitura de duas cenas",
        "context": {
            "synopsis": "Uma família abre um presente.",  # mais estreito que o aceito
            "characters": [
                {"name": "alba", "description": "Bebê na caixa.", "basis": "observado"},  # mesmo nome
                {"name": "Mãe", "description": "Segura a caixa.", "basis": "inferido"},
            ],
            "main_events": [{"text": "A caixa é aberta.", "basis": "inferido"}],
            # premise e conflict ausentes: NÃO INFORMADO, não "apagar"
        },
        "blocks": [{"block_id": ws.blocks[0].id, "title": "O presente"}],
    }
    proposal = _send(client, piloto, narrow)
    plan = proposal["context_plan"]
    assert plan["partial"] is True and plan["blocks_read"] == 1 and plan["blocks_in_project"] == len(ws.blocks)
    by_key = {c["key"]: c for c in plan["changes"]}
    assert by_key["synopsis"]["kind"] == "replace" and by_key["synopsis"]["default"] is False
    assert by_key["synopsis"]["current"] == GLOBAL["synopsis"]
    assert by_key["character:alba"]["kind"] == "replace" and by_key["character:alba"]["default"] is False
    assert by_key["character:mae"]["kind"] == "add" and by_key["character:mae"]["default"] is True
    assert sum(1 for c in plan["changes"] if c["field"] == "main_events") == 1
    assert "Premissa" in plan["kept"] and "Conflito" in plan["kept"]
    assert any("Leitura parcial" in n for n in plan["notes"])

    # Aceite sem escolher mudanças: só os acréscimos.
    done = _accept(client, proposal["id"], block_ids=[ws.blocks[0].id], context_base=before["context_version"])
    assert done.status_code == 200, done.text
    after = client.get(f"/api/projects/{piloto}/narrative").json()
    ctx = after["context"]
    assert ctx["synopsis"] == GLOBAL["synopsis"] and ctx["premise"] == GLOBAL["premise"]
    assert ctx["conflict"] == GLOBAL["conflict"]
    people = {c["name"]: c["description"] for c in ctx["characters"]}
    assert people["Alba"] == "A irmã preferida." and people["Mãe"] == "Segura a caixa." and "Luna" in people
    assert [e["text"] for e in ctx["main_events"]] == ["O rei anuncia o baile.", "A caixa é aberta."]
    assert after["context_version"] != before["context_version"]
    assert [s["mode"] for s in after["context_sources"]] == ["mudanças escolhidas", "mudanças escolhidas"]
    decision = after["proposals"][0]["context_decision"]
    assert len(decision["applied"]) == 2 and any("Sinopse (substituição)" in d for d in decision["declined"])
    history = client.get(f"/api/projects/{piloto}/history?limit=3").json()
    accepted = next(e for e in history if e["event_kind"] == "narrative_accepted")
    assert "2 mudança(s) aplicada(s), 2 recusada(s)" in accepted["summary"]


def test_remover_so_com_pedido_explicito_e_escolha(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    before = _global(client, piloto)
    proposal = _send(
        client,
        piloto,
        {"project_id": piloto, "agent": "Correção", "context": {"remove": ["premise"], "remove_characters": ["Luna"]}},
    )
    keys = {c["key"]: c for c in proposal["context_plan"]["changes"]}
    assert keys["remove:premise"]["kind"] == "remove" and keys["remove:premise"]["default"] is False
    assert keys["remove_character:luna"]["current"].startswith("A irmã que serve")
    # Contexto mudou entre abrir e aceitar: nada é aplicado.
    stale = _accept(client, proposal["id"], context_base="outra-versao", context_changes=["remove:premise"])
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "context_changed"
    # Sem escolher: nada é removido (só acréscimos, e não há nenhum).
    kept = _accept(client, proposal["id"], context_base=before["context_version"])
    assert kept.status_code == 200
    ctx = client.get(f"/api/projects/{piloto}/narrative").json()["context"]
    assert ctx["premise"] == GLOBAL["premise"] and len(ctx["characters"]) == 2
    # Outra leitura igual, desta vez escolhendo a remoção da premissa (e não a da Luna).
    again = _send(
        client,
        piloto,
        {"project_id": piloto, "agent": "Correção 2", "context": {"remove": ["premise"], "remove_characters": ["Luna"]}},
    )
    done = _accept(client, again["id"], context_changes=["remove:premise"])
    assert done.status_code == 200, done.text
    ctx = client.get(f"/api/projects/{piloto}/narrative").json()["context"]
    assert ctx["premise"] is None and ctx["synopsis"] == GLOBAL["synopsis"]
    assert [c["name"] for c in ctx["characters"]] == ["Alba", "Luna"]
    bad = _send(client, piloto, {"project_id": piloto, "agent": "Correção 3", "context": {"remove": ["conflict"]}})
    wrong = _accept(client, bad["id"], context_changes=["synopsis"])
    assert wrong.status_code == 422 and wrong.json()["detail"]["code"] == "unknown_context_change"


def test_contexto_vazio_e_nao_informado_e_aceite_antigo_continua(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    empty = _send(
        client,
        piloto,
        {"project_id": piloto, "agent": "Sem contexto", "context": {}, "blocks": [{"block_id": ws.blocks[0].id, "title": "t"}]},
    )
    assert empty["has_context"] is False and empty["context_plan"] is None
    # Aceite de contexto gravado antes da 0018 (sem context_json): vale o documento inteiro, como antes.
    legacy = _send(client, piloto, {"project_id": piloto, "agent": "Antiga", "context": GLOBAL})
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO narrative_acceptances (proposal_id, project_id, block_id, accepted_at, accepted_by, "
            "actor_kind) VALUES (?, ?, NULL, '2026-10-02T00:00:00Z', 'Coletex', 'human')",
            (legacy["id"], piloto),
        )
    view = client.get(f"/api/projects/{piloto}/narrative").json()
    assert view["context"]["synopsis"] == GLOBAL["synopsis"] and view["context_version"] == legacy["id"]
    assert view["context_sources"][0]["mode"].startswith("contexto inteiro")
    # A leitura que já teve o contexto aceito não oferece de novo a prévia.
    assert next(p for p in view["proposals"] if p["id"] == legacy["id"])["context_accepted"] is True
