"""Etapa 6 (montagem, parte sem Windows): linha do tempo canônica, prévia MP4 e pacote para o CapCut.

- a linha do tempo usa o áudio original inteiro (69,4 s no piloto) e os clips aprovados por bloco;
- clip menor que uma fala gera conflito (a fala não é esticada); bloco sem cena impede marcar como final;
- áudio do vídeo: resultado novo preserva o áudio aprovado no lugar do original (padrão); resultado anterior fica
  mudo; somar ao original num bloco com fala é conflito de dupla voz;
- a prévia mantém a duração do áudio original e se chama "prévia incompleta" quando falta algo;
- o pacote CapCut (não é draft nativo) preserva IDs e tempos e, conferido de volta, bate com o projeto.
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.models import Decision, SubjectType
from alterlife.jobs.worker import Worker
from alterlife.projects.service import get_workspace
from alterlife.storyboard.service import record_decision
from alterlife.timeline.jobs import AssemblyHandlers
from midia_sintetica import FFPROBE, make_video, needs_ffmpeg
from quadro_aprovado import aprovar_quadro, identidade_ok
from test_biblioteca import png
from test_prompts import _criar_aprovado, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
S = 1_000_000


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _approve_results(client, db, store, project, media: dict[int, bytes]) -> dict[int, dict]:
    """Prompt aprovado, exportação e resultado aprovado para cada posição de bloco em ``media``."""
    for position in media:
        prompt = _criar_aprovado(db, store, project, position)
        aprovar_quadro(client, project, prompt.block_id)  # o pacote de vídeo fixa o quadro inicial aprovado
    export = client.post(f"/api/projects/{project}/flow/exports", json={}).json()
    prefixes = {i["block_position"]: i["file_prefix"] for i in export["items"]}
    approved = {}
    for position, data in media.items():
        ext = ".png" if data.startswith(b"\x89PNG") else ".mp4"
        uploaded = client.post(
            f"/api/projects/{project}/flow/results",
            content=data,
            headers={"x-nome-arquivo": f"{prefixes[position]}_ok{ext}"},
        )
        assert uploaded.status_code == 201, uploaded.text
        result = uploaded.json()["result"]
        body = {"expected_revision": 1, "decision": "provisional", "note": "teste: uso provisório"}
        if ext == ".png":  # imagem de cena: a conferência de identidade de cada personagem (F2-24)
            body["identity"] = identidade_ok(client, result["id"])
        decided = client.post(f"/api/flow-results/{result['id']}/decision", json=body)
        assert decided.status_code == 200, decided.text
        approved[position] = decided.json()
    return approved


def _block(timeline, position):
    return next(c for c in timeline["clips"] if c["block_position"] == position)


def _video(tmp_path: Path, name: str, seconds: float, audio: bool = True) -> bytes:
    path = make_video(tmp_path / name, [("grade", seconds)], audio=[(0.0, seconds)] if audio else None)
    return path.read_bytes()


def test_sem_resultados_tudo_falta_e_nao_pode_ser_final(client, db, store, piloto):  # noqa: F811
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    ws = get_workspace(db, store, piloto)
    original = next(m for m in ws.media if m.role == "original")
    assert (
        timeline["duration_us"] == original.duration_us and abs(timeline["duration_us"] - 69.4 * S) < 0.1 * S
    )
    assert timeline["audio_source"]["media_id"] == original.id
    assert len(timeline["clips"]) == len(ws.blocks) == 12
    assert all(c["status"] == "missing" and c["fill_us"] > 0 for c in timeline["clips"])
    assert timeline["complete"] is False and timeline["label"] == "prévia incompleta"
    assert sum(1 for i in timeline["issues"] if i["kind"] == "missing") == 12
    refused = client.post(
        f"/api/projects/{piloto}/assembly/final",
        json={"expected_timeline_sha256": timeline["timeline_sha256"]},
    )
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "not_final"
    assert any("sem resultado aprovado" in b for b in refused.json()["detail"]["blockers"])


@needs_ffmpeg
def test_clip_curto_com_fala_e_conflito_e_longo_e_cortado(client, db, store, piloto, tmp_path):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    speaking = next(
        b for b in ws.blocks if b.transcript_segment_ids and b.source_end_us - b.source_start_us > 2 * S
    )
    other = next(b for b in ws.blocks if b.id != speaking.id)
    other_len = (other.source_end_us - other.source_start_us) / S
    _approve_results(
        client, db, store, piloto,
        {speaking.position: _video(tmp_path, "curto.mp4", 0.5), other.position: _video(tmp_path, "longo.mp4", other_len + 1)},
    )  # fmt: skip
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    short = _block(timeline, speaking.position)
    assert short["status"] == "short" and abs(short["source_out_us"] - 0.5 * S) < 0.05 * S
    assert short["fill_us"] == (speaking.source_end_us - speaking.source_start_us) - short["source_out_us"]
    conflict = next(
        i for i in timeline["issues"] if i["block_id"] == speaking.id and i["kind"] == "speech_uncovered"
    )
    assert (
        conflict["severity"] == "conflict" and "não é esticada" in conflict["message"] and conflict["options"]
    )
    long = _block(timeline, other.position)
    assert long["status"] == "ready" and long["fill_us"] == 0
    assert (
        long["source_out_us"] == other.source_end_us - other.source_start_us and long["trimmed_us"] > 0.9 * S
    )
    # Resultado novo: o áudio aprovado do vídeo é preservado por padrão (origem desconhecida sem recibo).
    assert long["audio_policy"] == "preserve" and long["audio_policy_is_default"] is True
    assert "resultado novo" in long["audio_policy_reason"] and long["audio_origin"] == "origem desconhecida"


@needs_ffmpeg
def test_audio_do_video_preservado_por_padrao_e_dupla_voz(client, db, store, piloto, tmp_path):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    speaking = next(b for b in ws.blocks if b.transcript_segment_ids)
    length = (speaking.source_end_us - speaking.source_start_us) / S
    approved = _approve_results(
        client, db, store, piloto, {speaking.position: _video(tmp_path, "v.mp4", length)}
    )
    url = f"/api/projects/{piloto}/timeline/blocks/{speaking.id}/audio"
    clip = _block(client.get(f"/api/projects/{piloto}/timeline").json(), speaking.position)
    # Novo: preserva o áudio aprovado NO LUGAR do original (sem dupla voz automática).
    assert clip["audio_policy"] == "preserve" and clip["audio_policy_is_default"] is True
    timeline = client.put(url, json={"policy": "generated", "note": "efeito sonoro"}).json()
    clip = _block(timeline, speaking.position)
    assert clip["audio_policy"] == "generated" and clip["has_generated_audio"] is True
    assert clip["audio_policy_reason"].startswith("escolhido por")
    assert any(i["kind"] == "double_voice" and i["block_id"] == speaking.id for i in timeline["issues"])
    history = client.get(f"/api/projects/{piloto}/history").json()
    assert history[0]["event_kind"] == "timeline_audio_changed"
    timeline = client.put(url, json={"policy": "mute"}).json()
    assert _block(timeline, speaking.position)["audio_policy"] == "mute"
    assert _block(timeline, speaking.position)["audio_policy_is_default"] is False
    assert not any(i["kind"] == "double_voice" for i in timeline["issues"])
    timeline = client.put(url, json={"policy": "default"}).json()
    assert _block(timeline, speaking.position)["audio_policy"] == "preserve"
    assert _block(timeline, speaking.position)["audio_policy_is_default"] is True

    # Resultado anterior a esta versão (sem padrão gravado): continua mudo — a montagem existente não muda.
    with db.transaction() as conn:
        conn.execute(
            "UPDATE generation_results SET audio_default = NULL WHERE id = ?",
            (approved[speaking.position]["id"],),
        )
    clip = _block(client.get(f"/api/projects/{piloto}/timeline").json(), speaking.position)
    assert clip["audio_policy"] == "mute" and clip["audio_policy_is_default"] is True
    assert "anterior" in clip["audio_policy_reason"]


@needs_ffmpeg
def test_previa_mantem_a_duracao_do_audio_original(client, db, store, settings, piloto, tmp_path):  # noqa: F811
    from alterlife.exports.ffmpeg import stream_durations

    ws = get_workspace(db, store, piloto)
    first, second = sorted(ws.blocks, key=lambda b: b.position)[:2]
    _approve_results(
        client, db, store, piloto,
        {first.position: _video(tmp_path, "a.mp4", 1.0), second.position: png(90, 160, (20, 140, 60))},
    )  # fmt: skip
    started = client.post(f"/api/projects/{piloto}/assembly/preview")
    assert started.status_code == 202 and started.json()["reused"] is False
    worker = Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)
    assert worker.run_once() == started.json()["job_id"]
    job = client.get(f"/api/jobs/{started.json()['job_id']}").json()
    assert job["status"] == "succeeded", job
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    preview = next(o for o in timeline["outputs"] if o["kind"] == "preview")
    assert preview["label"] == "prévia incompleta" and preview["current"] is True
    assert preview["file_name"].startswith("previa-incompleta-")
    expected = timeline["duration_us"]
    assert abs(preview["measured"]["audio_us"] - expected) < 50_000, preview["measured"]
    assert abs(preview["measured"]["video_us"] - expected) < 50_000, preview["measured"]
    content = client.get(f"/api/assembly-outputs/{preview['id']}/file")
    assert content.status_code == 200 and content.headers["content-type"] == "video/mp4"
    path = tmp_path / "previa.mp4"
    path.write_bytes(content.content)
    assert abs(stream_durations(FFPROBE, path)["audio_us"] - expected) < 50_000
    again = client.post(f"/api/projects/{piloto}/assembly/preview").json()
    assert again == {"job_id": started.json()["job_id"], "reused": True}


@needs_ffmpeg
def test_pacote_capcut_preserva_ids_e_tempos_e_confere_de_volta(client, db, store, piloto, tmp_path):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    first = min(ws.blocks, key=lambda b: b.position)
    _approve_results(client, db, store, piloto, {first.position: _video(tmp_path, "a.mp4", 1.0)})
    created = client.post(f"/api/projects/{piloto}/assembly/capcut")
    assert created.status_code == 201, created.text
    output = created.json()
    assert (
        output["kind"] == "capcut" and output["complete"] is False and "prévia incompleta" in output["label"]
    )
    package = client.get(f"/api/assembly-outputs/{output['id']}/file")
    assert package.status_code == 200 and output["file_name"] in package.headers["content-disposition"]
    archive = zipfile.ZipFile(io.BytesIO(package.content))
    names = set(archive.namelist())
    assert {"manifesto.json", "tempos.csv", "falas.srt", "LEIA-ME.txt", "audio/audio-original.m4a"} <= names
    manifest = json.loads(archive.read("manifesto.json"))
    assert manifest["native_draft"] is False and manifest["format"] == "alterlife.capcut_package/1"
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    assert manifest["timeline_sha256"] == timeline["timeline_sha256"]
    assert [
        (c["block_id"], c["block_revision"], c["timeline_start_us"], c["timeline_end_us"])
        for c in manifest["clips"]
    ] == [
        (c["block_id"], c["block_revision"], c["timeline_start_us"], c["timeline_end_us"])
        for c in timeline["clips"]
    ]
    assert manifest["clips"][0]["file"].startswith("midia/01_B01_")
    assert "NÃO É UM PROJETO (DRAFT) DO CAPCUT" in archive.read("LEIA-ME.txt").decode()
    assert archive.read("falas.srt").decode().startswith("1\r\n")

    url = f"/api/projects/{piloto}/assembly/capcut/verify"
    check = client.post(url, content=package.content).json()
    assert check == {
        "format_ok": True, "project_matches": True, "same_timeline": True, "files_ok": True,
        "clips_checked": 12, "differences": [],
    }  # fmt: skip
    client.put(f"/api/projects/{piloto}/timeline/blocks/{first.id}/audio", json={"policy": "generated"})
    changed = client.post(url, content=package.content).json()
    assert changed["same_timeline"] is False and any("decisão de áudio" in d for d in changed["differences"])

    tampered = io.BytesIO()
    with zipfile.ZipFile(tampered, "w") as out:
        for name in names:
            data = archive.read(name)
            out.writestr(name, data + b"x" if name.startswith("midia/") else data)
    assert client.post(url, content=tampered.getvalue()).json()["files_ok"] is False
    assert client.post(url, content=b"nada").json()["format_ok"] is False


def test_final_so_com_tudo_coberto_e_falas_aprovadas(client, db, store, piloto):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    _approve_results(
        client, db, store, piloto, {b.position: png(9, 16, (b.position * 20, 80, 120)) for b in ws.blocks}
    )
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    assert timeline["complete"] is True and timeline["label"] == "completa"
    assert all(c["status"] == "ready" for c in timeline["clips"])
    assert timeline["final_blockers"] and "Falas:" in timeline["final_blockers"][0]
    for segment in ws.segments:
        record_decision(
            db, SubjectType.TRANSCRIPT_SEGMENT, segment.id, segment.revision, Decision.APPROVED, "Coletex"
        )
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    assert timeline["final_blockers"] == []
    stale = client.post(f"/api/projects/{piloto}/assembly/final", json={"expected_timeline_sha256": "0" * 64})
    assert stale.status_code == 409
    final = client.post(
        f"/api/projects/{piloto}/assembly/final",
        json={"expected_timeline_sha256": timeline["timeline_sha256"]},
    )
    assert final.status_code == 201, final.text
    assert final.json()["kind"] == "final" and final.json()["label"] == "montagem final"
    assert client.get(f"/api/projects/{piloto}/timeline").json()["final"]["id"] == final.json()["id"]


# ------------------------------------------------- revisão Windows de 3caf25b: o que a montagem não pode usar


def _quebrar_tres_blocos(client, db, store, project):
    """Tudo aprovado com PNG; depois o bloco 01 fica desatualizado, o 02 perde o arquivo e o 03 vira mídia inválida."""
    from alterlife.domain.prompts import PromptFieldsPatch
    from alterlife.prompts.service import get_prompt, update_prompt

    ws = get_workspace(db, store, project)
    blocks = sorted(ws.blocks, key=lambda b: b.position)
    approved = _approve_results(
        client, db, store, project, {b.position: png(9, 16, (b.position * 20, 80, 120)) for b in blocks}
    )
    assert client.get(f"/api/projects/{project}/timeline").json()["complete"] is True
    with db.read() as conn:
        prompt_id = conn.execute(
            "SELECT i.prompt_id FROM generation_results r JOIN flow_export_items i "
            "ON i.export_id = r.export_id AND i.item_code = r.item_code WHERE r.id = ?",
            (approved[1]["id"],),
        ).fetchone()[0]
        relative = conn.execute(
            "SELECT relative_path FROM generation_results WHERE id = ?", (approved[2]["id"],)
        ).fetchone()[0]
    prompt = get_prompt(db, prompt_id)
    update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    (store.project_dir(project) / relative).unlink()
    with db.transaction() as conn:
        conn.execute(
            "UPDATE generation_results SET media_check = 'invalid', media_problem = 'Arquivo sem vídeo legível.' "
            "WHERE id = ?",
            (approved[3]["id"],),
        )
    return approved


def test_desatualizado_arquivo_ausente_e_midia_invalida_nao_entram_na_montagem(client, db, store, piloto):  # noqa: F811
    approved = _quebrar_tres_blocos(client, db, store, piloto)
    timeline = client.get(f"/api/projects/{piloto}/timeline").json()
    assert timeline["complete"] is False and timeline["label"] == "prévia incompleta"
    stale, missing, invalid = (_block(timeline, p) for p in (1, 2, 3))
    assert stale["status"] == "stale" and stale["status_label"] == "resultado desatualizado"
    assert missing["status"] == "unusable" and invalid["status"] == "unusable"
    assert all(c["source_out_us"] == 0 and c["fill_us"] > 0 for c in (stale, missing, invalid))
    kinds = {i["block_position"]: i["kind"] for i in timeline["issues"] if i["severity"] == "conflict"}
    assert kinds == {1: "stale", 2: "file_missing", 3: "invalid_media"}
    assert any("não está mais na pasta do projeto" in b for b in timeline["final_blockers"])
    assert any("não é um vídeo válido" in b and "sem vídeo legível" in b for b in timeline["final_blockers"])

    final = client.post(
        f"/api/projects/{piloto}/assembly/final",
        json={"expected_timeline_sha256": timeline["timeline_sha256"]},
    )
    assert final.status_code == 422, final.text

    created = client.post(f"/api/projects/{piloto}/assembly/capcut")
    assert created.status_code == 201, created.text
    assert created.json()["complete"] is False
    package = client.get(f"/api/assembly-outputs/{created.json()['id']}/file").content
    archive = zipfile.ZipFile(io.BytesIO(package))
    entries = {c["block_position"]: c for c in json.loads(archive.read("manifesto.json"))["clips"]}
    for position in (1, 2, 3):
        assert entries[position]["file"] is None and entries[position]["result_id"] is None
    assert entries[4]["result_id"] == approved[4]["id"]
    assert len([n for n in archive.namelist() if n.startswith("midia/")]) == 9
    check = client.post(f"/api/projects/{piloto}/assembly/capcut/verify", content=package).json()
    assert check["same_timeline"] is True and check["differences"] == []


@needs_ffmpeg
def test_previa_exclui_invalido_e_reconfere(client, db, store, settings, piloto, tmp_path):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    first, second = sorted(ws.blocks, key=lambda b: b.position)[:2]
    approved = _approve_results(
        client, db, store, piloto,
        {first.position: _video(tmp_path, "a.mp4", 1.0), second.position: _video(tmp_path, "b.mp4", 1.5)},
    )  # fmt: skip
    with db.transaction() as conn:
        conn.execute(
            "UPDATE generation_results SET media_check = 'unchecked' WHERE id = ?", (approved[1]["id"],)
        )
        conn.execute(
            "UPDATE generation_results SET media_check = 'invalid', media_problem = 'Substitua o arquivo.' "
            "WHERE id = ?",
            (approved[2]["id"],),
        )
    before = client.get(f"/api/projects/{piloto}/timeline").json()
    assert _block(before, 1)["status"] == "unusable" and _block(before, 2)["status"] == "unusable"
    assert any("ainda não foi conferido" in i["message"] for i in before["issues"])

    started = client.post(f"/api/projects/{piloto}/assembly/preview")
    worker = Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)
    assert worker.run_once() == started.json()["job_id"]
    assert client.get(f"/api/jobs/{started.json()['job_id']}").json()["status"] == "succeeded"
    after = client.get(f"/api/projects/{piloto}/timeline").json()
    assert _block(after, 1)["status"] == "short"  # conferido de novo pelo FFprobe: entra
    assert _block(after, 2)["status"] == "unusable"  # inválido continua de fora
    with db.read() as conn:
        row = conn.execute(
            "SELECT manifest_json FROM assembly_outputs WHERE project_id = ? AND kind = 'preview'", (piloto,)
        ).fetchone()
    used = {c["block_id"]: c["status"] for c in json.loads(row["manifest_json"])["clips"]}
    assert used[first.id] == "short" and used[second.id] == "unusable"


# ------------------------------------------------- revisão Windows de d936b4d: falas e arquivos de apoio do pacote


def _rezip(package: bytes, *, drop: str | None = None, change: str | None = None, manifest=None) -> bytes:
    source = zipfile.ZipFile(io.BytesIO(package))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as target:
        for name in source.namelist():
            if name == drop:
                continue
            data = source.read(name)
            if name == change:
                data += b"x"
            if name == "manifesto.json" and manifest is not None:
                data = json.dumps(manifest(json.loads(data))).encode()
            target.writestr(name, data)
    return out.getvalue()


def _pacote_com_bloco_01(client, db, store, project) -> tuple[dict, bytes]:
    first = min(get_workspace(db, store, project).blocks, key=lambda b: b.position)
    _approve_results(client, db, store, project, {first.position: png(9, 16, (200, 40, 40))})
    created = client.post(f"/api/projects/{project}/assembly/capcut")
    assert created.status_code == 201, created.text
    return created.json(), client.get(f"/api/assembly-outputs/{created.json()['id']}/file").content


def test_corrigir_fala_invalida_pacote_antigo(client, db, store, piloto):  # noqa: F811
    """P2: corrigir o texto (e depois os tempos) de uma fala de outro bloco deixava o pacote antigo "igual"."""
    output, package = _pacote_com_bloco_01(client, db, store, piloto)
    url = f"/api/projects/{piloto}/assembly/capcut/verify"
    assert client.post(url, content=package).json()["differences"] == []
    before = client.get(f"/api/projects/{piloto}/timeline").json()
    last = max(get_workspace(db, store, piloto).segments, key=lambda s: s.start_us)
    old_text = last.text
    assert old_text in zipfile.ZipFile(io.BytesIO(package)).read("falas.srt").decode()

    edited = client.patch(
        f"/api/segments/{last.id}",
        json={"expected_revision": last.revision, "patch": {"text": old_text + " (corrigida)"}},
    )
    assert edited.status_code == 200, edited.text
    after = client.get(f"/api/projects/{piloto}/timeline").json()
    assert after["speech_sha256"] != before["speech_sha256"]
    assert after["timeline_sha256"] == before["timeline_sha256"]  # a prévia MP4 não depende do texto
    capcut = next(o for o in after["outputs"] if o["id"] == output["id"])
    assert capcut["current"] is False  # aparece como feito antes da mudança
    number = next(i["number"] for i in after["speech_items"] if i["id"] == last.id)
    check = client.post(url, content=package).json()
    assert check["same_timeline"] is False and check["files_ok"] is True
    assert check["differences"][0].startswith("As falas mudaram desde o pacote")
    assert f"Fala {number:02d}: o texto mudou; agora é “{old_text} (corrigida)”." in check["differences"]

    segment = next(s for s in get_workspace(db, store, piloto).segments if s.id == last.id)
    moved = client.patch(
        f"/api/segments/{last.id}",
        json={"expected_revision": segment.revision, "patch": {"end_us": segment.end_us - 100_000}},
    )
    assert moved.status_code == 200, moved.text
    check = client.post(url, content=package).json()
    assert any(d.startswith(f"Fala {number:02d}: os tempos mudaram") for d in check["differences"])

    fresh = client.post(f"/api/projects/{piloto}/assembly/capcut").json()
    content = client.get(f"/api/assembly-outputs/{fresh['id']}/file").content
    assert f"{old_text} (corrigida)" in zipfile.ZipFile(io.BytesIO(content)).read("falas.srt").decode()
    again = client.post(url, content=content).json()
    assert again["same_timeline"] is True and again["differences"] == []
    assert client.get(f"/api/projects/{piloto}/timeline").json()["outputs"][0]["current"] is True


def test_conferencia_exige_arquivos_de_apoio_integros(client, db, store, piloto):  # noqa: F811
    """P2: tirar o falas.srt do zip (ou o tempos.csv, ou o LEIA-ME) passava como "o pacote bate"."""
    _, package = _pacote_com_bloco_01(client, db, store, piloto)
    url = f"/api/projects/{piloto}/assembly/capcut/verify"
    for name in ("falas.srt", "tempos.csv", "LEIA-ME.txt"):
        missing = client.post(url, content=_rezip(package, drop=name)).json()
        assert missing["files_ok"] is False and missing["same_timeline"] is False
        assert missing["differences"] == [f"Falta no pacote: {name}."]
        changed = client.post(url, content=_rezip(package, change=name)).json()
        assert changed["files_ok"] is False and changed["differences"] == [f"Arquivo alterado: {name}."]
    old = client.post(url, content=_rezip(package, manifest=lambda m: {**m, "files": {}})).json()
    assert old["files_ok"] is False and len(old["differences"]) == 3
    assert all("pacote antigo" in d for d in old["differences"])
    assert client.post(url, content=_rezip(package)).json()["differences"] == []


# ------------------------------------------------------------------ modo "só o áudio da adaptação" e trecho


def _volume(path: Path, start_s: float, seconds: float) -> float:
    """Volume médio (dB) de uma janela do arquivo, pelo FFmpeg (silêncio digital ≈ -91 dB)."""
    import re
    import subprocess

    from midia_sintetica import FFMPEG

    run = subprocess.run(
        [FFMPEG, "-hide_banner", "-nostdin", "-ss", f"{start_s}", "-t", f"{seconds}", "-i", str(path),
         "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, timeout=120,
    )  # fmt: skip
    found = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", run.stderr)
    assert found, run.stderr[-500:]
    return -120.0 if found.group(1) == "-inf" else float(found.group(1))


def _render(client, db, store, settings, project, body) -> dict:
    started = client.post(f"/api/projects/{project}/assembly/preview", json=body)
    assert started.status_code == 202, started.text
    worker = Worker(db, AssemblyHandlers(db, store, settings).as_dict(), lease_s=60, poll_s=0.1)
    assert worker.run_once() == started.json()["job_id"]
    job = client.get(f"/api/jobs/{started.json()['job_id']}").json()
    assert job["status"] == "succeeded", job
    outputs = client.get(f"/api/projects/{project}/timeline").json()["outputs"]
    return next(o for o in outputs if o["job_id"] == started.json()["job_id"])


@needs_ffmpeg
def test_previa_do_bloco_com_so_o_audio_da_adaptacao(client, db, store, settings, piloto, tmp_path):  # noqa: F811
    """O clip gerado tem fala (tom) só em 0–1 s. Na janela 2,5–4 s o original em inglês fala (“She kind of looks
    like me”): no modo adaptação essa janela sai em silêncio; no modo original, com som."""
    ws = get_workspace(db, store, piloto)
    first = sorted(ws.blocks, key=lambda b: b.position)[0]
    length = (first.source_end_us - first.source_start_us) / S
    clip = make_video(tmp_path / "gerado.mp4", [("grade", length + 2)], audio=[(0.0, 1.0)]).read_bytes()
    _approve_results(client, db, store, piloto, {first.position: clip})

    adapt = _render(
        client, db, store, settings, piloto, {"audio_mode": "adaptation", "block_ids": [first.id]}
    )
    assert adapt["audio_mode"] == "adaptation" and adapt["silent_blocks"] == []
    assert (
        adapt["segment"]["block_positions"] == [1] and adapt["segment"]["start_us"] == first.source_start_us
    )
    assert adapt["label"] == "prévia · bloco 01 · só áudio da adaptação", adapt["label"]
    assert "-adaptacao-blocos-01-01-" in adapt["file_name"]
    for key in ("audio_us", "video_us"):
        assert abs(adapt["measured"][key] - length * S) < 60_000, adapt["measured"]
    path = tmp_path / "adapt.mp4"
    path.write_bytes(client.get(f"/api/assembly-outputs/{adapt['id']}/file").content)
    assert _volume(path, 0.1, 0.8) > -40  # a fala da adaptação (tom do clip) está lá
    assert _volume(path, 2.5, 1.5) < -80  # sem o inglês original por baixo

    # Modo original com o padrão de resultado novo (preservar): o áudio aprovado entra NO LUGAR do original no bloco.
    orig = _render(client, db, store, settings, piloto, {"audio_mode": "original", "block_ids": [first.id]})
    assert orig["audio_mode"] == "original" and orig["label"] == "prévia · bloco 01"
    path_o = tmp_path / "orig.mp4"
    path_o.write_bytes(client.get(f"/api/assembly-outputs/{orig['id']}/file").content)
    assert _volume(path_o, 0.1, 0.8) > -40  # o áudio aprovado do clip
    assert _volume(path_o, 2.5, 1.5) < -80  # o original não é sobreposto automaticamente

    # Mudo neste bloco: volta a fala original (escolha pela interface).
    client.put(f"/api/projects/{piloto}/timeline/blocks/{first.id}/audio", json={"policy": "mute"})
    mute = _render(client, db, store, settings, piloto, {"audio_mode": "original", "block_ids": [first.id]})
    path_m = tmp_path / "mudo.mp4"
    path_m.write_bytes(client.get(f"/api/assembly-outputs/{mute['id']}/file").content)
    assert _volume(path_m, 2.5, 1.5) > -60  # a fala original continua


@needs_ffmpeg
def test_adaptacao_sem_audio_fica_em_silencio(client, db, store, settings, piloto, tmp_path):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    first = sorted(ws.blocks, key=lambda b: b.position)[0]
    length = (first.source_end_us - first.source_start_us) / S
    _approve_results(
        client, db, store, piloto, {first.position: _video(tmp_path, "mudo.mp4", length, audio=False)}
    )
    out = _render(client, db, store, settings, piloto, {"audio_mode": "adaptation", "block_ids": [first.id]})
    assert out["silent_blocks"] == [1] and out["complete"] is False
    assert out["label"].startswith("prévia incompleta") and "só áudio da adaptação" in out["label"]


def test_trecho_precisa_ser_de_blocos_vizinhos(client, db, store, piloto):  # noqa: F811
    ws = get_workspace(db, store, piloto)
    b = sorted(ws.blocks, key=lambda x: x.position)
    gap = client.post(f"/api/projects/{piloto}/assembly/preview", json={"block_ids": [b[0].id, b[2].id]})
    assert gap.status_code == 422 and gap.json()["detail"]["code"] == "segment_not_contiguous"
    other = client.post(f"/api/projects/{piloto}/assembly/preview", json={"block_ids": ["nao-existe"]})
    assert other.status_code == 422 and other.json()["detail"]["code"] == "unknown_block"
    bad = client.post(f"/api/projects/{piloto}/assembly/preview", json={"audio_mode": "ingles"})
    assert bad.status_code == 422
