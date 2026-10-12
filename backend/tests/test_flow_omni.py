"""F2-37: somente dados temporários, FFmpeg local e ponte simulada; zero geração real."""
import json
import os
import sqlite3
from pathlib import Path

import cv2
import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.swaps import FlowSwapEvent, SwapConfig
from alterlife.influencer import flow_omni, swaps
from alterlife.media.probe import probe_media
from alterlife.production import asset_queue, bridge
from alterlife.storage.database import Database, available_migrations
from alterlife.storage.media import sha256_file
from influencer_apoio import FFMPEG, make_clip
from test_trocar_pessoa import context  # noqa: F401

EXT = "chrome-extension://" + "a" * 32
pytestmark = pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")


S = 1_000_000


@pytest.mark.parametrize(("total", "low", "windows"), [
    (18 * S, 7 * S, [(8 * S, 10 * S)]),  # 18 s: emenda de 8 a 10 s (o último trecho fica com até 10 s)
    (21_240_000, 7 * S, [(7 * S, 10 * S), (14 * S, 17_240_000)]),  # antes: 10 + 10 + 1,24 s
    (26_250_000, 7 * S, [(7 * S, 10 * S), (16_250_000, 20 * S)]),
    (30 * S, 7 * S, [(10 * S, 10 * S), (20 * S, 20 * S)]),  # 30 s: só 10 + 10 + 10 cabe em 3 trechos
    (10_500_000, 4 * S, [(4 * S, 6_500_000)]),  # 7 + 4 > 10,5: os trechos descem ao mínimo de 4 s
    (10_000_001, 4 * S, [(4 * S, 6_000_001)]),  # antes: 10 s + 1 µs
])
def test_seam_windows_keep_every_segment_between_4_and_10_s(total, low, windows):
    assert flow_omni.seam_windows(total) == (low, windows)
    assert flow_omni.segment_count(0, total) == len(windows) + 1


def test_segment_below_flow_minimum_is_refused():
    with pytest.raises(InvalidOperation) as exc:
        flow_omni.segment_count(0, 3_900_000)
    assert exc.value.code == "swap_duration"


def _window(lo, hi, faces=None, earlier=()):
    """Pontos de uma janela: ``faces`` = nitidez do rosto no quadro da emenda; ``earlier`` = emendas com rosto nítido só
    mais cedo nos 2 s antes (a continuidade acha, mas não no ponto)."""
    faces = faces or {}
    return [{"time_us": t, "face_visible": t in faces, "sharpness": faces.get(t, 0.0),
             "continuity_face": faces.get(t, 0.0) >= 25 or t in earlier} for t in flow_omni.window_times(lo, hi)]


def test_seam_goes_where_the_face_is_frontal_and_sharp():
    # 12/10: 18 s, o corte fixo em 10 s caiu com o dançarino de costas. Rosto de frente nítido em 8,6 s; borrado em 9,4 s.
    low, windows = flow_omni.seam_windows(18 * S)
    measured = [_window(*windows[0], {8_600_000: 80.0, 9_400_000: 12.0})]
    assert [s["time_us"] for s in flow_omni.choose_seams(18 * S, measured, low)] == [8_600_000]


def test_seams_are_chosen_together_not_one_by_one():
    # 21,24 s: o rosto mais nítido da 1ª janela (7,0 s) deixaria a 2ª emenda sem rosto (17,2 − 7,0 = 10,2 s > 10 s).
    low, windows = flow_omni.seam_windows(21_240_000)
    measured = [_window(*windows[0], {7_000_000: 200.0, 7_400_000: 50.0}), _window(*windows[1], {17_200_000: 60.0})]
    assert [s["time_us"] for s in flow_omni.choose_seams(21_240_000, measured, low)] == [7_400_000, 17_200_000]
    # Sem rosto em lugar nenhum: as emendas mais tardias que ainda deixam o último trecho com 4 s.
    blind = [_window(*w) for w in windows]
    assert [s["time_us"] for s in flow_omni.choose_seams(21_240_000, blind, low)] == [10 * S, 17_240_000]


def test_seam_prefers_a_face_the_continuity_will_find_then_the_face_at_the_seam():
    low, windows = flow_omni.seam_windows(18 * S)
    # Rosto borrado no ponto 9,6 s não serve; em 9,0 s a continuidade acha rosto nítido 1 s antes: fica 9,0 (não 10,0).
    only_earlier = [_window(*windows[0], {9_600_000: 12.0}, earlier={9_000_000})]
    assert [s["time_us"] for s in flow_omni.choose_seams(18 * S, only_earlier, low)] == [9_000_000]
    # Com rosto nítido no próprio quadro da emenda (8,8 s), ele vence.
    at_seam = [_window(*windows[0], {9_600_000: 12.0, 8_800_000: 40.0}, earlier={9_000_000})]
    assert [s["time_us"] for s in flow_omni.choose_seams(18 * S, at_seam, low)] == [8_800_000]


def test_continuity_rejects_hidden_or_blurred_faces_and_ranks_face_not_background():
    candidates = [
        {"time_us": 9_900_000, "face_visible": False, "sharpness": 5000},
        {"time_us": 9_800_000, "face_visible": True, "sharpness": 10},
        {"time_us": 9_200_000, "face_visible": True, "sharpness": 100},
        {"time_us": 9_400_000, "face_visible": True, "sharpness": 100},
    ]
    assert flow_omni.choose_frame(candidates) == candidates[3]
    with pytest.raises(InvalidOperation) as exc:
        flow_omni.choose_frame(candidates[:2])
    assert exc.value.code == "swap_continuity"
    # 12/10 (escadaria): sem rosto de frente nítido, usa o quadro inteiro mais nítido e marca a emenda para conferir.
    sem_rosto = [{**c, "frame_sharpness": float(n)} for n, c in enumerate(candidates[:2], start=1)]
    escolhido = flow_omni.choose_frame(sem_rosto)
    assert escolhido["time_us"] == 9_800_000 and escolhido["sem_rosto"] is True


@pytest.mark.parametrize("durations", [(4.0,), (4.0, 4.0), (4.0, 4.0, 4.08)])
def test_crossfade_preserves_frames_outside_six_frame_seams_and_total_duration(settings, tmp_path, durations):
    inputs, boundaries, expected = [], [], []
    for i, duration in enumerate(durations):
        path = tmp_path / f"segment-{i}.mp4"
        white = i % 2
        flow_omni._ffmpeg(settings, [
            "-f", "lavfi", "-i", f"color=c={'white' if white else 'black'}:s=64x64:r=25:d={duration}",
            "-an", "-c:v", "libx264", "-crf", "0", "-pix_fmt", "yuv420p", str(path),
        ])
        inputs.extend(("-i", str(path)))
        if i:
            boundaries.append(len(expected))
        expected.extend([255 if white else 0] * round(duration * 25))
    target = tmp_path / "joined.mp4"
    flow_omni._ffmpeg(settings, [
        *inputs, "-filter_complex", flow_omni.seam_filter(list(durations)), "-map", "[v]",
        "-an", "-c:v", "libx264", "-crf", "0", "-pix_fmt", "yuv420p", str(target),
    ])
    capture, actual = cv2.VideoCapture(str(target)), []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            actual.append(int(frame[32, 32, 0]))
    finally:
        capture.release()
    assert len(actual) == len(expected)
    assert probe_media(target, settings).duration_us == round(sum(durations) * 1e6)
    transition = {j for seam in boundaries for j in range(seam - 3, seam + 3)}
    assert all(value == expected[i] for i, value in enumerate(actual) if i not in transition)
    for seam in boundaries:
        window = actual[seam - 3:seam + 3]
        assert sum(0 < value < 255 for value in window) == 5
        assert window == sorted(window, reverse=expected[seam] == 0)


def pair(db):
    code = bridge.create_pairing_code(db).code
    result = bridge.pair(db, code=code, origin=EXT, label="F2-37 simulado")
    link = bridge.authenticate(db, authorization="Bearer " + result.token, origin=EXT)
    return link, {"origin": EXT, "authorization": "Bearer " + result.token}


def prepare(db, store, settings, context, credits=20):  # noqa: F811 - fixture compartilhada
    project, _, _, _, intent = context
    swaps.configure(db, project, SwapConfig(flow_ceiling_credits=credits), "Pessoa de teste")
    data = intent("flow_omni")
    proposal = swaps.propose(db, store, settings, project, data, "Agente de teste", "agent")
    return data, proposal


def grant(task, cost=20):
    files = [task["source"], *task["references"]]
    return FlowSwapEvent(state="sending", flow_project="11111111-2222-3333-4444-555555555555",
        baseline=["https://flow-content.google/video/old"],
        settings={"model": "Omni 1.1 Flash", "resolution": "720p", "duration_s": task["duration_s"], "count": 1, "cost_credits": cost},
        attached=[{"position": i, "kind": "video" if i == 0 else "image", "loaded": True, "file_id": f"id-{i}", "sha256": ref["sha256"]} for i, ref in enumerate(files)])


@pytest.mark.parametrize(("lida", "aceita"), [(None, True), ("arredondada", True), ("1 s a mais", False)])
def test_duracao_arredondada_do_flow_confere_com_o_pacote(db, store, settings, context, lida, aceita):  # noqa: F811
    # 12/10: o Flow mostra “7s” para o vídeo de 7,041667 s e o Estúdio recusava “Configurações do Flow não conferem”.
    data, _ = prepare(db, store, settings, context)
    swaps.send(db, store, settings, data.id, "Pessoa", "human", "20")
    link, _ = pair(db)
    task = flow_omni.next_action(db, store, link)["task"]
    event = grant(task)
    exata = task["duration_s"]
    event.settings["duration_s"] = exata if lida is None else round(exata) if lida == "arredondada" else exata + 1
    if aceita:
        flow_omni.record_event(db, store, settings, link, task["id"], event)
    else:
        with pytest.raises(InvalidOperation, match="Configurações do Flow não conferem"):
            flow_omni.record_event(db, store, settings, link, task["id"], event)


def test_agent_ceiling_idempotency_and_quote_does_not_become_usd(db, store, settings, context):  # noqa: F811
    data, proposal = prepare(db, store, settings, context)
    assert proposal["estimate_credits"] == 20 and proposal["estimate_cents"] == 0
    assert proposal["intent"]["duration"] == "source" and proposal["intent"]["resolution"] == "720p"
    assert swaps.propose(db, store, settings, proposal["project_id"], data, "Agente", "agent")["id"] == data.id
    for kind, amount, code in [("agent", "20", "swap_human_only"), ("human", "0.20", "swap_confirmation")]:
        with pytest.raises(InvalidOperation) as exc:
            swaps.send(db, store, settings, data.id, "Autor", kind, amount)
        assert exc.value.code == code
    sent = swaps.send(db, store, settings, data.id, "Pessoa", "human", "20")
    assert sent["reserved_credits"] == 20 and sent["reserved_cents"] == 0
    second = context[-1]("flow_omni")
    swaps.propose(db, store, settings, proposal["project_id"], second, "Agente", "agent")
    with pytest.raises(InvalidOperation) as exc:
        swaps.send(db, store, settings, second.id, "Pessoa", "human", "20")
    assert exc.value.code == "swap_ceiling"
    link, _ = pair(db)
    task = flow_omni.next_action(db, store, link)["task"]
    other_link, _ = pair(db)
    assert flow_omni.next_action(db, store, other_link)["action"] == "wait"
    assert asset_queue.next_action(db, store, link).action == "wait"
    with pytest.raises(InvalidOperation) as exc:
        flow_omni.record_event(db, store, settings, link, task["id"], grant(task, 21))
    assert exc.value.code == "swap_ceiling"
    flow_omni.record_event(db, store, settings, link, task["id"], grant(task))
    assert flow_omni.next_action(db, store, link)["action"] == "verify"
    with pytest.raises(InvalidOperation) as exc:
        flow_omni.record_event(db, store, settings, link, task["id"], grant(task))
    assert exc.value.code == "swap_idempotency"
    assert swaps.get(db, data.id)["segments"][0]["cost_credits"] == 20


def test_policy_refusal_is_terminal_never_approves_or_frees_spend(db, store, settings, context):  # noqa: F811
    data, _ = prepare(db, store, settings, context)
    swaps.send(db, store, settings, data.id, "Pessoa", "human", "20")
    link, _ = pair(db)
    task = flow_omni.next_action(db, store, link)["task"]
    flow_omni.record_event(db, store, settings, link, task["id"], grant(task))
    flow_omni.record_event(db, store, settings, link, task["id"], FlowSwapEvent(state="refused"))
    result = swaps.get(db, data.id)
    assert result["state"] == "failed" and result["segments"][0]["state"] == "refused"
    assert result["review"] == "candidate" and result["reserved_credits"] == 20 and result["video_url"] is None
    assert flow_omni.next_action(db, store, link)["action"] == "wait"
    assert swaps.send(db, store, settings, data.id, "Pessoa", "human", "20")["state"] == "failed"


def test_failure_before_send_keeps_step_frees_reserve_and_retries_with_one_click(db, store, settings, context):  # noqa: F811
    """T44: o erro da extensão antes do clique chega à tela com o passo; a reserva volta; “Tentar de novo” reusa o pedido
    só por pessoa e com o mesmo valor; depois do clique de envio não há nova tentativa."""
    data, _ = prepare(db, store, settings, context)
    swaps.send(db, store, settings, data.id, "Pessoa", "human", "20")
    link, _ = pair(db)
    task = flow_omni.next_action(db, store, link)["task"]
    assert task["source"]["name"] == f"source-{task['source']['sha256'][:12]}.mp4"
    step = "Passo 2 de 5 (subir o vídeo-fonte): a mídia ainda estava subindo no Flow."
    flow_omni.record_event(db, store, settings, link, task["id"], FlowSwapEvent(state="error", message=step))
    failed = swaps.get(db, data.id)
    assert failed["state"] == "failed" and failed["retryable"] and failed["reserved_credits"] == 0
    assert step in failed["error"] and "nenhum crédito gasto" in failed["error"]
    for kind, amount, code in [("agent", "20", "swap_human_only"), ("human", "19", "swap_confirmation")]:
        with pytest.raises(InvalidOperation) as exc:
            swaps.retry(db, store, data.id, "Autor", kind, amount)
        assert exc.value.code == code
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    again = client.post(f"/api/influencer-swaps/{data.id}/retry", json={"amount": "20"}).json()
    assert again["state"] == "sent" and again["reserved_credits"] == 20 and again["error"] is None and not again["retryable"]
    other, _ = pair(db)
    retried = flow_omni.next_action(db, store, other)["task"]
    assert retried["id"] == task["id"] and retried["source"] == task["source"]
    flow_omni.record_event(db, store, settings, other, task["id"], grant(retried))
    shown = "o Flow mostrou falha no resultado: “Falha na geração”; nenhum retry."
    flow_omni.record_event(db, store, settings, other, task["id"], FlowSwapEvent(state="failed", message=shown))
    spent = swaps.get(db, data.id)
    assert spent["state"] == "failed" and not spent["retryable"] and spent["reserved_credits"] == 20
    assert shown in spent["error"]  # T44 correção 1: o mesmo texto do Monitor da extensão
    with pytest.raises(InvalidOperation) as exc:
        swaps.retry(db, store, data.id, "Pessoa", "human", "20")
    assert exc.value.code == "swap_state"


def test_one_click_human_value_and_ceiling_only_for_this_request(db, store, settings, context):  # noqa: F811
    """T43: o “Confirmar e enviar” do Novo vídeo. Teto do projeto 0 (o padrão): o valor confirmado vira teto só deste
    pedido; agente nunca confirma; valor diferente do calculado não envia; o teto do projeto não muda."""
    project, _, motion, _, intent = context
    quote = swaps.quote(db, store, settings, project, motion.id, "flow_omni", 5, "480p")
    assert quote | {"duration_s": round(quote["duration_s"])} == {
        "engine": "flow_omni", "model": "Omni 1.1 Flash", "estimate_cents": 0, "estimate_credits": 20, "duration_s": 6,
        "resolution": "720p", "segments": 1, "seams": [], "project_covers": False,
    }
    data = intent("flow_omni")
    proposal = swaps.propose(db, store, settings, project, data, "Agente", "agent")
    assert proposal["estimate_credits"] == quote["estimate_credits"]  # o número mostrado é o que o pedido grava
    for kind, amount, ceiling, code in [
        ("agent", "20", True, "swap_human_only"),
        ("human", "19", True, "swap_confirmation"),
        ("human", "20", False, "swap_ceiling"),
    ]:
        with pytest.raises(InvalidOperation) as exc:
            swaps.send(db, store, settings, data.id, "Autor", kind, amount, request_ceiling=ceiling)
        assert exc.value.code == code
        assert swaps.get(db, data.id)["state"] == "awaiting_confirmation"
    sent = swaps.send(db, store, settings, data.id, "Coletex", "human", "20", request_ceiling=True)
    assert (sent["state"], sent["confirmed_by"], sent["request_ceiling"], sent["reserved_credits"]) == ("sent", "Coletex", 20, 20)
    assert sent["job_id"] and sent["flow_stage"] == "queued"
    with db.read() as conn:
        details = json.loads(conn.execute(
            "SELECT details_json FROM history WHERE event_kind='influencer_swap_sent' AND subject_id=?", (data.id,)
        ).fetchone()[0])  # fmt: skip
    assert details | {"reserved_cents": 0} == {"reserved_cents": 0, "actor_kind": "human", "confirmed_amount": "20", "request_ceiling": 20}
    view = swaps.overview(db, project)
    assert view["config"]["flow_ceiling_credits"] == 0 and view["reserved_credits"] == 0
    # Salvar o orçamento do projeto continua livre: o teto só deste pedido não conta contra o do projeto.
    swaps.configure(db, project, SwapConfig(flow_ceiling_credits=0, ceiling_cents=5), "Coletex")
    # Teto do projeto que cobre: o mesmo clique não cria teto próprio; a reserva conta no projeto.
    swaps.configure(db, project, SwapConfig(flow_ceiling_credits=20), "Coletex")
    second = intent("flow_omni")
    assert swaps.quote(db, store, settings, project, motion.id, "flow_omni", 5, "480p")["project_covers"] is True
    swaps.propose(db, store, settings, project, second, "Coletex", "human")
    covered = swaps.send(db, store, settings, second.id, "Coletex", "human", "20", request_ceiling=True)
    assert covered["request_ceiling"] is None and swaps.overview(db, project)["reserved_credits"] == 20
    with pytest.raises(InvalidOperation) as exc:
        swaps.configure(db, project, SwapConfig(flow_ceiling_credits=19), "Coletex")
    assert exc.value.code == "swap_ceiling"


def test_flow_stage_follows_the_extension(db, store, settings, context):  # noqa: F811
    data, _ = prepare(db, store, settings, context)
    assert swaps.get(db, data.id)["flow_stage"] is None
    assert swaps.send(db, store, settings, data.id, "Pessoa", "human", "20")["flow_stage"] == "queued"
    link, _ = pair(db)
    task = flow_omni.next_action(db, store, link)["task"]
    assert swaps.get(db, data.id)["flow_stage"] == "sending"
    flow_omni.record_event(db, store, settings, link, task["id"], grant(task))
    assert swaps.get(db, data.id)["flow_stage"] == "generating"


def test_rest_quote_and_agent_cannot_use_one_click(db, store, settings, context):  # noqa: F811
    project, _, motion, _, intent = context
    data = intent("flow_omni")
    swaps.propose(db, store, settings, project, data, "Agente", "agent")
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    url = f"/api/projects/{project}/influencer-swaps/quote"
    quote = client.get(url, params={"motion_id": motion.id, "engine": "flow_omni"})
    assert quote.status_code == 200 and quote.json()["estimate_credits"] == 20
    genjutsu = client.get(url, params={"motion_id": motion.id, "engine": "genjutsu", "duration": 10, "resolution": "720p"})
    assert genjutsu.json()["estimate_cents"] == 681 and genjutsu.json()["model"] == "Genjutsu"
    assert client.get(url, params={"motion_id": motion.id, "engine": "genjutsu", "duration": 7}).status_code == 422
    body = {"amount": "20", "request_ceiling": True}
    response = client.post(f"/api/influencer-swaps/{data.id}/send", json=body, headers={"X-Alterlife-Agente": "MCP"})
    assert response.status_code == 403
    assert swaps.get(db, data.id)["state"] == "awaiting_confirmation"
    sent = client.post(f"/api/influencer-swaps/{data.id}/send", json=body).json()
    assert sent["state"] == "sent" and sent["request_ceiling"] == 20


@pytest.mark.parametrize(("value", "message"), [
    (None, "Confira se a pessoa do vídeo é anônima (não é figura pública): o Flow Omni recusa figura pública."),
    (0, "Figura pública no vídeo: o Flow Omni recusa trocar a pessoa."),
])
def test_flow_omni_refuses_motion_without_anonymous_person_check(db, store, settings, context, value, message):  # noqa: F811
    # T60: o Flow recusou duas vezes o vídeo do estádio (jogador real) por “pessoas famosas”, com prompt neutro.
    project, _, motion, _, intent = context
    swaps.configure(db, project, SwapConfig(flow_ceiling_credits=20), "Pessoa")
    with db.transaction() as conn:
        conn.execute("UPDATE influencer_motions SET check_anonymous_person=? WHERE id=?", (value, motion.id))
    with pytest.raises(InvalidOperation) as exc:
        swaps.propose(db, store, settings, project, intent("flow_omni"), "Pessoa", "human")
    assert (exc.value.code, exc.value.message) == ("swap_public_figure", message)
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM influencer_swaps").fetchone()[0] == 0
    assert swaps.propose(db, store, settings, project, intent("simulado"), "Pessoa", "human")["state"] == "awaiting_confirmation"


def test_check_cleared_after_proposal_stops_before_the_send_click(db, store, settings, context):  # noqa: F811
    """Conferência desfeita depois de propor: a extensão não chega ao clique de envio; nenhum crédito gasto."""
    data, _ = prepare(db, store, settings, context)
    swaps.send(db, store, settings, data.id, "Pessoa", "human", "20")
    link, _ = pair(db)
    task = flow_omni.next_action(db, store, link)["task"]
    with db.transaction() as conn:
        conn.execute("UPDATE influencer_motions SET check_anonymous_person=0 WHERE id=?", (context[2].id,))
    with pytest.raises(InvalidOperation) as exc:
        flow_omni.record_event(db, store, settings, link, task["id"], grant(task))
    assert exc.value.code == "swap_public_figure"
    assert swaps.get(db, data.id)["segments"][0]["cost_credits"] is None


def test_rest_receipt_candidate_and_duplicate_delivery(db, store, settings, context, tmp_path):  # noqa: F811
    data, _ = prepare(db, store, settings, context)
    client = TestClient(create_app(settings), base_url="http://127.0.0.1")
    assert client.post(f"/api/influencer-swaps/{data.id}/send", json={"amount": "20"}).status_code == 200
    _, headers = pair(db)
    assert client.post("/api/ponte/trocas/proxima", headers={"origin": EXT}).status_code == 401
    task = client.post("/api/ponte/trocas/proxima", headers=headers).json()["task"]
    assert client.post(task["source"]["url"], headers=headers).content[4:8] == b"ftyp"
    body = grant(task)
    assert client.post(f"/api/ponte/trocas/segmentos/{task['id']}/eventos", headers=headers, json=body.model_dump()).status_code == 200
    path = make_clip(tmp_path / "download.mp4", 6, size="720x1280", audio=False)  # T51: 720p vertical real do Omni
    receipt = {"path": str(path), "key": "https://flow-content.google/video/new", "history_text": task["text"], "history_ref_ids": [a["file_id"] for a in body.attached]}
    url = f"/api/ponte/trocas/segmentos/{task['id']}/arquivo-baixado"
    assert client.post(url, headers=headers, json=receipt).json() == {"ok": True, "created": True}
    assert client.post(url, headers=headers, json=receipt).json() == {"ok": True, "created": False}
    result = swaps.get(db, data.id)
    assert result["state"] == "ready" and result["review"] == "candidate" and result["seams_us"] == []
    assert abs(probe_media(swaps.result_file(db, store, data.id, "video"), settings).duration_us - 6_000_000) < 100_000


def test_large_local_package_exact_prompt_and_remainder(settings, tmp_path):
    from test_biblioteca import png
    clip = make_clip(tmp_path / "source.mp4", 21.24, size="720x1280", pattern="color")  # liso: nenhum rosto
    image = tmp_path / "approved.png"
    image.write_bytes(png(9, 16, (10, 20, 30)))
    person = {"replace": "the dancing man", "images": [{"path": str(image), "sha256": sha256_file(image)[0]}],
              "fields": {"body": "Ombros estreitos e braços finos."}, "appearance": "Colete sem mangas, sem estampas."}
    snapshot = {"source": str(clip), "sha256": sha256_file(clip)[0], "people": [person], "start_us": 0, "end_us": 21_240_000}
    folder = tmp_path / "package"
    parts = flow_omni.prepare_package(settings, folder, snapshot)
    # T60: sem rosto no vídeo sintético, emendas o mais tarde possível com o último trecho no mínimo de 4 s (antes: 1,24 s).
    assert [p["duration_us"] for p in parts] == [10_000_000, 7_240_000, 4_000_000]
    durations = [probe_media(folder / f"segment-{i+1:03d}" / "source.mp4", settings).duration_us for i in range(3)]
    assert durations == [10_000_000, 7_240_000, 4_000_000]
    assert [p["seam"] and (p["seam"]["time_us"], p["seam"]["sem_rosto"]) for p in parts] == [None, (10_000_000, True), (17_240_000, True)]
    text = (folder / "prompt.txt").read_text(encoding="utf-8")
    assert person["fields"]["body"] in text and person["appearance"] in text
    assert ".." not in text and "sleeve stripes" not in text and "exaggerated shoulders" not in text
    assert "identity" not in text and text.endswith("Keep everything else the same.")  # T47: sem frase de identidade (política do Flow)
    manifest = json.loads((folder / "package.json").read_text(encoding="utf-8"))
    assert (manifest["seams_us"], manifest["min_segment_us"]) == ([10_000_000, 17_240_000], 7_000_000)


def test_migration_43_44_preserves_config_and_requests(settings, tmp_path):
    from types import SimpleNamespace

    from alterlife.storage.media import MediaStore
    from influencer_apoio import approved_influencer
    database = Database(tmp_path / "old.db", available_migrations()[:43])
    database.migrate(tmp_path / "backups")
    store = MediaStore(tmp_path / "projects")
    # Sem serviços atuais de criação sobre schema histórico: a fixture semeia um projeto v43. Movimento e post também
    # entram por SQL com as colunas da v43 (T60: o serviço de movimentos já grava colunas posteriores, como a 0061).
    project_id = "11111111-1111-4111-8111-111111111111"
    with database.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id,name,language,aspect_ratio,revision,storyboard_revision,"
            "transcript_revision,created_at,updated_at) VALUES (?,?,'pt-BR','9:16',1,0,0,'t','t')",
            (project_id, "Projeto v43 preservado"),
        )
    project, entity, _ = approved_influencer(database, store, project_id=project_id)
    motion, post = SimpleNamespace(id="motion-v43"), SimpleNamespace(id="post-v43")
    with database.transaction() as conn:
        conn.execute(
            "INSERT INTO influencer_motions (id,project_id,title,kind,original_relative_path,original_name,original_sha256,"
            "original_bytes,duration_us,width,height,fps,has_audio,origin,performer,rights,rights_note,keep_audio,"
            "trim_start_us,trim_end_us,check_full_body,check_single_person,check_no_cuts,notes,derived_json,revision,"
            "created_at,updated_at) VALUES (?,?,'Teste','danca','influencer/movimentos/m/original.mp4','test.mp4',?,100,"
            "6000000,144,256,'25',1,'teste','Adulto sintético','own','',0,0,6000000,1,NULL,NULL,'','{}',2,'t','t')",
            (motion.id, project, "a" * 64),
        )
        for revision in (1, 2):
            conn.execute("INSERT INTO influencer_motion_revisions VALUES (?,?,?,'[]','{}','Pessoa',NULL,'t')",
                         (motion.id, revision, "create" if revision == 1 else "update"))  # fmt: skip
        conn.execute(
            "INSERT INTO influencer_posts (id,project_id,entity_id,profile_revision,title,route,motion_id,motion_revision,"
            "hook,caption,ai_label,status,revision,created_at,updated_at) "
            "VALUES (?,?,?,1,'Teste','guided_motion',?,2,'Teste','','IA','draft',1,'t','t')",
            (post.id, project, entity, motion.id),
        )
    with database.read() as conn:
        before_motion = dict(conn.execute("SELECT * FROM influencer_motions WHERE id=?", (motion.id,)).fetchone())
        before_revisions = [tuple(r) for r in conn.execute("SELECT * FROM influencer_motion_revisions WHERE motion_id=? ORDER BY revision", (motion.id,))]
    with database.transaction() as conn:
        conn.execute("INSERT INTO influencer_swap_config VALUES (?,?,?,?,?)", (project, 1000, "0.318", "0.681", 1))
        conn.execute("INSERT INTO influencer_swaps (id,project_id,post_id,intent_json,snapshot_json,engine,estimate_cents,state,author,author_kind,created_at,updated_at) VALUES (?,?,?,?,?,'genjutsu',159,'awaiting_confirmation','Pessoa','human','t','t')", ("old", project, post.id, '{}', '{}'))
    migrated = Database(database.path, available_migrations()[:44])
    report = migrated.migrate(tmp_path / "backups")
    assert (report.from_version, report.to_version) == (43, 44) and report.backup_path.is_file()
    with migrated.read() as conn:
        old = conn.execute("SELECT * FROM influencer_swaps WHERE id='old'").fetchone()
        assert old["estimate_cents"] == 159 and old["estimate_credits"] == 0
        config = conn.execute("SELECT * FROM influencer_swap_config WHERE project_id=?", (project,)).fetchone()
        assert config["price_confirmed"] == 1 and config["flow_chunk_credits"] == 20
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert dict(conn.execute("SELECT * FROM influencer_motions WHERE id=?", (motion.id,)).fetchone()) == before_motion
        assert [tuple(r) for r in conn.execute("SELECT * FROM influencer_motion_revisions WHERE motion_id=? ORDER BY revision", (motion.id,))] == before_revisions
        assert conn.execute("SELECT motion_id FROM influencer_posts WHERE id=?", (post.id,)).fetchone()[0] == motion.id
    with migrated.transaction() as conn:
        conn.execute("UPDATE influencer_motions SET rights='third_party' WHERE id=?", (motion.id,))
        conn.execute("UPDATE influencer_posts SET motion_revision=motion_revision+1 WHERE id=?", (post.id,))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE influencer_motions SET rights='invalid' WHERE id=?", (motion.id,))
        conn.execute("UPDATE influencer_motions SET rights='research_only' WHERE id=?", (motion.id,))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE influencer_posts SET motion_revision=motion_revision+1 WHERE id=?", (post.id,))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO influencer_posts (id,project_id,entity_id,profile_revision,title,route,motion_id,motion_revision,hook,caption,ai_label,created_at,updated_at) SELECT 'denied',project_id,entity_id,profile_revision,title,route,motion_id,motion_revision,hook,caption,ai_label,created_at,updated_at FROM influencer_posts WHERE id=?", (post.id,))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO influencer_swaps (id,project_id,post_id,intent_json,snapshot_json,engine,estimate_cents,state,author,author_kind,created_at,updated_at) VALUES (?,?,?,?,?,'simulado',0,'awaiting_confirmation','Pessoa','human','t','t')", ("denied", project, post.id, json.dumps({"motion_id": motion.id}), '{}'))


def test_migration_61_adds_check_and_applies_t61_list_only_to_fenaky_motions(tmp_path):
    database = Database(tmp_path / "v60.db", available_migrations()[:60])
    database.migrate(tmp_path / "backups")
    project = "11111111-1111-4111-8111-111111111111"
    origins = {"m-estadio": "Fenaky · 004-1", "m-anonima": "Fenaky · 001-0", "m-duvida": "Fenaky · 002-1",
               "m-outro": "https://exemplo.invalid/video — 004-1", "m-novo": "Fenaky · 999-9"}
    with database.transaction() as conn:
        conn.execute("INSERT INTO projects (id,name,language,aspect_ratio,revision,storyboard_revision,transcript_revision,"
                     "created_at,updated_at) VALUES (?,'v60','pt-BR','9:16',1,0,0,'t','t')", (project,))
        for motion_id, origin in origins.items():
            conn.execute(
                "INSERT INTO influencer_motions (id,project_id,title,kind,original_relative_path,original_sha256,original_bytes,"
                "duration_us,has_audio,origin,performer,rights,rights_note,keep_audio,trim_start_us,trim_end_us,notes,revision,"
                "created_at,updated_at) VALUES (?,?,'T','danca','o.mp4',?,1,18000000,0,?,'','licensed','x',0,0,18000000,'',3,'t','t')",
                (motion_id, project, "a" * 64, origin),
            )
    report = Database(database.path, available_migrations()[:61]).migrate(tmp_path / "backups")
    assert (report.from_version, report.to_version) == (60, 61)
    with database.read() as conn:
        rows = {r["id"]: (r["check_anonymous_person"], r["revision"]) for r in conn.execute("SELECT * FROM influencer_motions")}
        assert rows == {"m-estadio": (0, 3), "m-anonima": (1, 3), "m-duvida": (None, 3), "m-outro": (None, 3), "m-novo": (None, 3)}
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE influencer_motions SET check_anonymous_person=2 WHERE id='m-novo'")


@pytest.mark.skipif(not os.environ.get("F237_KIT"), reason="Kit real opcional; informar F237_KIT (somente corte/pacote)")
def test_real_jonny_kit_only_cut_and_package(settings, tmp_path):
    kit = Path(os.environ["F237_KIT"])
    source, image = kit / "1-video-danca-10s.mp4", kit / "2-jonny-ficha.png"
    text = (kit / "3-prompt.txt").read_text(encoding="utf-8")
    description = text.split("Match <IMAGE_REF_0> exactly: ", 1)[1].split("\n\n", 1)[0].rstrip(".")
    description = description.replace("navy track jacket with blue stripes on the sleeves", "navy track jacket with full-length long sleeves and blue stripes on the sleeves")
    snapshot = {"source": str(source), "sha256": sha256_file(source)[0], "start_us": 0, "end_us": probe_media(source, settings).duration_us,
                "people": [{"replace": "the dancing man", "fields": {}, "appearance": description, "images": [{"path": str(image), "sha256": sha256_file(image)[0]}]}]}
    package = flow_omni.prepare_package(settings, tmp_path / "kit-package", snapshot)
    assert package[0]["text"].endswith("Keep everything else the same.")
    assert "full-length long sleeves" in package[0]["text"] and "identity" not in package[0]["text"]
    assert sum(p["duration_us"] for p in package) == snapshot["end_us"]
    assert all(p["duration_us"] <= 10_000_000 for p in package)
    assert package[0]["references"][0]["sha256"] == sha256_file(image)[0]
