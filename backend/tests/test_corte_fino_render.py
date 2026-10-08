"""Montagem fina, Tarefa 6: render com corte e ganho; validade das saídas (MF-P3, R-MF-9, R-MF-10) e entrega conferida
pelos bytes (MF-P3-C).

Medições por FFmpeg em fontes sintéticas: alinhamento de imagem e som por marcadores (quadro branco + bipe juntos) e
ganho pelo pico. Validam o mecanismo, não arte nem lip sync."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.exports.ffmpeg import stream_durations
from alterlife.jobs import service as jobs
from alterlife.jobs.worker import Worker
from alterlife.timeline import final_export, outputs
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import FFMPEG, FFPROBE, needs_ffmpeg
from montagem_autoral_apoio import S, blocos, clipe_tom, importar, linha, obra
from obra_autoral_apoio import cena
from test_corte_fino_api import conferir, gravar

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg
FRAME = 1 / 30


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


@pytest.fixture
def worker(db, store, settings):
    return Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)


# ---------------------------------------------------------------- apoio


def _obra(client, db, store, tmp_path, path=None, segundos=6):
    e = obra(db, store, lambda e: [cena(e, "A", segundos)])
    bid = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, bid, path or clipe_tom(tmp_path, "a", 6.0, trechos=[(0.3, 5.7)]))
    return e.project_id, bid


def _cortar(client, pid, bid, i=None, o=None, g=0.0, note=None):
    c = conferir(client, pid, bid, i, o, g)
    assert c["ok"], c
    return gravar(
        client, pid, bid, c, i=i, o=o, g=g, note=note or ("conferido no teste" if c["risks"] else None)
    )


def _restaurar(client, pid, bid):
    return gravar(client, pid, bid, action="restore")


def _previa(client, worker, db, pid, body: dict | None = None) -> dict:
    r = client.post(f"/api/projects/{pid}/assembly/preview", json=body)
    assert r.status_code == 202, r.text
    if not r.json()["reused"]:
        assert worker.run_once() == r.json()["job_id"]
    job = jobs.get_job(db, r.json()["job_id"])
    assert job.status == "succeeded", (job.error_code, job.error)
    return next(o for o in linha(client, pid)["outputs"] if o["job_id"] == job.id)


def _marcar(client, pid) -> dict:
    t = linha(client, pid)
    body = {
        "expected_timeline_sha256": t["timeline_sha256"],
        "acknowledged_junctions": [j["key"] for j in t["new_junctions"]],
    }
    r = client.post(f"/api/projects/{pid}/assembly/final", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _mp4(client, worker, db, pid) -> dict:
    t = linha(client, pid)
    r = client.post(
        f"/api/projects/{pid}/assembly/final-mp4",
        json={"expected_snapshot_sha256": t["snapshots"]["adaptation"]},
    )
    assert r.status_code == 202, r.text
    assert worker.run_once() == r.json()["job_id"]
    job = jobs.get_job(db, r.json()["job_id"])
    assert job.status == "succeeded", (job.error_code, job.error)
    return next(o for o in linha(client, pid)["outputs"] if o["job_id"] == job.id)


def _saida(client, pid, output_id) -> dict:
    return next(o for o in linha(client, pid)["outputs"] if o["id"] == output_id)


def _caminho(db, store, output_id) -> Path:
    with db.read() as conn:
        row = conn.execute(
            "SELECT project_id, relative_path FROM assembly_outputs WHERE id = ?", (output_id,)
        ).fetchone()
    return store.project_dir(row["project_id"]) / row["relative_path"]


def _trocar_mesmo_tamanho_e_data(path: Path) -> bytes:
    """Troca bytes no meio do arquivo sem mudar o tamanho e devolve a data (mtime_ns) anterior."""
    original = path.read_bytes()
    st = path.stat()
    middle = len(original) // 2
    changed = (
        original[:middle] + bytes(b ^ 0xFF for b in original[middle : middle + 64]) + original[middle + 64 :]
    )
    path.write_bytes(changed)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    after = path.stat()
    assert (after.st_size, after.st_mtime_ns) == (st.st_size, st.st_mtime_ns)
    return original


def _devolver(path: Path, original: bytes) -> None:
    st = path.stat()
    path.write_bytes(original)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))


def _quadros_brancos(path: Path) -> list[float]:
    run = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-an", "-vf",
         "signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    times, current = [], None
    for line in run.stdout.splitlines():
        found = re.search(r"pts_time:([\d.]+)", line)
        if found:
            current = float(found.group(1))
        elif "YAVG=" in line and current is not None and float(line.split("=")[1]) > 128:
            times.append(current)
    return times


def _bipes(path: Path) -> list[float]:
    run = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af",
         "aresample=48000,asetnsamples=n=1600:p=0,astats=metadata=1:reset=1,"
         "ametadata=print:key=lavfi.astats.Overall.Peak_level:file=-", "-f", "null", "-"],
        capture_output=True, text=True, timeout=120, check=True,
    )  # fmt: skip
    times, current = [], None
    for line in run.stdout.splitlines():
        found = re.search(r"pts_time:([\d.]+)", line)
        if found:
            current = float(found.group(1))
        elif "Peak_level=" in line and current is not None:
            value = line.split("=")[1]
            if value not in ("-inf", "inf") and float(value) > -40:
                times.append(current)
    return times


def _agrupar(times: list[float]) -> list[float]:
    """Início de cada grupo de tempos vizinhos (um marcador pode cair em dois blocos de análise)."""
    out: list[float] = []
    for t in sorted(times):
        if not out or t - out[-1] > 0.2:
            out.append(t)
    return out


def _pico(path: Path, start: float, duration: float) -> float:
    run = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostats", "-ss", f"{start}", "-t", f"{duration}", "-i", str(path),
         "-af", "volumedetect", "-vn", "-f", "null", "-"],
        capture_output=True, text=True, timeout=60, check=True,
    )  # fmt: skip
    return float(re.search(r"max_volume: (-?[\d.]+) dB", run.stderr).group(1))


# ---------------------------------------------------------------- render


def test_argumentos_sem_ajuste_iguais_aos_ouros(client, db, store, tmp_path) -> None:
    """Sem ajuste, nenhuma cadeia nova aparece (os ouros completos estão em test_montagem_perfis e
    test_montagem_fina_ouro)."""
    from test_montagem_fina_ouro import estado, obra_de_referencia

    e = obra_de_referencia(client, db, store, tmp_path)
    data, _, _ = estado(db, store, e.project_id, tmp_path)
    for argv in data["args"].values():
        joined = " ".join(argv)
        assert (
            "trim=start=" not in joined
            and "atrim=start=" not in joined
            and "volume=" not in joined.replace("volume=enable", "")
        )


def test_previa_com_corte_alinha_video_e_audio(client, db, store, worker, tmp_path) -> None:
    path = clipe_tom(tmp_path, "marcas", 6.0, amplitude=0.5, marcadores=[1.0, 2.5, 4.0])
    pid, bid = _obra(client, db, store, tmp_path, path=path)
    _cortar(client, pid, bid, 400_000, 4_700_000)
    out = _previa(client, worker, db, pid)
    target = _caminho(db, store, out["id"])
    durations = stream_durations(FFPROBE, target)
    assert (
        abs(durations["video_us"] - 4_300_000) <= 34_000 and abs(durations["audio_us"] - 4_300_000) <= 34_000
    )
    video, audio = _agrupar(_quadros_brancos(target)), _agrupar(_bipes(target))
    assert len(video) == 3 and len(audio) == 3, (video, audio)
    for expected, v, a in zip((0.6, 2.1, 3.6), video, audio, strict=True):
        assert abs(v - expected) <= FRAME + 0.001, (v, expected)
        assert abs(a - expected) <= FRAME + 0.001, (a, expected)
        assert abs(v - a) <= FRAME + 0.001, (v, a)


def test_ganho_mais_6_db_medido_em_fonte_sintetica(client, db, store, worker, tmp_path) -> None:
    sem_volume = {"normalize_audio": False}  # F2-23: sem o volume padronizado, o nível medido é o do ajuste
    neutro, _ = _obra(client, db, store, tmp_path, path=clipe_tom(tmp_path, "tom0", 6.0, amplitude=0.1))
    out0 = _previa(client, worker, db, neutro, sem_volume)
    assert abs(_pico(_caminho(db, store, out0["id"]), 0.5, 5.0) - (-20.0)) <= 0.5  # 0 dB = a fonte
    pid, bid = _obra(client, db, store, tmp_path, path=clipe_tom(tmp_path, "tom6", 6.0, amplitude=0.1))
    _cortar(client, pid, bid, None, None, 6.0)
    out = _previa(client, worker, db, pid, sem_volume)
    assert abs(_pico(_caminho(db, store, out["id"]), 0.5, 5.0) - (-14.0)) <= 0.5


def test_mp4_final_com_corte_tem_a_duracao_montada_e_passa_na_conferencia(
    client, db, store, worker, tmp_path
) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    _cortar(client, pid, bid, 400_000, 4_700_000, note="ouvi: o som de 4,7 a 5,7 s é ruído")
    _marcar(client, pid)
    out = _mp4(client, worker, db, pid)
    assert out["current"] and out["checks"]["ok"] and abs(out["checks"]["video_us"] - 4_300_000) <= 34_000
    with db.read() as conn:
        manifest = json.loads(conn.execute("SELECT manifest_json FROM assembly_outputs WHERE id = ?",
                                           (out["id"],)).fetchone()[0])  # fmt: skip
    assert (
        manifest["snapshot"]["duration_us"] == 4_300_000
        and manifest["snapshot"]["blocks"][0]["edit"]["in_us"] == 400_000
    )


def test_corte_antes_do_prepare_do_final_da_stale_snapshot_sem_arquivo(
    client, db, store, worker, tmp_path
) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    _marcar(client, pid)
    t = linha(client, pid)
    r = client.post(
        f"/api/projects/{pid}/assembly/final-mp4",
        json={"expected_snapshot_sha256": t["snapshots"]["adaptation"]},
    )
    assert r.status_code == 202
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
    worker.run_once()
    job = jobs.get_job(db, r.json()["job_id"])
    assert (job.status, job.error_code) == ("failed", "stale_snapshot")
    assert not (store.project_dir(pid) / "montagem" / "finais").is_dir() or not list(
        (store.project_dir(pid) / "montagem" / "finais").glob("*.mp4")
    )


def test_corte_durante_a_previa_vai_para_o_historico_com_os_insumos_usados(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    r = client.post(f"/api/projects/{pid}/assembly/preview", json=None)
    real = final_export.render_montage

    def during(*a, **kw):
        _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
        return real(*a, **kw)

    monkeypatch.setattr(final_export, "render_montage", during)
    worker.run_once()
    assert jobs.get_job(db, r.json()["job_id"]).status == "succeeded"
    out = next(o for o in linha(client, pid)["outputs"] if o["kind"] == "preview")
    assert out["changed_during_render"] and not out["current"]
    with db.read() as conn:
        manifest = json.loads(conn.execute("SELECT manifest_json FROM assembly_outputs WHERE id = ?",
                                           (out["id"],)).fetchone()[0])  # fmt: skip
    assert "edit" not in manifest["snapshot"]["blocks"][0] and manifest["snapshot"]["duration_us"] == 6 * S


def test_corte_durante_o_mp4_final_nao_vira_atual_e_o_anterior_continua_baixavel(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    _marcar(client, pid)
    primeiro = _mp4(client, worker, db, pid)
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
    _marcar(client, pid)
    real = final_export.render_montage

    def during(*a, **kw):
        _cortar(client, pid, bid, 0, 4 * S, note="ouvi de novo")
        return real(*a, **kw)

    monkeypatch.setattr(final_export, "render_montage", during)
    segundo = _mp4(client, worker, db, pid)
    assert segundo["changed_during_render"] and not segundo["current"]
    assert not _saida(client, pid, primeiro["id"])["current"]
    r = client.get(f"/api/assembly-outputs/{primeiro['id']}/file?download=true")
    assert r.status_code == 200 and r.content[4:8] == b"ftyp"


# ---------------------------------------------------------------- MF-P3: regra única de “atual”


def test_ciclo_a_b_a_reativa_as_saidas_da_montagem_a(client, db, store, worker, tmp_path) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    previa_a, marca_a = _previa(client, worker, db, pid), _marcar(client, pid)
    t = linha(client, pid)
    assert _saida(client, pid, previa_a["id"])["current"] and t["final"]["id"] == marca_a["id"]
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")  # B
    previa_b, marca_b = _previa(client, worker, db, pid), _marcar(client, pid)
    assert (
        not _saida(client, pid, previa_a["id"])["current"]
        and not _saida(client, pid, marca_a["id"])["current"]
    )
    assert (
        _saida(client, pid, previa_b["id"])["current"] and linha(client, pid)["final"]["id"] == marca_b["id"]
    )
    _restaurar(client, pid, bid)  # A de novo
    t = linha(client, pid)
    assert _saida(client, pid, previa_a["id"])["current"] and _saida(client, pid, marca_a["id"])["current"]
    assert (
        not _saida(client, pid, previa_b["id"])["current"]
        and not _saida(client, pid, marca_b["id"])["current"]
    )
    assert t["final"]["id"] == marca_a["id"]  # a marcação compatível, não a mais nova
    eligibility = outputs.export_eligibility(db, store, pid, None)
    assert eligibility.ok and eligibility.final_id == marca_a["id"]
    out = _mp4(client, worker, db, pid)  # o prepare confere tudo de novo
    with db.read() as conn:
        manifest = json.loads(conn.execute("SELECT manifest_json FROM assembly_outputs WHERE id = ?",
                                           (out["id"],)).fetchone()[0])  # fmt: skip
    assert out["current"] and manifest["final_id"] == marca_a["id"]


def test_restaurar_nao_reativa_saida_com_arquivo_ausente_ou_alterado(
    client, db, store, worker, tmp_path
) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    previa_a = _previa(client, worker, db, pid)
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
    _caminho(db, store, previa_a["id"]).unlink()  # ausente
    _restaurar(client, pid, bid)
    s = _saida(client, pid, previa_a["id"])
    assert not s["current"] and s["file_state"] == "ausente" and "arquivo ausente" in s["label"]
    # alterado com a data nova (controle de “data diferente”)
    pid2, bid2 = _obra(client, db, store, tmp_path, path=clipe_tom(tmp_path, "b", 6.0, trechos=[(0.3, 5.7)]))
    previa = _previa(client, worker, db, pid2)
    _cortar(client, pid2, bid2, 0, 5 * S, note="ouvi")
    path = _caminho(db, store, previa["id"])
    data = path.read_bytes()
    path.write_bytes(data[:100] + bytes([data[100] ^ 1]) + data[101:])
    _restaurar(client, pid2, bid2)
    s = _saida(client, pid2, previa["id"])
    assert not s["current"] and s["file_state"] == "alterado" and "arquivo alterado" in s["label"]


def test_restaurar_nao_reativa_quando_outra_fonte_mudou(client, db, store, worker, tmp_path) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    previa_a, marca_a = _previa(client, worker, db, pid), _marcar(client, pid)
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
    r = client.put(f"/api/projects/{pid}/timeline/blocks/{bid}/audio", json={"policy": "mute"})  # outra fonte
    assert r.status_code == 200
    _restaurar(client, pid, bid)
    assert (
        not _saida(client, pid, previa_a["id"])["current"]
        and not _saida(client, pid, marca_a["id"])["current"]
    )
    assert not outputs.export_eligibility(db, store, pid, None).ok


def test_saida_mudou_durante_a_montagem_nunca_volta_a_ser_atual(
    client, db, store, worker, tmp_path, monkeypatch
) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    r = client.post(f"/api/projects/{pid}/assembly/preview", json=None)
    real = final_export.render_montage

    def during(*a, **kw):
        _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
        return real(*a, **kw)

    monkeypatch.setattr(final_export, "render_montage", during)
    worker.run_once()
    out = next(o for o in linha(client, pid)["outputs"] if o["job_id"] == r.json()["job_id"])
    assert out["changed_during_render"]
    monkeypatch.setattr(final_export, "render_montage", real)
    _restaurar(client, pid, bid)  # a montagem volta a ser a do snapshot congelado dela
    assert not _saida(client, pid, out["id"])["current"]


def test_elegibilidade_sem_marcacao_compativel_responde_como_hoje(client, db, store, tmp_path) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    assert outputs.export_eligibility(db, store, pid, None).code == "not_final"
    _marcar(client, pid)
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
    e = outputs.export_eligibility(db, store, pid, None)
    assert (e.ok, e.code) == (False, "stale_snapshot") and "marque como final de novo" in e.message


def test_projetos_com_video_mesmas_saidas_atuais_sem_o_ciclo(client, db, store, piloto) -> None:  # noqa: F811
    from test_saidas_snapshot import _marcar as marcar_video  # marcação nova num projeto com vídeo
    from test_saidas_snapshot import _piloto_completo

    _piloto_completo(client, db, store, piloto)
    antiga = marcar_video(client, piloto)
    mark = marcar_video(client, piloto)
    t = linha(client, piloto)
    assert t["final"]["id"] == mark["id"] and t["final"]["current"]  # a mais recente, como antes
    e = outputs.export_eligibility(db, store, piloto, "original")
    assert e.ok and e.final_id == mark["id"] and antiga["id"] != mark["id"]


# ---------------------------------------------------------------- MF-P3-C: os bytes, não os metadados


def test_ciclo_a_b_a_nao_reativa_saida_trocada_com_mesmo_tamanho_e_data(
    client, db, store, worker, tmp_path
) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    previa_a, marca_a = _previa(client, worker, db, pid), _marcar(client, pid)
    mp4_a = _mp4(client, worker, db, pid)
    assert _saida(client, pid, mp4_a["id"])[
        "current"
    ]  # lido e atual (qualquer cache estaria preenchido aqui)
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")  # B
    path = _caminho(db, store, mp4_a["id"])
    original = _trocar_mesmo_tamanho_e_data(path)
    _restaurar(client, pid, bid)  # A
    s = _saida(client, pid, mp4_a["id"])
    assert not s["current"] and s["file_state"] == "alterado"
    assert _saida(client, pid, previa_a["id"])["current"] and _saida(client, pid, marca_a["id"])["current"]
    _devolver(path, original)
    assert _saida(client, pid, mp4_a["id"])["current"]  # controle intacto


def test_entrega_recusa_bytes_trocados_com_mesmo_tamanho_e_data(client, db, store, worker, tmp_path) -> None:
    pid, _ = _obra(client, db, store, tmp_path)
    out = _previa(client, worker, db, pid)
    url = f"/api/assembly-outputs/{out['id']}/file"
    ok = client.get(url)
    assert ok.status_code == 200 and ok.content[4:8] == b"ftyp"
    ranged = client.get(url, headers={"Range": "bytes=0-99"})
    assert ranged.status_code == 206 and len(ranged.content) == 100 and ranged.content == ok.content[:100]
    path = _caminho(db, store, out["id"])
    original = _trocar_mesmo_tamanho_e_data(path)
    for kwargs in ({}, {"params": {"download": "true"}}, {"headers": {"Range": "bytes=0-99"}},
                   {"headers": {"If-None-Match": ok.headers.get("etag", "")}}):  # fmt: skip
        r = client.get(url, **kwargs)
        assert r.status_code == 409 and r.json()["detail"]["code"] == "file_changed", kwargs
        assert b"ftyp" not in r.content
    assert client.head(url).status_code == 409
    _devolver(path, original)
    assert client.get(url).status_code == 200  # intacto
    data = path.read_bytes()
    path.write_bytes(data[:100] + bytes([data[100] ^ 1]) + data[101:])  # alterado com data diferente
    assert client.get(url).json()["detail"]["code"] == "file_changed"
    path.unlink()  # ausente
    r = client.get(url)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "file_missing"


def test_entrega_nao_deixa_copias_temporarias(client, db, store, worker, settings, tmp_path) -> None:
    pid, _ = _obra(client, db, store, tmp_path)
    out = _previa(client, worker, db, pid)
    for _ in range(3):
        assert client.get(f"/api/assembly-outputs/{out['id']}/file").status_code == 200
    assert list((settings.data_dir / "tmp" / "entregas").glob("entrega-*")) == []


def test_erro_de_leitura_nao_libera_a_saida(client, db, store, worker, tmp_path, monkeypatch) -> None:
    pid, _ = _obra(client, db, store, tmp_path)
    out = _previa(client, worker, db, pid)
    path = _caminho(db, store, out["id"])
    real_open = Path.open

    def falha(self, *a, **kw):
        if self == path:
            raise OSError("leitura falhou (simulada)")
        return real_open(self, *a, **kw)

    monkeypatch.setattr(Path, "open", falha)
    s = _saida(client, pid, out["id"])
    assert not s["current"] and s["file_state"] == "ilegivel"
    r = client.get(f"/api/assembly-outputs/{out['id']}/file")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "file_unreadable"


def test_so_saidas_compativeis_sao_relidas(client, db, store, worker, tmp_path, monkeypatch) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    previa_a = _previa(client, worker, db, pid)
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
    previa_b = _previa(client, worker, db, pid)
    from alterlife.timeline import file_integrity

    lidos: list[Path] = []
    real = file_integrity.file_state

    def contar(path, size, sha):
        lidos.append(Path(path))
        return real(path, size, sha)

    monkeypatch.setattr(file_integrity, "file_state", contar)
    linha(client, pid)
    assert lidos == [_caminho(db, store, previa_b["id"])]
    linha(client, pid)
    assert len(lidos) == 2  # a cada construção, de novo (sem cache)
    assert _caminho(db, store, previa_a["id"]) not in lidos


def test_saida_sem_snapshot_e_entregue_como_hoje(client, db, store, settings, piloto, monkeypatch) -> None:  # noqa: F811
    with db.transaction() as conn:  # uma prévia antiga, sem snapshot (D-F2-4)
        folder = store.project_dir(piloto) / "montagem" / "previas"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "previa-antiga.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 100)
        conn.execute(
            "INSERT INTO assembly_outputs (id, project_id, kind, complete, timeline_sha256, manifest_json, relative_path, "
            "sha256, size_bytes, job_id, actor, created_at) VALUES ('o-antiga', ?, 'preview', 0, 'x', "
            "'{\"file_name\": \"previa-antiga.mp4\"}', 'montagem/previas/previa-antiga.mp4', 'nao-confere', 112, NULL, "
            "'Coletex', '2026-10-01T00:00:00Z')",
            (piloto,),
        )
    from alterlife.timeline import file_integrity

    monkeypatch.setattr(
        file_integrity, "verified_copy", lambda *a, **k: pytest.fail("saída sem snapshot é servida direto")
    )
    r = client.get("/api/assembly-outputs/o-antiga/file")
    assert r.status_code == 200 and r.content[4:8] == b"ftyp"


def test_f2_i1_dos_insumos_continua_igual(client, db, store, worker, tmp_path) -> None:
    from test_exportacao_final import resultado, trocar_antes_do_prepare

    pid, bid = _obra(client, db, store, tmp_path)
    _cortar(client, pid, bid, 0, 5 * S, note="ouvi")
    r = client.post(f"/api/projects/{pid}/assembly/preview", json=None)
    before, _, _ = trocar_antes_do_prepare(db, store, pid, tmp_path)
    worker.run_once()
    job = jobs.get_job(db, r.json()["job_id"])
    assert (job.status, job.error_code) == ("failed", "input_changed")
    assert resultado(db, before["id"]) == before


from test_prompts import piloto  # noqa: E402,F401 - fixture (piloto com vídeo)
