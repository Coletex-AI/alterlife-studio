"""P62: lacunas pequenas da auditoria do MCP — o agente acha sozinho, só pelo MCP, o próximo passo do episódio e os
pacotes/filas do Flow de um projeto (antes só pelo REST). Só leitura: nada é criado, iniciado nem aprovado."""

from __future__ import annotations

from alterlife.library import asset_prompts
from test_biblioteca import png
from test_esteira_preparo import _prepare, episode_input  # noqa: F401 - fixture reaproveitada
from test_fila_flow import FLOW_PROJECT
from test_fila_pacotes import _event, _ready
from test_mcp_edicao_influencer import call, err, ok
from test_vez_global_flow import _act, _create, _mundo, _running


def test_esteira_pelo_mcp_mostra_a_espera_do_roteiro_e_muda_com_a_decisao(settings, db, store, episode_input):  # noqa: F811
    client, body = episode_input
    project = _prepare(client, body)["project_id"]
    vista = ok(call(settings, db, store, "get_episode_pipeline", {"project_id": project}))
    assert vista["stage"] == "roteiro" and vista["waiting"]["code"] == "roteiro_nao_aprovado"
    assert vista["status"] == "espera" and "preparo" in vista["completed"]
    assert "[not_found]" in err(
        call(settings, db, store, "get_episode_pipeline", {"project_id": "nao-existe"})
    )


def test_pacotes_e_filas_do_projeto_levam_a_conferencia_e_a_vez(settings, db, store):
    client, _ext, packs = _mundo(settings, db, store, ("Episódio 5",))
    project, export = packs["Episódio 5"]
    vazio = ok(call(settings, db, store, "list_flow_packages", {"project_id": project}))
    assert vazio["runs"] == [] and [e["id"] for e in vazio["asset_exports"]] == [export["id"]]
    run = _act(client, _create(client, packs["Episódio 5"]), "start")
    lido = ok(call(settings, db, store, "list_flow_packages", {"project_id": project}))
    assert [r["id"] for r in lido["runs"]] == [run["id"]] and lido["runs"][0]["export_id"] == export["id"]
    vez = ok(call(settings, db, store, "get_flow_turn", {"run_id": lido["runs"][0]["id"]}))
    assert vez["run"]["id"] == run["id"]


def test_mcp_resultados_da_fila_nao_misturam_importacao_manual_do_mesmo_pacote(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    project, export = packs["Episódio 5"]
    manual = asset_prompts.import_asset_result(
        db, store, project, png(768, 1376, (90, 30, 10)),
        export["items"][0]["file_prefix"] + "_tentativa9.png", "Ensaio manual",
    )
    run = _running(client, ext, packs["Episódio 5"])
    task = ext.next()["task"]
    _ready(ext, task)
    assert _event(ext, task, "sending", flow_project=FLOW_PROJECT, baseline=["antigo"], cost_credits=0)["ok"]
    assert _event(ext, task, "sent")["ok"]
    candidate = {"key": "novo", "edit_id": "ed-1", "file_id": "f-1",
                 "history_text": export["items"][0]["text"], "history_ref_ids": ["ref-0"], "history_ref_count": 1}
    decision = ext.post(f"pacotes/tentativas/{task['attempt_id']}/resultados",
                        {"results": [candidate], "done": True}).json()
    assert decision["decision"] == "download"
    got = client.post(
        f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos", content=png(768, 1376, (40, 90, 160)),
        headers=ext.headers(**{"x-opcao": "novo", "x-arquivo-id": "f-1"}),
    )
    assert got.status_code == 201, got.text
    all_results = ok(call(settings, db, store, "list_flow_results", {"project_id": project}))
    assert manual.result_id in {r["id"] for r in all_results["asset_results"]}
    scoped = ok(call(settings, db, store, "list_flow_results", {"project_id": project, "run_id": run["id"]}))
    linked = scoped["run"]["items"][0]["attempts"][-1]["results"][0]["result_id"]
    assert linked != manual.result_id and [r["id"] for r in scoped["asset_results"]] == [linked]
    other_project = packs["Episódio 6"][0]
    assert "[wrong_project]" in err(call(settings, db, store, "list_flow_results",
                                       {"project_id": other_project, "run_id": run["id"]}))
