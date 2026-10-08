"""Mídias do Flow: grupo do mesmo conteúdo com original e cópias; uma preferida; troca registrada com autoria; o mesmo
id com outro conteúdo é recusado; outro projeto do Flow e outra versão (sha256) não reaproveitam nada."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.production.flow_media import list_media, media_group, record_media, set_preferred
from quadro_aprovado import identidade_ok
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


# ------------------------------------------------------------------ Tarefa 7: “não localizada nesta busca”


def _restart(client, run):
    from test_fila_flow import FLOW_PROJECT

    return client.post(f"/api/filas-pacote/{run['id']}/acao", json={
        "action": "start", "expected_revision": run["revision"], "confirm_spend": True, "flow_project": FLOW_PROJECT})  # fmt: skip


def _not_located(client, ext, task, piloto, reason="limite", terms=("Figure leaves babies",)):  # noqa: F811
    from test_fila_pacotes import _event

    miss = {"index": 0, "reason": reason, "terms": list(terms),
            "candidates": [{"title": "Figure leaves babies at d…", "file_id": "outra-1"}]}  # fmt: skip
    answer = _event(ext, task, "not_located", not_located=miss)
    assert answer["ok"] and answer["state"] == "not_located", answer
    return client.get(f"/api/projects/{piloto}/fila-pacote").json()


def test_nao_localizada_pausa_o_item_sem_concluir_perda_e_oferece_saidas(settings, db, store, piloto):  # noqa: F811
    client, ext, task = _ate_anexar(settings, db, store, piloto)
    assert _seen(ext, task, "up-0001", "enviada").status_code == 200  # há mídia conhecida deste conteúdo
    run = _not_located(client, ext, task, piloto)
    item = run["items"][0]
    assert item["state"] == "blocked" and item["recovery"]["not_located"]["reason"] == "limite"
    assert item["status_label"] == "não localizada nesta busca (nada enviado)"
    assert set(item["actions"]) == {"search_again", "allow_copy", "manual_pick", "skip"}
    last = item["attempts"][-1]
    assert (
        last["state"] == "not_located"
        and not last["may_have_spent"]
        and "NÃO foi dada como perdida" in last["message"]
    )
    with db.read() as conn:  # a mídia continua no grupo, só a última busca fica registrada
        from test_fila_flow import FLOW_PROJECT

        group = media_group(conn, FLOW_PROJECT, task["references"][0]["sha256"])
    assert [m.file_id for m in group] == ["up-0001"] and group[0].last_search["reason"] == "limite"
    # “Procurar de novo” com termo digitado: volta à fila; a próxima tarefa leva o termo.
    url = f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao"
    again = client.post(url, json={"action": "search_again", "index": 0, "term": "Hooded figure",
                                   "expected_revision": run["revision"]}).json()  # fmt: skip
    assert again["items"][0]["state"] == "waiting" and again["items"][0]["recovery"]["terms"] == {
        "0": ["Hooded figure"]
    }
    if again["status"] != "running":
        assert _restart(client, again).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert task["references"][0]["search_terms"] == ["Hooded figure"]
    assert [m["file_id"] for m in task["references"][0]["known_media"]] == ["up-0001"]


def test_copia_nova_autorizada_tem_escopo_e_registro(settings, db, store, piloto):  # noqa: F811
    client, ext, task = _ate_anexar(settings, db, store, piloto)
    assert _seen(ext, task, "up-0001", "enviada").status_code == 200
    run = _not_located(client, ext, task, piloto, reason="sem_candidata")
    item = run["items"][0]
    out = client.post(f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
                      json={"action": "allow_copy", "index": 0, "expected_revision": run["revision"]}).json()  # fmt: skip
    grant = out["items"][0]["recovery"]["copy_allowed"]["0"]
    assert grant["by"] and grant["sha256"] == task["references"][0]["sha256"] and "consumed_at" not in grant
    history = client.get(f"/api/projects/{piloto}/history").json()
    rows = history if isinstance(history, list) else history.get("items", [])
    assert any("cópia nova autorizada" in h["summary"] for h in rows)
    if out["status"] != "running":
        assert _restart(client, out).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert task["references"][0]["copy_allowed"] is True


def test_escolha_manual_e_tempo_esgotado_continuam_recuperaveis(settings, db, store, piloto):  # noqa: F811
    client, ext, task = _ate_anexar(settings, db, store, piloto)
    assert _seen(ext, task, "up-0001", "enviada").status_code == 200
    run = _not_located(client, ext, task, piloto)
    item = run["items"][0]
    out = client.post(f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
                      json={"action": "manual_pick", "index": 0, "expected_revision": run["revision"]}).json()  # fmt: skip
    if out["status"] != "running":
        assert _restart(client, out).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert task["references"][0]["manual_pick"] is True
    from test_fila_pacotes import GOOD, _event

    assert _event(ext, task, "checking")["ok"]
    assert _event(ext, task, "attaching", settings_seen=GOOD, agent_on=False, cost_credits=0)["ok"]
    # D4: 5 min sem inclusão à mão — pausa recuperável, nada sobe nem é enviado.
    run = _not_located(client, ext, task, piloto, reason="escolha_manual_sem_inclusao", terms=())
    item = run["items"][0]
    assert item["recovery"]["not_located"]["reason"] == "escolha_manual_sem_inclusao"
    assert "skip" in item["actions"] and not any(a["may_have_spent"] for a in item["attempts"])
    skipped = client.post(f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
                          json={"action": "skip", "expected_revision": run["revision"]}).json()  # fmt: skip
    assert skipped["items"][0]["state"] == "skipped"  # cancelar o item


# ------------------------------------------------------------------ Tarefa 8: resultado gerado vira mídia conhecida


def test_resultado_de_imagem_vira_midia_gerada_preferida_e_a_proxima_tarefa_a_reusa(
    settings,
    db,
    store,
    piloto,  # noqa: F811
):
    from test_biblioteca import png
    from test_fila_cenas import IMAGE, _anexo, _cena, _export, _queue, _send, _start
    from test_fila_flow import FLOW_PROJECT

    client, ext, prompt = _cena(settings, db, store, piloto)
    frame = _export(client, piloto, media_kind="image", frame="inicio", block_ids=[prompt.block_id])
    run = _queue(client, ext, piloto, frame, "scene_image", IMAGE, 0)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _send(ext, task, IMAGE, 0)
    seen = {"key": "q-1", "edit_id": "ed-1", "file_id": "arq-0001", "history_text": task["text"],
            "history_ref_count": len(task["references"]), "title": "Green six opens the door",
            "history_ref_ids": [_anexo(r) for r in task["references"]]}  # fmt: skip
    decision = ext.post(
        f"pacotes/tentativas/{task['attempt_id']}/resultados", {"results": [seen], "done": True}
    )
    assert decision.json()["decision"] == "download", decision.text
    data = png(768, 1376, (10, 200, 10))
    got = client.post(f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos", content=data,
                      headers=ext.headers(**{"x-opcao": "q-1", "x-arquivo-id": "arq-0001"}))  # fmt: skip
    assert got.status_code in (200, 201), got.text
    assert ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir").json()["state"] == "done"
    with db.read() as conn:
        group = media_group(conn, FLOW_PROJECT, got.json()["sha256"])
    assert [(m.file_id, m.origin, m.flow_title, m.edit_id, m.preferred, m.source) for m in group] == [
        ("arq-0001", "gerada", "Green six opens the door", "ed-1", True, "resultado")
    ]
    # O quadro final parte do inicial aprovado: a tarefa já traz a ORIGINAL gerada no Flow (reuso, sem subir cópia).
    still = next(
        r
        for r in client.get(f"/api/projects/{piloto}/flow/results").json()
        if r["id"] == got.json()["result_id"]
    )
    ok = client.post(f"/api/flow-results/{still['id']}/decision", json={
        "expected_revision": still["revision"], "decision": "provisional", "note": "quadro ok",
        "identity": identidade_ok(client, still["id"])})  # fmt: skip
    assert ok.status_code == 200, ok.text
    assert ext.post("pacotes/proxima").json()["action"] in ("wait", "probe")
    end = _export(client, piloto, media_kind="image", frame="fim", block_ids=[prompt.block_id])
    run = _queue(client, ext, piloto, end, "scene_image", IMAGE, 0)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    first = task["references"][0]
    assert first["sha256"] == got.json()["sha256"]
    assert first["known_media"] == [
        {"file_id": "arq-0001", "title": "Green six opens the door", "origin": "gerada", "preferred": True}
    ]
