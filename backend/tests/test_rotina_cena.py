# ruff: noqa: F811 - o fixture "piloto" vem de test_prompts (import necessário para o pytest)
"""Rotina por cena v1 — cadeia completa com a extensão SIMULADA (nada fala com o Flow), retomada sem reenvio e as
paradas por exceção (teto, conferência, bytes, recusa). O "provedor" é a FakeExtension dos testes da fila, acionada a
cada espera da rotina (o ``sleep`` injetado)."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision
from alterlife.prompts.service import get_prompt, record_prompt_decision
from alterlife.routine.client import StudioApi
from alterlife.routine.engine import RoutineConfig, SceneRoutine, SceneTask, run_batch
from alterlife.routine.records import RoutineFiles
from midia_sintetica import needs_ffmpeg
from obra_autoral_apoio import blocos
from quadro_aprovado import aprovar_quadro, aprovar_quadro_montado
from test_fila_cenas import _cena, _export, _results, _send, _video
from test_fila_flow import BASE, FLOW_PROJECT
from test_fila_pacotes import GOOD, _approved_reference
from test_obra_autoral_esteira import _run as _autoral_run
from test_obra_autoral_esteira import _scene as _autoral_cena
from test_obra_autoral_esteira import obra  # noqa: F401 - fixture
from test_prompts import _entidade, piloto  # noqa: F401 - fixture
from test_qualidade_pacote import _essenciais, _ids
from test_vez_global_flow import _obra
from test_video_elementos import _aprovar_quadro, _ref_ids

FAST = RoutineConfig(poll_s=0, reading_timeout_s=5, run_timeout_s=5, verify_wait_s=0)


class Interrupted(Exception):
    """Queda da rotina no meio (processo morto): não é tratada pelo motor."""


class Provider:
    """Extensão simulada: lê a caixa quando há fila pronta e, com a fila em curso, envia, gera e entrega o vídeo."""

    def __init__(self, client, ext, project, tmp_path: Path, outcome: str = "ok") -> None:
        self.client, self.ext, self.project, self.tmp, self.outcome = client, ext, project, tmp_path, outcome
        self.sends = 0
        self.clock = 0.0

    def monotonic(self) -> float:
        return self.clock

    def __call__(self, _seconds: float) -> None:
        self.clock += 0.1
        run = self.client.get(f"/api/projects/{self.project}/fila-pacote").json()
        if run is None:
            return
        exp = run["expected"]
        seen = {k: v for k, v in exp.items() if k != "cost_credits"}
        if run["status"] == "queued":  # aguardando a vez: a extensão só volta a perguntar (a vez chega por aí)
            self.ext.post("pacotes/proxima")
            return
        if run["status"] in ("ready", "paused", "turn") and not run.get("flow_seen_fresh_done"):
            answer = self.ext.post("pacotes/proxima").json()
            if answer["action"] == "probe":
                self.ext.post(f"pacotes/filas/{run['id']}/leitura", {"settings_seen": seen, "agent_on": False,
                              "cost_credits": exp["cost_credits"], "cost_text": f"{exp['cost_credits']} créditos"})  # fmt: skip
            return
        if run["status"] != "running":
            return
        answer = self.ext.post("pacotes/proxima").json()
        task = answer.get("task")
        if not task:
            return
        self.sends += 1
        _send(self.ext, task, seen, exp["cost_credits"])
        if self.outcome == "refuse":
            self.ext.post(f"pacotes/tentativas/{task['attempt_id']}/eventos", {
                "state": "failed", "message": "Esse comando pode violar nossas políticas. Não houve cobrança."})  # fmt: skip
            return
        key = f"video-{self.sends}"
        _results(self.ext, task, key, task["text"])
        path = self.tmp / f"{key}.mp4"
        _video(path, "720x1280", exp["duration_s"])
        got = self.client.post(f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivo-baixado",
                               json={"path": str(path), "option": key, "file_id": f"arq-{key}"},
                               headers=self.ext.headers())  # fmt: skip
        assert got.status_code in (200, 201), got.text
        assert self.ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir").json()["state"] == "done"


def _scene(settings, db, store, piloto):  # noqa: F811
    """Cena 01 com quadro A aprovado, imagem do elenco escolhida para o vídeo e pacote Elementos montado."""
    client, ext, prompt = _cena(settings, db, store, piloto)
    _aprovar_quadro(client, ext, piloto, prompt)
    ids = _ref_ids(prompt)[:1]
    out = client.put(f"/api/prompts/{prompt.id}/video-references",
                     json={"expected_revision": prompt.revision, "reference_ids": ids})  # fmt: skip
    assert out.status_code == 200, out.text
    prompt = get_prompt(db, prompt.id)
    record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, "Coletex")
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    assert video["video_mode"] == "Elementos" and video["items"][0]["reference_mode"] != "texto"
    return client, ext, prompt, video


def _task(piloto, block_id, **extra) -> SceneTask:  # noqa: F811
    base = dict(project_id=piloto, block_id=block_id, mode="completo", max_credits=180, spent_credits=0,
                flow_project=FLOW_PROJECT)  # fmt: skip
    return SceneTask(**{**base, **extra})


def _count(db, sql: str, *args) -> int:
    with db.read() as conn:
        return conn.execute(sql, args).fetchone()[0]


@needs_ffmpeg
def test_cadeia_completa_ate_o_material_de_revisao(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, ext, prompt, video = _scene(settings, db, store, piloto)
    provider = Provider(client, ext, piloto, tmp_path)
    files = RoutineFiles(tmp_path / "rotina")
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=FAST, sleep=provider,
                       monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "revisao_pendente", out.exception
    assert out.ids["export_id"] == video["id"] and provider.sends == 1  # reaproveitou o pacote; um envio
    assert out.possible_credits == 10  # 6 s (bloco de 5,5 s) no Omni = 10 créditos, como possível gasto
    folder = Path(out.review["folder"])
    manifest = json.loads((folder / "manifesto.json").read_text(encoding="utf-8"))
    assert manifest["stable"]["target"]["result_id"] == out.ids["result_id"] == out.review["result_id"]
    assert not list(folder.parent.glob("*.parcial"))
    doc = json.loads(files.execution_path(out.execution_id).read_text(encoding="utf-8"))
    steps = [s["step"] for s in doc["steps"]]
    assert steps[:4] == ["escolha_padrao", "pacote", "quadro_a", "conferencia"] and "acompanhamento" in steps
    assert steps[-1] == "resultado" and doc["steps"][0]["result"].startswith("mantida: a cena já tem escolha de")
    assert all(s["started_at"] and s["ended_at"] for s in doc["steps"])
    assert next(s for s in doc["steps"] if s["step"] == "acompanhamento")["wait"] == "provedor"
    with db.read() as conn:  # nada foi decidido pela rotina
        status = conn.execute(
            "SELECT status FROM generation_results WHERE id = ?", (out.ids["result_id"],)
        ).fetchone()[0]
    assert status == "needs_review"


@needs_ffmpeg
def test_material_de_revisao_traz_folha_densa_e_lista(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, ext, prompt, _ = _scene(settings, db, store, piloto)
    provider = Provider(client, ext, piloto, tmp_path)
    files = RoutineFiles(tmp_path / "rotina")
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=FAST, sleep=provider,
                       monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "revisao_pendente", out.exception
    dense = out.review["folha_densa"]
    folder = Path(out.review["folder"])
    assert dense["quadros"] >= 25 and Path(dense["folha"]).parent == folder and Path(dense["folha"]).is_file()
    assert Path(dense["lista"]).is_file() and "Corpo × móvel" in Path(dense["lista"]).read_text(
        encoding="utf-8"
    )


@needs_ffmpeg
def test_sem_ffmpeg_a_folha_densa_vira_aviso_sem_derrubar_a_cena(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, ext, prompt, _ = _scene(settings, db, store, piloto)
    provider = Provider(client, ext, piloto, tmp_path)
    files = RoutineFiles(tmp_path / "rotina")
    config = RoutineConfig(poll_s=0, reading_timeout_s=5, run_timeout_s=5, verify_wait_s=0,
                           ffmpeg=str(tmp_path / "sem-ffmpeg.exe"))  # fmt: skip
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=config, sleep=provider,
                       monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "revisao_pendente", out.exception
    assert "erro" in out.review["folha_densa"] and "quadros" not in out.review["folha_densa"]


@needs_ffmpeg
@pytest.mark.parametrize("cut", ["create_queue", "queue_action", "item_review", "materialize"])
def test_interrupcao_em_cada_etapa_retoma_sem_duplicar(
    settings, db, store, piloto, tmp_path, monkeypatch, cut
):  # noqa: F811
    client, ext, prompt, _video_pkg = _scene(settings, db, store, piloto)
    provider = Provider(client, ext, piloto, tmp_path)
    files = RoutineFiles(tmp_path / "rotina")
    api = StudioApi(client)
    exports_before = _count(db, "SELECT COUNT(*) FROM flow_exports WHERE project_id = ?", piloto)
    import alterlife.routine.engine as engine_mod

    if cut in ("create_queue", "queue_action"):
        real = getattr(StudioApi, cut)

        def crash(self, *a, **kw):
            real(self, *a, **kw)
            raise Interrupted(cut)  # o efeito aconteceu; a rotina caiu antes de gravar/seguir

        monkeypatch.setattr(StudioApi, cut, crash)
    elif cut == "item_review":
        monkeypatch.setattr(SceneRoutine, "_review", lambda self: (_ for _ in ()).throw(Interrupted(cut)))
    else:
        real_mat = engine_mod.materialize

        def crash_mat(*a, **kw):
            real_mat(*a, **kw)
            raise Interrupted(cut)

        monkeypatch.setattr(engine_mod, "materialize", crash_mat)
    with pytest.raises(Interrupted):
        SceneRoutine(api, _task(piloto, prompt.block_id), files, config=FAST, sleep=provider,
                     monotonic=provider.monotonic).run()  # fmt: skip
    monkeypatch.undo()
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=FAST, sleep=provider,
                       monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "revisao_pendente", out.exception
    assert provider.sends == 1  # um envio só, mesmo com a queda
    assert (
        _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ? AND source = 'scene_video'", piloto)
        == 1
    )
    assert _count(db, "SELECT COUNT(*) FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id "
                      "JOIN asset_runs r ON r.id = i.run_id WHERE r.source = 'scene_video'") == 1  # fmt: skip
    assert _count(db, "SELECT COUNT(*) FROM flow_exports WHERE project_id = ?", piloto) == exports_before
    if cut == "materialize":
        assert out.review["reread"] is True  # a saída publicada antes da queda é relida, não reescrita


@needs_ffmpeg
def test_resultado_mais_recente_na_mesma_cena_nao_vira_alvo(
    settings, db, store, piloto, tmp_path, monkeypatch
):  # noqa: F811
    client, ext, prompt, video = _scene(settings, db, store, piloto)
    provider = Provider(client, ext, piloto, tmp_path)
    files = RoutineFiles(tmp_path / "rotina")
    monkeypatch.setattr(
        SceneRoutine, "_review", lambda self: (_ for _ in ()).throw(Interrupted("antes da revisão"))
    )
    with pytest.raises(Interrupted):
        SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=FAST, sleep=provider,
                     monotonic=provider.monotonic).run()  # fmt: skip
    monkeypatch.undo()
    # Outro vídeo da mesma cena chega depois (importação manual com o prefixo do mesmo item), mais recente
    other = tmp_path / "outro.mp4"
    _video(other, "720x1280", 5)  # bytes diferentes do vídeo da tentativa
    item = video["items"][0]
    imported = client.post(f"/api/projects/{piloto}/flow/results", content=other.read_bytes(),
                           headers={"x-nome-arquivo": f"{item['file_prefix']}_manual.mp4"})  # fmt: skip
    assert imported.status_code == 201, imported.text
    newer = imported.json()["result"]["id"]
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=FAST, sleep=provider,
                       monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "revisao_pendente", out.exception
    assert out.ids["result_id"] != newer and provider.sends == 1


@needs_ffmpeg
def test_bytes_divergentes_preservam_a_parcial_sem_publicar(
    settings, db, store, piloto, tmp_path, monkeypatch
):  # noqa: F811
    client, ext, prompt, _v = _scene(settings, db, store, piloto)
    provider = Provider(client, ext, piloto, tmp_path)
    files = RoutineFiles(tmp_path / "rotina")

    def corrupt(self, result_id, dest, max_bytes):
        data = b"bytes trocados no caminho"
        dest.write_bytes(data)
        return len(data)

    monkeypatch.setattr(StudioApi, "download_result", corrupt)
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=FAST, sleep=provider,
                       monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "bytes_divergentes"
    root = files.review_root
    assert [p.name.endswith(".parcial") for p in root.iterdir()] == [True]
    assert (next(root.iterdir()) / "DIAGNOSTICO.json").is_file()


def test_teto_atingido_nao_cria_fila(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, _ext, prompt, _v = _scene(settings, db, store, piloto)
    runs_before = _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", piloto)
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id, max_credits=180, spent_credits=175),
                       RoutineFiles(tmp_path / "rotina"), config=FAST, sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "teto_creditos"
    assert out.exception["data"] == {"spent": 175, "cost": 10, "max": 180}
    assert _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", piloto) == runs_before


@pytest.mark.parametrize("where", ["descoberta", "persistida", "leitura"])
def test_fila_com_outro_item_nao_inicia(settings, db, store, piloto, tmp_path, where):  # noqa: F811
    client, ext, prompt, _video_pkg = _scene(settings, db, store, piloto)
    api = StudioApi(client)
    files = RoutineFiles(tmp_path / "rotina")
    routine = SceneRoutine(api, _task(piloto, prompt.block_id, max_credits=10), files, config=FAST)
    routine._package()
    run = api.create_queue(
        piloto,
        {
            "export_id": routine.state["export_id"],
            "item_codes": [routine.state["item_code"]],
            "max_attempts": 1,
            "expected": routine._expected(),
            "source": "scene_video",
        },
    )
    if where == "persistida":
        routine._save(run_id=run["id"])

    def add_other_item():
        # Outra cena pendente na fila; o motor deve recusar mesmo antes de conferir sua elegibilidade.
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO asset_run_items (id, run_id, item_code, position, state) "
                "VALUES (?, ?, 'B02', 2, 'waiting')",
                ("outra-cena", run["id"]),
            )

    provider = Provider(client, ext, piloto, tmp_path, outcome="refuse")
    added = False

    def read_then_provider(seconds):
        nonlocal added
        if where == "leitura" and not added:
            add_other_item()
            added = True
        provider(seconds)

    if where != "leitura":
        add_other_item()
    out = SceneRoutine(api, _task(piloto, prompt.block_id, max_credits=10), files, config=FAST,
                       sleep=read_then_provider, monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "fila_nao_exclusiva"
    assert api.queue(run["id"])["status"] == "ready"
    assert provider.sends == 0
    assert _count(db, "SELECT COUNT(*) FROM asset_attempts WHERE run_item_id IN "
                      "(SELECT id FROM asset_run_items WHERE run_id = ?)", run["id"]) == 0  # fmt: skip


@needs_ffmpeg
def test_rotina_humana_pede_a_vez_e_segue_quando_ela_chega(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, ext, prompt, _v = _scene(settings, db, store, piloto)
    # Outro projeto com uma fila de imagem em andamento (a mesma extensão; o Flow é um só).
    other = _obra(db, store, "Influencer")
    six = _entidade(db, store, other, "6 verde")
    support = _approved_reference(db, store, other, six, (20, 160, 60))
    pack = client.post(f"/api/projects/{other}/asset-exports", json={
        "art_direction": "Animação 3D.", "items": [{"entity_id": six.id, "support_reference_ids": [support]}]}).json()  # fmt: skip
    busy = client.post(f"/api/projects/{other}/fila-pacote",
                       json={"export_id": pack["id"], "item_codes": ["R01"], "expected": GOOD}).json()  # fmt: skip
    busy = ext.post(f"pacotes/filas/{busy['id']}/leitura", {"settings_seen": GOOD, "agent_on": False,
                    "cost_credits": 0, "cost_text": "0 créditos"}).json()  # fmt: skip
    busy = client.post(f"/api/filas-pacote/{busy['id']}/acao", json={"action": "start", "confirm_spend": True,
                       "expected_revision": busy["revision"], "flow_project": FLOW_PROJECT}).json()  # fmt: skip
    assert busy["status"] == "running"
    provider = Provider(client, ext, piloto, tmp_path)
    waited = []

    def other_ends_later(seconds):
        mine = client.get(f"/api/projects/{piloto}/fila-pacote").json()
        waited.append(mine["status"])
        if waited.count("queued") == 3:  # a outra fila termina (parada) depois de algumas voltas
            other_run = client.get(f"/api/filas-pacote/{busy['id']}").json()
            client.post(f"/api/filas-pacote/{busy['id']}/acao",
                        json={"action": "stop", "expected_revision": other_run["revision"]})  # fmt: skip
        provider(seconds)

    files = RoutineFiles(tmp_path / "rotina")
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id), files, config=FAST,
                       sleep=other_ends_later, monotonic=provider.monotonic).run()  # fmt: skip
    assert out.status == "revisao_pendente", out.exception
    assert waited.count("queued") >= 3 and "turn" in waited and provider.sends == 1
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["turn"]["requested_by"] == settings.reviewer_name and run["turn"]["outcome"]["code"] == "started"


def test_conferencia_falha_para_antes_da_fila(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, _ext, prompt, _v = _scene(settings, db, store, piloto)
    runs_before = _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", piloto)
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id, required_lines=["Porta azul.", "linha que não existe"]),
                       RoutineFiles(tmp_path / "rotina"), config=FAST, sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "conferencia_divergente"
    assert (
        "linha que não existe" in out.exception["message"] and "Porta azul." not in out.exception["message"]
    )
    assert _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", piloto) == runs_before


def test_ate_fila_so_monta_e_confere(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, _ext, prompt, video = _scene(settings, db, store, piloto)
    files = RoutineFiles(tmp_path / "rotina")
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id, mode="ate_fila"), files, config=FAST,
                       sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "pronto_para_fila" and out.package["export_id"] == video["id"]
    text = Path(out.package["text_file"]).read_text(encoding="utf-8")
    assert text == video["items"][0]["text"]


@needs_ffmpeg
def test_recusa_do_flow_para_e_nao_segue_o_lote(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, ext, prompt, _v = _scene(settings, db, store, piloto)
    provider = Provider(client, ext, piloto, tmp_path, outcome="refuse")
    outs = run_batch(StudioApi(client), [_task(piloto, prompt.block_id), _task(piloto, prompt.block_id)],
                     RoutineFiles(tmp_path / "rotina"), config=FAST, sleep=provider, monotonic=provider.monotonic)  # fmt: skip
    assert len(outs) == 1 and outs[0].status == "excecao" and outs[0].exception["code"] == "recusa"
    assert "Não houve cobrança" in outs[0].exception["message"] and provider.sends == 1


def test_esteira_pendente_sem_roteiro_aprovado(settings, db, store, piloto, tmp_path):  # noqa: F811
    from test_prompts import _criar

    client = TestClient(create_app(settings), base_url=BASE)
    prompt = _criar(db, store, piloto, 1)  # rascunho: a Esteira pede a aprovação, nada de pacote
    out = SceneRoutine(StudioApi(client), _task(piloto, prompt.block_id, mode="ate_fila"),
                       RoutineFiles(tmp_path / "rotina"), config=FAST, sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "esteira_pendente"


def test_rotina_confere_o_pacote_do_quadro_antes_da_fila_dele(settings, db, store, obra, tmp_path):
    """F2-25: cena à espera do Quadro A — a rotina monta o pacote do quadro pela Esteira e o confere pelo produto, como
    o de vídeo; divergência para antes de qualquer fila; conferido, para com ``quadro_a_pendente``."""
    from alterlife.production.flow import flow_export_file
    from test_qualidade_pacote import _adulterar

    client = TestClient(create_app(settings), base_url=BASE)
    project = obra.project_id
    block_id = blocos(db, project)["c01"]["id"]
    for _ in range(10):  # a Esteira até a cena pedir o pacote do quadro (a rotina é quem o monta)
        scene = _autoral_cena(client, db, project, "c01")
        if (scene["next"] or {}).get("kind") == "exportar_quadro":
            break
        assert all(step["ok"] for step in _autoral_run(client, project, scene)["steps"])
    assert scene["next"]["kind"] == "exportar_quadro"
    runs_before = _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", project)
    files = RoutineFiles(tmp_path / "rotina")

    def run():
        return SceneRoutine(StudioApi(client), SceneTask(project_id=project, block_id=block_id, mode="ate_fila"),
                            files, config=FAST, sleep=lambda s: None).run()  # fmt: skip

    def frames():
        return [e for e in client.get(f"/api/projects/{project}/flow/exports").json() if e.get("frame") == "inicio"]

    out = run()
    assert out.status == "excecao" and out.exception["code"] == "quadro_a_pendente", out.exception
    package = out.exception["data"]["package"]
    assert [e["id"] for e in frames()] == [package["export_id"]] and package["check_status"] == "ok"
    text = Path(package["text_file"]).read_text(encoding="utf-8")
    assert text == frames()[0]["items"][0]["text"] and "INPUTS (imagens anexadas, nesta ordem):" in text
    steps = [s["step"] for s in json.loads(files.execution_path(out.execution_id).read_text(encoding="utf-8"))["steps"]]
    assert steps[-3:] == ["pacote", "pacote_quadro", "conferencia_quadro"]
    # Pacote do quadro já montado e adulterado (linha INPUTS trocada): diverge antes da fila; nada montado de novo.
    path, _ = flow_export_file(db, store, package["export_id"])
    prefix = "INPUTS (imagens anexadas, nesta ordem):"
    _adulterar(path, lambda t: t.replace(prefix, f"{prefix} Imagem 9: outra;"), swap_reference=False)
    out = run()
    assert out.status == "excecao" and out.exception["code"] == "conferencia_quadro_divergente"
    keys = {i["key"] for i in out.exception["data"]["itens"]}
    assert "inputs:ordem" in keys and "texto" in keys
    assert len(frames()) == 1
    assert _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", project) == runs_before


def _agente(settings):
    """A rotina se identifica; aprovação exige delegação de prompt."""
    agent = dataclasses.replace(settings, reviewer_name="rotina (agente)", reviewer_kind="agent")
    return StudioApi(TestClient(create_app(agent), base_url=BASE), agent="Claude")


def _ate_o_pacote(client, db, project_id: str, key: str) -> dict:
    """Obra autoral: a Esteira da cena até o pacote de vídeo (quadro A por imagem sintética; nada é gerado)."""
    for _ in range(10):
        scene = _autoral_cena(client, db, project_id, key)
        if scene["next"] is None and scene["production"] == "aguarda_quadro":
            aprovar_quadro_montado(client, project_id, scene["block_id"])
            continue
        if scene["next"] is None:
            return scene
        assert all(step["ok"] for step in _autoral_run(client, project_id, scene)["steps"])
    raise AssertionError("a Esteira não chegou ao pacote")


@pytest.mark.parametrize("delegated", [False, True])
def test_escolha_padrao_so_aprova_com_delegacao(settings, db, obra, tmp_path, delegated):
    client = TestClient(create_app(settings), base_url=BASE)
    project = obra.project_id
    block_id = blocos(db, project)["c01"]["id"]
    _ate_o_pacote(client, db, project, "c01")
    prompt_id = next(e["prompt"]["id"] for e in client.get(f"/api/projects/{project}/prompts").json()["entries"]
                     if e["block_id"] == block_id)  # fmt: skip
    marked = _essenciais(client, prompt_id, [obra.ids["framboesa"]])  # essencial com imagem: há escolha padrão
    record_prompt_decision(db, prompt_id, marked["revision"], Decision.APPROVED, "Coletex")
    old = _ate_o_pacote(client, db, project, "c01")["package"]
    exports = client.get(f"/api/projects/{project}/flow/exports").json()
    assert next(e for e in exports if e["id"] == old["export_id"])["items"][0]["reference_versions"] == []  # C11
    if delegated:
        from datetime import UTC, datetime, timedelta

        granted = client.post("/api/autonomia", json={
            "project_id": project, "scope_kind": "project", "agent": "Claude",
            "decision_types": ["prompt_cena"],
            "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
        })
        assert granted.status_code == 201, granted.text
    files = RoutineFiles(tmp_path / "rotina")
    out = SceneRoutine(_agente(settings), SceneTask(project_id=project, block_id=block_id, mode="ate_fila"), files,
                       config=FAST, sleep=lambda s: None).run()  # fmt: skip
    if not delegated:
        assert out.status == "excecao" and out.exception["code"] == "aprovacao_escolha_padrao"
        view = client.get(f"/api/prompts/{prompt_id}").json()
        assert view["review"]["state"] != "approved"
        assert len(client.get(f"/api/projects/{project}/flow/exports").json()) == len(exports)
        return
    assert out.status == "pronto_para_fila", out.exception
    assert out.package["check_status"] == "ok" and out.ids["export_id"] != old["export_id"]  # pela Esteira, de novo
    view = client.get(f"/api/prompts/{prompt_id}").json()
    assert view["revision"] == marked["revision"] + 1 and view["video_reference_choice"]["origin"] == "regra_padrao"
    assert view["review"]["state"] == "approved" and view["review"]["last_decision"]["actor_kind"] == "agent"
    new = next(e for e in client.get(f"/api/projects/{project}/flow/exports").json() if e["id"] == out.ids["export_id"])
    assert [r["entity_id"] for r in new["items"][0]["reference_versions"]] == [obra.ids["framboesa"]]


def test_escolha_humana_so_quadro_a_nao_e_trocada(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)
    marked = _essenciais(client, prompt.id, [_ids(db, store, piloto)["6 verde"]])  # há escolha padrão disponível
    only_a = client.put(f"/api/prompts/{prompt.id}/video-references",
                        json={"expected_revision": marked["revision"], "reference_ids": []}).json()  # fmt: skip
    record_prompt_decision(db, prompt.id, only_a["revision"], Decision.APPROVED, "Coletex")
    aprovar_quadro(client, piloto, prompt.block_id)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    files = RoutineFiles(tmp_path / "rotina")
    out = SceneRoutine(_agente(settings), _task(piloto, prompt.block_id, mode="ate_fila"), files, config=FAST,
                       sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "pronto_para_fila", out.exception
    assert out.ids["export_id"] == video["id"]
    view = client.get(f"/api/prompts/{prompt.id}").json()
    assert view["revision"] == only_a["revision"] and view["dependencies"]["video_reference_ids"] is None
    step = json.loads(files.execution_path(out.execution_id).read_text(encoding="utf-8"))["steps"][0]
    assert step["result"] == f"mantida: a cena já tem escolha de {settings.reviewer_name}, revisão {only_a['revision']}"


def test_pacote_divergente_para_sem_fila(settings, db, store, piloto, tmp_path):  # noqa: F811
    client, _ext, prompt = _cena(settings, db, store, piloto)  # sem essenciais: não há escolha padrão
    aprovar_quadro(client, piloto, prompt.block_id)
    video = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt.block_id])
    runs_before = _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", piloto)
    files = RoutineFiles(tmp_path / "rotina")
    out = SceneRoutine(_agente(settings), _task(piloto, prompt.block_id), files, config=FAST,
                       sleep=lambda s: None).run()  # fmt: skip
    assert out.status == "excecao" and out.exception["code"] == "conferencia_divergente"
    itens = out.exception["data"]["itens"]
    assert [(i["key"], i["status"]) for i in itens] == [("escolha", "diverge")]
    assert out.ids["export_id"] == video["id"] and "run_id" not in out.ids
    assert _count(db, "SELECT COUNT(*) FROM asset_runs WHERE project_id = ?", piloto) == runs_before
    assert client.get(f"/api/prompts/{prompt.id}").json()["revision"] == prompt.revision  # nada foi gravado


def test_resultado_da_tentativa_traz_o_id_do_resultado(settings, db, store, piloto, tmp_path):  # noqa: F811
    """R1d: a visão da tentativa expõe o vínculo `result_id` gravado na entrega (quadro A da cena, imagem)."""
    client, ext, prompt = _cena(settings, db, store, piloto)
    frame = _aprovar_quadro(client, ext, piloto, prompt)
    with sqlite3.connect(settings.db_path) as conn:
        run_id = conn.execute(
            "SELECT r.id FROM asset_runs r WHERE r.source = 'scene_image' ORDER BY created_at DESC"
        ).fetchone()[0]
    run = client.get(f"/api/filas-pacote/{run_id}").json()
    linked = [o["result_id"] for o in run["items"][0]["attempts"][-1]["results"]]
    assert frame["id"] in linked
