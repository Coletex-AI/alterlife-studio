"""Ocorrências do Flow por cena (L4, 04/10/2026), contra a extensão SIMULADA. A consulta é só de leitura e separa a
última tentativa de cada operação (quadro A, quadro B, vídeo) das ocorrências históricas.

Casos pedidos na revisão do plano (Codex, 9bf103a): falha antiga seguida de sucesso; quadro mais recente que a tentativa
de vídeo; sem tentativa; envio em andamento com Enter incerto. ``failed`` continua “o Flow recusou ou falhou” e o
Enter incerto mantém o possível gasto — sem “nada enviado”.
"""

from __future__ import annotations

from test_envio_final import _pronto, _vou_enviar
from test_fila_cenas import IMAGE, _cena, _event, _export, _queue, _send, _start
from test_prompts import piloto  # noqa: F401 - fixture
from test_video_elementos import _aprovar_quadro


def _ocorrencias(client, project):
    response = client.get(f"/api/projects/{project}/flow-occurrences")
    assert response.status_code == 200, response.text
    return response.json()


def _last(data, block_id, operation):
    found = [o for o in data["last"] if o["block_id"] == block_id and o["operation"] == operation]
    assert len(found) <= 1
    return found[0] if found else None


def _quadro_que_falha(client, ext, project, prompt, which):
    """Pacote do quadro, fila iniciada, envio aceito e o Flow recusa/falha (com a mensagem que o Flow mostrou)."""
    frame = _export(client, project, media_kind="image", frame=which, block_ids=[prompt.block_id])
    run = _queue(client, ext, project, frame, "scene_image", IMAGE, 0)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _send(ext, task, IMAGE, 0)
    answer = _event(
        ext, task, "failed", message="O Flow mostrou: “Falha: este comando pode violar nossas políticas”"
    )
    assert answer["ok"] and answer["state"] == "failed"
    # A fila pausa com a falha: parar libera o próximo pacote (nada é reenviado).
    view = client.get(f"/api/filas-pacote/{run['id']}").json()
    client.post(
        f"/api/filas-pacote/{run['id']}/acao", json={"action": "stop", "expected_revision": view["revision"]}
    )
    return frame, task


def test_sem_tentativa_nada_aparece(settings, db, store, piloto):  # noqa: F811
    client, _ext, _prompt = _cena(settings, db, store, piloto)
    data = _ocorrencias(client, piloto)
    assert data == {"project_id": piloto, "last": [], "history": []}


def test_falha_antiga_seguida_de_sucesso_fica_no_historico_e_nao_e_a_ultima(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt = _cena(settings, db, store, piloto)
    frame, failed = _quadro_que_falha(client, ext, piloto, prompt, "inicio")
    _aprovar_quadro(client, ext, piloto, prompt)
    data = _ocorrencias(client, piloto)
    last = _last(data, prompt.block_id, "quadro_a")
    assert (
        last["state"] == "done" and last["occurrence"] is None and last["attempt_id"] != failed["attempt_id"]
    )
    old = [o for o in data["history"] if o["attempt_id"] == failed["attempt_id"]]
    assert len(old) == 1
    old = old[0]
    # Sem classificação inventada: o rótulo é o do estado gravado, com a mensagem que o Flow mostrou.
    assert old["occurrence"] == "falhou" and old["state_label"] == "o Flow recusou ou falhou"
    assert "pode violar nossas políticas" in old["message"]
    # Pertencimento por ids: a cena e o pacote do item gravado, a revisão do texto e a tentativa.
    assert (
        old["block_id"] == prompt.block_id
        and old["export_id"] == frame["id"]
        and old["export_code"] == frame["code"]
    )
    assert (
        old["item_code"] == "B01"
        and old["prompt_revision"] == prompt.revision
        and old["run_source"] == "scene_image"
    )
    assert old["operation"] == "quadro_a" and old["operation_label"] == "Quadro A (inicial)"


def test_quadro_mais_recente_nao_substitui_a_ultima_tentativa_de_video(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    assert _vou_enviar(ext, task, expected)["ok"]
    assert _event(ext, task, "uncertain", message="Nenhum bloco novo conferiu com o pedido")["ok"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    client.post(
        f"/api/filas-pacote/{run['id']}/acao", json={"action": "stop", "expected_revision": run["revision"]}
    )
    # Depois do vídeo, um quadro B novo (aprovado): ele é a última tentativa do B, não do vídeo.
    _aprovar_quadro(client, ext, piloto, prompt, "fim", color=(120, 120, 200))
    data = _ocorrencias(client, piloto)
    video = _last(data, prompt.block_id, "video")
    frame_b = _last(data, prompt.block_id, "quadro_b")
    assert video["attempt_id"] == task["attempt_id"] and video["state"] == "uncertain"
    assert video["occurrence"] == "incerto" and video["may_have_spent"] is True
    assert frame_b["state"] == "done" and frame_b["updated_at"] >= video["updated_at"]
    assert _last(data, prompt.block_id, "quadro_a")["state"] == "done"
    assert [o["operation"] for o in data["history"]] == ["video"]


def test_enter_incerto_em_andamento_preserva_o_significado_e_nao_grava_nada(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    assert _vou_enviar(ext, task, expected)["ok"]
    answer = _event(ext, task, "enter_uncertain", message="Os anexos mudaram depois do Enter.")
    assert answer["ok"] and answer["state"] == "sending"
    with db.read() as conn:
        before = [tuple(r) for r in conn.execute("SELECT * FROM asset_attempts ORDER BY id")]
        history_before = conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]
    data = _ocorrencias(client, piloto)
    video = _last(data, prompt.block_id, "video")
    assert video["state"] == "sending" and video["stage"] == "enter_incerto"
    assert video["occurrence"] == "enter_incerto" and video["may_have_spent"] is True
    assert "nada enviado" not in video["state_label"] and "pode ter acontecido" in video["state_label"]
    assert data["history"][0]["attempt_id"] == task["attempt_id"]
    # Só leitura: as tentativas e o histórico do projeto ficam como estavam; a regra de “não aceito” continua valendo.
    with db.read() as conn:
        assert [tuple(r) for r in conn.execute("SELECT * FROM asset_attempts ORDER BY id")] == before
        assert conn.execute("SELECT COUNT(*) FROM history").fetchone()[0] == history_before
    refused = _event(ext, task, "not_accepted", message="caixa não esvaziou")
    assert refused["abort"] and not refused["ok"]
