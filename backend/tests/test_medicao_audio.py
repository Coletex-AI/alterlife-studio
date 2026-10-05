"""Fase 2, Tarefa 2 (MF1): classificação do som de um clipe, em ordem fixa e com resultado exato.

1 sem_trilha → 2 nao_medido → 3 muda (nenhuma janela a −60 dBFS ou mais; inclui o silêncio digital) → 4 continuo
(p90 − p10 < 12 dB) → 5 som_ate (fim pela energia; não reconhece fala) → 6 muda por só estalos isolados.
A medição antiga (``last_sound_us``, ``speech_end_us``) não muda. Piso do envelope atual: −100 dB (``FLOOR_DB``)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from alterlife.analysis.audio import FLOOR_DB
from alterlife.production.audio_measure import SILENCE_ABS_DB, classify_sound, measure_sound
from alterlife.production.flow import last_sound_us, speech_end_us
from midia_sintetica import FFMPEG, make_video, needs_ffmpeg
from test_prompts import piloto  # noqa: F401 - fixture (piloto com a Biblioteca aprovada)

W = 50_000  # janela de 50 ms, como o envelope


def test_piso_do_envelope_e_o_limite_de_silencio_fixados() -> None:
    assert FLOOR_DB == -100.0  # se mudar, os casos abaixo precisam ser revistos
    assert SILENCE_ABS_DB == -60.0


def test_sem_trilha_vem_antes_de_tudo() -> None:
    m = classify_sound([-20.0] * 40, W, has_audio=False)
    assert (m.status, m.end_us) == ("sem_trilha", None)


def test_erro_de_extracao_e_nao_medido_com_motivo() -> None:
    m = classify_sound(None, W, has_audio=True, error="extracao_falhou")
    assert (m.status, m.reason, m.end_us) == ("nao_medido", "extracao_falhou", None)
    assert classify_sound([], W, has_audio=True).status == "nao_medido"


def test_silencio_digital_e_muda_e_nao_continuo() -> None:
    m = classify_sound([FLOOR_DB] * 120, W, has_audio=True)
    assert (m.status, m.reason) == ("muda", "abaixo_de_menos_60")
    assert m.p90_db - m.p10_db == 0  # a mesma faixa zero do som contínuo; a ordem decide


def test_som_constante_audivel_e_continuo() -> None:
    m = classify_sound([-20.0] * 120, W, has_audio=True)
    assert (m.status, m.end_us) == ("continuo", None)


def test_sinal_baixo_constante_e_continuo() -> None:
    assert classify_sound([-52.0] * 120, W, has_audio=True).status == "continuo"


def test_ruido_de_fundo_constante_do_teste_legado_e_continuo() -> None:
    assert last_sound_us([-54.0] * 10, 100_000) is None  # legado inalterado
    assert classify_sound([-54.0] * 10, 100_000, has_audio=True).status == "continuo"


def test_sinal_abaixo_de_menos_60_e_muda() -> None:
    assert classify_sound([-65.0] * 120, W, has_audio=True).status == "muda"


def test_tom_com_pausas_e_som_ate_o_fim_do_ultimo_trecho() -> None:
    db = [FLOOR_DB] * 30 + [-20.0] * 20 + [FLOOR_DB] * 70
    m = classify_sound(db, W, has_audio=True)
    assert (m.status, m.end_us) == ("som_ate", 2_500_000)
    assert m.end_us == last_sound_us(db, W)
    assert m.threshold_db == -44.0  # min(−40, p90 − 24) com p90 = −20


def test_tom_baixo_com_pausas_e_som_ate() -> None:
    db = [FLOOR_DB] * 30 + [-52.0] * 20 + [FLOOR_DB] * 70
    m = classify_sound(db, W, has_audio=True)
    assert (m.status, m.end_us, m.threshold_db) == ("som_ate", 2_500_000, -76.0)


def test_so_estalos_isolados_e_muda_por_estalos() -> None:
    db = [FLOOR_DB if i % 2 == 0 else -20.0 for i in range(120)]  # nunca 2 seguidas acima do limiar
    m = classify_sound(db, W, has_audio=True)
    assert m.p90_db == -20.0 and m.p90_db - m.p10_db >= 12
    assert (m.status, m.reason, m.end_us) == ("muda", "so_estalos", None)


def test_estalos_raros_sao_continuo() -> None:
    db = [-20.0 if i % 10 == 0 else FLOOR_DB for i in range(120)]  # p90 cai no piso: faixa 0
    m = classify_sound(db, W, has_audio=True)
    assert (m.status, m.p90_db) == ("continuo", FLOOR_DB)  # limite documentado (Contrato 2)


def test_reproduz_a_evidencia_da_revisao() -> None:
    """``revisao-plano-fase2-0fa4254-2026-10-05/audio-em-memoria.json``: as duas entradas que o ``last_sound_us``
    devolve como None (faixa 0) agora têm classes distintas e definidas."""
    silencio = classify_sound([-120.0] * 60, W, has_audio=True)
    constante = classify_sound([-20.0] * 60, W, has_audio=True)
    assert (silencio.status, constante.status) == ("muda", "continuo")
    assert last_sound_us([-120.0] * 60, W) is None and last_sound_us([-20.0] * 60, W) is None
    pausas = [-120.0] * 10 + [-20.0] * 20 + [-120.0] * 30
    assert classify_sound(pausas, W, has_audio=True).end_us == last_sound_us(pausas, W) == 1_500_000


def test_json_tem_versao_e_parametros_e_hash_estavel() -> None:
    db = [FLOOR_DB] * 30 + [-20.0] * 20 + [FLOOR_DB] * 70
    m = classify_sound(db, W, has_audio=True)
    doc = json.loads(m.to_json())
    assert doc["version"] == 1 and doc["status"] == "som_ate" and doc["window_us"] == W
    assert {"peak_db", "p10_db", "p90_db", "threshold_db", "reason", "end_us"} <= set(doc)
    assert m.sha256() == classify_sound(list(db), W, has_audio=True).sha256()


# ---------------------------------------------------------------- com arquivo (FFmpeg)


def _noise(path: Path, seconds: float) -> Path:
    assert FFMPEG is not None
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", str(seconds), "-i",
         "color=c=gray:s=144x256:r=30", "-f", "lavfi", "-t", str(seconds), "-i",
         "anoisesrc=color=pink:amplitude=0.3:sample_rate=16000", "-shortest", "-c:v", "libx264", "-pix_fmt",
         "yuv420p", "-c:a", "aac", str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    return path


@needs_ffmpeg
def test_arquivo_sem_faixa_tom_com_pausa_silencio_e_ruido(settings, tmp_path: Path) -> None:
    sem = make_video(tmp_path / "sem.mp4", [("grade", 3.0)])
    tom = make_video(tmp_path / "tom.mp4", [("grade", 3.0)], audio=[(0.5, 1.5)])
    mudo = make_video(tmp_path / "mudo.mp4", [("grade", 3.0)], audio=[])
    ruido = _noise(tmp_path / "ruido.mp4", 3.0)
    assert measure_sound(sem, settings, 3_000_000, has_audio=False)[0].status == "sem_trilha"
    m, legacy = measure_sound(tom, settings, 3_000_000, has_audio=True)
    assert m.status == "som_ate" and abs(m.end_us - 1_500_000) <= 50_000
    assert legacy == speech_end_us(tom, settings, 3_000_000) == m.end_us  # o fim antigo é o mesmo
    assert measure_sound(mudo, settings, 3_000_000, has_audio=True)[0].status == "muda"
    assert measure_sound(ruido, settings, 3_000_000, has_audio=True)[0].status == "continuo"


def test_sem_ffmpeg_e_nao_medido(settings, tmp_path: Path, monkeypatch) -> None:
    import alterlife.production.audio_measure as module

    monkeypatch.setattr(module, "find_ffmpeg", lambda _settings: None)
    m, legacy = measure_sound(tmp_path / "qualquer.mp4", settings, 1_000_000, has_audio=True)
    assert (m.status, m.reason, legacy) == ("nao_medido", "ffmpeg_ausente", None)


@needs_ffmpeg
def test_speech_end_us_das_linhas_antigas_nao_e_reescrito(
    settings,
    db,
    store,
    piloto,  # noqa: F811 - fixture
    tmp_path: Path,
) -> None:
    """“Medir o áudio de novo” grava só speech_measure_json; o speech_end_us antigo fica como estava."""
    from fastapi.testclient import TestClient

    from alterlife.api.app import create_app
    from alterlife.production.flow import remeasure_sound
    from quadro_aprovado import aprovar_quadro
    from test_flow import _cartaz_com_imagem, _export, _upload

    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:8742")
    aprovar_quadro(client, piloto, prompt.block_id)
    export = _export(client, piloto, media_kind="video", block_ids=[prompt.block_id])
    clip = make_video(tmp_path / "gerado.mp4", [("grade", 3.0)], audio=[(0.2, 2.0)]).read_bytes()
    result = _upload(client, piloto, clip, f"{export['items'][0]['file_prefix']}_t1.mp4").json()["result"]
    with db.transaction() as conn:  # linha como as anteriores à 0034: fim antigo gravado, sem medição nova
        conn.execute(
            "UPDATE generation_results SET speech_end_us = 1234567, speech_measure_json = NULL WHERE id = ?",
            (result["id"],),
        )
    measure = remeasure_sound(db, store, settings, result["id"])
    with db.read() as conn:
        row = conn.execute(
            "SELECT speech_end_us, speech_measure_json FROM generation_results WHERE id = ?", (result["id"],)
        ).fetchone()
    assert row["speech_end_us"] == 1234567
    assert json.loads(row["speech_measure_json"])["status"] == measure.status == "som_ate"


@needs_ffmpeg
def test_importacao_nova_grava_a_medicao_e_o_fim_antigo_igual(
    settings,
    db,
    store,
    piloto,  # noqa: F811 - fixture
    tmp_path: Path,
) -> None:
    from fastapi.testclient import TestClient

    from alterlife.api.app import create_app
    from quadro_aprovado import aprovar_quadro
    from test_flow import _cartaz_com_imagem, _export, _upload

    prompt = _cartaz_com_imagem(db, store, piloto)
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:8742")
    aprovar_quadro(client, piloto, prompt.block_id)
    export = _export(client, piloto, media_kind="video", block_ids=[prompt.block_id])
    path = make_video(tmp_path / "gerado.mp4", [("grade", 3.0)], audio=[(0.2, 2.0)])
    result = _upload(client, piloto, path.read_bytes(), f"{export['items'][0]['file_prefix']}_t1.mp4").json()[
        "result"
    ]
    with db.read() as conn:
        row = conn.execute(
            "SELECT speech_end_us, speech_measure_json, duration_us FROM generation_results WHERE id = ?",
            (result["id"],),
        ).fetchone()
    doc = json.loads(row["speech_measure_json"])
    assert doc["status"] == "som_ate" and doc["end_us"] == row["speech_end_us"]
    assert row["speech_end_us"] == speech_end_us(path, settings, row["duration_us"])
