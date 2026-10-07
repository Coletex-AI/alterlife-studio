"""C12 (Parte 1 da novela): o `speech_cut` da fala GERADA segue o modo de áudio realmente montado.

Origem: `pesquisa/integracao-f220-2026-10-07/DIAGNOSTICO-C12-SPEECH-CUT.md`. O conflito era emitido sem olhar a política
de áudio do bloco nem o modo da entrega. No modo original com o clipe `mute`, o áudio do clipe não entra no render
(`exports/ffmpeg.py`), então a fala gerada cortada não é ouvida e não deve bloquear o final. O que fica igual:
- a ocorrência bruta continua na linha do tempo compartilhada (`issues`, `final_blockers`, `complete`);
- continua bloqueando no modo adaptação e no modo original com o áudio do clipe liberado (`preserve`/`generated`);
- prévia do trecho, final do trecho e final do projeto inteiro (marcar e exportar) concordam.

Piloto sintético: bloco 01 = 0–5,5 s com vídeo de 8 s com áudio; a fala medida do clipe é posta em 7,8 s só no banco
temporário do teste (o tom sintético não é medido como fala), como a C12 (8,35 s num bloco que usa 8,06 s)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision, SubjectType
from alterlife.projects.service import get_workspace
from alterlife.storyboard.service import record_decision
from alterlife.timeline import outputs as assembly
from midia_sintetica import needs_ffmpeg
from test_biblioteca import png
from test_montagem import _approve_results, _video
from test_prompts import piloto  # noqa: F401 - fixture (piloto com vídeo, 12 blocos)

FALA_GERADA_ATE = 7_800_000


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url="http://127.0.0.1:8742")


def _montar(client, db, store, project, tmp_path, policy: str, *, todos: bool = False) -> list[str]:
    """Bloco 01 com vídeo e fala gerada passando do bloco; 02 (ou 02–12) com imagem; falas aprovadas."""
    media = {1: _video(tmp_path, "c.mp4", 8.0, audio=True)}
    media.update({p: png(9, 16, (p * 20, 80, 120)) for p in (range(2, 13) if todos else (2,))})
    _approve_results(client, db, store, project, media)
    with db.transaction() as conn:
        conn.execute(
            "UPDATE generation_results SET speech_end_us = ?, has_audio = 1 WHERE project_id = ? AND media_kind = 'video'",
            (FALA_GERADA_ATE, project),
        )
    until = None if todos else 16_500_000
    for seg in get_workspace(db, store, project).segments:
        if until is None or seg.start_us < until:
            record_decision(
                db, SubjectType.TRANSCRIPT_SEGMENT, seg.id, seg.revision, Decision.APPROVED, "teste"
            )
    ids = [c["block_id"] for c in client.get(f"/api/projects/{project}/timeline").json()["clips"]]
    r = client.put(
        f"/api/projects/{project}/timeline/blocks/{ids[0]}/audio", json={"policy": policy, "note": "teste"}
    )
    assert r.status_code == 200, r.text
    return ids


def _check(client, project, ids, mode) -> dict:
    r = client.post(
        f"/api/projects/{project}/assembly/segment-final/check", json={"block_ids": ids, "audio_mode": mode}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _bruto(client, project) -> dict:
    tl = client.get(f"/api/projects/{project}/timeline").json()
    cut = [i for i in tl["issues"] if i["kind"] == "speech_cut"]
    assert (
        len(cut) == 1 and cut[0]["message"] in tl["final_blockers"] and not tl["complete"]
    )  # ocorrência bruta
    return tl


# ---------------------------------------------------------------- final do trecho e prévia do trecho


@needs_ffmpeg
def test_trecho_original_com_clipe_mudo_nao_bloqueia(client, db, store, piloto, tmp_path) -> None:  # noqa: F811
    ids = _montar(client, db, store, piloto, tmp_path, "mute")
    tl = _bruto(client, piloto)
    check = _check(client, piloto, ids[:2], "original")
    assert check["ok"] and "speech_cut" not in check["codes"], check["codes"]
    from alterlife.domain.assembly import TimelineView  # noqa: PLC0415

    view, _, _ = assembly.preview_segment(TimelineView.model_validate(tl), ids[:2], "original")
    assert view.complete and not [i for i in view.issues if i.kind == "speech_cut"]


@needs_ffmpeg
def test_trecho_adaptacao_continua_bloqueando(client, db, store, piloto, tmp_path) -> None:  # noqa: F811
    ids = _montar(client, db, store, piloto, tmp_path, "mute")
    _bruto(client, piloto)
    check = _check(client, piloto, ids[:2], "adaptation")
    assert not check["ok"] and "speech_cut" in check["codes"]


@needs_ffmpeg
@pytest.mark.parametrize("policy", ["preserve", "generated"])
def test_trecho_original_audio_liberado_bloqueia(client, db, store, piloto, tmp_path, policy) -> None:  # noqa: F811
    ids = _montar(client, db, store, piloto, tmp_path, policy)
    _bruto(client, piloto)
    check = _check(client, piloto, ids[:2], "original")
    assert not check["ok"] and "speech_cut" in check["codes"]


# ---------------------------------------------------------------- final do projeto inteiro: marcar e exportar


@needs_ffmpeg
def test_final_inteiro_concorda_com_o_trecho(client, db, store, piloto, tmp_path) -> None:  # noqa: F811
    _montar(client, db, store, piloto, tmp_path, "mute", todos=True)
    tl = _bruto(client, piloto)
    assert tl["final_blockers_by_mode"]["original"] == []
    assert any("fala do vídeo gerado" in b for b in tl["final_blockers_by_mode"]["adaptation"])
    # adaptação: o áudio gerado tocaria cortado → recusa
    refused = client.post(f"/api/projects/{piloto}/assembly/final",
                          json={"expected_timeline_sha256": tl["timeline_sha256"], "audio_mode": "adaptation"})  # fmt: skip
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "not_final"
    # original com o clipe mudo: marca, e o MP4 fica elegível no mesmo modo (o `prepare` usa a mesma elegibilidade)
    marked = client.post(f"/api/projects/{piloto}/assembly/final",
                         json={"expected_timeline_sha256": tl["timeline_sha256"], "audio_mode": "original"})  # fmt: skip
    assert marked.status_code == 201, marked.text
    assert assembly.export_eligibility(db, store, piloto, "original").ok
    assert assembly.export_eligibility(db, store, piloto, "adaptation").code in (
        "audio_mode_mismatch",
        "not_final",
    )


@needs_ffmpeg
def test_final_inteiro_original_audio_liberado_bloqueia(client, db, store, piloto, tmp_path) -> None:  # noqa: F811
    _montar(client, db, store, piloto, tmp_path, "preserve", todos=True)
    tl = _bruto(client, piloto)
    assert tl["final_blockers_by_mode"]["original"]
    refused = client.post(f"/api/projects/{piloto}/assembly/final",
                          json={"expected_timeline_sha256": tl["timeline_sha256"], "audio_mode": "original"})  # fmt: skip
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "not_final"
