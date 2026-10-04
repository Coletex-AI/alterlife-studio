"""Mídias do Flow: grupo do mesmo conteúdo com original e cópias; uma preferida; troca registrada com autoria; o mesmo
id com outro conteúdo é recusado; outro projeto do Flow e outra versão (sha256) não reaproveitam nada."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.production.flow_media import list_media, media_group, record_media, set_preferred
from test_fila_flow import BASE
from test_prompts import piloto  # noqa: F401 - fixture

F1, F2 = "flow-a", "flow-b"
NOW = "2026-10-04T10:00:00Z"


def _rec(conn, project, file_id, sha, origin, flow=F1, at=NOW, **kw):
    return record_media(
        conn,
        project_id=project,
        flow_project=flow,
        file_id=file_id,
        sha256=sha,
        origin=origin,
        source="anexo" if origin == "enviada" else "resultado",
        now=at,
        **kw,
    )


def test_grupo_com_original_e_copia_e_uma_preferida(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        copy = _rec(conn, piloto, "c-1", "sha-1", "enviada", flow_title="alterlife-x.jpg")
        assert copy.preferred and copy.preference_reason == "regra: primeira enviada (sem original gerada)"
        gen = _rec(conn, piloto, "g-1", "sha-1", "gerada", at="2026-10-04T10:05:00Z", edit_id="e-1")
        group = media_group(conn, F1, "sha-1")
    # A original chegou depois e ninguém escolheu: pela regra, ela passa a preferida; a cópia fica equivalente.
    assert [m.file_id for m in group] == ["g-1", "c-1"]
    assert group[0].preferred and not group[1].preferred and group[1].copy_of is None
    assert gen.copy_of is None and gen.edit_id == "e-1"
    with db.transaction() as conn:
        assert media_group(conn, F2, "sha-1") == []  # outro projeto do Flow
        assert media_group(conn, F1, "sha-2") == []  # outra versão da imagem
        later = _rec(conn, piloto, "c-2", "sha-1", "enviada")
    assert later.copy_of == "g-1" and not later.preferred


def test_troca_de_preferida_registrada_e_respeitada(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "g-1", "sha-1", "gerada")
        c = _rec(conn, piloto, "c-1", "sha-1", "enviada")
    chosen = set_preferred(db, c.id, "Coletex", "a cópia tem nome legível")
    assert chosen.preferred and chosen.preference_actor == "Coletex"
    assert "Coletex" in chosen.preference_reason and "nome legível" in chosen.preference_reason
    with db.transaction() as conn:
        _rec(conn, piloto, "g-2", "sha-1", "gerada")  # nova gerada não toma a preferida escolhida por alguém
        assert media_group(conn, F1, "sha-1")[0].file_id == "c-1"
    assert [m.file_id for m in list_media(db, piloto, "sha-1")][0] == "c-1"


def test_mesmo_id_com_outro_conteudo_e_recusado(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "x-1", "sha-1", "enviada")
        with pytest.raises(InvalidOperation) as err:
            _rec(conn, piloto, "x-1", "sha-2", "enviada")
    assert err.value.code == "flow_media_conflict"


def test_rota_lista_e_troca_preferida(settings, db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "g-1", "sha-1", "gerada")
        c = _rec(conn, piloto, "c-1", "sha-1", "enviada")
    client = TestClient(create_app(settings), base_url=BASE)
    listed = client.get(f"/api/projects/{piloto}/flow-media", params={"sha256": "sha-1"}).json()
    assert [m["file_id"] for m in listed] == ["g-1", "c-1"]
    out = client.post(f"/api/flow-media/{c.id}/preferida", json={"note": "teste"})
    assert out.status_code == 200 and out.json()["preferred"] is True
    history = client.get(f"/api/projects/{piloto}/history").json()
    rows = history if isinstance(history, list) else history.get("items", [])
    assert any("Mídia preferida no Flow" in h["summary"] for h in rows)


# ------------------------------------------------------------------ C1: conferência completa dos anexos

A, B = "a" * 64, "b" * 64
REFS = [{"index": 0, "sha256": A, "slot": None}, {"index": 1, "sha256": B, "slot": None}]
OK = [
    {"index": 0, "sha256": A, "file_id": "g-1", "position": 0, "slot": None},
    {"index": 1, "sha256": B, "file_id": "x-1", "position": 1, "slot": None},
]
ACCEPTED = {0: {"g-1", "c-1"}, 1: {"x-1"}}


def _problems(attached, refs=REFS, accepted=ACCEPTED):
    from alterlife.production.asset_queue import attachment_problems

    return attachment_problems(refs, attached, accepted)


def test_conferencia_correta_passa():
    assert _problems(OK) == []
    assert _problems([{**OK[0], "file_id": "c-1"}, OK[1]]) == []  # cópia equivalente do grupo vale


def test_imagem_repetida_e_outra_ausente_nao_passa():
    twice = [OK[0], {**OK[0], "position": 1}]  # A duas vezes, B ausente
    problems = _problems(twice)
    assert any("repetida" in p for p in problems) and any("ausente" in p for p in problems)


def test_indice_duplicado_nao_passa():
    assert any("repetida" in p for p in _problems([OK[0], {**OK[1], "index": 0, "sha256": A}]))


def test_posicao_duplicada_ou_invalida_nao_passa():
    assert any("posições" in p for p in _problems([OK[0], {**OK[1], "position": 0}]))
    for bad in (None, -1, 2, "1", 1.0, True):
        attached = (
            [OK[0], {**OK[1], "position": bad}]
            if bad is not None
            else [OK[0], {k: v for k, v in OK[1].items() if k != "position"}]
        )
        assert any("posições" in p for p in _problems(attached)), bad


def test_ordem_invertida_nao_passa():
    swapped = [{**OK[0], "position": 1}, {**OK[1], "position": 0}]
    assert any("ordem" in p for p in _problems(swapped))


def test_troca_entre_inicio_e_fim_nao_passa():
    refs = [{"index": 0, "sha256": A, "slot": "inicio"}, {"index": 1, "sha256": B, "slot": "fim"}]
    swapped = [{**OK[0], "slot": "fim"}, {**OK[1], "slot": "inicio"}]
    assert sum("função" in p for p in _problems(swapped, refs)) == 2
    assert _problems([{**OK[0], "slot": "inicio"}, {**OK[1], "slot": "fim"}], refs) == []


def test_id_incompativel_nao_passa():
    assert any("id outra" in p for p in _problems([{**OK[0], "file_id": "outra"}, OK[1]]))
    assert any("(vazio)" in p for p in _problems([{**OK[0], "file_id": None}, OK[1]]))


# ------------------------------------------------------------------ C2: registro de mídia só com prova


def _ate_anexar(settings, db, store, piloto):  # noqa: F811
    from test_fila_pacotes import GOOD, _create, _event, _probe, _setup, _start

    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert _event(ext, task, "checking")["ok"]
    assert _event(ext, task, "attaching", settings_seen=GOOD, agent_on=False, cost_credits=0)["ok"]
    return client, ext, task


def _seen(ext, task, file_id, how, sha=None):
    ref = task["references"][0]
    body = {"index": 0, "sha256": sha or ref["sha256"], "file_id": file_id, "title": "t", "how": how}
    return ext.post(f"pacotes/tentativas/{task['attempt_id']}/midia-flow", body)


def _grant(db, task, **grant):
    import json

    with db.transaction() as conn:
        item = conn.execute(
            "SELECT i.id FROM asset_run_items i JOIN asset_attempts a ON a.run_item_id = i.id WHERE a.id = ?",
            (task["attempt_id"],),
        ).fetchone()
        conn.execute(
            "UPDATE asset_run_items SET recovery_json = ? WHERE id = ?",
            (json.dumps({"copy_allowed": {"0": {"by": "Coletex", "at": NOW, **grant}}}), item["id"]),
        )


def test_primeira_subida_vale_e_id_desconhecido_nao_vira_equivalente(settings, db, store, piloto):  # noqa: F811
    _client, ext, task = _ate_anexar(settings, db, store, piloto)
    # Reuso ou escolha manual de id desconhecido: recusado, nada registrado.
    for how in ("reusada", "escolha_manual"):
        out = _seen(ext, task, "desconhecido-1", how)
        assert out.status_code == 422 and out.json()["detail"]["code"] == "flow_media_unknown_id", how
    first = _seen(ext, task, "up-0001", "enviada")  # grupo vazio: primeira subida desta imagem
    assert (
        first.status_code == 200 and first.json()["preferred"] is True and first.json()["source"] == "anexo"
    )
    again = _seen(ext, task, "up-0001", "reusada")  # reuso correto: confirmado
    assert again.status_code == 200 and again.json()["last_found_at"]


def test_copia_so_com_autorizacao_valida_desta_imagem_e_uma_vez(settings, db, store, piloto):  # noqa: F811
    _client, ext, task = _ate_anexar(settings, db, store, piloto)
    sha = task["references"][0]["sha256"]
    assert _seen(ext, task, "up-0001", "enviada").status_code == 200
    no_grant = _seen(ext, task, "copia-1", "enviada")  # grupo não vazio, sem autorização
    assert no_grant.status_code == 422 and no_grant.json()["detail"]["code"] == "flow_copy_not_authorized"
    _grant(db, task, sha256="f" * 64)  # autorização de OUTRA imagem
    assert _seen(ext, task, "copia-1", "enviada").json()["detail"]["code"] == "flow_copy_not_authorized"
    _grant(db, task, sha256=sha)  # válida para esta imagem
    ok = _seen(ext, task, "copia-1", "enviada")
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["source"] == "copia_autorizada" and body["copy_of"] == "up-0001" and not body["preferred"]
    used = _seen(ext, task, "copia-2", "enviada")  # a mesma autorização não vale duas vezes
    assert used.status_code == 422 and used.json()["detail"]["code"] == "flow_copy_not_authorized"
    _grant(db, task, sha256=sha, consumed_at=NOW)  # autorização já consumida
    assert _seen(ext, task, "copia-3", "enviada").json()["detail"]["code"] == "flow_copy_not_authorized"


def test_id_fora_do_grupo_nao_envia(settings, db, store, piloto):  # noqa: F811
    from test_fila_pacotes import _event

    _client, ext, task = _ate_anexar(settings, db, store, piloto)
    ref = task["references"][0]
    attached = [
        {"index": 0, "sha256": ref["sha256"], "file_id": "nunca-registrado", "position": 0, "slot": None}
    ]
    answer = _event(ext, task, "ready_to_send", attached=attached)
    assert (
        answer["abort"]
        and "nunca-registrado" in answer["message"]
        and "Nada foi enviado" in answer["message"]
    )


def test_tarefa_seguinte_traz_as_midias_conhecidas(settings, db, store, piloto):  # noqa: F811
    from test_fila_flow import FLOW_PROJECT

    _client, ext, task = _ate_anexar(settings, db, store, piloto)
    assert task["references"][0]["known_media"] == [] and task["references"][0]["copy_allowed"] is False
    assert _seen(ext, task, "up-0001", "enviada").status_code == 200
    with db.read() as conn:
        assert [m.file_id for m in media_group(conn, FLOW_PROJECT, task["references"][0]["sha256"])] == [
            "up-0001"
        ]
