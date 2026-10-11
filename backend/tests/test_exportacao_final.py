"""Fase 2, Tarefa 6: tarefa ``render_final`` (Contrato 5; MF2). Cinco passos persistidos — prepare, render, verify,
publish e register —, insumos congelados no prepare, recusa sem arquivo quando o snapshot mudou, histórico quando a
montagem muda durante o render, nenhum passo repetido sozinho depois de uma interrupção, registro idempotente pelo
``job_id``, parcial nunca listado nem baixado.

As interrupções são simuladas com uma exceção que escapa do worker (como o processo morrendo) e o lease vencido;
a interrupção real no Windows fica para o ensaio da Tarefa 10."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import ToolFailed
from alterlife.jobs import service as jobs
from alterlife.jobs.worker import StepContext, Worker
from alterlife.timeline import final_export
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import blocos, clipe, decidir_bloco, importar, linha, obra
from obra_autoral_apoio import cena
from test_prompts import piloto  # noqa: F401 - fixture (piloto com vídeo)

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg


class Queda(BaseException):  # noqa: N818 - simula o processo do estúdio morrendo no meio
    pass


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def worker(db, store, settings):
    return Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)


def _pronta(client, db, store, tmp_path: Path):
    """Obra autoral sintética (agente, ensaio técnico) com dois blocos aprovados, um congelado, marcada como final."""
    e = obra(db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)]), cena(e, "B", 4)])
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3.0, [(0.2, 2.0)]))
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 3.0, [(0.2, 2.0)]))
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_freeze")
    _marcar(client, e.project_id)
    return e, b


def _marcar(client, project_id) -> dict:
    t = linha(client, project_id)
    body = {"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": []}
    r = client.post(f"/api/projects/{project_id}/assembly/final", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _exportar(client, project_id, *, snapshot: str | None = None, status: int = 202) -> dict:
    t = linha(client, project_id)
    body = {"expected_snapshot_sha256": snapshot or t["snapshots"]["adaptation"]}
    r = client.post(f"/api/projects/{project_id}/assembly/final-mp4", json=body)
    assert r.status_code == status, r.text
    return r.json()


def _pasta(store, project_id) -> Path:
    return store.project_dir(project_id) / "montagem" / "finais"


def _arquivos(store, project_id) -> list[str]:
    folder = _pasta(store, project_id)
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def _mp4s(db, project_id) -> list:
    with db.read() as conn:
        return conn.execute(
            "SELECT * FROM assembly_outputs WHERE project_id = ? AND kind = 'final_mp4'", (project_id,)
        ).fetchall()


def _vencer(worker) -> list[str]:
    return worker.reconcile(now=datetime.now(UTC) + timedelta(minutes=10))


def _job(db, job_id):
    return jobs.get_job(db, job_id)


def _passo(job, name):
    return next(s for s in job.steps if s.step == name)


def _cair_no(monkeypatch, step_name: str) -> None:
    """O estúdio “morre” assim que o worker vai começar ``step_name`` (entre o passo anterior e este)."""
    real = jobs.start_step

    def start(db, job_id, step, **kw):
        if step == step_name:
            raise Queda()
        return real(db, job_id, step, **kw)

    monkeypatch.setattr(jobs, "start_step", start)


def _cair_dentro(monkeypatch, name: str) -> None:
    """O estúdio morre DENTRO do passo (com o passo marcado como em andamento)."""
    real = getattr(final_export, name)

    def boom(*a, **kw):
        if name == "render_montage":
            out = a[6]
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"parcial pela metade")
        raise Queda()

    monkeypatch.setattr(final_export, name, boom)
    return real


# ---------------------------------------------------------------- pedido e elegibilidade


def test_recusa_sem_final_marcado_com_marcacao_antiga_e_com_snapshot_velho(
    client, db, store, tmp_path
) -> None:
    e = obra(db, store, lambda e: [cena(e, "A", 3)])
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3.0, [(0.2, 2.0)]))
    assert _exportar(client, e.project_id, status=422)["detail"]["code"] == "not_final"
    _marcar(client, e.project_id)
    old = linha(client, e.project_id)["snapshots"]["adaptation"]
    r = client.put(
        f"/api/projects/{e.project_id}/timeline/blocks/{b['c01']['id']}/audio", json={"policy": "mute"}
    )
    assert r.status_code == 200, r.text
    assert _exportar(client, e.project_id, snapshot=old, status=422)["detail"]["code"] == "stale_snapshot"
    t = linha(client, e.project_id)
    with db.transaction() as conn:  # marcação como as gravadas antes da 0034 (sem snapshot), mais nova
        conn.execute(
            "INSERT INTO assembly_outputs (id, project_id, kind, complete, timeline_sha256, manifest_json, actor, "
            "created_at) VALUES ('legado-ensaio', ?, 'final', 1, ?, '{}', 'agente, ensaio técnico', "
            "'2999-01-01T00:00:00.000Z')",
            (e.project_id, t["timeline_sha256"]),
        )
    assert _exportar(client, e.project_id, status=422)["detail"]["code"] == "final_mark_legacy"
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []


def test_exporta_confere_e_registra_com_hash_tamanho_e_insumos_congelados(
    client, db, store, worker, tmp_path
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    assert started["reused"] is False
    assert worker.run_once() == started["job_id"]
    job = _job(db, started["job_id"])
    assert job.status == "succeeded", job
    assert [s.step for s in job.steps] == ["prepare", "render", "verify", "publish", "register"]
    frozen = _passo(job, "prepare").output
    assert frozen["profile"] == "final" and frozen["audio_mode"] == "adaptation"
    assert frozen["size"] == [720, 1280] and len(frozen["files"]) == 2
    assert all(len(f["sha256"]) == 64 for f in frozen["files"].values())
    (row,) = _mp4s(db, e.project_id)
    assert row["job_id"] == job.id and row["snapshot_sha256"] == frozen["snapshot_sha256"]
    assert row["sha256"] and row["size_bytes"] > 0 and row["relative_path"].startswith("montagem/finais/")
    out = next(o for o in linha(client, e.project_id)["outputs"] if o["kind"] == "final_mp4")
    assert out["current"] and out["final_kind"] == "mp4" and out["checks"]["ok"] is True
    assert out["provisional_blocks"] == [1, 2] and out["actor_kind"] in ("human", "agent")
    assert _arquivos(store, e.project_id) == [out["file_name"]]  # nenhum parcial sobrando
    r = client.get(f"/api/assembly-outputs/{out['id']}/file")
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"


def test_mp4_final_autoral_respeita_o_bloco_mudo(client, db, store, worker, tmp_path) -> None:
    from test_previa_autoral import _pico_db

    e, b = _pronta(client, db, store, tmp_path)
    r = client.put(
        f"/api/projects/{e.project_id}/timeline/blocks/{b['c02']['id']}/audio", json={"policy": "mute"}
    )
    assert r.status_code == 200, r.text
    _marcar(client, e.project_id)
    started = _exportar(client, e.project_id)
    worker.run_once()
    assert _job(db, started["job_id"]).status == "succeeded"
    (row,) = _mp4s(db, e.project_id)
    path = store.project_dir(e.project_id) / row["relative_path"]
    assert _pico_db(path, 0.4, 1.4) > -30  # bloco 01: áudio do clipe (preservar)
    assert _pico_db(path, 3.4, 1.4) < -60  # bloco 02 mudo: silêncio, mesmo com tom no clipe


# ---------------------------------------------------------------- MF2: pedido e insumos


def test_trocar_resultado_antes_de_comecar_nao_gera_arquivo(client, db, store, worker, tmp_path) -> None:
    e, b = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a2", 3.0, [(0.2, 2.5)]))
    worker.run_once()
    job = _job(db, started["job_id"])
    assert (job.status, job.error_code) == ("failed", "stale_snapshot")
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []


def test_trocar_politica_antes_de_comecar_nao_gera_arquivo(client, db, store, worker, tmp_path) -> None:
    e, b = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    r = client.put(
        f"/api/projects/{e.project_id}/timeline/blocks/{b['c01']['id']}/audio", json={"policy": "mute"}
    )
    assert r.status_code == 200, r.text
    worker.run_once()
    job = _job(db, started["job_id"])
    assert (job.status, job.error_code) == ("failed", "stale_snapshot")
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []


def test_mudanca_durante_o_render_vai_para_o_historico_com_os_insumos_usados(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, b = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    real = final_export.render_montage

    def during(*a, **kw):
        decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_black")
        return real(*a, **kw)

    monkeypatch.setattr(final_export, "render_montage", during)
    worker.run_once()
    job = _job(db, started["job_id"])
    assert job.status == "succeeded", job
    frozen = _passo(job, "prepare").output
    (row,) = _mp4s(db, e.project_id)
    assert row["snapshot_sha256"] == frozen["snapshot_sha256"]
    out = next(o for o in linha(client, e.project_id)["outputs"] if o["kind"] == "final_mp4")
    assert out["changed_during_render"] is True and out["current"] is False
    assert "mudou durante a montagem" in out["label"]
    import json

    manifest = json.loads(row["manifest_json"])
    assert manifest["snapshot"]["blocks"][1]["fill_mode"] == "freeze"  # o documento é o que foi renderizado
    with db.read() as conn:
        event = conn.execute(
            "SELECT summary FROM history WHERE project_id = ? AND event_kind = 'assembly_final_mp4'",
            (e.project_id,),
        ).fetchone()
    assert "mudou durante a montagem" in event["summary"]


def test_arquivo_trocado_no_disco_durante_o_render_falha_sem_arquivo(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    real = final_export.render_montage

    def during(*a, **kw):
        result = real(*a, **kw)
        first = next(iter(a[4].values()))
        first.write_bytes(first.read_bytes() + b"\0")  # alguém trocou o arquivo no disco
        return result

    monkeypatch.setattr(final_export, "render_montage", during)
    worker.run_once()
    job = _job(db, started["job_id"])
    assert (job.status, job.error_code) == ("failed", "input_changed")
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []


# ---------------------------------------------------------------- F2-I1: arquivo trocado antes do prepare


def trocar_antes_do_prepare(db, store, project_id, tmp_path: Path):
    """Troca, no MESMO caminho, o arquivo de um resultado aprovado por outro MP4 válido — sem importar nem aprovar
    nada (reprodução do Codex, `entrega-claude/revisao-fase2-ac827bd-2026-10-05/`). Devolve a linha do resultado
    antes da troca e os bytes aprovados (para devolver o arquivo)."""
    from alterlife.production.flow import result_file

    with db.read() as conn:
        row = conn.execute(
            "SELECT id, sha256, revision, status, decided_at, review_json, speech_measure_json FROM generation_results "
            "WHERE project_id = ? AND media_kind = 'video' AND status = 'approved' ORDER BY created_at LIMIT 1",
            (project_id,),
        ).fetchone()
    path, _ = result_file(db, store, row["id"])
    approved = path.read_bytes()
    path.write_bytes(clipe(tmp_path, "substituto-sem-nova-aprovacao", 3.0, [(0.2, 1.0)]).read_bytes())
    return dict(row), approved, path


def resultado(db, result_id: str) -> dict:
    with db.read() as conn:
        return dict(
            conn.execute(
                "SELECT id, sha256, revision, status, decided_at, review_json, speech_measure_json "
                "FROM generation_results WHERE id = ?",
                (result_id,),
            ).fetchone()
        )


def test_mp4_recusa_insumo_trocado_antes_do_prepare(client, db, store, worker, tmp_path) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    before, approved, path = trocar_antes_do_prepare(db, store, e.project_id, tmp_path)
    worker.run_once()
    job = _job(db, started["job_id"])
    assert (job.status, job.error_code) == ("failed", "input_changed")
    assert "Bloco 01" in job.error_detail and "aprovad" in job.error_detail
    prepare = _passo(job, "prepare")
    assert prepare.status == "failed" and "files" not in prepare.output  # nada congelado
    assert [s.step for s in job.steps] == ["prepare"]  # nada renderizado
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []
    assert resultado(db, before["id"]) == before  # hash, aprovação e medição intocados
    # Devolver o arquivo aprovado e Retomar: monta com o arquivo aprovado.
    path.write_bytes(approved)
    jobs.retry_job(db, started["job_id"])
    worker.run_once()
    job = _job(db, started["job_id"])
    assert job.status == "succeeded", job
    assert _passo(job, "prepare").output["files"][before["id"]]["sha256"] == before["sha256"]


def test_mp4_controle_congela_o_hash_aprovado_do_snapshot(client, db, store, worker, tmp_path) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    worker.run_once()
    job = _job(db, started["job_id"])
    assert job.status == "succeeded"
    frozen = _passo(job, "prepare").output
    approved = {b["result"]["id"]: b["result"]["sha256"] for b in frozen["snapshot"]["blocks"] if b["result"]}
    assert {rid: f["sha256"] for rid, f in frozen["files"].items()} == approved


def test_mp4_de_projeto_com_video_confere_a_fonte_original(
    client,
    db,
    store,
    settings,
    piloto,  # noqa: F811 - fixture
    tmp_path,
    monkeypatch,
) -> None:
    from alterlife.domain.errors import InvalidOperation
    from test_saidas_snapshot import _marcar, _piloto_completo

    _piloto_completo(client, db, store, piloto)
    _marcar(client, piloto)
    started = client.post(
        f"/api/projects/{piloto}/assembly/final-mp4",
        json={"expected_snapshot_sha256": linha(client, piloto)["snapshots"]["original"]},
    )
    assert started.status_code == 202, started.text
    job = _job(db, started.json()["job_id"])
    prepare = final_export.final_steps(db, store, settings, job)[0]
    out = prepare.run(StepContext(db=db, job=job))
    with db.read() as conn:
        media = conn.execute(
            "SELECT id, sha256 FROM source_media WHERE project_id = ? AND role = 'original'", (piloto,)
        ).fetchone()
    assert (out["source"]["media_id"], out["source"]["sha256"]) == (media["id"], media["sha256"])
    fake = tmp_path / "original-trocado.mp4"
    fake.write_bytes(b"outro arquivo no lugar do original autorizado")
    monkeypatch.setattr(final_export, "source_file", lambda *a, **kw: fake)
    with pytest.raises(InvalidOperation) as refused:
        prepare.run(StepContext(db=db, job=job))
    assert refused.value.code == "input_changed" and "original" in refused.value.message


def test_register_nunca_remonta(db, store, settings, monkeypatch) -> None:
    called = []
    monkeypatch.setattr(final_export, "render_montage", lambda *a, **kw: called.append(1))
    handlers = AssemblyHandlers(db, store, settings)
    job = jobs.enqueue_job(
        db, kind=final_export.KIND_RENDER_FINAL, project_id=None, input_revision=None, idempotency_key="x",
        params={"project_id": "p", "snapshot_sha256": "0" * 64, "audio_mode": "adaptation", "actor": "a"},
    )[0]  # fmt: skip
    register = next(
        s for s in handlers.as_dict()[final_export.KIND_RENDER_FINAL](job) if s.name == "register"
    )
    with pytest.raises(Exception) as caught:
        register.run(StepContext(db=db, job=job))
    assert getattr(caught.value, "code", None) == "resume_required" and called == []


# ---------------------------------------------------------------- MF2: fronteiras de interrupção


@pytest.mark.parametrize("onde", ["prepare", "render", "verify", "publish", "register"])
def test_interrompido_em_qualquer_passo_pede_retomar_e_nao_repete_sozinho(
    client, db, store, worker, tmp_path, monkeypatch, onde
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    _cair_no(monkeypatch, onde)
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    assert _vencer(worker) == [started["job_id"]]
    job = _job(db, started["job_id"])
    assert job.status == "interrupted" and job.needs_confirmation
    assert "não é repetida sozinha" in job.message and "internet" not in job.message
    assert worker.run_once() is None  # nada roda sem Retomar
    jobs.retry_job(db, started["job_id"])
    assert worker.run_once() == started["job_id"]
    assert _job(db, started["job_id"]).status == "succeeded"
    assert len(_mp4s(db, e.project_id)) == 1


def test_interrupcao_no_render_apaga_o_parcial_e_monta_de_novo_com_aviso(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    _cair_dentro(monkeypatch, "render_montage")
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    assert any(n.endswith(".parcial.mp4") for n in _arquivos(store, e.project_id))
    _vencer(worker)
    assert _passo(_job(db, started["job_id"]), "render").status == "interrupted"
    jobs.retry_job(db, started["job_id"])
    worker.run_once()
    job = _job(db, started["job_id"])
    assert job.status == "succeeded", job
    assert _passo(job, "render").output["redone"] is True
    out = next(o for o in linha(client, e.project_id)["outputs"] if o["kind"] == "final_mp4")
    assert out["checks"]["ok"] and not any(n.endswith(".parcial.mp4") for n in _arquivos(store, e.project_id))
    (row,) = _mp4s(db, e.project_id)
    assert "montagem refeita do começo" in row["manifest_json"]


def test_interrupcao_entre_render_e_verify_reconfere_pelo_hash(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    _cair_no(monkeypatch, "verify")
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    _vencer(worker)
    calls = []
    real = final_export.render_montage
    monkeypatch.setattr(final_export, "render_montage", lambda *a, **kw: calls.append(1) or real(*a, **kw))
    jobs.retry_job(db, started["job_id"])
    worker.run_once()
    assert _job(db, started["job_id"]).status == "succeeded" and calls == []  # o parcial confere pelo hash


def test_interrupcao_entre_verify_e_publish_so_renomeia(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    _cair_no(monkeypatch, "publish")
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    _vencer(worker)
    calls = []
    monkeypatch.setattr(final_export, "render_montage", lambda *a, **kw: calls.append("render"))
    monkeypatch.setattr(final_export, "verify_final", lambda *a, **kw: calls.append("verify"))
    jobs.retry_job(db, started["job_id"])
    worker.run_once()
    assert _job(db, started["job_id"]).status == "succeeded" and calls == []
    assert len(_mp4s(db, e.project_id)) == 1


def test_interrupcao_depois_do_rename_e_antes_do_registro_registra_uma_vez(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    real_finish = jobs.finish_step

    def finish(db_, job_id, step, **kw):  # a linha foi gravada, mas o passo não chegou a terminar
        if step == "register":
            raise Queda()
        return real_finish(db_, job_id, step, **kw)

    monkeypatch.setattr(jobs, "finish_step", finish)
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    (first,) = _mp4s(db, e.project_id)
    _vencer(worker)
    jobs.retry_job(db, started["job_id"])
    worker.run_once()
    job = _job(db, started["job_id"])
    assert job.status == "succeeded"
    (again,) = _mp4s(db, e.project_id)
    assert again["id"] == first["id"] == _passo(job, "register").output["output_id"]


def test_retomar_com_snapshot_mudado_da_stale_snapshot_sem_novo_arquivo(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, b = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    _cair_dentro(monkeypatch, "render_montage")
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    _vencer(worker)
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_black")
    jobs.retry_job(db, started["job_id"])
    worker.run_once()
    job = _job(db, started["job_id"])
    assert (job.status, job.error_code) == ("failed", "stale_snapshot")
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []


# ---------------------------------------------------------------- arquivos e download


def test_parcial_nunca_listado_nem_baixado(client, db, store, worker, tmp_path, monkeypatch) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    _exportar(client, e.project_id)
    _cair_dentro(monkeypatch, "render_montage")
    with pytest.raises(Queda):
        worker.run_once()
    assert any(n.endswith(".parcial.mp4") for n in _arquivos(store, e.project_id))
    assert [o for o in linha(client, e.project_id)["outputs"] if o["kind"] == "final_mp4"] == []


def test_publicado_e_nao_registrado_nao_e_oferecido(client, db, store, worker, tmp_path, monkeypatch) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    _exportar(client, e.project_id)
    _cair_no(monkeypatch, "register")
    with pytest.raises(Queda):
        worker.run_once()
    published = [n for n in _arquivos(store, e.project_id) if not n.startswith(".")]
    assert len(published) == 1  # o arquivo final já existe no disco…
    assert [
        o for o in linha(client, e.project_id)["outputs"] if o["kind"] == "final_mp4"
    ] == []  # …mas não é oferecido


def test_limpeza_nao_apaga_parcial_de_tarefa_interrompida_nem_publicado(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    _cair_dentro(monkeypatch, "render_montage")
    with pytest.raises(Queda):
        worker.run_once()
    monkeypatch.undo()
    _vencer(worker)
    folder = _pasta(store, e.project_id)
    kept = folder / f".{started['job_id']}.parcial.mp4"
    orphan = folder / ".00000000-0000-0000-0000-000000000000.parcial.mp4"
    published = folder / "final-de-outra-tarefa.mp4"
    orphan.write_bytes(b"x")
    published.write_bytes(b"y")
    removed = final_export.clean_orphan_partials(db, store)
    assert orphan.name in [p.name for p in removed]
    assert kept.is_file() and published.is_file() and not orphan.exists()


def test_cancelar_encerra_o_ffmpeg_apaga_o_parcial_e_nao_registra(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    real = final_export.render_montage

    def during(*a, **kw):
        jobs.cancel_job(db, started["job_id"])
        return real(*a, **kw)

    monkeypatch.setattr(final_export, "render_montage", during)
    worker.run_once()
    job = _job(db, started["job_id"])
    assert job.status == "cancelled"
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []


@pytest.mark.parametrize("onde", ["ffmpeg", "conferencia"])
def test_falha_do_ffmpeg_ou_da_conferencia_nao_registra_saida(
    client, db, store, worker, tmp_path, monkeypatch, onde
) -> None:
    e, _ = _pronta(client, db, store, tmp_path)
    started = _exportar(client, e.project_id)
    if onde == "ffmpeg":

        def broken(*a, **kw):
            raise ToolFailed("O FFmpeg não montou o MP4 final. erro sintético", code="ffmpeg_failed")

        monkeypatch.setattr(final_export, "render_montage", broken)
    else:
        monkeypatch.setattr(
            final_export, "verify_final", lambda *a, **kw: {"ok": False, "problems": ["sem faixa de áudio"]}
        )
    worker.run_once()
    job = _job(db, started["job_id"])
    assert job.status == "failed"
    assert job.error_code == ("ffmpeg_failed" if onde == "ffmpeg" else "final_check_failed")
    assert ("erro sintético" if onde == "ffmpeg" else "sem faixa de áudio") in job.error_detail
    assert _arquivos(store, e.project_id) == [] and _mp4s(db, e.project_id) == []


def test_mesmo_pedido_reaproveita_e_pedido_diferente_espera_na_fila(
    client, db, store, worker, tmp_path
) -> None:
    e, b = _pronta(client, db, store, tmp_path)
    first = _exportar(client, e.project_id)
    assert _exportar(client, e.project_id) == {"job_id": first["job_id"], "reused": True}
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_black")
    _marcar(client, e.project_id)
    second = _exportar(client, e.project_id)
    assert second["job_id"] != first["job_id"] and second["reused"] is False
    worker.run_once()
    worker.run_once()
    assert _job(db, first["job_id"]).error_code == "stale_snapshot"  # confere o snapshot quando roda
    assert _job(db, second["job_id"]).status == "succeeded"
    assert len(_mp4s(db, e.project_id)) == 1


def test_limpeza_opcional_nao_sobrescreve_mp4_anterior(client, db, store, worker, tmp_path):
    import hashlib
    import json

    e, _ = _pronta(client, db, store, tmp_path)
    first_clip = linha(client, e.project_id)["clips"][0]
    updated = client.put(f"/api/flow-results/{first_clip['result_id']}/receipt",
                         json={"model": "Veo 3.1 Fast", "audio_origin": "modelo", "audio_treatment": "nativo"})
    assert updated.status_code == 200, updated.text
    _marcar(client, e.project_id)
    snapshot = linha(client, e.project_id)["snapshots"]["adaptation"]
    paths, hashes, jobs_created = [], [], []
    for enabled in (True, False):
        response = client.post(f"/api/projects/{e.project_id}/assembly/final-mp4",
                               json={"expected_snapshot_sha256": snapshot, "clean_veo_audio": enabled})
        assert response.status_code == 202, response.text
        job_id = response.json()["job_id"]
        jobs_created.append(job_id)
        assert worker.run_once() == job_id
        job = _job(db, job_id)
        assert job.status == "succeeded", job.error_detail
        row = next(row for row in _mp4s(db, e.project_id) if row["job_id"] == job_id)
        manifest = json.loads(row["manifest_json"])
        cleanup = manifest["audio_cleanup"]
        assert cleanup["requested"] is enabled
        assert cleanup["speech_intervals_us"] == (
            {first_clip["result_id"]: [[500000, 1500000]]} if enabled else {}
        )
        path = store.project_dir(e.project_id) / row["relative_path"]
        paths.append(path)
        hashes.append(hashlib.sha256(path.read_bytes()).hexdigest())
    assert jobs_created[0] != jobs_created[1] and paths[0] != paths[1]
    assert hashes[0] != hashes[1]
    assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths] == hashes
    # O recibo determina quais falas recebem limpeza: mudar a proveniência invalida a saída anterior.
    changed = client.put(f"/api/flow-results/{first_clip['result_id']}/receipt",
                         json={"model": "Omni 1.1 Flash", "audio_origin": "modelo"})
    assert changed.status_code == 200, changed.text
    timeline = linha(client, e.project_id)
    assert timeline["snapshots"]["adaptation"] != snapshot
    assert all(not output["current"] for output in timeline["outputs"] if output["kind"] == "final_mp4")
