"""F2-20: final de um trecho de blocos (projeto com vídeo, áudio original).

Piloto: bloco 01 = 0–5,5 s, 02 = 5,5–16,5 s, 03 = 16,5–21,5 s. A fala “Skinnier than me.” (4,20–5,76 s) atravessa a
emenda 01|02; as falas de 01–02 vão até 14,56 s e a próxima começa em 16,56 s (bloco 03).

- L1: a completude vale só para o trecho (conflitos dos blocos dele, falas ouvidas nele); o final do projeto inteiro
  não muda; o snapshot do trecho só muda com o trecho; o MP4 sai em 720p com o trecho identificado e é entregue por
  cópia conferida.
- L2: fala que continua depois do fim bloqueia até o silêncio confirmado; a marcação atual autoriza recuperá-la
  no trecho imediatamente seguinte, como pré-rolo do original antes da imagem. Sem a marcação, o começo bloqueia."""

from __future__ import annotations

import asyncio
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision, SegmentPatch, SubjectType
from alterlife.jobs import service as jobs
from alterlife.jobs.worker import Worker
from alterlife.mcp.server import build_server
from alterlife.projects.service import get_workspace
from alterlife.storyboard.service import record_decision, update_segment
from alterlife.timeline import outputs as assembly
from alterlife.timeline import segment_final
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import linha
from test_biblioteca import png
from test_montagem import _approve_results, _video
from test_prompts import piloto  # noqa: F401 - fixture (piloto com vídeo)

BASE = "http://127.0.0.1:8742"
S = 1_000_000
CRUZA = 4_200_000  # “Skinnier than me.” (4,20–5,76 s): atravessa 01|02


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _ids(db, store, project, *positions) -> list[str]:
    blocks = {b.position: b.id for b in get_workspace(db, store, project).blocks}
    return [blocks[p] for p in positions]


def _cenas(client, db, store, project, *positions) -> None:
    _approve_results(client, db, store, project, {p: png(9, 16, (p * 20, 80, 120)) for p in positions})


def _aprovar_falas(db, store, project, until_us: int, *, skip: tuple[int, ...] = ()) -> None:
    """Aprova as falas que começam antes de ``until_us`` (menos as que começam em ``skip``)."""
    for seg in get_workspace(db, store, project).segments:
        if seg.start_us < until_us and seg.start_us not in skip:
            record_decision(db, SubjectType.TRANSCRIPT_SEGMENT, seg.id, seg.revision, Decision.APPROVED, "Coletex")


def _conferir(client, project, block_ids, **extra) -> dict:
    r = client.post(f"/api/projects/{project}/assembly/segment-final/check", json={"block_ids": block_ids, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _marcar(client, project, block_ids, *, status=201, **extra) -> dict:
    body = {"block_ids": block_ids, "expected_timeline_sha256": linha(client, project)["timeline_sha256"], **extra}
    r = client.post(f"/api/projects/{project}/assembly/segment-final", json=body)
    assert r.status_code == status, r.text
    return r.json()


def _saida(client, project, output_id) -> dict:
    return next(o for o in linha(client, project)["outputs"] if o["id"] == output_id)


def _fala(db, store, project, start_us):
    return next(s for s in get_workspace(db, store, project).segments if s.start_us == start_us)


# ---------------------------------------------------------------- L1: completude só do trecho


def test_trecho_completo_marca_sem_mexer_no_final_do_projeto(client, db, store, piloto) -> None:  # noqa: F811
    _cenas(client, db, store, piloto, 1, 2)
    _aprovar_falas(db, store, piloto, 16_500_000)  # só as do trecho; as de 03–12 continuam sem aprovação
    whole = linha(client, piloto)
    assert whole["final_blockers"]  # o projeto inteiro continua sem poder ser final
    ids = _ids(db, store, piloto, 1, 2)
    check = _conferir(client, piloto, ids)
    assert check["ok"] and check["blockers"] == [] and check["speech"] == {"total": 6, "approved": 6}
    assert (check["start_us"], check["end_us"], check["block_positions"]) == (0, 16_500_000, [1, 2])
    mark = _marcar(client, piloto, ids)
    assert mark["kind"] == "segment_final" and mark["current"] and mark["snapshot_sha256"] == check["snapshot_sha256"]
    assert mark["label"] == "final do trecho · blocos 01–02"
    assert mark["segment"]["block_ids"] == ids and mark["segment"]["tail_silence_from_us"] is None
    after = linha(client, piloto)
    assert after["final"] is None and _saida(client, piloto, mark["id"])["current"]
    assert assembly.export_eligibility(db, store, piloto, "original").code == "not_final"  # final inteiro intacto
    again = _conferir(client, piloto, ids)
    assert again["final"]["id"] == mark["id"] and again["mp4"] is None


def test_trecho_com_conflito_nao_marca(client, db, store, piloto) -> None:  # noqa: F811
    _cenas(client, db, store, piloto, 1)  # bloco 02 sem cena
    _aprovar_falas(db, store, piloto, 16_500_000)
    ids = _ids(db, store, piloto, 1, 2)
    check = _conferir(client, piloto, ids)
    assert not check["ok"] and check["codes"] == ["missing"]
    refused = _marcar(client, piloto, ids, status=422)["detail"]
    assert refused["code"] == "not_final" and any("Bloco 02" in b for b in refused["blockers"])
    assert _conferir(client, piloto, _ids(db, store, piloto, 1), tail_silence_from_us=CRUZA)["ok"]  # o 01 sozinho


def test_fala_nao_aprovada_dentro_do_trecho_bloqueia(client, db, store, piloto) -> None:  # noqa: F811
    _cenas(client, db, store, piloto, 1, 2)
    _aprovar_falas(db, store, piloto, 16_500_000, skip=(11_960_000,))
    check = _conferir(client, piloto, _ids(db, store, piloto, 1, 2))
    assert check["codes"] == ["speech_not_approved"] and check["speech"] == {"total": 6, "approved": 5}
    assert "5 de 6" in check["blockers"][0]


def test_trecho_que_nao_e_de_vizinhos_e_recusado(client, db, store, piloto) -> None:  # noqa: F811
    r = client.post(
        f"/api/projects/{piloto}/assembly/segment-final/check", json={"block_ids": _ids(db, store, piloto, 1, 3)}
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "segment_not_contiguous"


# ---------------------------------------------------------------- L2: fala que atravessa a borda


def test_fala_que_atravessa_o_fim_fica_fora_com_silencio_confirmado(client, db, store, piloto) -> None:  # noqa: F811
    _cenas(client, db, store, piloto, 1)
    _aprovar_falas(db, store, piloto, CRUZA)  # a fala que atravessa NÃO é aprovada: ela fica fora
    ids = _ids(db, store, piloto, 1)
    crossing = _fala(db, store, piloto, CRUZA)
    check = _conferir(client, piloto, ids)
    assert not check["ok"] and set(check["codes"]) == {"speech_cut_end", "speech_not_approved"}
    assert check["suggested_tail_silence_from_us"] == CRUZA
    assert [s["id"] for s in check["crossing_end"]] == [crossing.id]
    assert any("silencie o original a partir de 4,2" in b for b in check["blockers"])

    silent = _conferir(client, piloto, ids, tail_silence_from_us=CRUZA)
    assert silent["ok"] and [s["id"] for s in silent["silenced_speech"]] == [crossing.id]
    assert silent["speech"] == {"total": 2, "approved": 2} and silent["snapshot_sha256"] != check["snapshot_sha256"]

    body = {"tail_silence_from_us": CRUZA}
    assert _marcar(client, piloto, ids, status=422, **body)["detail"]["code"] == "silence_not_confirmed"
    body["acknowledged_silenced_speech"] = [crossing.id]
    assert _marcar(client, piloto, ids, status=422, **body)["detail"]["code"] == "note_required"
    mark = _marcar(client, piloto, ids, note="a fala fica fora desta parte", **body)
    assert mark["current"] and "original em silêncio a partir de 4,2" in mark["label"]
    assert mark["segment"]["silenced_speech"][0]["id"] == crossing.id
    assert mark["actor"] == "Revisor de teste" and mark["actor_kind"] in ("human", "agent")
    with db.read() as conn:
        row = conn.execute(
            "SELECT summary, actor, details_json FROM history WHERE subject_id = ?", (mark["id"],)
        ).fetchone()
    assert "motivo: a fala fica fora desta parte" in row["summary"] and row["actor"] == "Revisor de teste"
    assert json.loads(row["details_json"])["segment"]["tail_silence_from_us"] == CRUZA


@pytest.mark.parametrize(
    ("tail", "mode"),
    [(4_500_000, "original"), (6_000_000, "original"), (CRUZA, "adaptation")],
    ids=["no-meio-da-fala", "fora-do-ultimo-bloco", "modo-adaptacao"],
)
def test_silencio_invalido_e_recusado(client, db, store, piloto, tail, mode) -> None:  # noqa: F811
    r = client.post(
        f"/api/projects/{piloto}/assembly/segment-final/check",
        json={"block_ids": _ids(db, store, piloto, 1), "tail_silence_from_us": tail, "audio_mode": mode},
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "tail_silence_invalid"


def test_fala_que_comeca_antes_do_trecho_bloqueia(client, db, store, piloto) -> None:  # noqa: F811
    _cenas(client, db, store, piloto, 2)
    _aprovar_falas(db, store, piloto, 16_500_000)
    check = _conferir(client, piloto, _ids(db, store, piloto, 2))
    assert check["codes"] == ["speech_cut_start"] and "cortada no começo" in check["blockers"][0]
    adaptation = _conferir(client, piloto, _ids(db, store, piloto, 2), audio_mode="adaptation")
    assert "speech_cut_start" not in adaptation["codes"]  # sem áudio original, a borda não corta fala


def test_fala_que_passa_a_borda_por_menos_de_0_1_s_fica_no_trecho_seguinte(client, db, store, piloto) -> None:  # noqa: F811
    """V01: “That's a lot of serum…” começando 0,05 s antes do bloco 03 (16,50 s) é ajuste fino dos tempos, como na
    montagem: toca no trecho 03 sem bloquear o começo, e o trecho 01–02 não a conta nem pede silêncio no fim. A partir
    de 0,1 s volta a ser fala que atravessa a borda."""
    seg = _fala(db, store, piloto, 16_560_000)
    update_segment(db, seg.id, seg.revision, SegmentPatch(start_us=16_450_000), "Coletex")
    _cenas(client, db, store, piloto, 1, 2, 3)
    _aprovar_falas(db, store, piloto, 21_500_000)
    antes = _conferir(client, piloto, _ids(db, store, piloto, 1, 2))
    assert antes["ok"] and antes["speech"] == {"total": 6, "approved": 6} and antes["crossing_end"] == []
    assert antes["suggested_tail_silence_from_us"] is None
    depois = _conferir(client, piloto, _ids(db, store, piloto, 3))
    assert "speech_cut_start" not in depois["codes"] and depois["crossing_start"] == []
    assert depois["speech"]["total"] == 2  # ela e “Mind your own business.” (que atravessa o fim do 03)

    seg = _fala(db, store, piloto, 16_450_000)
    update_segment(db, seg.id, seg.revision, SegmentPatch(start_us=16_400_000), "Coletex")
    _aprovar_falas(db, store, piloto, 21_500_000)
    assert [s["id"] for s in _conferir(client, piloto, _ids(db, store, piloto, 3))["crossing_start"]] == [seg.id]
    assert [s["id"] for s in _conferir(client, piloto, _ids(db, store, piloto, 1, 2))["crossing_end"]] == [seg.id]


# ---------------------------------------------------------------- modo de áudio (revisão Codex, P3) e MCP (P1)


def test_adaptacao_sem_audio_da_adaptacao_nao_confere_nem_marca(client, db, store, piloto) -> None:  # noqa: F811
    _cenas(client, db, store, piloto, 1, 2)  # imagens: sem áudio de clipe
    _aprovar_falas(db, store, piloto, 16_500_000)
    ids = _ids(db, store, piloto, 1, 2)
    assert _conferir(client, piloto, ids)["ok"]  # controle: com o original, imagem basta
    check = _conferir(client, piloto, ids, audio_mode="adaptation")
    assert check["codes"] == ["no_adaptation_audio", "no_adaptation_audio"]
    assert "Bloco 01" in check["blockers"][0] and "silêncio" in check["blockers"][0]
    refused = _marcar(client, piloto, ids, status=422, audio_mode="adaptation")["detail"]
    assert refused["code"] == "not_final" and "no_adaptation_audio" in refused["codes"]


@needs_ffmpeg
def test_dupla_voz_do_original_nao_bloqueia_a_adaptacao(client, db, store, piloto, tmp_path) -> None:  # noqa: F811
    _approve_results(client, db, store, piloto, {1: _video(tmp_path, "b1.mp4", 5.5)})  # vídeo com áudio
    (b1,) = _ids(db, store, piloto, 1)
    r = client.put(f"/api/projects/{piloto}/timeline/blocks/{b1}/audio", json={"policy": "generated"})
    assert r.status_code == 200, r.text
    assert any(i["kind"] == "double_voice" for i in linha(client, piloto)["issues"])
    _aprovar_falas(db, store, piloto, 5_500_000)
    original = _conferir(client, piloto, [b1], tail_silence_from_us=CRUZA)
    assert original["codes"] == ["double_voice"]  # controle: com o original somado, continua bloqueando
    check = _conferir(client, piloto, [b1], audio_mode="adaptation")
    assert check["ok"] and check["codes"] == []
    mark = _marcar(client, piloto, [b1], audio_mode="adaptation")
    assert mark["kind"] == "segment_final" and mark["audio_mode"] == "adaptation" and mark["current"]
    assert segment_final.segment_export_eligibility(db, store, piloto, mark["id"]).ok
    r = client.post(
        f"/api/projects/{piloto}/assembly/segment-final-mp4",
        json={"final_id": mark["id"], "expected_snapshot_sha256": mark["snapshot_sha256"]},
    )
    assert r.status_code == 202, r.text
    assert jobs.get_job(db, r.json()["job_id"]).params["audio_mode"] == "adaptation"


def test_mcp_check_segment_so_le(settings, db, store, piloto) -> None:  # noqa: F811
    _cenas(TestClient(create_app(settings), base_url=BASE), db, store, piloto, 1)
    _aprovar_falas(db, store, piloto, CRUZA)
    (b1,) = _ids(db, store, piloto, 1)
    server = build_server(settings, db=db, store=store)

    async def go():
        from mcp import Client  # noqa: PLC0415

        async with Client(server) as mcp:
            tools = {t.name: t for t in (await mcp.list_tools()).tools}
            result = await mcp.call_tool(
                "check_segment", {"project_id": piloto, "block_ids": [b1], "tail_silence_from_us": CRUZA}
            )
            return tools, result

    with db.read() as conn:
        before = conn.execute("SELECT COUNT(*) FROM assembly_outputs").fetchone()[0]
    tools, result = asyncio.run(go())
    assert "check_segment_final" not in tools and tools["check_segment"].annotations.read_only_hint is True
    assert not result.is_error, result.content
    check = result.structured_content["check"]
    assert check["ok"] and check["silenced_speech"][0]["start_us"] == CRUZA
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM assembly_outputs").fetchone()[0] == before


# ---------------------------------------------------------------- snapshot do trecho


def test_snapshot_do_trecho_muda_so_com_o_trecho(client, db, store, piloto) -> None:  # noqa: F811
    _cenas(client, db, store, piloto, 1, 2)
    _aprovar_falas(db, store, piloto, 70 * S)
    ids = _ids(db, store, piloto, 1, 2)
    mark = _marcar(client, piloto, ids)
    whole_before = linha(client, piloto)["snapshots"]["original"]
    outside = _fala(db, store, piloto, 25_080_000)  # bloco 05
    record_decision(db, SubjectType.TRANSCRIPT_SEGMENT, outside.id, outside.revision, Decision.REVOKED, "Coletex")
    (b3,) = _ids(db, store, piloto, 3)
    r = client.put(f"/api/projects/{piloto}/timeline/blocks/{b3}/audio", json={"policy": "generated"})
    assert r.status_code == 200, r.text
    assert linha(client, piloto)["snapshots"]["original"] != whole_before  # o projeto inteiro mudou…
    assert _saida(client, piloto, mark["id"])["current"]  # …o trecho, não
    assert segment_final.segment_export_eligibility(db, store, piloto, mark["id"]).ok
    inside = _fala(db, store, piloto, 11_960_000)
    record_decision(db, SubjectType.TRANSCRIPT_SEGMENT, inside.id, inside.revision, Decision.REVOKED, "Coletex")
    assert not _saida(client, piloto, mark["id"])["current"]
    assert segment_final.segment_export_eligibility(db, store, piloto, mark["id"]).code == "stale_snapshot"
    r = client.post(
        f"/api/projects/{piloto}/assembly/segment-final-mp4",
        json={"final_id": mark["id"], "expected_snapshot_sha256": mark["snapshot_sha256"]},
    )
    assert r.status_code == 422 and r.json()["detail"]["code"] == "stale_snapshot"


# ---------------------------------------------------------------- MP4 do trecho


@needs_ffmpeg
def test_mp4_do_trecho_em_720p_com_silencio_no_fim_e_entrega_conferida(
    client, db, store, settings, piloto  # noqa: F811
) -> None:
    from test_previa_autoral import _pico_db

    _cenas(client, db, store, piloto, 1)
    _aprovar_falas(db, store, piloto, CRUZA)
    ids = _ids(db, store, piloto, 1)
    crossing = _fala(db, store, piloto, CRUZA)
    mark = _marcar(
        client, piloto, ids, tail_silence_from_us=CRUZA, acknowledged_silenced_speech=[crossing.id],
        note="fala fica para a parte 2",
    )  # fmt: skip
    r = client.post(
        f"/api/projects/{piloto}/assembly/segment-final-mp4",
        json={"final_id": mark["id"], "expected_snapshot_sha256": mark["snapshot_sha256"]},
    )
    assert r.status_code == 202, r.text
    worker = Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)
    assert worker.run_once() == r.json()["job_id"]
    job = jobs.get_job(db, r.json()["job_id"])
    assert job.status == "succeeded", (job.error_code, job.error_detail)
    out = next(o for o in linha(client, piloto)["outputs"] if o["kind"] == "segment_final_mp4")
    assert out["current"] and out["checks"]["ok"] and (out["checks"]["width"], out["checks"]["height"]) == (720, 1280)
    assert out["label"].startswith("MP4 final do trecho (720p) · bloco 01 · original em silêncio")
    assert out["file_name"].startswith("mp4-final-trecho-01-01-720p-") and out["segment"]["end_us"] == 5_500_000
    assert abs(out["measured"]["video_us"] - 5_500_000) <= 40_000
    assert linha(client, piloto)["final"] is None  # nada do final inteiro
    with db.read() as conn:
        relative = conn.execute("SELECT relative_path FROM assembly_outputs WHERE id = ?", (out["id"],)).fetchone()[0]
    path = store.project_dir(piloto) / relative
    assert _pico_db(path, 0.5, 3.4) > -50  # fala do original antes do silêncio
    assert _pico_db(path, 4.3, 1.1) < -80  # silêncio a partir de 4,2 s até o fim
    got = client.get(f"/api/assembly-outputs/{out['id']}/file")
    assert got.status_code == 200 and hashlib.sha256(got.content).hexdigest() == out["sha256"]


def test_pre_rolo_exige_marcacao_atual_do_vizinho_e_aprovacao_das_falas(
    client, db, store, piloto  # noqa: F811
) -> None:
    _cenas(client, db, store, piloto, 1, 2)
    _aprovar_falas(db, store, piloto, 16_500_000, skip=(CRUZA,))
    crossing = _fala(db, store, piloto, CRUZA)
    first, second = _ids(db, store, piloto, 1), _ids(db, store, piloto, 2)
    assert "speech_cut_start" in _conferir(client, piloto, second)["codes"]
    parent = _marcar(
        client, piloto, first, tail_silence_from_us=CRUZA, acknowledged_silenced_speech=[crossing.id],
        note="fala inteira na parte seguinte",
    )
    unapproved = _conferir(client, piloto, second)
    assert unapproved["pre_roll_us"] == 1_300_000 and unapproved["codes"] == ["speech_not_approved"]
    assert unapproved["speech"] == {"total": 4, "approved": 3}
    record_decision(db, SubjectType.TRANSCRIPT_SEGMENT, crossing.id, crossing.revision, Decision.APPROVED, "Coletex")
    # Aprovar a fala muda o snapshot que guardava a exclusão: renovar a autorização do trecho anterior.
    assert "speech_cut_start" in _conferir(client, piloto, second)["codes"]
    parent = _marcar(
        client, piloto, first, tail_silence_from_us=CRUZA, acknowledged_silenced_speech=[crossing.id],
        note="fala revisada inteira na parte seguinte",
    )
    check = _conferir(client, piloto, second)
    assert check["ok"] and check["crossing_start"] == []
    assert check["audio_start_us"] == CRUZA and check["pre_roll_us"] == 1_300_000
    assert check["duration_us"] == 12_300_000
    assert check["recovery"]["previous_final_id"] == parent["id"]
    assert [s["id"] for s in check["recovered_speech"]] == [crossing.id]
    child = _marcar(client, piloto, second)
    assert _saida(client, piloto, child["id"])["current"]
    assert segment_final.segment_export_eligibility(db, store, piloto, child["id"]).ok
    adaptation = _conferir(client, piloto, second, audio_mode="adaptation")
    assert adaptation["pre_roll_us"] == 0 and adaptation["recovered_speech"] == []
    # Revogar a fala recuperada invalida a autorização anterior e o final que dependia dela.
    record_decision(db, SubjectType.TRANSCRIPT_SEGMENT, crossing.id, crossing.revision, Decision.REVOKED, "Coletex")
    stale = _conferir(client, piloto, second)
    assert stale["pre_roll_us"] == 0 and set(stale["codes"]) == {"speech_cut_start", "speech_not_approved"}
    assert not _saida(client, piloto, child["id"])["current"]
    assert segment_final.segment_export_eligibility(db, store, piloto, child["id"]).code == "stale_snapshot"


def test_pre_rolo_recupera_tambem_fala_inteira_silenciada_antes_da_borda(
    client, db, store, piloto  # noqa: F811
) -> None:
    _cenas(client, db, store, piloto, 1, 2)
    ws = get_workspace(db, store, piloto)
    other = min(ws.segments, key=lambda s: s.start_us)
    update_segment(db, other.id, other.revision, SegmentPatch(start_us=4_300_000, end_us=5_200_000), "Coletex")
    _aprovar_falas(db, store, piloto, 16_500_000)
    first, second = _ids(db, store, piloto, 1), _ids(db, store, piloto, 2)
    crossing = _fala(db, store, piloto, CRUZA)
    _marcar(
        client, piloto, first, tail_silence_from_us=CRUZA,
        acknowledged_silenced_speech=[crossing.id, other.id], note="duas falas na parte seguinte",
    )
    check = _conferir(client, piloto, second)
    assert check["ok"]
    assert {s["id"] for s in check["recovered_speech"]} == {crossing.id, other.id}
    assert check["speech"] == {"total": 5, "approved": 5}


@needs_ffmpeg
@pytest.mark.parametrize("first_media", ["image", "video"])
def test_mp4_recupera_inicio_da_fala_e_mantem_imagem_sincronizada(
    client, db, store, settings, piloto, tmp_path, first_media  # noqa: F811
) -> None:
    import subprocess

    from midia_sintetica import FFPROBE, make_video
    from test_previa_autoral import _pico_db

    _cenas(client, db, store, piloto, 1)
    if first_media == "image":
        _cenas(client, db, store, piloto, 2)
    else:
        video = make_video(tmp_path / "primeiro.mp4", [("cinza", 1), ("cores", 10)])
        _approve_results(client, db, store, piloto, {2: video.read_bytes()})
    _aprovar_falas(db, store, piloto, 16_500_000)
    first, second = _ids(db, store, piloto, 1), _ids(db, store, piloto, 2)
    crossing = _fala(db, store, piloto, CRUZA)
    _marcar(
        client, piloto, first, tail_silence_from_us=CRUZA,
        acknowledged_silenced_speech=[crossing.id], note="fala inteira na próxima parte",
    )
    mark = _marcar(client, piloto, second)
    started = client.post(
        f"/api/projects/{piloto}/assembly/segment-final-mp4",
        json={"final_id": mark["id"], "expected_snapshot_sha256": mark["snapshot_sha256"], "normalize_audio": False},
    )
    assert started.status_code == 202, started.text
    worker = Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)
    assert worker.run_once() == started.json()["job_id"]
    job = jobs.get_job(db, started.json()["job_id"])
    assert job.status == "succeeded", (job.error_code, job.error_detail)
    out = next(o for o in linha(client, piloto)["outputs"] if o["kind"] == "segment_final_mp4")
    assert out["current"] and out["checks"]["ok"]
    assert abs(out["measured"]["video_us"] - 12_300_000) <= 34_000
    with db.read() as conn:
        relative = conn.execute("SELECT relative_path FROM assembly_outputs WHERE id = ?", (out["id"],)).fetchone()[0]
    path = store.project_dir(piloto) / relative
    assert _pico_db(path, 0.1, 0.9) > -50  # início recuperado, antes do movimento do primeiro bloco
    ffmpeg = str(FFPROBE).replace("ffprobe", "ffmpeg")
    def pixel(at):
        run = subprocess.run(
            [ffmpeg, "-v", "error", "-ss", str(at), "-i", str(path), "-frames:v", "1",
             "-vf", "scale=1:1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
            capture_output=True, check=True,
        )
        return tuple(run.stdout)
    initial, after = pixel(0.3), pixel(1.5)
    assert max(initial) > 100  # imagem da cena, não preto, desde o pré-rolo
    assert max(abs(a - b) for a, b in zip(initial, after, strict=True)) <= 3
    if first_media == "video":
        assert max(abs(a - b) for a, b in zip(initial, pixel(2.6), strict=True)) > 20  # movimento só depois


@needs_ffmpeg
def test_pre_rolo_em_cadeia_desloca_silencio_do_fim_e_snapshots(
    client, db, store, settings, piloto  # noqa: F811
) -> None:
    from test_previa_autoral import _pico_db

    speech = _fala(db, store, piloto, 16_560_000)
    update_segment(db, speech.id, speech.revision, SegmentPatch(start_us=16_200_000), "Coletex")
    _cenas(client, db, store, piloto, 1, 2, 3, 4)
    _aprovar_falas(db, store, piloto, 70 * S)
    first, second = _ids(db, store, piloto, 1), _ids(db, store, piloto, 2)
    crossing = _fala(db, store, piloto, CRUZA)
    _marcar(
        client, piloto, first, tail_silence_from_us=CRUZA,
        acknowledged_silenced_speech=[crossing.id], note="fala na parte 2",
    )
    mark = _marcar(
        client, piloto, second, tail_silence_from_us=16_200_000,
        acknowledged_silenced_speech=[speech.id], note="fala na parte 3",
    )
    third = _ids(db, store, piloto, 3, 4)
    check = _conferir(client, piloto, third)
    assert check["ok"] and check["pre_roll_us"] == 300_000
    assert check["recovery"]["previous_final_id"] == mark["id"]
    child = _marcar(client, piloto, third)
    assert _saida(client, piloto, child["id"])["current"]
    started = client.post(
        f"/api/projects/{piloto}/assembly/segment-final-mp4",
        json={"final_id": mark["id"], "expected_snapshot_sha256": mark["snapshot_sha256"]},
    )
    assert started.status_code == 202, started.text
    worker = Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)
    assert worker.run_once() == started.json()["job_id"]
    job = jobs.get_job(db, started.json()["job_id"])
    assert job.status == "succeeded", (job.error_code, job.error_detail)
    out = next(o for o in linha(client, piloto)["outputs"] if o["kind"] == "segment_final_mp4")
    with db.read() as conn:
        relative = conn.execute("SELECT relative_path FROM assembly_outputs WHERE id = ?", (out["id"],)).fetchone()[0]
    path = store.project_dir(piloto) / relative
    assert _pico_db(path, 0.1, 0.9) > -50
    assert _pico_db(path, 12.05, 0.2) < -80  # 16,2 − 4,2: silêncio deslocado pelo pré-rolo
    assert _saida(client, piloto, child["id"])["current"]  # MP4 do pai não altera a dependência
