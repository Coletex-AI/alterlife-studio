"""F2-09 — identidade do resultado do Flow e procura sem reenvio (incidente da refação da C10, 06/10/2026).

O incidente: a linha de base tinha o bloco antigo como ``/video/<id>``; depois do envio ele foi informado como
``/image/<id>`` (o mesmo recurso), passou por “novo”, e o histórico com o texto idêntico deu “confere”. O arquivo
importado era o da tentativa anterior. Aqui, com a extensão SIMULADA e a fila de quadros da cena (imagem), cobre:

- defesa do estúdio: bloco da linha de base (pelo recurso, não pelo texto do endereço) ou resultado já importado por
  outra tentativa no mesmo projeto do Flow (mesmo recurso, editor ou arquivo) não vira resultado; arquivo com o mesmo
  SHA-256 de outro resultado da fila não entra como resultado novo;
- controles: id novo com o mesmo texto, várias opções distintas, download repetido da mesma opção (idempotente) e outro
  projeto do Flow continuam como antes;
- procura sem reenvio depois de uma importação equivocada (estado legado, criado sem a defesa): só procura, sem nova
  tentativa nem envio; o candidato antigo fica no histórico e de fora da procura; o novo entra uma vez; ambíguo ou
  ausente fica pendente; decisões existentes não mudam.
"""

from __future__ import annotations

import pytest

from alterlife.production import asset_queue
from test_biblioteca import png
from test_fila_cenas import IMAGE, _anexo, _cena, _event, _export, _prepare, _queue, _start
from test_fila_flow import FLOW_PROJECT
from test_prompts import piloto  # noqa: F401 - fixture

CDN = "https://flow-content.google"
ID_A = "2cf56236-c1a1-447f-a5ad-44e180bbe2b2"  # o resultado da tentativa anterior (o do incidente)
ID_B = "00000000-1111-2222-3333-444444444444"
ID_C = "9f8e7d6c-5b4a-4321-8765-0fedcba98765"
ID_D = "12345678-aaaa-bbbb-cccc-1234567890ab"
ED_A = "7e82d45c-9445-4fed-8059-3dfe55f6bcfc"
RED, BLUE, GREEN, GRAY = png(768, 1376, (200, 30, 30)), png(768, 1376, (30, 30, 200)), png(768, 1376, (30, 200, 30)), png(768, 1376, (90, 90, 90))  # fmt: skip


def _img(uuid: str) -> str:
    return f"{CDN}/image/{uuid}"


def _vid(uuid: str) -> str:
    return f"{CDN}/video/{uuid}"


def _envio(client, ext, project, prompt, baseline) -> dict:
    """Uma fila do quadro inicial, enviada e aceita, com a linha de base dada (como a extensão a coletou)."""
    ext.post("pacotes/proxima")  # fecha a fila anterior, se houver (como o painel ao pedir a próxima tarefa)
    frame = _export(client, project, media_kind="image", frame="inicio", block_ids=[prompt.block_id])
    run = _queue(client, ext, project, frame, "scene_image", IMAGE, 0)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _prepare(ext, task, IMAGE, 0)
    sending = {"flow_project": FLOW_PROJECT, "baseline": baseline, "cost_credits": 0, "settings_seen": IMAGE}
    assert _event(ext, task, "sending", **sending)["ok"]
    assert _event(ext, task, "sent", message="aceito pelo Enter confiável")["ok"]
    return task


def _bloco(task, key, edit_id, file_id) -> dict:
    return {"key": key, "loaded": True, "edit_id": edit_id, "file_id": file_id, "history_text": task["text"],
            "history_ref_count": len(task["references"]), "history_ref_ids": [_anexo(r) for r in task["references"]]}  # fmt: skip


def _relatar(ext, task, *blocos, done=True, final=False) -> dict:
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    got = ext.post(url, {"results": list(blocos), "done": done, "final": final})
    assert got.status_code == 200, got.text
    return got.json()


def _entregar(client, ext, task, key, data, file_id):
    return client.post(f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos", content=data,
                       headers=ext.headers(**{"x-opcao": key, "x-arquivo-id": file_id}))  # fmt: skip


def _concluir(ext, task) -> dict:
    return ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir").json()


def _anterior(client, ext, project, prompt) -> tuple[dict, str]:
    """A tentativa anterior: resultado _img(ID_A), editor ED_A, arquivo RED — importado e concluído (como 2fa502d4)."""
    task = _envio(client, ext, project, prompt, ["https://flow.google.com/asb/antigo"])
    assert _relatar(ext, task, _bloco(task, _img(ID_A), ED_A, ID_A))["decision"] == "download"
    got = _entregar(client, ext, task, _img(ID_A), RED, ID_A)
    assert got.status_code in (200, 201), got.text
    assert _concluir(ext, task)["state"] == "done"
    return task, got.json()["result_id"]


def _fila(client, project) -> dict:
    return client.get(f"/api/projects/{project}/fila-pacote").json()


def _tentativa(client, project) -> dict:
    return _fila(client, project)["items"][0]["attempts"][-1]


def _resultados(client, project) -> dict[str, dict]:
    return {r["id"]: r for r in client.get(f"/api/projects/{project}/flow/results").json()}


@pytest.fixture
def cena(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    return client, ext, prompt, piloto


# ------------------------------------------------------------------ defesa do estúdio


@pytest.mark.parametrize(("na_base", "informado"), [(_vid(ID_A), _img(ID_A)), (_img(ID_A), _vid(ID_A))])
def test_bloco_da_linha_de_base_pelo_recurso_nao_vira_resultado(cena, na_base, informado) -> None:
    client, ext, prompt, project = cena
    task = _envio(client, ext, project, prompt, [na_base, "falhas-antes:0"])
    antes = set(_resultados(client, project))
    decision = _relatar(ext, task, _bloco(task, informado, ED_A, ID_A))
    assert decision["decision"] != "download" and "linha de base" in decision["message"]
    attempt = _tentativa(client, project)
    assert attempt["may_have_spent"] and not attempt["results"]  # o gasto possível fica; nada importado
    assert set(_resultados(client, project)) == antes


@pytest.mark.parametrize("repetido", ["recurso", "editor", "arquivo"])
def test_resultado_ja_importado_por_outra_tentativa_e_recusado_mesmo_fora_da_base(cena, repetido) -> None:
    client, ext, prompt, project = cena
    _anterior(client, ext, project, prompt)
    task = _envio(client, ext, project, prompt, [])  # a extensão antiga não viu o bloco antigo na base
    bloco = {
        "recurso": _bloco(task, _vid(ID_A), ID_B, None),
        "editor": _bloco(task, _img(ID_B), ED_A, ID_B),
        "arquivo": _bloco(task, _img(ID_B), ID_C, ID_A),
    }[repetido]
    decision = _relatar(ext, task, bloco)
    assert decision["decision"] != "download" and "já importado" in decision["message"]
    assert not _tentativa(client, project)["results"]


def test_id_novo_com_o_mesmo_texto_e_aceito_e_o_alias_antigo_nao(cena) -> None:
    client, ext, prompt, project = cena
    _anterior(client, ext, project, prompt)
    task = _envio(client, ext, project, prompt, [_vid(ID_A)])
    decision = _relatar(ext, task, _bloco(task, _img(ID_A), ED_A, ID_A), _bloco(task, _img(ID_B), ID_B, ID_B))
    # Só o novo, pelo mesmo texto do pedido: o bloco antigo /image/<id> é o /video/<id> da base.
    assert decision["decision"] == "download" and decision["keys"] == [_img(ID_B)]
    got = _entregar(client, ext, task, _img(ID_B), BLUE, ID_B)
    assert got.status_code in (200, 201) and got.json()["created"]
    assert _concluir(ext, task)["state"] == "done"


def test_controle_opcoes_distintas_e_download_idempotente(cena) -> None:
    client, ext, prompt, project = cena
    task = _envio(client, ext, project, prompt, [])
    decision = _relatar(ext, task, _bloco(task, _img(ID_B), ID_B, ID_B), _bloco(task, _img(ID_C), ID_C, ID_C))
    assert decision["decision"] == "download" and decision["keys"] == [_img(ID_B), _img(ID_C)]
    first = _entregar(client, ext, task, _img(ID_B), BLUE, ID_B).json()
    again = _entregar(client, ext, task, _img(ID_B), BLUE, ID_B).json()  # o mesmo download outra vez
    assert first["created"] and not again["created"] and again["result_id"] == first["result_id"]
    assert _entregar(client, ext, task, _img(ID_C), GREEN, ID_C).status_code in (200, 201)
    assert _concluir(ext, task)["state"] == "done"


def test_arquivo_igual_ao_de_outro_resultado_da_fila_nao_entra_como_novo(cena) -> None:
    client, ext, prompt, project = cena
    _anterior(client, ext, project, prompt)
    task = _envio(client, ext, project, prompt, [])
    assert _relatar(ext, task, _bloco(task, _img(ID_B), ID_B, ID_B))["decision"] == "download"
    antes = set(_resultados(client, project))
    got = _entregar(client, ext, task, _img(ID_B), RED, ID_B)  # os bytes da tentativa anterior
    assert got.status_code == 422 and got.json()["detail"]["code"] == "repeated_file"
    assert set(_resultados(client, project)) == antes
    attempt = _tentativa(client, project)
    assert attempt["state"] != "done" and attempt["may_have_spent"]
    assert "mesmo SHA-256" in attempt["message"]


def test_controle_outro_projeto_do_flow_nao_e_bloqueado(cena, db) -> None:
    client, ext, prompt, project = cena
    first, _ = _anterior(client, ext, project, prompt)
    # Banco sintético: a tentativa anterior passa a ser de OUTRO projeto do Flow.
    with db.transaction() as conn:
        conn.execute("UPDATE asset_attempts SET flow_project = 'outro' WHERE id = ?", (first["attempt_id"],))
    task = _envio(client, ext, project, prompt, [])
    assert _relatar(ext, task, _bloco(task, _img(ID_A), ED_A, ID_A))["decision"] == "download"
    assert _entregar(client, ext, task, _img(ID_A), RED, ID_A).status_code in (200, 201)
    assert _concluir(ext, task)["state"] == "done"


# ------------------------------------------------------------------ procura sem reenvio


def _importacao_errada(cena, monkeypatch) -> tuple[dict, str, str]:
    """O estado do incidente, criado como a versão anterior criava (sem a defesa): a refação importou de novo o arquivo
    da tentativa anterior. Devolve (tarefa da refação, resultado anterior, resultado importado por engano)."""
    client, ext, prompt, project = cena
    _, previous = _anterior(client, ext, project, prompt)
    # Como a versão anterior: chave comparada pelo texto do endereço e sem a defesa dos resultados já importados.
    monkeypatch.setattr(asset_queue, "media_identity", lambda key: key, raising=False)
    monkeypatch.setattr(
        asset_queue, "_known_results", lambda *a, **k: asset_queue.KnownResults(), raising=False
    )
    task = _envio(client, ext, project, prompt, [_vid(ID_A), "falhas-antes:0"])
    assert _relatar(ext, task, _bloco(task, _img(ID_A), ED_A, ID_A))["decision"] == "download"
    got = _entregar(client, ext, task, _img(ID_A), RED, ID_A)
    assert got.status_code in (200, 201), got.text
    assert _concluir(ext, task)["state"] == "done"
    monkeypatch.undo()
    wrong = got.json()["result_id"]
    rejected = client.post(f"/api/flow-results/{wrong}/decision", json={
        "expected_revision": _resultados(client, project)[wrong]["revision"], "decision": "rejected",
        "note": "importação errada: é o arquivo da tentativa anterior (não é avaliação do vídeo)"})  # fmt: skip
    assert rejected.status_code == 200, rejected.text
    return task, previous, wrong


def _acao(client, project, action) -> object:
    run = _fila(client, project)
    item = run["items"][0]
    return client.post(f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
                       json={"action": action, "expected_revision": run["revision"]})  # fmt: skip


def _tentativas(db) -> int:
    with db.read() as conn:
        return conn.execute("SELECT COUNT(*) FROM asset_attempts").fetchone()[0]


def test_procura_sem_reenvio_importa_o_novo_uma_vez(cena, db, monkeypatch) -> None:
    client, ext, _, project = cena
    task, previous, wrong = _importacao_errada(cena, monkeypatch)
    assert "search_result" in _fila(client, project)["items"][0]["actions"]
    count = _tentativas(db)
    assert _acao(client, project, "search_result").status_code == 200
    attempt = _tentativa(client, project)
    assert attempt["id"] == task["attempt_id"] and attempt["state"] == "sent" and attempt["may_have_spent"]
    assert "sem reenviar" in attempt["message"]
    assert _tentativas(db) == count  # nenhuma tentativa nova
    # A extensão só procura: a próxima tarefa é “verify” da MESMA tentativa (também depois de reiniciar).
    for _ in range(2):
        answer = ext.post("pacotes/proxima").json()
        assert answer["action"] == "verify" and answer["task"]["attempt_id"] == task["attempt_id"]
        assert answer["task"]["accepted"] and _img(ID_A) in answer["task"]["baseline"]
    assert _tentativas(db) == count
    refused = _event(
        ext, task, "sending", flow_project=FLOW_PROJECT, baseline=[], cost_credits=0, settings_seen=IMAGE
    )
    assert refused["abort"]  # a procura nunca passa pelo envio
    decision = _relatar(ext, task, _bloco(task, _img(ID_A), ED_A, ID_A), _bloco(task, _img(ID_D), ID_D, ID_D))
    assert decision["decision"] == "download" and decision["keys"] == [_img(ID_D)]
    got = _entregar(client, ext, task, _img(ID_D), GRAY, ID_D)
    assert got.status_code in (200, 201) and got.json()["created"]
    assert _concluir(ext, task)["state"] == "done"
    results = _resultados(client, project)
    assert results[wrong]["status"] == "rejected" and results[previous]["status"] == "needs_review"
    assert results[got.json()["result_id"]]["status"] == "needs_review"  # rejeitar o errado não aprova o novo
    item = _fila(client, project)["items"][0]
    assert item["recovery"]["result_search"]["status"] == "encontrado"
    assert len(item["attempts"][-1]["results"]) == 2  # o antigo continua no histórico da tentativa
    # Repetir: a ação não vale mais; entregar de novo o mesmo arquivo não duplica.
    assert (
        "search_result" not in item["actions"] and _acao(client, project, "search_result").status_code == 422
    )
    assert not _entregar(client, ext, task, _img(ID_D), GRAY, ID_D).json()["created"]
    assert _tentativas(db) == count


def test_procura_ambigua_ou_vazia_fica_pendente_sem_gasto_novo(cena, db, monkeypatch) -> None:
    client, ext, _, project = cena
    task, _, _ = _importacao_errada(cena, monkeypatch)
    count, antes = _tentativas(db), set(_resultados(client, project))
    assert _acao(client, project, "search_result").status_code == 200
    assert ext.post("pacotes/proxima").json()["action"] == "verify"  # a extensão pega a procura (sem enviar)
    decision = _relatar(ext, task, _bloco(task, _img(ID_C), ID_C, ID_C), _bloco(task, _img(ID_D), ID_D, ID_D))
    assert decision["decision"] == "uncertain" and "ambíg" in decision["message"]
    attempt = _tentativa(client, project)
    assert attempt["state"] == "uncertain" and attempt["may_have_spent"]
    item = _fila(client, project)["items"][0]
    assert "verify" in item["actions"] and item["recovery"]["result_search"]["status"] == "pendente"
    assert _acao(client, project, "verify").status_code == 200  # procurar de novo, ainda sem reenviar
    assert ext.post("pacotes/proxima").json()["action"] == "verify"
    decision = _relatar(ext, task, done=False, final=True)  # nada apareceu no tempo de observação
    assert decision["decision"] == "uncertain"
    assert set(_resultados(client, project)) == antes and _tentativas(db) == count


def test_procura_nao_vale_para_fila_concluida_valida(cena) -> None:
    client, ext, prompt, project = cena
    _anterior(client, ext, project, prompt)
    item = _fila(client, project)["items"][0]
    assert item["attempts"][-1]["state"] == "done" and "search_result" not in item["actions"]
    assert _acao(client, project, "search_result").status_code == 422


# ------------------------------------------------------------------ FQ1: download que repetiu bytes antigos


def _repete(client, ext, project, prompt, *blocos):
    """Tentativa nova com os candidatos dados (o primeiro baixa os bytes do resultado anterior: recusado)."""
    _anterior(client, ext, project, prompt)
    task = _envio(client, ext, project, prompt, [])
    decision = _relatar(ext, task, *[_bloco(task, _img(i), i, i) for i in blocos])
    assert decision["decision"] == "download" and decision["keys"][0] == _img(blocos[0])
    got = _entregar(client, ext, task, _img(blocos[0]), RED, blocos[0])  # os bytes de A
    assert got.status_code == 422 and got.json()["detail"]["code"] == "repeated_file"
    return task


def _procurar(client, ext, project) -> dict:
    assert _acao(client, project, "verify").status_code == 200
    answer = ext.post("pacotes/proxima").json()
    assert answer["action"] == "verify"
    return answer["task"]


def test_fq1_bytes_repetidos_e_a_procura_importa_o_candidato_novo_uma_vez(cena, db) -> None:
    client, ext, prompt, project = cena
    task = _repete(client, ext, project, prompt, ID_B)
    count, antes = _tentativas(db), set(_resultados(client, project))
    attempt = _tentativa(client, project)
    assert attempt["state"] == "uncertain" and attempt["may_have_spent"]
    assert attempt["results"][0]["history_check"].startswith("arquivo repetido (1×)")  # B fica no histórico
    _procurar(client, ext, project)
    decision = _relatar(ext, task, _bloco(task, _img(ID_D), ID_D, ID_D))
    assert decision["decision"] == "download" and decision["keys"] == [_img(ID_D)]
    got = _entregar(client, ext, task, _img(ID_D), BLUE, ID_D)
    assert got.status_code in (200, 201) and got.json()["created"]
    assert not _entregar(client, ext, task, _img(ID_D), BLUE, ID_D).json()["created"]  # repetir não duplica
    assert _concluir(ext, task)["state"] == "done"
    attempt = _tentativa(client, project)
    assert attempt["id"] == task["attempt_id"] and attempt["may_have_spent"] and _tentativas(db) == count
    assert set(_resultados(client, project)) - antes == {got.json()["result_id"]}
    assert [r["history_check"][:16] for r in attempt["results"]] == ["arquivo repetido", "confere"]


def test_fq1_candidato_repetido_ganha_um_download_a_mais_e_depois_fica_de_fora(cena, db) -> None:
    client, ext, prompt, project = cena
    task = _repete(client, ext, project, prompt, ID_B)
    count, antes = _tentativas(db), set(_resultados(client, project))
    _procurar(client, ext, project)
    decision = _relatar(ext, task, _bloco(task, _img(ID_B), ID_B, ID_B))  # só B: um download a mais
    assert decision["decision"] == "download" and decision["keys"] == [_img(ID_B)]
    again = _entregar(client, ext, task, _img(ID_B), RED, ID_B)  # repetiu de novo
    assert again.status_code == 422 and "fica fora desta procura" in again.json()["detail"]["message"]
    retomada = _procurar(client, ext, project)  # também depois de reiniciar: a mesma tentativa, só procura
    assert _img(ID_B) in retomada["baseline"]  # a extensão não espera mais por B
    decision = _relatar(ext, task, _bloco(task, _img(ID_B), ID_B, ID_B))
    assert decision["decision"] == "uncertain" and "repetiu 2×" in decision["message"]
    assert set(_resultados(client, project)) == antes and _tentativas(db) == count
    assert _tentativa(client, project)["may_have_spent"]


def test_fq1_download_a_mais_traz_o_arquivo_certo(cena) -> None:
    client, ext, prompt, project = cena
    task = _repete(client, ext, project, prompt, ID_B)
    _procurar(client, ext, project)
    assert _relatar(ext, task, _bloco(task, _img(ID_B), ID_B, ID_B))["keys"] == [_img(ID_B)]
    # O primeiro download tinha trazido o arquivo errado; o segundo traz o certo.
    got = _entregar(client, ext, task, _img(ID_B), BLUE, ID_B)
    assert got.status_code in (200, 201) and got.json()["created"]
    assert _concluir(ext, task)["state"] == "done"


def test_fq1_falha_comum_de_download_nao_e_diagnostico(cena) -> None:
    client, ext, prompt, project = cena
    _anterior(client, ext, project, prompt)
    task = _envio(client, ext, project, prompt, [])
    assert _relatar(ext, task, _bloco(task, _img(ID_B), ID_B, ID_B))["keys"] == [_img(ID_B)]
    small = _entregar(client, ext, task, _img(ID_B), png(100, 100, (5, 5, 5)), ID_B)  # prévia, não o original
    assert small.status_code == 422 and small.json()["detail"]["code"] == "preview_not_full"
    _procurar(client, ext, project)
    decision = _relatar(ext, task, _bloco(task, _img(ID_D), ID_D, ID_D))
    assert decision["keys"] == [_img(ID_B)]  # B continua pendente: a falha não é prova de candidato antigo
    assert _entregar(client, ext, task, _img(ID_B), BLUE, ID_B).json()["created"]
    assert _concluir(ext, task)["state"] == "done"


def test_fq1_outras_opcoes_nao_se_perdem(cena) -> None:
    client, ext, prompt, project = cena
    task = _repete(client, ext, project, prompt, ID_B, ID_C)  # B (repete) e C, os dois atribuídos
    _procurar(client, ext, project)
    decision = _relatar(ext, task)  # C continua pendente: é ela que se baixa (B não)
    assert decision["decision"] == "download" and decision["keys"] == [_img(ID_C)]
    assert _entregar(client, ext, task, _img(ID_C), GREEN, ID_C).json()["created"]
    assert _concluir(ext, task)["state"] == "done"
