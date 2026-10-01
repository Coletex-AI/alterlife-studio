"""Exportações (JSON/Markdown/SRT/zip), leitura MP4 e cópia de compatibilidade."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import zipfile

import pytest

from alterlife.domain.errors import InvalidOperation, ToolUnavailable
from alterlife.domain.models import BlockPatch, SegmentPatch, SubjectType
from alterlife.exports.storyboard import (
    export_names,
    markdown_text,
    review_package_bytes,
    srt_text,
    storyboard_document,
)
from alterlife.imports.pilot import import_pilot
from alterlife.media.compat import create_compat_copy, media_file
from alterlife.media.ffmpeg import probe_ffmpeg
from alterlife.media.mp4 import probe_mp4
from alterlife.projects.service import get_workspace, project_history
from alterlife.storyboard.service import (
    approve_subject,
    delete_segment,
    split_block,
    update_block,
    update_segment,
)
from conftest import PILOT

ACTOR = "Revisor de teste"
HAS_FFMPEG = shutil.which("ffmpeg") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="FFmpeg não instalado neste ambiente")


@pytest.fixture
def pilot(db, store):
    return import_pilot(db, store, PILOT, mode="link").project_id


# ------------------------------------------------------------- SRT


def test_srt_do_piloto_recem_importado_e_identico_ao_original(db, store, pilot):
    exported = srt_text(get_workspace(db, store, pilot)).encode("utf-8")
    assert exported == (PILOT / "transcricao_whisper.srt").read_bytes()


def test_fala_que_cruza_limite_continua_unica_no_srt(db, store, pilot):
    ws = get_workspace(db, store, pilot)
    # Divide o bloco 02 no meio de "Same shape, same face..." (5,76–9,28 s).
    split_block(db, ws.blocks[1].id, 1, 7_000_000, ACTOR)
    text = srt_text(get_workspace(db, store, pilot))
    assert text.count("Skinnier than me.") == 1
    assert text.count("Same shape, same face, same number, but skinnier.") == 1
    assert text.count(" --> ") == 31


def test_srt_reflete_edicao_e_exclusao(db, store, pilot):
    ws = get_workspace(db, store, pilot)
    update_segment(db, ws.segments[22].id, 1, SegmentPatch(text="Seven?!"), ACTOR)
    delete_segment(db, ws.segments[23].id, 1, ACTOR)
    text = srt_text(get_workspace(db, store, pilot))
    assert "Seven?!" in text and "Seven come here." not in text
    assert text.count(" --> ") == 30
    assert text.splitlines()[-3] == "30"


# ------------------------------------------------------------- JSON e Markdown


def test_json_mantem_ids_e_tempos(db, store, pilot):
    ws = get_workspace(db, store, pilot)
    doc = storyboard_document(ws)
    assert doc["schema"] == "alterlife.storyboard/1" and doc["time_unit"] == "microseconds"
    assert [b["id"] for b in doc["blocks"]] == [b.id for b in ws.blocks]
    assert doc["blocks"][0]["source_end_us"] == 5_500_000 and doc["blocks"][0]["source_end_s"] == "5.5"
    segment_ids = [s["id"] for s in doc["segments"]]
    assert len(segment_ids) == len(set(segment_ids)) == 31
    referenced = {sid for b in doc["blocks"] for sid in b["transcript_segment_ids"]}
    assert referenced == set(segment_ids)
    skinnier = next(s for s in doc["segments"] if s["text"] == "Skinnier than me.")
    assert skinnier["block_ids"] == [doc["blocks"][0]["id"], doc["blocks"][1]["id"]]
    assert doc["provenance"][0]["flags"]["original_anchor_images_recovered"] is False
    json.dumps(doc)  # serializável


def test_markdown_mostra_estado_incertezas_e_referencias(db, store, pilot):
    ws = get_workspace(db, store, pilot)
    approve_subject(db, SubjectType.STORYBOARD_BLOCK, ws.blocks[0].id, 1, ACTOR)
    update_block(db, ws.blocks[2].id, 1, BlockPatch(title="Frascos de soro"), ACTOR)
    text = markdown_text(get_workspace(db, store, pilot))
    assert "## 01 — 0,00–5,50 s — Cartaz e semelhança" in text
    assert f"aprovado na revisão 1 por {ACTOR}" in text
    assert "## 03 — 16,50–21,50 s — Frascos de soro" in text and "rascunho (editado, sem decisão)" in text
    assert "também no bloco 02" in text
    assert "Não interpretar o produto fictício como tratamento real" in text
    assert "blocos editoriais aproximados" in text


def test_nomes_de_exportacao_incluem_revisoes(db, store, pilot):
    names = export_names(get_workspace(db, store, pilot))
    assert names["srt"].endswith("-sb1-tr1.transcricao.srt")


def test_pacote_de_revisao_zip(db, store, pilot):
    data = review_package_bytes(db, store, pilot)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = set(archive.namelist())
        assert {"storyboard.json", "storyboard.md", "transcricao.srt", "LEIA-ME.txt"} <= names
        assert len([n for n in names if n.startswith("frames/")]) == 35
        assert "midia/referencia.mp4" in names
        video = archive.read("midia/referencia.mp4")
        assert hashlib.sha256(video).hexdigest() == get_workspace(db, store, pilot).media[0].sha256
        doc = json.loads(archive.read("storyboard.json"))
        assert len(doc["blocks"]) == 12


# ------------------------------------------------------------- mídia


def test_leitor_mp4_confere_com_o_piloto():
    info = probe_mp4(PILOT / "referencia.mp4")
    assert info.duration_us == 69_400_000
    assert info.codecs == "hvc1.1.6.L186, mp4a.40.5"
    assert (info.video.width, info.video.height, str(info.video.fps)) == (576, 1024, "30")
    assert (info.audio.sample_rate, info.audio.channels) == (44100, 2)


@needs_ffmpeg
def test_leitor_mp4_confere_com_ffprobe():
    probe = json.loads(
        subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration", "-of", "json",
             str(PILOT / "referencia.mp4")],
            capture_output=True, text=True, check=True,
        ).stdout
    )  # fmt: skip
    info = probe_mp4(PILOT / "referencia.mp4")
    assert {s["codec_name"] for s in probe["streams"]} == {info.video.codec, info.audio.codec}
    assert round(float(probe["format"]["duration"]) * 1_000_000) == info.duration_us


def test_ffmpeg_ausente_e_diagnostico_legitimo(db, store, pilot, tmp_path):
    status = probe_ffmpeg(str(tmp_path / "nao-existe" / "ffmpeg.exe"))
    assert not status.available and "não existe" in status.problem
    original = get_workspace(db, store, pilot).media[0]
    with pytest.raises(ToolUnavailable):
        create_compat_copy(
            db,
            store,
            media_id=original.id,
            format_id="h264_aac_mp4",
            ffmpeg_path=str(tmp_path / "nao-existe" / "ffmpeg.exe"),
            timeout_s=60,
            reason=None,
            actor=ACTOR,
        )
    assert len(get_workspace(db, store, pilot).media) == 1


def test_formato_desconhecido_e_recusado(db, store, pilot):
    original = get_workspace(db, store, pilot).media[0]
    with pytest.raises(InvalidOperation):
        create_compat_copy(
            db,
            store,
            media_id=original.id,
            format_id="mkv_qualquer",
            ffmpeg_path=None,
            timeout_s=60,
            reason=None,
            actor=ACTOR,
        )


@needs_ffmpeg
def test_ffmpeg_detectado_com_codificadores():
    status = probe_ffmpeg(None)
    assert status.available and status.version
    assert status.encoders["libx264"] and status.encoders["aac"]


@needs_ffmpeg
def test_copia_h264_aac_preserva_original_e_registra_proveniencia(db, store, pilot):
    original = get_workspace(db, store, pilot).media[0]
    before = hashlib.sha256((PILOT / "referencia.mp4").read_bytes()).hexdigest()
    copy, created = create_compat_copy(
        db,
        store,
        media_id=original.id,
        format_id="h264_aac_mp4",
        ffmpeg_path=None,
        timeout_s=600,
        reason={"navegador": "teste", "hevc": ""},
        actor=ACTOR,
    )
    assert created and copy.role == "compat_copy" and copy.derived_from_id == original.id
    assert copy.codecs.startswith("avc1.") and "mp4a.40.2" in copy.codecs
    assert abs(copy.measured_duration_us - 69_400_000) < 100_000
    assert copy.provenance["original_sha256"] == original.sha256
    assert "<original>" in copy.provenance["arguments"] and copy.provenance["tool_version"]
    assert copy.provenance["reason"] == {"navegador": "teste", "hevc": ""}
    path, mime = media_file(db, store, copy.id)
    assert mime == "video/mp4" and path.name == "referencia.compat-h264_aac_mp4.mp4"
    assert "derived" in path.parts
    assert hashlib.sha256((PILOT / "referencia.mp4").read_bytes()).hexdigest() == before
    again, created_again = create_compat_copy(
        db,
        store,
        media_id=original.id,
        format_id="h264_aac_mp4",
        ffmpeg_path=None,
        timeout_s=600,
        reason=None,
        actor=ACTOR,
    )
    assert not created_again and again.id == copy.id
    assert project_history(db, pilot)[0].event_kind == "compat_copy_created"
    with pytest.raises(InvalidOperation):
        create_compat_copy(
            db,
            store,
            media_id=copy.id,
            format_id="vp9_opus_webm",
            ffmpeg_path=None,
            timeout_s=600,
            reason=None,
            actor=ACTOR,
        )


@needs_ffmpeg
def test_copia_vp9_opus_webm(db, store, pilot):
    original = get_workspace(db, store, pilot).media[0]
    copy, created = create_compat_copy(
        db,
        store,
        media_id=original.id,
        format_id="vp9_opus_webm",
        ffmpeg_path=None,
        timeout_s=600,
        reason=None,
        actor=ACTOR,
    )
    assert created and copy.mime_type == "video/webm" and copy.codecs == "vp9, opus"
    path, _ = media_file(db, store, copy.id)
    assert path.read_bytes()[:4] == b"\x1a\x45\xdf\xa3"
    streams = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert sorted(streams) == ["opus", "vp9"]
