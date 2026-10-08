# ruff: noqa: F811 - o fixture "piloto" vem de test_prompts (import necessário para o pytest)
"""F2-24: travas de identidade antes de gerar vídeo (ep. 4: C02, C03, C04), contra a extensão SIMULADA.

1. Trava no envio: item de vídeo com o quadro anexado que deixou de estar aprovado não vai ao Flow — nem a fila é
   criada, nem a retomada inicia, nem o item é enviado (``start_frame_not_approved``); a rotina para
   (``quadro_a_nao_aprovado``).
2. Trava na reaprovação: rejeitado por um agente não é aprovado por outro agente (nem por agente sem o cabeçalho
   ``X-Alterlife-Agente``); o próprio autor reconsidera; uma pessoa desfaz só com nota.
3. Conferência de identidade: aprovar um quadro exige ok/falha + nota de CADA personagem do elenco; a folha mostra a
   referência aprovada de cada um ao lado do quadro; a rotina não cria fila de vídeo sem ela.
"""

from __future__ import annotations

import dataclasses
import json
import sqlite3

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.library.images import inspect_image
from alterlife.routine.client import StudioApi
from alterlife.routine.engine import SceneRoutine
from alterlife.routine.records import RoutineFiles
from midia_sintetica import needs_ffmpeg
from quadro_aprovado import aprovar_quadro, identidade_ok
from test_biblioteca import png
from test_fila_cenas import _cena, _export, _queue, _start
from test_fila_flow import BASE
from test_prompts import piloto  # noqa: F401 - fixture
from test_rotina_cena import FAST, _scene, _task
from test_video_elementos import VIDEO_E

ELEMENTOS = {**VIDEO_E, "video_mode": "Elementos"}
LOCK = "start_frame_not_approved"
CLAUDE = {"X-Alterlife-Agente": "Claude"}
GEMINI = {"X-Alterlife-Agente": "GeminiOMP"}
IMAGE_CRITERIA_OK = {k: {"status": "ok"} for k in ("identidade", "enquadramento", "acabamento", "sem_texto")}


def _resultado(client, project, result_id) -> dict:
    return next(r for r in client.get(f"/api/projects/{project}/flow/results").json() if r["id"] == result_id)


def _decidir(client, project, result_id, decision, headers=None, **body):
    current = _resultado(client, project, result_id)
    return client.post(f"/api/flow-results/{result_id}/decision", headers=headers or {},
                       json={"expected_revision": current["revision"], "decision": decision, **body})  # fmt: skip


def _quadro_importado(client, project, block_id, color=(200, 200, 40)) -> dict:
    """Quadro A gerado fora e importado com o prefixo do item: aguarda revisão."""
    pack = _export(client, project, media_kind="image", frame="inicio", block_ids=[block_id])
    imported = client.post(f"/api/projects/{project}/flow/results", content=png(768, 1376, color),
                           headers={"x-nome-arquivo": f"{pack['items'][0]['file_prefix']}_tentativa1.png"})  # fmt: skip
    assert imported.status_code == 201, imported.text
    return imported.json()["result"]


def _agente(settings) -> TestClient:
    """A instância de agente (8799): revisor e operador com o MESMO nome; o agente vem do cabeçalho."""
    agent = dataclasses.replace(settings, reviewer_name="Claude Code — agente (delegação de Coletex)",
                                reviewer_kind="agent")  # fmt: skip
    return TestClient(create_app(agent), base_url=BASE)


def _runs(db, source="scene_video") -> int:
    with db.read() as conn:
        return conn.execute("SELECT COUNT(*) FROM asset_runs WHERE source = ?", (source,)).fetchone()[0]


def _historico(db, result_id) -> list[tuple[str, str, dict]]:
    with db.read() as conn:
        rows = conn.execute(
            "SELECT event_kind, summary, details_json FROM history WHERE subject_id = ? ORDER BY id",
            (result_id,),
        ).fetchall()
    return [(r["event_kind"], r["summary"], json.loads(r["details_json"])) for r in rows]


def _pacote_video(settings, db, store, piloto):
    """Quadro A aprovado (com a conferência de identidade) e pacote de vídeo em Elementos montado com ele fixado."""
    client, ext, prompt = _cena(settings, db, store, piloto)
    frame = aprovar_quadro(client, piloto, prompt.block_id)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    assert video["items"][0]["pinned_frames"][0]["result_id"] == frame["id"]
    return client, ext, frame, video


# ------------------------------------------------------------------ 1. trava no envio


def test_quadro_rejeitado_depois_do_pacote_a_fila_nao_e_criada(settings, db, store, piloto):
    client, _ext, frame, video = _pacote_video(settings, db, store, piloto)
    assert _decidir(client, piloto, frame["id"], "rejected", note="Limão amarelo").status_code == 200
    refused = client.post(f"/api/projects/{piloto}/fila-pacote", json={
        "export_id": video["id"], "item_codes": ["B01"], "source": "scene_video", "expected": ELEMENTOS})  # fmt: skip
    detail = refused.json()["detail"]
    assert refused.status_code == 422 and detail["code"] == LOCK, detail
    assert "Quadro A (inicial)" in detail["message"] and "foi rejeitado por" in detail["message"]
    assert "Limão amarelo" in detail["message"] and _runs(db) == 0


def test_retomada_da_fila_pausada_nao_inicia_com_o_quadro_rejeitado(settings, db, store, piloto):
    client, ext, frame, video = _pacote_video(settings, db, store, piloto)
    run = _queue(client, ext, piloto, video, "scene_video", ELEMENTOS, 7)
    assert _start(client, run).status_code == 200
    run = client.get(f"/api/filas-pacote/{run['id']}").json()
    paused = client.post(f"/api/filas-pacote/{run['id']}/acao",
                         json={"action": "pause", "expected_revision": run["revision"]})  # fmt: skip
    assert paused.status_code == 200, paused.text
    assert (
        _decidir(client, piloto, frame["id"], "rejected", note="revisto depois do pacote").status_code == 200
    )
    run = client.get(f"/api/filas-pacote/{run['id']}").json()
    resumed = _start(client, run)
    assert resumed.status_code == 422 and resumed.json()["detail"]["code"] == LOCK, resumed.text
    after = client.get(f"/api/filas-pacote/{run['id']}").json()
    assert after["status"] == "paused" and after["items"][0]["attempts"] == []
    assert ext.post("pacotes/proxima").json()["action"] in ("wait", "probe")  # nada para enviar


def test_fila_em_andamento_bloqueia_o_item_sem_enviar(settings, db, store, piloto):
    client, ext, frame, video = _pacote_video(settings, db, store, piloto)
    run = _queue(client, ext, piloto, video, "scene_video", ELEMENTOS, 7)
    assert _start(client, run).status_code == 200
    assert (
        _decidir(client, piloto, frame["id"], "rejected", note="rejeitado com a fila iniciada").status_code
        == 200
    )
    answer = ext.post("pacotes/proxima").json()
    assert answer["action"] == "wait" and "Quadro não aprovado agora" in answer["reason"], answer
    item = client.get(f"/api/filas-pacote/{run['id']}").json()["items"][0]
    assert item["state"] == "blocked" and item["blocked_code"] == LOCK and item["attempts"] == []


# ------------------------------------------------------------------ 2. trava na reaprovação


def test_agente_nao_desfaz_rejeicao_de_outro_agente_e_o_autor_reconsidera(settings, db, store, piloto):
    client, _ext, prompt = _cena(settings, db, store, piloto)
    agent = _agente(settings)
    frame = _quadro_importado(client, piloto, prompt.block_id)
    rejected = _decidir(agent, piloto, frame["id"], "rejected", headers=CLAUDE, note="Limão amarelo")
    assert rejected.status_code == 200, rejected.text
    review = rejected.json()["stages"]["review"]
    assert review["agent"] == "Claude" and "agente: Claude" in review["status_label"]
    identity = identidade_ok(agent, frame["id"])
    for headers, who in ((GEMINI, "do agente GeminiOMP"), ({}, "agente não identificado")):
        refused = _decidir(agent, piloto, frame["id"], "provisional", headers=headers, note="parece bom",
                           identity=identity)  # fmt: skip
        detail = refused.json()["detail"]
        assert refused.status_code == 422 and detail["code"] == "rejection_locked", detail
        assert who in detail["message"] and "Claude" in detail["message"]
    assert _resultado(client, piloto, frame["id"])["status"] == "rejected"
    again = _decidir(agent, piloto, frame["id"], "provisional", headers=CLAUDE, note="reconsiderado pelo autor",
                     identity=identity)  # fmt: skip
    assert again.status_code == 200 and again.json()["status"] == "approved", again.text
    kinds = {kind: details for kind, _summary, details in _historico(db, frame["id"])}
    assert kinds["generation_result_rejected"]["agent"] == "Claude"
    assert kinds["generation_result_approved"]["agent"] == "Claude"


def test_pessoa_desfaz_a_rejeicao_do_agente_so_com_nota(settings, db, store, piloto):
    client, _ext, prompt = _cena(settings, db, store, piloto)
    agent = _agente(settings)
    frame = _quadro_importado(client, piloto, prompt.block_id)
    assert (
        _decidir(agent, piloto, frame["id"], "rejected", headers=CLAUDE, note="Limão amarelo").status_code
        == 200
    )
    identity = identidade_ok(client, frame["id"])
    no_note = _decidir(client, piloto, frame["id"], "approved", criteria=IMAGE_CRITERIA_OK, identity=identity)
    assert no_note.status_code == 422, no_note.text
    assert no_note.json()["detail"]["code"] == "rejection_override_note_required"
    ok = _decidir(client, piloto, frame["id"], "approved", criteria=IMAGE_CRITERIA_OK, identity=identity,
                  note="Limão está verde na referência e aqui; a rejeição foi engano de luz")  # fmt: skip
    assert ok.status_code == 200 and ok.json()["status"] == "approved", ok.text
    _kind, summary, details = _historico(db, frame["id"])[-1]
    assert "desfazendo a rejeição de" in summary and details["overrides_rejection_by"]["agent"] == "Claude"


# ------------------------------------------------------------------ 3. conferência de identidade


def test_aprovar_quadro_exige_a_identidade_de_cada_personagem_do_elenco(settings, db, store, piloto):
    client, _ext, prompt = _cena(settings, db, store, piloto)
    frame = _quadro_importado(client, piloto, prompt.block_id)
    sheet = client.get(f"/api/flow-results/{frame['id']}/identity").json()
    names = [c["entity_name"] for c in sheet["characters"]]
    assert sheet["required"] and len(names) >= 2 and not sheet["complete"] and not sheet["approved_now"]
    with_refs = [c for c in sheet["characters"] if c["references"]]
    assert with_refs and len(with_refs) < len(
        names
    )  # no piloto, o 7 dourado não tem imagem aprovada (vai pelo texto)
    for character in with_refs:  # a referência aprovada de cada um, pronta para pôr ao lado do quadro
        assert client.get(character["references"][0]["url"]).status_code == 200
    ids = [c["entity_id"] for c in sheet["characters"]]

    def tentar(identity):
        return _decidir(client, piloto, frame["id"], "provisional", note="quadro A", identity=identity)

    missing = tentar([])
    assert missing.status_code == 422 and missing.json()["detail"]["code"] == "identity_check_required"
    assert missing.json()["detail"]["missing"] == names
    partial = tentar([{"entity_id": ids[0], "status": "ok", "note": "cabeça redonda, verde"}])
    assert partial.json()["detail"]["missing"] == names[1:]
    failed = tentar([{"entity_id": ids[0], "status": "falha", "note": "cabeça fina e alongada"}]
                    + [{"entity_id": i, "status": "ok", "note": "igual"} for i in ids[1:]])  # fmt: skip
    assert failed.status_code == 422 and failed.json()["detail"]["code"] == "identity_check_failed"
    assert failed.json()["detail"]["failed"] == [names[0]]
    stranger = tentar([{"entity_id": "outro", "status": "ok", "note": "x"}])
    assert stranger.json()["detail"]["code"] == "identity_unknown_character"
    no_note = tentar([{"entity_id": i, "status": "ok", "note": "  "} for i in ids])
    assert no_note.status_code == 422 and no_note.json()["detail"]["code"] == "validation_error"
    assert _resultado(client, piloto, frame["id"])["status"] == "needs_review"  # nada gravado nas recusas

    checks = [
        {"entity_id": i, "status": "ok", "note": f"cabeça, rosto, cor e roupa de {n} iguais"}
        for i, n in zip(ids, names, strict=True)
    ]
    ok = tentar(list(reversed(checks)))
    assert ok.status_code == 200, ok.text
    recorded = ok.json()["stages"]["review"]["identity"]
    assert [c["entity_name"] for c in recorded] == names and all(c["status"] == "ok" for c in recorded)
    sheet = client.get(f"/api/flow-results/{frame['id']}/identity").json()
    assert sheet["complete"] and sheet["passed"] and sheet["approved_now"]
    assert [c["check"]["note"] for c in sheet["characters"]] == [c["note"] for c in checks]


@needs_ffmpeg
def test_folha_de_identidade_poe_o_quadro_e_as_referencias_lado_a_lado(settings, db, store, piloto):
    client, _ext, prompt = _cena(settings, db, store, piloto)
    frame = _quadro_importado(client, piloto, prompt.block_id)
    sheet = client.get(f"/api/flow-results/{frame['id']}/identity").json()
    panels = 1 + sum(len(c["references"]) for c in sheet["characters"])
    image = client.get(sheet["sheet_url"])
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg", image.text
    info = inspect_image(image.content)
    # Todos com a mesma altura; o quadro (768×1376) e cada referência (≥ 72×128, retrato) com ~0,56 da altura.
    assert info.height == 640 and info.width >= panels * 340, (info.width, panels)


# ------------------------------------------------------------------ 4. a rotina exige a conferência


def test_rotina_nao_cria_fila_de_video_sem_a_conferencia_de_identidade(settings, db, store, piloto, tmp_path):
    client, _ext, prompt, video = _scene(settings, db, store, piloto)
    frame_id = video["items"][0]["pinned_frames"][0]["result_id"]
    names = [
        c["entity_name"] for c in client.get(f"/api/flow-results/{frame_id}/identity").json()["characters"]
    ]
    with sqlite3.connect(
        settings.db_path
    ) as conn:  # quadro aprovado antes da F2-24: sem a conferência registrada
        conn.execute(
            "UPDATE generation_results SET review_json = json_remove(review_json, '$.identity') WHERE id = ?",
            (frame_id,),
        )
    out = SceneRoutine(StudioApi(client, agent="Claude"), _task(piloto, prompt.block_id),
                       RoutineFiles(tmp_path / "rotina"), config=FAST, sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "identidade_nao_conferida", out.exception
    assert out.exception["data"]["sem_conferencia"] == names and _runs(db) == 0


def test_rotina_para_quando_o_quadro_e_rejeitado_na_hora_da_fila(
    settings, db, store, piloto, tmp_path, monkeypatch
):
    client, _ext, prompt, video = _scene(settings, db, store, piloto)
    frame_id = video["items"][0]["pinned_frames"][0]["result_id"]
    create = StudioApi.create_queue

    def rejected_meanwhile(self, project_id, body):
        assert (
            _decidir(
                client, piloto, frame_id, "rejected", note="rejeitado enquanto a rotina seguia"
            ).status_code
            == 200
        )
        return create(self, project_id, body)

    monkeypatch.setattr(StudioApi, "create_queue", rejected_meanwhile)
    out = SceneRoutine(StudioApi(client, agent="Claude"), _task(piloto, prompt.block_id),
                       RoutineFiles(tmp_path / "rotina"), config=FAST, sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "quadro_a_nao_aprovado", out.exception
    assert out.exception["data"]["api_code"] == LOCK and _runs(db) == 0
