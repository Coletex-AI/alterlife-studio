"""Banco de movimentos do Influencer (F2-26): importar vídeo curto local, aparar, direitos (“só pesquisa” nunca vai
para um post), compatibilidade básica, miniatura e folha; post com movimento guiado e o pacote de entrada. Vídeos
sintéticos do FFmpeg (lavfi)."""

from __future__ import annotations

import hashlib
import io
import json
import uuid
import zipfile

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import ImportRejected, InvalidOperation, RevisionConflict
from alterlife.domain.influencer import MotionPatch, PostWrite
from alterlife.domain.swaps import SwapPropose
from alterlife.influencer import motions, posts, swaps
from alterlife.storage.media import sha256_file
from influencer_apoio import ACTOR, approved_influencer, audio_streams, make_clip
from midia_sintetica import needs_ffmpeg

pytestmark = needs_ffmpeg
BASE = "http://127.0.0.1:8811"


def _import(db, store, settings, project_id, clip, rights="own", performer="Ana (adulta, autorizou por escrito)",
            **over):  # fmt: skip  # noqa: ANN001
    args = {"original_name": clip.name, "title": "Giro do bigode", "kind": "danca", "rights": rights,
            "origin": "gravado no estúdio em 08/10/2026", "performer": performer, "rights_note": ""}  # fmt: skip
    args.update(over)
    return motions.import_motion(db, store, settings, project_id, clip, actor=ACTOR, **args)


def _patch(db, store, settings, motion, **fields):  # noqa: ANN001
    data = MotionPatch.model_validate({"expected_revision": motion.revision, **fields})
    return motions.update_motion(db, store, settings, motion.id, data, ACTOR)


def _guided(db, store, project_id, entity_id, motion, post_id=None, expected=0, **over):  # noqa: ANN001
    data = {"expected_revision": expected, "entity_id": entity_id, "profile_revision": 1, "route": "guided_motion",
            "motion_id": motion.id, "motion_revision": motion.revision, "hook": "Gira o bigode no 1º segundo.",
            "caption": "Desafio do bigode."}  # fmt: skip
    data.update(over)
    return posts.save_post(db, store, project_id, post_id, PostWrite.model_validate(data), ACTOR)


def test_importa_guarda_original_e_prepara_trecho_sem_audio(db, store, settings, tmp_path):
    project_id, _, _ = approved_influencer(db, store)
    clip = make_clip(tmp_path / "danca.mp4", 6)
    motion = _import(db, store, settings, project_id, clip)
    assert motion.original_sha256 == sha256_file(clip)[0] and motion.has_audio and not motion.keep_audio
    assert (motion.trim_start_us, motion.trim_end_us) == (0, motion.duration_us)
    assert motion.derived.revision == 1 and motion.derived.sheet_frames == 12
    trecho, mime = motions.motion_file(db, store, motion.id, "trecho")
    assert mime == "video/mp4" and sha256_file(trecho)[0] == motion.derived.trim_sha256
    assert audio_streams(trecho) == 0  # guardado sem a música até alguém escolher manter
    for which in ("miniatura", "folha"):
        path, mime = motions.motion_file(db, store, motion.id, which)
        assert mime == "image/jpeg" and path.read_bytes()[:2] == b"\xff\xd8"
    # Corpo inteiro ainda não conferido: impede; uma pessoa, sem cortes e pessoa anônima (T60) só avisam.
    assert not motion.compat.usable and motion.compat.duration_ok and motion.compat.aspect_ok
    assert any("corpo inteiro" in b for b in motion.compat.blockers)
    assert motion.checks.anonymous_person is None
    ok = _patch(
        db, store, settings, motion,
        checks={"full_body": True, "single_person": True, "no_cuts": True, "anonymous_person": True},
    )  # fmt: skip
    assert ok.compat.usable and ok.compat.warnings == [] and ok.revision == 2
    assert ok.derived.revision == 1  # conferência não refaz o trecho


def test_aparar_refaz_derivados_e_zera_a_conferencia(db, store, settings, tmp_path):
    project_id, _, _ = approved_influencer(db, store)
    motion = _import(db, store, settings, project_id, make_clip(tmp_path / "longo.mp4", 14))
    assert motion.trim_end_us == 10_000_000 and motion.compat.duration_ok
    checked = _patch(db, store, settings, motion, checks={"full_body": True})
    with pytest.raises(RevisionConflict):
        _patch(db, store, settings, motion, trim_start_us=1_000_000)
    trimmed = _patch(
        db, store, settings, checked, trim_start_us=2_000_000, trim_end_us=4_000_000, keep_audio=True
    )
    assert trimmed.revision == 3 and trimmed.derived.revision == 3 and trimmed.checks.full_body is None
    assert not trimmed.compat.duration_ok and not trimmed.compat.usable
    path, _ = motions.motion_file(db, store, motion.id, "trecho")
    assert path.name == "trecho-r3.mp4" and audio_streams(path) == 1
    assert (path.parent / "trecho-r1.mp4").is_file()  # o derivado anterior fica (histórico)
    with pytest.raises(InvalidOperation):
        _patch(db, store, settings, trimmed, trim_end_us=motion.duration_us + 1)
    assert [r.revision for r in motions.motion_revisions(db, motion.id)] == [3, 2, 1]


def test_horizontal_e_nao_video(db, store, settings, tmp_path):
    project_id, _, _ = approved_influencer(db, store)
    wide = _import(db, store, settings, project_id, make_clip(tmp_path / "deitado.mp4", 5, size="256x144"))
    assert not wide.compat.aspect_ok and any("16:9" in b for b in wide.compat.blockers)
    junk = tmp_path / "nota.mp4"
    junk.write_bytes(b"isto nao e video")
    with pytest.raises(ImportRejected):
        _import(db, store, settings, project_id, junk)
    assert len(motions.list_motions(db, project_id)) == 1
    folder = store.project_dir(project_id) / "influencer" / "movimentos"
    assert len(list(folder.iterdir())) == 1  # o recusado não deixou pasta


def test_so_pesquisa_fica_visivel_mas_nunca_vai_para_post(db, store, settings, tmp_path):
    """Aceite 2 do MVP1: o legal é selecionável; o “só pesquisa” aparece, impedido, com o motivo."""
    project_id, entity_id, _ = approved_influencer(db, store)
    legal = _import(db, store, settings, project_id, make_clip(tmp_path / "nosso.mp4", 5))
    legal = _patch(db, store, settings, legal, checks={"full_body": True})
    research = _import(db, store, settings, project_id, make_clip(tmp_path / "reel.mp4", 5), rights="research_only",
                       performer="", origin="https://exemplo.invalid/reel")  # fmt: skip
    research = _patch(db, store, settings, research, checks={"full_body": True})
    listed = {m.id: m for m in motions.list_motions(db, project_id)}
    assert listed[legal.id].compat.usable
    assert not listed[research.id].compat.usable
    assert listed[research.id].compat.blockers == [
        "Só pesquisa: guardado para estudo, nunca vai para um post."
    ]
    with pytest.raises(InvalidOperation) as caught:
        _guided(db, store, project_id, entity_id, research)
    assert caught.value.code == "motion_research_only"

    post = _guided(db, store, project_id, entity_id, legal)
    assert post.ready and post.motion_revision == legal.revision
    # Direito revisto para “só pesquisa” depois: o post continua ligado (histórico), deixa de estar pronto e não
    # pode ser apontado para a revisão nova; editar só o texto continua possível.
    revoked = _patch(db, store, settings, legal, rights="research_only", note="licença não confirmada")
    after = posts.get_post(db, store, post.id)
    assert not after.ready and any("mudou" in b for b in after.blockers)
    assert any("Só pesquisa" in b for b in after.blockers)
    edited = _guided(db, store, project_id, entity_id, legal, post_id=post.id, expected=1, hook="Novo gancho")
    assert edited.revision == 2 and not edited.ready
    with pytest.raises(InvalidOperation) as caught:
        _guided(db, store, project_id, entity_id, revoked, post_id=post.id, expected=2)
    assert caught.value.code == "motion_research_only"


@pytest.mark.parametrize("engine", ["simulado", "flow_omni"])
def test_referencia_de_terceiro_entra_em_post_e_troca_sem_licenca(settings, db, store, tmp_path, engine):
    project_id, entity_id, _ = approved_influencer(db, store)
    client = TestClient(create_app(settings), base_url=BASE)
    clip = make_clip(tmp_path / "terceiro.mp4", 6)
    origin = "https://exemplo.invalid/video — Autor de teste — 10/10/2026"
    response = client.post(
        f"/api/projects/{project_id}/influencer-motions",
        params={"titulo": "Dança de terceiro", "tipo": "danca", "direitos": "third_party", "origem": origin, "arquivo": clip.name},
        content=clip.read_bytes(), headers={"Content-Type": "application/octet-stream"},
    )
    assert response.status_code == 201, response.text
    imported = response.json()
    assert imported["rights"] == "third_party" and imported["origin"] == origin
    assert imported["rights_note"] == "" and imported["performer"] == ""
    checked = client.patch(f"/api/influencer-motions/{imported['id']}", json={
        "expected_revision": 1, "checks": {"full_body": True, "single_person": True, "no_cuts": True, "anonymous_person": True},
    }).json()
    assert checked["compat"]["usable"] and checked["compat"]["warnings"] == []
    motion = motions.get_motion(db, imported["id"])
    post = _guided(db, store, project_id, entity_id, motion, ai_label="Rótulo IA explícito do teste.")
    assert post.ready and post.full_caption == "Desafio do bigode.\n\nRótulo IA explícito do teste."
    proposal = swaps.propose(db, store, settings, project_id, SwapPropose(
        id=str(uuid.uuid4()), post_id=post.id, motion_id=motion.id, motion_revision=motion.revision,
        people=[{"entity_id": entity_id, "profile_revision": 1, "replace": "a pessoa que dança"}], engine=engine,
    ), "Agente de teste", "agent")
    assert proposal["state"] == "awaiting_confirmation" and proposal["review"] == "candidate"
    with db.read() as conn:
        revisions = conn.execute("SELECT revision,snapshot_json FROM influencer_motion_revisions WHERE motion_id=? ORDER BY revision", (motion.id,)).fetchall()
        assert [(row["revision"], json.loads(row["snapshot_json"])["origin"]) for row in revisions] == [(1, origin), (2, origin)]
    changed = _patch(db, store, settings, motion, rights="research_only")
    with pytest.raises(InvalidOperation) as error:
        _guided(db, store, project_id, entity_id, changed)
    assert error.value.code == "motion_research_only"


def test_api_importa_posta_e_baixa_pacote_rastreavel(settings, db, store, tmp_path):
    """Aceite 4 do MVP1: o pacote de entrada leva revisões, hashes, direitos e roteiro; só sai de post pronto."""
    project_id, entity_id, refs = approved_influencer(db, store)
    client = TestClient(create_app(settings), base_url=BASE)
    clip = make_clip(tmp_path / "driver.mp4", 4)
    created = client.post(
        f"/api/projects/{project_id}/influencer-motions",
        params={"titulo": "Giro", "tipo": "danca", "direitos": "own", "quem": "Ana (adulta, autorizou)",
                "origem": "gravado por nós", "arquivo": "driver.mp4"},
        content=clip.read_bytes(), headers={"Content-Type": "application/octet-stream"},
    )  # fmt: skip
    assert created.status_code == 201, created.text
    motion = created.json()
    assert (
        client.get(f"/api/influencer-motions/{motion['id']}/files/folha").headers["content-type"]
        == "image/jpeg"
    )
    missing_rights = client.post(
        f"/api/projects/{project_id}/influencer-motions", params={"titulo": "x", "tipo": "danca"},
        content=clip.read_bytes(),
    )  # fmt: skip
    assert missing_rights.status_code == 422
    patched = client.patch(f"/api/influencer-motions/{motion['id']}",
                           json={"expected_revision": 1, "checks": {"full_body": True}}).json()  # fmt: skip

    body = {"entity_id": entity_id, "profile_revision": 1, "route": "image_to_video", "hook": "Gancho."}
    still = client.post(f"/api/projects/{project_id}/influencer-posts", json=body).json()
    body.update(route="guided_motion", motion_id=motion["id"], motion_revision=patched["revision"],
                caption="Desafio do bigode", ai_label="Personagem virtual criado com IA.")  # fmt: skip
    post = client.post(f"/api/projects/{project_id}/influencer-posts", json=body)
    assert post.status_code == 201 and post.json()["ready"], post.text
    post = post.json()
    assert post["full_caption"] == "Desafio do bigode\n\nPersonagem virtual criado com IA."

    package = client.get(f"/api/influencer-posts/{post['id']}/package.zip")
    assert package.status_code == 200 and package.headers["content-type"] == "application/zip"
    archive = zipfile.ZipFile(io.BytesIO(package.content))
    manifest = json.loads(archive.read("manifesto.json"))
    assert (
        manifest["format"] == "dramatika.influencer_post_input/1" and "Nada foi enviado" in manifest["notice"]
    )
    assert manifest["influencer"]["profile_revision"] == 1 and manifest["post"]["hook_0_2s"] == "Gancho."
    assert [i["role"] for i in manifest["images"]] == ["mestra", "perfil", "corpo_inteiro"]
    assert {i["reference_id"] for i in manifest["images"]} == set(refs.values())
    for image in manifest["images"]:
        assert set(archive.namelist()) >= {image["file"]}
    trecho = archive.read("movimento/trecho.mp4")
    assert hashlib.sha256(trecho).hexdigest() == manifest["motion"]["trim_sha256"]

    assert hashlib.sha256(trecho).hexdigest() == manifest["motion"]["trim_sha256"]
    assert "Gancho (0–2 s)" in archive.read("roteiro.md").decode("utf-8")

    # Movimento mudou: o post deixa de estar pronto e o pacote é recusado com o motivo.
    client.patch(f"/api/influencer-motions/{motion['id']}",
                 json={"expected_revision": patched["revision"], "rights": "research_only"})  # fmt: skip
    refused = client.get(f"/api/influencer-posts/{post['id']}/package.zip")
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "post_not_ready"
    assert still["ready"]
    events = [h["event_kind"] for h in client.get(f"/api/projects/{project_id}/history").json()]
    assert "influencer_post_package" in events and "influencer_motion_imported" in events
