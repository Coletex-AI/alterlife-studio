"""Fila do Flow a partir das CENAS: quadro inicial (imagem) e vídeo em Frames, contra a extensão SIMULADA.

Cobre:
- o quadro inicial sai do prompt aprovado (o instante de “Começa:”, quem aparece, o enquadramento), sem cadastro novo,
  como pacote de imagem da cena;
- a fila de quadros: o resultado volta como resultado da cena (revisão na tela da cena); aprovado, não ocupa o lugar do
  resultado final da cena nem entra na montagem;
- a fila de vídeo em Frames: só com o quadro inicial APROVADO (vai como Início); 720p, x1, modelo e duração escolhidos
  ao criar, com o custo da tabela conferido com o rótulo do Flow; o MP4 é conferido pelo ffprobe (720p, duração e
  áudio registrado) e entra com o áudio original preservado na montagem.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.asset_queue import FlowSettings
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import ReferenceAttach
from alterlife.domain.models import Decision, ReviewState, SubjectType
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.library.service import attach_reference, record_library_decision, upload_reference_image
from alterlife.production.asset_queue import read_browser_download, video_contract
from alterlife.production.flow import approved_results
from alterlife.prompts.service import get_prompt, record_prompt_decision
from midia_sintetica import _run, needs_ffmpeg
from quadro_aprovado import identidade_ok
from test_biblioteca import png
from test_fila_flow import BASE, FLOW_PROJECT, FakeExtension
from test_prompts import _apoio_onde_falta, _criar, _entidade, piloto  # noqa: F401 - fixture

ACTION = (
    "Onde: Sala da casa, papel de parede florido.\n"
    "O que acontece: O 6 verde abre a porta e sorri.\n"
    "Começa: O 6 verde, de pé, segura a maçaneta da porta azul.\n"
    "Termina: O 6 verde sorri para a câmera.\n"
    "Atuação:\n"
    "• 6 verde [Antes da transformação]: o que se vê: Segura a maçaneta; Sorri · emoção a transmitir: Alegria.\n"
    "Objetos: Porta azul."
)
IMAGE = {"mode": "Imagem", "aspect": "9:16", "count": 1, "model": "Nano Banana Pro"}
VIDEO = {"mode": "Vídeo", "video_mode": "Frames", "aspect": "9:16", "count": 1, "model": "Omni 1.1 Flash",
         "resolution": "720p", "duration_s": 4}  # fmt: skip


def _cena(settings, db, store, piloto):  # noqa: F811
    six = _entidade(db, store, piloto, "6 verde")
    asset = upload_reference_image(db, store, piloto, png(72, 128, (30, 160, 30))).asset
    ref = attach_reference(db, store, six.id, ReferenceAttach(asset_id=asset.id, caption="6 verde frente"))
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
    )
    _apoio_onde_falta(db, piloto)
    prompt = _criar(db, store, piloto, 1, fields=PromptFieldsPatch(
        camera="Plano médio, câmera parada na altura dos olhos.", style="Animação 3D.", action=ACTION))  # fmt: skip
    outcome = record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, "Coletex")
    assert outcome.review.state == ReviewState.APPROVED
    client = TestClient(create_app(settings), base_url=BASE)
    code = client.post("/api/flow-ponte/codigo").json()["code"]
    ext = FakeExtension(client)
    assert ext.pair(code).status_code == 201
    ext.beat()
    return client, ext, get_prompt(db, prompt.id)


def _export(client, project, **body):
    response = client.post(f"/api/projects/{project}/flow/exports", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def _queue(client, ext, project, export, source, expected, probe_cost):
    run = client.post(f"/api/projects/{project}/fila-pacote",
                      json={"export_id": export["id"], "item_codes": ["B01"], "source": source, "expected": expected})  # fmt: skip
    assert run.status_code == 201, run.text
    run = run.json()
    answer = ext.post("pacotes/proxima").json()
    assert answer["action"] == "probe"
    seen = {k: v for k, v in expected.items()}
    run = ext.post(f"pacotes/filas/{run['id']}/leitura",
                   {"settings_seen": seen, "agent_on": False, "cost_credits": probe_cost,
                    "cost_text": f"{probe_cost} créditos"}).json()  # fmt: skip
    return run


def _start(client, run):
    return client.post(f"/api/filas-pacote/{run['id']}/acao", json={
        "action": "start", "expected_revision": run["revision"], "confirm_spend": True, "flow_project": FLOW_PROJECT})  # fmt: skip


def _final(task):
    """Leitura final dos anexos da caixa, como a extensão manda no “vou enviar” (R1): a caixa como foi preparada."""
    return [{"index": r["index"], "sha256": r["sha256"], "file_id": _anexo(r), "position": r["index"],
             "slot": r.get("slot")} for r in task["references"]]  # fmt: skip


def _event(ext, task, state, **extra):
    if state == "sending" and "attached" not in extra:
        extra["attached"] = _final(task)
    return ext.post(f"pacotes/tentativas/{task['attempt_id']}/eventos", {"state": state, **extra}).json()


def _send(ext, task, seen, cost):
    """Da leitura ao envio aceito, com os anexos na ordem (e os espaços Início/Fim, no vídeo)."""
    _prepare(ext, task, seen, cost)
    sending = {
        "flow_project": ext.flow_project,
        "baseline": ["antigo"],
        "cost_credits": cost,
        "settings_seen": seen,
    }
    assert _event(ext, task, "sending", **sending)["ok"]
    assert _event(ext, task, "sent", message="aceito pelo Enter confiável")["ok"]


def _anexo(ref) -> str:
    """Id da mídia no anexo, como a extensão faz: a mídia conhecida preferida (reuso, sem subir cópia); sem mídia
    conhecida, um id simulado por conteúdo (no Flow, o mesmo id nunca é de duas imagens)."""
    known = ref.get("known_media") or []
    return known[0]["file_id"] if known else f"anexo-{ref['sha256'][:12]}"


def _prepare(ext, task, seen, cost):
    assert _event(ext, task, "checking")["ok"]
    assert _event(ext, task, "attaching", settings_seen=seen, agent_on=False, cost_credits=cost)["ok"]
    attached = []
    for ref in task["references"]:
        data = ext.client.post(ref["url"], headers=ext.headers()).content
        assert hashlib.sha256(data).hexdigest() == ref["sha256"]
        attached.append({"index": ref["index"], "sha256": ref["sha256"], "name": ref["upload_name"],
                         "file_id": _anexo(ref), "slot": ref["slot"], "position": ref["index"]})  # fmt: skip
        known = {m["file_id"] for m in ref["known_media"]}
        file_id = _anexo(ref)
        how = "reusada" if file_id in known else "enviada"
        seen = ext.post(f"pacotes/tentativas/{task['attempt_id']}/midia-flow", {
            "index": ref["index"], "sha256": ref["sha256"], "file_id": file_id, "title": ref["upload_name"],
            "how": how})  # fmt: skip
        assert seen.status_code == 200, seen.text
    assert _event(ext, task, "ready_to_send", attached=attached)["ok"]


def _results(ext, task, key, text):
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    seen = {"key": key, "edit_id": f"ed-{key}", "file_id": f"arq-{key}", "history_text": text,
            "history_ref_count": len(task["references"]),
            "history_ref_ids": [_anexo(r) for r in task["references"]]}  # fmt: skip
    decision = ext.post(url, {"results": [seen], "done": True}).json()
    assert decision["decision"] == "download", decision
    return decision


def _deliver(client, ext, task, key, data):
    files = f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos"
    got = client.post(
        files, content=data, headers=ext.headers(**{"x-opcao": key, "x-arquivo-id": f"arq-{key}"})
    )
    assert got.status_code in (200, 201), got.text
    assert ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir").json()["state"] == "done"
    return got.json()


def _video(path: Path, size: str, seconds: float) -> bytes:
    """MP4 sintético (com áudio) no tamanho pedido."""
    _run(["-f", "lavfi", "-t", f"{seconds}", "-i", f"testsrc2=size={size}:rate=24", "-f", "lavfi", "-t",
          f"{seconds}", "-i", "sine=frequency=330:sample_rate=16000", "-c:v", "libx264", "-preset", "ultrafast",
          "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-shortest", str(path)])  # fmt: skip
    return path.read_bytes()


def test_quadro_inicial_sai_do_roteiro_aprovado_como_pacote_de_imagem_da_cena(settings, db, store, piloto):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)
    frame = _export(client, piloto, media_kind="image", frame="inicio", block_ids=[prompt.block_id])
    item = frame["items"][0]
    assert frame["frame"] == "inicio"
    text = item["text"]
    assert text.startswith("Quadro inicial da cena 01")
    assert "O 6 verde, de pé, segura a maçaneta da porta azul." in text  # o instante de “Começa:”
    assert "• 6 verde [Antes da transformação]: Segura a maçaneta" in text  # o primeiro gesto
    assert "Enquadramento: Plano médio, câmera parada na altura dos olhos." in text
    assert "Termina:" not in text and "Falas (pt-BR)" not in text and "Duração planejada" not in text
    assert any("Quadro inicial do prompt está vazio" in w for w in item["reference_warnings"])
    assert item["reference_versions"]  # o elenco vai como apoio
    final = _export(client, piloto, media_kind="image", frame="fim", block_ids=[prompt.block_id])
    assert "O 6 verde sorri para a câmera." in final["items"][0]["text"] and final["frame"] == "fim"
    exports = {x["id"]: x for x in client.get(f"/api/projects/{piloto}/flow/exports").json()}
    assert exports[frame["id"]]["superseded_by"] is None  # o quadro final não substitui o inicial
    refused = client.post(f"/api/projects/{piloto}/flow/exports",
                          json={"media_kind": "video", "frame": "inicio", "block_ids": [prompt.block_id]})  # fmt: skip
    assert refused.status_code == 422


@needs_ffmpeg
def test_quadro_aprovado_vira_inicio_do_video_em_frames_com_custo_e_contrato(
    settings,
    db,
    store,
    piloto,  # noqa: F811
    tmp_path,
):
    client, ext, prompt = _cena(settings, db, store, piloto)
    frame = _export(client, piloto, media_kind="image", frame="inicio", block_ids=[prompt.block_id])
    frames_video = {
        "media_kind": "video",
        "video_mode": "Frames",
        "model": "video-omni",
        "block_ids": [prompt.block_id],
    }

    # Vídeo em Frames sem quadro inicial aprovado: nem o pacote de vídeo é montado (ele fixa os quadros aprovados).
    early = client.post(f"/api/projects/{piloto}/flow/exports", json=frames_video)
    assert early.status_code == 422 and "Sem quadro inicial aprovado" in early.text

    # 1. Fila do quadro inicial (imagem, grátis).
    run = _queue(client, ext, piloto, frame, "scene_image", IMAGE, 0)
    assert run["source"] == "scene_image" and run["items"][0]["block_id"] == prompt.block_id
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert task["queue_source"] == "scene_image" and task["media"] == "image"
    assert task["text"] == frame["items"][0]["text"] and task["references"]
    _send(ext, task, IMAGE, 0)
    _results(ext, task, "quadro-1", task["text"])
    delivered = _deliver(client, ext, task, "quadro-1", png(768, 1376, (200, 120, 120)))
    assert delivered["file_name"] == f"AL-{frame['code']}-B01_tentativa1.png"
    results = client.get(f"/api/projects/{piloto}/flow/results").json()
    still = next(r for r in results if r["id"] == delivered["result_id"])
    assert (
        still["frame"] == "inicio"
        and still["block_id"] == prompt.block_id
        and still["status"] == "needs_review"
    )
    approved = client.post(f"/api/flow-results/{still['id']}/decision", json={
        "expected_revision": still["revision"], "decision": "provisional", "note": "quadro inicial aprovado",
        "identity": identidade_ok(client, still["id"])})  # fmt: skip
    assert approved.status_code == 200, approved.text
    with db.read() as conn:  # o quadro aprovado não é o resultado da cena (fora da montagem)
        assert prompt.block_id not in approved_results(conn, piloto)

    # Só o inicial aprovado: o Frames do Flow precisa de Início E Fim (04/10/2026) — o pacote em Frames é recusado.
    assert ext.post("pacotes/proxima").json()["action"] in ("wait", "probe")  # a fila do quadro se fecha
    early = client.post(f"/api/projects/{piloto}/flow/exports", json=frames_video)
    assert early.status_code == 422 and "Sem quadro final aprovado" in early.text

    # 1b. Quadro final: parte do inicial aprovado (1ª imagem anexada, e o texto do pacote diz isso).
    end = _export(client, piloto, media_kind="image", frame="fim", block_ids=[prompt.block_id])
    assert "A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena" in end["items"][0]["text"]
    run = _queue(client, ext, piloto, end, "scene_image", IMAGE, 0)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    first = ext.client.post(task["references"][0]["url"], headers=ext.headers()).content
    assert hashlib.sha256(first).hexdigest() == still["sha256"] and len(task["references"]) >= 2
    _send(ext, task, IMAGE, 0)
    _results(ext, task, "quadro-fim-1", task["text"])
    delivered = _deliver(client, ext, task, "quadro-fim-1", png(768, 1376, (120, 120, 200)))
    results = client.get(f"/api/projects/{piloto}/flow/results").json()
    final = next(r for r in results if r["id"] == delivered["result_id"])
    assert final["frame"] == "fim"
    approved = client.post(f"/api/flow-results/{final['id']}/decision", json={
        "expected_revision": final["revision"], "decision": "provisional", "note": "quadro final aprovado",
        "identity": identidade_ok(client, final["id"])})  # fmt: skip
    assert approved.status_code == 200, approved.text

    # 2. Fila de vídeo em Frames: o inicial aprovado é o Início e o final, o Fim; custo da tabela (Omni 4 s = 7).
    assert ext.post("pacotes/proxima").json()["action"] in (
        "wait",
        "probe",
    )  # a fila do quadro final se fecha
    video = _export(client, piloto, **frames_video)  # agora, com os dois quadros aprovados e fixados
    assert video["video_mode"] == "Frames" and [p["role"] for p in video["items"][0]["pinned_frames"]] == [
        "inicio",
        "fim",
    ]
    wrong = _queue(client, ext, piloto, video, "scene_video", VIDEO, 10)
    refused = _start(client, wrong).json()["detail"]
    assert (
        refused["code"] == "flow_settings_differ"
        and "custo 10 crédito(s) (pela tabela: 7)" in refused["message"]
    )
    client.post(
        f"/api/filas-pacote/{wrong['id']}/acao",
        json={"action": "stop", "expected_revision": wrong["revision"]},
    )
    run = _queue(client, ext, piloto, video, "scene_video", VIDEO, 7)
    assert run["expected"]["cost_credits"] == 7 and run["expected"]["resolution"] == "720p"
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert task["media"] == "video" and [r["slot"] for r in task["references"]] == ["inicio", "fim"]
    data = ext.client.post(task["references"][0]["url"], headers=ext.headers()).content
    assert hashlib.sha256(data).hexdigest() == still["sha256"]  # o Início é o quadro aprovado
    # Rótulo do Flow diferente na hora do envio: pausa sem enviar.
    assert _event(ext, task, "checking")["ok"]
    differ = _event(ext, task, "attaching", settings_seen=VIDEO, agent_on=False, cost_credits=12)
    assert differ["abort"] and "pela tabela: 7" in differ["message"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused" and not run["items"][0]["attempts"][-1]["may_have_spent"]
    run = _start(client, run).json()
    task = ext.post("pacotes/proxima").json()["task"]
    # Leitura logo antes do clique (com os anexos): o modelo mudou no Flow — o botão do vídeo não mostra o modelo.
    _prepare(ext, task, VIDEO, 7)
    swapped = {**VIDEO, "model": "Veo 3.1 Lite", "duration_s": 8}
    refused = _event(ext, task, "sending", flow_project=FLOW_PROJECT, baseline=["antigo"], cost_credits=10,
                     settings_seen=swapped)  # fmt: skip
    assert (
        refused["abort"]
        and "modelo Veo 3.1 Lite" in refused["message"]
        and "Nada foi enviado" in refused["message"]
    )
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused" and not run["items"][0]["attempts"][-1]["may_have_spent"]
    run = _start(client, run).json()
    task = ext.post("pacotes/proxima").json()["task"]
    _send(ext, task, VIDEO, 7)
    _results(ext, task, "video-1", task["text"])
    # Vídeo: o Flow não mostra o arquivo no editor; o navegador baixa pelo menu e a extensão manda o CAMINHO.
    _video(tmp_path / "ok.mp4", "720x1280", 4)
    url = f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivo-baixado"
    got = client.post(url, json={"path": str(tmp_path / "ok.mp4"), "option": "video-1", "file_id": "arq-video-1"},
                      headers=ext.headers())  # fmt: skip
    assert got.status_code in (200, 201), got.text
    assert ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir").json()["state"] == "done"
    delivered = got.json()
    assert delivered["file_name"] == f"AL-{video['code']}-B01_tentativa1.mp4"
    attempt = client.get(f"/api/projects/{piloto}/fila-pacote").json()["items"][0]["attempts"][-1]
    assert attempt["results"][0]["contract"].startswith("confere: 720×1280 · 4.0")
    assert "com áudio" in attempt["results"][0]["contract"]
    result = next(
        r
        for r in client.get(f"/api/projects/{piloto}/flow/results").json()
        if r["id"] == delivered["result_id"]
    )
    assert result["media_kind"] == "video" and result["frame"] is None and result["audio_default"] == "mute"


def test_download_do_navegador_so_le_video_recente_da_pasta_do_usuario(tmp_path):
    home = tmp_path / "usuario"
    (home / "Downloads").mkdir(parents=True)
    ok = home / "Downloads" / "Pai_manda.mp4"
    ok.write_bytes(b"mp4")
    assert read_browser_download(str(ok), home=home) == b"mp4"
    fora = tmp_path / "fora.mp4"
    fora.write_bytes(b"x")
    imagem = home / "Downloads" / "x.png"
    imagem.write_bytes(b"x")
    casos = {
        "Downloads/Pai_manda.mp4": "download_path",  # relativo
        str(fora): "download_path",  # fora da pasta do usuário
        str(home / "Downloads" / ".." / ".." / "fora.mp4"): "download_path",  # escapa por ..
        str(imagem): "download_type",
        str(home / "Downloads" / "sumiu.mp4"): "download_missing",
    }
    for path, code in casos.items():
        with pytest.raises(InvalidOperation) as caught:
            read_browser_download(path, home=home)
        assert caught.value.code == code, path
    later = datetime.now(UTC) + timedelta(minutes=31)
    with pytest.raises(InvalidOperation) as caught:
        read_browser_download(str(ok), home=home, now=later)
    assert caught.value.code == "download_old"


def test_contrato_do_mp4_e_puro():
    expected = FlowSettings(**VIDEO)
    assert video_contract(expected, 720, 1280, 4_010_000, True, "ok", None)[0]
    ok, text = video_contract(expected, 144, 256, 2_000_000, False, "ok", None)
    assert not ok and "144×256 (esperado 720×1280, 720p)" in text and "duração 2.00 s (esperado 4 s)" in text
    assert "sem áudio" in text
    assert not video_contract(expected, 720, 1280, 4_000_000, None, "unchecked", None)[0]
