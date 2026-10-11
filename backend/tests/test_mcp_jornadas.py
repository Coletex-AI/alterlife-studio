"""P62: lacunas pequenas da auditoria do MCP — o agente acha sozinho, só pelo MCP, o próximo passo do episódio e os
pacotes/filas do Flow de um projeto (antes só pelo REST). Só leitura: nada é criado, iniciado nem aprovado."""

from __future__ import annotations

from test_esteira_preparo import _prepare, episode_input  # noqa: F401 - fixture reaproveitada
from test_mcp_edicao_influencer import call, err, ok
from test_vez_global_flow import _act, _create, _mundo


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
