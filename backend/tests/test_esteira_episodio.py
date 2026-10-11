"""F2-32: decisões, orçamento conservador, retomada e refação, com extensão simulada."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision
from alterlife.editing.jobs import EditingHandlers
from alterlife.jobs.worker import Worker
from alterlife.prompts.service import get_prompt, record_prompt_decision
from alterlife.routine.client import StudioApi
from alterlife.routine.engine import RoutineConfig
from alterlife.routine.episode import EpisodeRoutine
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import _run, needs_ffmpeg
from obra_autoral_apoio import cena, decidir, elenco, projeto_vazio, propor
from quadro_aprovado import identidade_ok
from test_biblioteca import png
from test_fila_cenas import _anexo, _event, _prepare, _send
from test_fila_flow import FLOW_PROJECT, FakeExtension
from test_obra_autoral_esteira import _com_imagens

FAST = RoutineConfig(poll_s=0, reading_timeout_s=20, run_timeout_s=300, verify_wait_s=0)


class EpisodeProvider:
    def __init__(self, client, ext, project, folder: Path, worker):
        self.client, self.ext, self.project, self.folder, self.worker = client, ext, project, folder, worker
        self.clock = 0.0
        self.images = self.videos = 0
        self.divergent = False
        self.limit_before_send = False
        self.missing_reference = False
        self.missing_result = False

    def monotonic(self):
        return self.clock

    def __call__(self, _seconds):
        self.clock += 0.1
        self.worker.run_once()
        run = self.client.get(f"/api/projects/{self.project}/fila-pacote").json()
        if run is None:
            return
        expected = run["expected"]
        seen = {k: v for k, v in expected.items() if k != "cost_credits"}
        if run["status"] in ("ready", "paused", "queued", "turn"):
            answer = self.ext.post("pacotes/proxima").json()
            if answer["action"] == "probe":
                if self.divergent:
                    seen = {**seen, "model": "Nano Banana 2"}
                response = self.ext.post(f"pacotes/filas/{run['id']}/leitura", {"settings_seen": seen, "agent_on": False, "cost_credits": expected["cost_credits"], "cost_text": f"{expected['cost_credits']} créditos"})
                assert response.status_code == 200, response.text
            return
        if run["status"] != "running":
            return
        answer = self.ext.post("pacotes/proxima").json()
        task = answer.get("task")
        if not task:
            return
        if self.limit_before_send:
            self.limit_before_send = False
            _prepare(self.ext, task, seen, expected["cost_credits"])
            assert _event(self.ext, task, "error", message="Flow chegou ao limite de uso de imagens; nada enviado.")["ok"]
            return
        if self.missing_reference:
            self.missing_reference = False
            assert _event(self.ext, task, "checking")["ok"]
            assert _event(self.ext, task, "attaching", settings_seen=seen, agent_on=False, cost_credits=expected["cost_credits"])["ok"]
            r = self.ext.post(f"pacotes/tentativas/{task['attempt_id']}/midia-flow", {"index": 0, "sha256": task["references"][0]["sha256"], "file_id": "midia-ausente", "how": "enviada"})
            assert r.status_code == 200, r.text
            assert _event(self.ext, task, "not_located", not_located={"index": 0, "reason": "sem_candidata", "terms": ["referência"], "candidates": []})["ok"]
            return
        _send(self.ext, task, seen, expected["cost_credits"])
        image = run["source"] == "scene_image"
        if image:
            self.images += 1
        else:
            self.videos += 1
        if self.missing_result:
            response = self.ext.post(f"pacotes/tentativas/{task['attempt_id']}/resultados", {"results": [], "done": True})
            assert response.status_code == 200, response.text
            return
        keys = [f"{task['attempt_id']}-{i}" for i in range(expected["count"])]
        results = [{"key": k, "edit_id": f"ed-{k}", "file_id": f"arq-{k}", "history_text": task["text"], "history_ref_count": len(task["references"]), "history_ref_ids": [_anexo(r) for r in task["references"]]} for k in keys]
        r = self.ext.post(f"pacotes/tentativas/{task['attempt_id']}/resultados", {"results": results, "done": True})
        assert r.json()["decision"] == "download", r.text
        for i, key in enumerate(keys):
            if image:
                media = png(768, 1376, ((self.images * 19 + i) % 255, 90, 140))
                r = self.client.post(f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos", content=media, headers=self.ext.headers(**{"x-opcao": key, "x-arquivo-id": f"arq-{key}"}))
            else:
                path = self.folder / f"{key}.mp4"
                _run(["-f", "lavfi", "-t", str(expected["duration_s"]), "-i", f"color=c=0x{self.videos * 135713 % 16777215:06x}:size=720x1280:rate=24",
                      "-f", "lavfi", "-t", str(expected["duration_s"]), "-i", f"sine=frequency={330 + self.videos * 17}:sample_rate=16000",
                      "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)])
                r = self.client.post(f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivo-baixado", json={"path": str(path), "option": key, "file_id": f"arq-{key}"}, headers=self.ext.headers())
            assert r.status_code in (200, 201), r.text
        r = self.ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir")
        assert r.json()["state"] == "done", r.text


def setup_episode(settings, db, store, tmp_path, count=2, agent=None):
    e = elenco(db, store, projeto_vazio(db, "Episódio descartável F2-32"))
    _com_imagens(db, store, e)
    propor(db, e, [cena(e, f"Cena {i + 1}", 4, [("Oi, mãe!", 0.5, 1.5)]) for i in range(count)])
    decidir(db, e.project_id)
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:8812")
    prepare_prompts(client, db, e.project_id)
    return finish_setup(client, settings, db, store, tmp_path, e.project_id, agent)


def prepare_prompts(client, db, project):
    for entry in client.get(f"/api/projects/{project}/prompts").json()["entries"]:
        prompt = entry["prompt"]
        ref_ids = [r["reference_id"] for r in prompt["video_references"]][:1]
        r = client.put(f"/api/prompts/{prompt['id']}/video-references", json={"expected_revision": prompt["revision"], "reference_ids": ref_ids})
        assert r.status_code == 200, r.text
        prompt = get_prompt(db, prompt["id"])
        record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, "Revisor do ensaio")


def finish_setup(client, settings, db, store, tmp_path, project, agent=None):
    ext = FakeExtension(client)
    assert ext.pair(client.post("/api/flow-ponte/codigo").json()["code"]).status_code == 201
    ext.beat()
    worker = Worker(db, {**AssemblyHandlers(db, store, settings).as_dict(), **EditingHandlers(db, store, settings).as_dict()}, poll_s=0)
    provider = EpisodeProvider(client, ext, project, tmp_path, worker)
    url = f"/api/projects/{project}/episode"
    r = client.put(url + "/config", json={"expected_revision": 0, "ceiling": 200, "flow_project": FLOW_PROJECT, "allow_copy": True})
    assert r.status_code == 200, r.text
    # P36/P45: confirmar envio (gasto) nunca é delegável; a esteira que envia é operada por Coletex.
    api = StudioApi(client, agent=agent)
    def run(until="edicao"):
        return EpisodeRoutine(api, project, tmp_path / "esteira", FAST, sleep=provider, monotonic=provider.monotonic).run(until)
    return client, provider, run, project


def approve_results(client, state, image=True):
    for scene in state["scenes"].values():
        ids = scene["frame" if image else "video"]
        for rid in ids:
            result = client.get(f"/api/projects/{state['project_id']}/flow/results").json()
            result = next(r for r in result if r["id"] == rid)
            body = {"expected_revision": result["revision"], "decision": "provisional", "replace": True, "note": "Revisor: identidade e estado inicial conferidos; ensaio"}
            if image:
                body["identity"] = identidade_ok(client, rid)
            r = client.post(f"/api/flow-results/{rid}/decision", json=body)
            assert r.status_code == 200, r.text
    if not image:
        url = f"/api/projects/{state['project_id']}/timeline"
        timeline = client.get(url).json()
        blocks = [issue["block_id"] for issue in timeline["issues"] if issue["kind"] == "speech_unmeasured"]
        for block in blocks:
            timeline = client.get(url).json()
            r = client.post(url + f"/blocks/{block}/decisions", json={"expected_timeline_sha256": timeline["timeline_sha256"], "kind": "speech_checked", "note": "Revisor SIMULADO: fonte sintética conhecida do ensaio; não é aprovação artística nem audição real."})
            assert r.status_code == 200, r.text


def decide_gate(client, state, gate):
    timeline = client.get(f"/api/projects/{state['project_id']}/timeline").json() if gate == "videos" else None
    junctions = [j["key"] for j in timeline["new_junctions"]] if timeline else []
    r = client.post(f"/api/projects/{state['project_id']}/episode/decision", json={"expected_revision": state["revision"], "gate": gate, "note": "Decisão do revisor do ensaio", "acknowledged_junctions": junctions})
    assert r.status_code == 200, r.text
    return r.json()


@needs_ffmpeg
def test_retomada_nao_gera_e_nunca_aprova(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path)
    state = run()
    assert state["waiting"]["gate"] == "quadros", state["waiting"]
    assert provider.images == 2 and provider.videos == 0
    assert all(r["status"] == "needs_review" for r in client.get(f"/api/projects/{project}/flow/results").json())
    refused = client.post(f"/api/projects/{project}/episode/decision", json={"expected_revision": state["revision"], "gate": "quadros", "note": "sem conferir"})
    assert refused.status_code == 422
    again = run()
    assert again["waiting"]["gate"] == "quadros" and provider.images == 2
    approve_results(client, state)
    state = client.get(f"/api/projects/{project}/episode").json()
    state = decide_gate(client, state, "quadros")
    assert all(s["selected_frame"] == s["frame"][0] for s in state["scenes"].values())
    state = run("videos")
    assert state["waiting"] is None and provider.videos == 2, state["waiting"]
    assert state["credits"]["spent"] == 14  # duas tentativas de 4 s, 7 créditos cada, conforme a fila conferida


@needs_ffmpeg
def test_refacao_preserva_outras_cenas_e_repeticao_do_pedido(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path)
    state = run()
    other = state["scenes"]["C02"]["frame"]
    rid = state["scenes"]["C01"]["frame"][0]
    result = next(r for r in client.get(f"/api/projects/{project}/flow/results").json() if r["id"] == rid)
    r = client.post(f"/api/flow-results/{rid}/decision", json={"expected_revision": result["revision"], "decision": "rejected", "note": "Estado final indevido"})
    assert r.status_code == 200, r.text
    state = run()
    assert state["waiting"]["code"] == "quadro_rejeitado"
    assert state["scenes"]["C01"]["selected_frame"] is None and provider.images == 2
    assert state["scenes"]["C01"]["frame"] == [rid]
    body = {"expected_revision": state["revision"], "scene": "C01", "reason": "estado final indevido", "prompt_patch": "Antes da ação: caixa fechada."}
    r = client.post(f"/api/projects/{project}/episode/redo", json=body)
    assert r.status_code == 200, r.text
    redo = r.json()
    assert redo["redos"][0]["culprit"] == state["scenes"]["C01"]["starts"]
    repeated = client.post(f"/api/projects/{project}/episode/redo", json={**body, "expected_revision": redo["revision"]})
    assert repeated.json()["revision"] == redo["revision"]
    prompt = get_prompt(db, redo["scenes"]["C01"]["prompt_id"])
    assert prompt.fields.still == body["prompt_patch"]
    record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, "Revisor do ensaio")
    state = run()
    assert state["waiting"]["gate"] == "quadros", state["waiting"]
    assert provider.images == 3 and state["scenes"]["C02"]["frame"] == other
    assert len(state["scenes"]["C01"]["frame"]) == 1
    assert state["scenes"]["C01"]["frame"] != [rid]
    approve_results(client, state)
    state = run()
    assert state["scenes"]["C01"]["selected_frame"] == state["scenes"]["C01"]["frame"][0]
    assert state["redos"][0]["reason"] == "estado final indevido"


@needs_ffmpeg
def test_leitura_divergente_para_antes_de_gastar(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1)
    provider.divergent = True
    state = run()
    assert state["waiting"]["code"] == "leitura_divergente", state["waiting"]
    assert provider.images == provider.videos == 0
    assert state["credits"]["spent"] == 0


@needs_ffmpeg
def test_esteira_como_agente_para_antes_de_confirmar_envio(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1, agent="Operador simulado")
    state = run()
    assert state["waiting"]["code"] == "delegation_denied", state["waiting"]
    assert provider.images == provider.videos == 0 and state["credits"]["spent"] == 0


@needs_ffmpeg
def test_limite_para_e_troca_de_conta_retoma_sem_regerar(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1)
    provider.limit_before_send = True
    state = run()
    assert state["waiting"]["code"] == "limite_imagens_flow", state["waiting"]
    assert provider.images == 0 and state["credits"]["spent"] == 0
    r = client.put(f"/api/projects/{project}/episode/config", json={"expected_revision": state["revision"], "ceiling": 200, "flow_project": "conta-nova", "allow_copy": True})
    assert r.status_code == 200, r.text
    provider.ext.flow_project = "conta-nova"
    provider.ext.beat()
    state = run()
    assert state["waiting"]["gate"] == "quadros", state["waiting"]
    assert provider.images == 1 and state["credits"]["spent"] == 0


@needs_ffmpeg
def test_reenvio_de_midia_e_uma_copia_nao_uma_nova_geracao(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1)
    provider.missing_reference = True
    state = run()
    assert state["waiting"]["gate"] == "quadros", state["waiting"]
    assert provider.images == 1
    scene = state["scenes"]["C01"]
    queue = client.get(f"/api/filas-pacote/{scene['frame_routine']['run_id']}").json()
    assert [a["may_have_spent"] for a in queue["items"][0]["attempts"]] == [False, True]
    assert scene["frame_routine"]["copies"] == 1


@needs_ffmpeg
def test_teto_insuficiente_nao_envia_primeiro_video(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1)
    state = run()
    approve_results(client, state)
    state = run()
    state = decide_gate(client, state, "quadros")
    r = client.put(f"/api/projects/{project}/episode/config", json={"expected_revision": state["revision"], "ceiling": 6, "flow_project": FLOW_PROJECT})
    assert r.status_code == 200, r.text
    state = run()
    assert state["waiting"]["code"] == "teto_creditos", state["waiting"]
    assert provider.videos == 0 and state["credits"]["spent"] == 0


@needs_ffmpeg
def test_item_que_nao_voltou_para_sem_reenvio(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1)
    provider.missing_result = True
    state = run()
    assert state["waiting"]["code"] == "item_nao_voltou", state["waiting"]
    assert provider.images == 1
    state = run()
    assert state["waiting"]["code"] == "item_nao_voltou", state["waiting"]
    assert provider.images == 1


@needs_ffmpeg
def test_aprovacao_videos_nao_esconde_bloqueio_de_fala(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1)
    state = run()
    approve_results(client, state)
    state = run()
    decide_gate(client, state, "quadros")
    state = run()
    rid = state["scenes"]["C01"]["video"][0]
    result = client.get(f"/api/projects/{project}/flow/results").json()
    result = next(r for r in result if r["id"] == rid)
    r = client.post(f"/api/flow-results/{rid}/decision", json={"expected_revision": result["revision"], "decision": "provisional", "replace": True, "note": "Revisor: vídeo selecionado, fala ainda não conferida"})
    assert r.status_code == 200, r.text
    state = run()
    r = client.post(f"/api/projects/{project}/episode/decision", json={"expected_revision": state["revision"], "gate": "videos", "note": "Ainda não ouvi"})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "episode_video_review_pending", r.text
    assert client.get(f"/api/projects/{project}/episode").json()["waiting"]["gate"] == "videos"


@needs_ffmpeg
def test_mudar_plano_refaz_so_edicao_e_volta_a_parada_postar(settings, db, store, tmp_path):
    client, provider, run, project = setup_episode(settings, db, store, tmp_path, 1)
    state = run()
    approve_results(client, state)
    state = run()
    decide_gate(client, state, "quadros")
    state = run()
    approve_results(client, state, image=False)
    state = run()
    decide_gate(client, state, "videos")
    state = run()
    assert state["waiting"]["gate"] == "postar", state["waiting"]
    render = state["effects"]["edit_render"]
    counts = provider.images, provider.videos
    editing = client.get(f"/api/projects/{project}/editing").json()
    plan = editing["plan"]["plan"]
    plan["barra_progresso"] = not plan["barra_progresso"]
    r = client.put(f"/api/projects/{project}/editing/plan", json={"expected_revision": editing["plan"]["revision"], "plan": plan, "note": "Revisor: mudei a edição dentro da parada"})
    assert r.status_code == 200, r.text
    state = run()
    assert state["waiting"]["gate"] == "postar", state["waiting"]
    assert state["effects"]["edit_render"] != render
    assert (provider.images, provider.videos) == counts
    new_render = client.get("/api/edit-renders/" + state["effects"]["edit_render"]).json()
    assert new_render["plan_revision"] == 2 and new_render["status"] != "pronto_para_postar"
