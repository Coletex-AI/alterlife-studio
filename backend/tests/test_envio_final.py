"""Autorização final do envio (revisão Codex da entrega 5b4060c, 04/10/2026), contra a extensão SIMULADA.

R1 — o “vou enviar” leva a leitura FINAL dos anexos da caixa (ids, posições e funções), feita depois da espera pela
grade; o estúdio a confere de novo. Troca de imagem, inversão, troca Início/Fim, id ilegível ou leitura ausente
bloqueiam antes de qualquer envio, sem gasto.

R2 — na mesma autorização, o pacote, o roteiro e os QUADROS FIXADOS são revalidados: quadro rejeitado ou outro
aprovado depois do preparo, final trocado em Frames, prompt alterado durante a espera — nada entra no Flow; o pacote
fica como histórico. Sem mudanças, o envio é autorizado.
"""

from __future__ import annotations

from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.prompts.service import update_prompt
from quadro_aprovado import aprovar_quadro
from test_fila_cenas import FLOW_PROJECT, _anexo, _cena, _event, _export, _prepare, _queue, _start
from test_prompts import piloto  # noqa: F401 - fixture
from test_video_elementos import VIDEO_E, _aprovar_quadro


def _pronto(settings, db, store, project, frames=False):
    """Quadro(s) aprovado(s), pacote de vídeo, fila iniciada e a tentativa preparada até “pronto para enviar”."""
    client, ext, prompt = _cena(settings, db, store, project)
    first = _aprovar_quadro(client, ext, project, prompt)
    if frames:
        _aprovar_quadro(client, ext, project, prompt, "fim", color=(120, 120, 200))
    body = {"media_kind": "video", "model": "video-omni", "block_ids": [prompt.block_id]}
    video = _export(client, project, **body, **({"video_mode": "Frames"} if frames else {}))
    expected = {**VIDEO_E, "video_mode": "Frames" if frames else "Elementos"}
    run = _queue(client, ext, project, video, "scene_video", expected, 7)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _prepare(ext, task, expected, 7)
    return client, ext, prompt, video, task, expected, first


def _vou_enviar(ext, task, expected, **extra):
    return _event(ext, task, "sending", flow_project=FLOW_PROJECT, baseline=["antigo"], cost_credits=7,
                  settings_seen=expected, agent_on=False, **extra)  # fmt: skip


def _final(task, **troca):
    out = [{"index": r["index"], "sha256": r["sha256"], "file_id": _anexo(r), "position": r["index"],
            "slot": r.get("slot")} for r in task["references"]]  # fmt: skip
    for n, mudanca in troca.items():
        out[int(n[1:])].update(mudanca)
    return out


def _tentativa(client, project):
    item = client.get(f"/api/projects/{project}/fila-pacote").json()["items"][0]
    return item, item["attempts"][-1]


# ------------------------------------------------------------------ sem mudanças: autorizado


def test_sem_mudancas_o_envio_e_autorizado(settings, db, store, piloto):  # noqa: F811
    client, ext, _prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    answer = _vou_enviar(ext, task, expected)
    assert answer["ok"] and answer["state"] == "sending", answer


# ------------------------------------------------------------------ R1: leitura final dos anexos


def test_r1_troca_de_imagem_mantendo_a_quantidade_bloqueia(settings, db, store, piloto):  # noqa: F811
    client, ext, _prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    answer = _vou_enviar(ext, task, expected, attached=_final(task, p0={"file_id": "outra-imagem-0001"}))
    assert (
        answer["abort"]
        and "outra-imagem-0001" in answer["message"]
        and "Nada foi enviado" in answer["message"]
    )
    _item, last = _tentativa(client, piloto)
    assert last["state"] == "error" and not last["may_have_spent"]


def test_r1_inversao_da_ordem_bloqueia(settings, db, store, piloto, monkeypatch):  # noqa: F811
    from alterlife.domain.models import Decision
    from alterlife.prompts.service import record_prompt_decision

    # Quadro A + uma imagem do elenco: a caixa com as duas invertidas não pode seguir.
    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    ids = [ref.reference_id for cast in prompt.dependencies.cast for ref in cast.references][:1]
    view = client.put(f"/api/prompts/{prompt.id}/video-references",
                      json={"expected_revision": prompt.revision, "reference_ids": ids}).json()  # fmt: skip
    record_prompt_decision(db, prompt.id, view["revision"], Decision.APPROVED, "Coletex")
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    expected = {**VIDEO_E, "video_mode": "Elementos"}
    run = _queue(client, ext, piloto, video, "scene_video", expected, 7)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert len(task["references"]) == 2
    _prepare(ext, task, expected, 7)
    answer = _vou_enviar(ext, task, expected, attached=_final(task, p0={"position": 1}, p1={"position": 0}))
    assert answer["abort"] and "ordem" in answer["message"]
    _item, last = _tentativa(client, piloto)
    assert not last["may_have_spent"]


def test_r1_troca_inicio_e_fim_bloqueia(settings, db, store, piloto):  # noqa: F811
    client, ext, _prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto, frames=True)
    assert [r["slot"] for r in task["references"]] == ["inicio", "fim"]
    answer = _vou_enviar(
        ext, task, expected, attached=_final(task, p0={"slot": "fim"}, p1={"slot": "inicio"})
    )
    assert answer["abort"] and "função" in answer["message"]


def test_r1_id_ilegivel_ou_leitura_ausente_bloqueia(settings, db, store, piloto):  # noqa: F811
    client, ext, _prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    answer = _vou_enviar(ext, task, expected, attached=_final(task, p0={"file_id": None}))
    assert answer["abort"] and "(vazio)" in answer["message"]


def test_r1_sem_a_leitura_final_nao_autoriza(settings, db, store, piloto):  # noqa: F811
    client, ext, _prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    answer = ext.post(f"pacotes/tentativas/{task['attempt_id']}/eventos", {
        "state": "sending", "flow_project": FLOW_PROJECT, "baseline": ["antigo"], "cost_credits": 7,
        "settings_seen": expected, "agent_on": False}).json()  # fmt: skip
    assert answer["abort"] and "faltou a leitura final dos anexos" in answer["message"]


# ------------------------------------------------------------------ R2: pacote e quadros fixados na autorização


def _sem_envio_e_pacote_preservado(client, project, video, answer, motivo, code=None):
    assert answer["abort"] and motivo in answer["message"] and "Nada foi enviado" in answer["message"], answer
    assert answer.get("code") == code, answer
    item, last = _tentativa(client, project)
    assert last["state"] == "abandoned" and not last["may_have_spent"] and item["state"] == "blocked"
    listed = next(
        e for e in client.get(f"/api/projects/{project}/flow/exports").json() if e["id"] == video["id"]
    )
    assert listed["items"][0]["pinned_frames"] == video["items"][0]["pinned_frames"]  # o histórico não muda
    assert listed["items"][0]["text"] == video["items"][0]["text"]


def test_r2_quadro_rejeitado_depois_do_preparo_bloqueia(settings, db, store, piloto):  # noqa: F811
    client, ext, _prompt, video, task, expected, first = _pronto(settings, db, store, piloto)
    current = next(
        r for r in client.get(f"/api/projects/{piloto}/flow/results").json() if r["id"] == first["id"]
    )
    rejected = client.post(f"/api/flow-results/{first['id']}/decision", json={
        "expected_revision": current["revision"], "decision": "rejected", "note": "revisto enquanto a fila esperava"})  # fmt: skip
    assert rejected.status_code == 200, rejected.text
    _sem_envio_e_pacote_preservado(  # F2-24: a trava própria do quadro anexado, com quem rejeitou
        client, piloto, video, _vou_enviar(ext, task, expected), "foi rejeitado por", "start_frame_not_approved"
    )


def test_r2_outro_quadro_aprovado_depois_do_preparo_bloqueia(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt, video, task, expected, _a = _pronto(settings, db, store, piloto)
    aprovar_quadro(client, piloto, prompt.block_id, color=(10, 200, 10))  # aprovado à mão, sem fila
    _sem_envio_e_pacote_preservado(
        client, piloto, video, _vou_enviar(ext, task, expected), "foi substituído por outro quadro",
        "start_frame_not_approved",
    )


def test_r2_quadro_final_trocado_em_frames_bloqueia(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt, video, task, expected, _a = _pronto(settings, db, store, piloto, frames=True)
    aprovar_quadro(client, piloto, prompt.block_id, "fim", color=(250, 10, 10))
    _sem_envio_e_pacote_preservado(
        client, piloto, video, _vou_enviar(ext, task, expected), "Quadro B (final)", "start_frame_not_approved"
    )


def test_r2_roteiro_alterado_durante_a_espera_bloqueia(settings, db, store, piloto):  # noqa: F811
    client, ext, prompt, video, task, expected, _a = _pronto(settings, db, store, piloto)
    current = client.get(f"/api/prompts/{prompt.id}").json()
    update_prompt(db, prompt.id, current["revision"], PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    _sem_envio_e_pacote_preservado(client, piloto, video, _vou_enviar(ext, task, expected), "prompt mudou")


# ------------------------------------------------------------------ R1-G: incerteza depois do Enter preservada


def test_enter_incerto_nao_vira_nada_enviado_e_a_retomada_sabe(settings, db, store, piloto):  # noqa: F811
    """Revisão Codex de 2954e8c: depois do Enter, os anexos mudaram e o clique não foi feito. A tentativa continua
    “enviando”, com o efeito incerto registrado; “não aceito / nada enviado” é recusado; a retomada (procurar de novo)
    recebe a marca e o fim sem resultado fica INCERTO, com possível gasto."""
    client, ext, _prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    assert _vou_enviar(ext, task, expected)["ok"]
    marked = _event(
        ext, task, "enter_uncertain", message="os anexos mudaram depois do Enter (imagem 1 trocada)"
    )
    assert marked["ok"] and marked["state"] == "sending" and "efeito é incerto" in marked["message"]
    refused = _event(ext, task, "not_accepted", message="a caixa ainda tem o pedido")
    assert refused["abort"] and "não dá para afirmar que nada foi enviado" in refused["message"]
    _item, last = _tentativa(client, piloto)
    assert last["state"] == "sending" and last["may_have_spent"] and last["stage"] == "enter_incerto"
    # Retomada: a extensão (de novo, ou outra) recebe a tentativa para procurar, com a marca do Enter incerto.
    again = ext.post("pacotes/proxima").json()
    assert again["action"] == "verify" and again["task"]["uncertain_after_enter"] is True
    assert again["task"]["accepted"] is False
    # Nada apareceu: fica incerto (pode ter gastado), nunca “nada enviado”.
    final = _event(ext, task, "uncertain", message="Nenhum bloco novo no tempo de espera.")
    assert final["state"] == "uncertain"
    _item, last = _tentativa(client, piloto)
    assert last["state"] == "uncertain" and last["may_have_spent"]


def test_sem_enter_incerto_a_retomada_segue_como_antes(settings, db, store, piloto):  # noqa: F811
    client, ext, _prompt, _video, task, expected, _a = _pronto(settings, db, store, piloto)
    assert _vou_enviar(ext, task, expected)["ok"]
    again = ext.post("pacotes/proxima").json()
    assert again["action"] == "verify" and again["task"]["uncertain_after_enter"] is False
    assert _event(ext, task, "not_accepted", message="a caixa ainda tem o pedido e a grade não mudou")["ok"]
