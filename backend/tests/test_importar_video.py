"""Entrada de vídeo da etapa 3: arquivo enviado pelo navegador e link público pelo vTower (SIMULADO)."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.config import Settings
from alterlife.domain.errors import ImportRejected
from alterlife.imports import media_file
from alterlife.jobs import service as jobs
from alterlife.media.probe import probe_media
from alterlife.storage.database import Database
from alterlife.storage.media import MediaStore
from ferramentas_simuladas import fake_vtower
from midia_sintetica import make_video, needs_ffmpeg

BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg


@pytest.fixture(scope="module")
def video(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("videos")
    return make_video(
        folder / "Meu vídeo (teste).mp4",
        [("grade", 2), ("barras", 2), ("cores", 2)],
        audio=[(0.2, 1.5), (2.5, 4.0)],
        tracks=["por", "eng"],
    )


@pytest.fixture(scope="module")
def mute(tmp_path_factory) -> Path:
    return make_video(tmp_path_factory.mktemp("mudo") / "mudo.mp4", [("grade", 1.5)])


# ------------------------------------------------------------------ identificação


def test_identifica_duracao_imagem_e_todas_as_trilhas(video: Path, settings: Settings) -> None:
    info = probe_media(video, settings)
    assert info.duration_us == 6_000_000
    assert (info.width, info.height, info.fps) == (144, 256, "30")
    assert info.video_codec == "h264" and info.container.startswith("mov")
    assert [(t.position, t.language, t.codec) for t in info.audio_tracks] == [
        (0, "por", "aac"),
        (1, "eng", "aac"),
    ]
    assert info.audio_tracks[0].sample_rate == 16000


def test_video_sem_audio_e_arquivo_que_nao_e_video(mute: Path, settings: Settings, tmp_path: Path) -> None:
    assert probe_media(mute, settings).audio_tracks == []
    fake = tmp_path / "texto.mp4"
    fake.write_text("isto não é vídeo")
    with pytest.raises(ImportRejected) as failure:
        probe_media(fake, settings)
    assert "não é um vídeo" in failure.value.message


def test_nome_de_arquivo_seguro() -> None:
    assert media_file.safe_file_name("Meu vídeo (teste).MP4") == "Meu_v_deo_teste.mp4"
    assert media_file.safe_file_name("../../etc/passwd") == "passwd.mp4"
    assert media_file.safe_file_name("CON.mp4") == "video_CON.mp4"
    assert media_file.safe_file_name("") == "video.mp4"


# ------------------------------------------------------------------ registro no projeto


def _temp_copy(source: Path, tmp_path: Path) -> Path:
    target = tmp_path / "envio.part"
    target.write_bytes(source.read_bytes())
    return target


def test_registra_projeto_com_original_preservado_e_hash(
    video: Path, db: Database, settings: Settings, tmp_path: Path
) -> None:
    store = MediaStore(settings.projects_dir)
    temp = _temp_copy(video, tmp_path)
    result = media_file.register_media_project(
        db,
        store,
        settings,
        file=temp,
        original_name=video.name,
        project_name=None,
        language=None,
        origin="local_file",
        actor="Revisor",
    )
    assert result.created and not temp.exists()
    with db.read() as conn:
        project = conn.execute("SELECT * FROM projects WHERE id = ?", (result.project_id,)).fetchone()
        media = conn.execute("SELECT * FROM source_media WHERE id = ?", (result.media_id,)).fetchone()
        imp = conn.execute("SELECT * FROM imports WHERE id = ?", (result.import_id,)).fetchone()
    assert (
        project["name"] == "Meu vídeo (teste)"
        and project["aspect_ratio"] == "9:16"
        and project["language"] == "und"
    )
    stored = store.project_dir(result.project_id) / media["relative_path"]
    assert media["relative_path"] == "source/Meu_v_deo_teste.mp4" and stored.is_file()
    assert media["sha256"] == hashlib.sha256(video.read_bytes()).hexdigest()
    assert media["duration_us"] == 6_000_000 and media["role"] == "original" and media["storage"] == "project"
    assert imp["package_kind"] == "local_file" and imp["mode"] == "copy"
    assert "duas trilhas de áudio" in " ".join(d.message for d in result.diagnostics)


def test_extensao_vem_do_conteudo_quando_o_nome_nao_corresponde(
    video: Path, db: Database, settings: Settings, tmp_path: Path
) -> None:
    # O vTower renomeia o que baixou para o nome pedido (video.mp4) mesmo se o yt-dlp entregou Matroska/WebM.
    matroska = tmp_path / "video.mp4"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-map", "0", "-c", "copy",
         "-f", "matroska", str(matroska)],
        check=True, timeout=120,
    )  # fmt: skip
    store = MediaStore(settings.projects_dir)
    result = media_file.register_media_project(
        db, store, settings, file=matroska, original_name="video.mp4", project_name="Baixado",
        language=None, origin="public_url", actor="Revisor",
    )  # fmt: skip
    with db.read() as conn:
        media = conn.execute("SELECT * FROM source_media WHERE id = ?", (result.media_id,)).fetchone()
    assert media["relative_path"] == "source/video.mkv" and media["mime_type"] == "video/x-matroska"
    assert any(d.code == "extension_from_content" and "Matroska" in d.message for d in result.diagnostics)


def test_mesmo_video_nao_duplica_projeto_sem_pedir(
    video: Path, db: Database, settings: Settings, tmp_path: Path
) -> None:
    store = MediaStore(settings.projects_dir)
    kwargs = {
        "original_name": "a.mp4",
        "project_name": "A",
        "language": "pt",
        "origin": "local_file",
        "actor": "R",
    }
    first = media_file.register_media_project(db, store, settings, file=_temp_copy(video, tmp_path), **kwargs)
    again = media_file.register_media_project(db, store, settings, file=_temp_copy(video, tmp_path), **kwargs)
    assert not again.created and again.project_id == first.project_id
    assert again.diagnostics[0].code == "already_imported"
    third = media_file.register_media_project(
        db, store, settings, file=_temp_copy(video, tmp_path), allow_duplicate=True, **kwargs
    )
    assert third.created and third.project_id != first.project_id


# ------------------------------------------------------------------ API: envio do arquivo


@pytest.fixture
def app_client(settings: Settings):
    app = create_app(settings)
    return app, TestClient(app, base_url=BASE)


def test_envio_pela_api_cria_projeto_e_poe_a_analise_na_fila(video: Path, app_client) -> None:
    app, client = app_client
    response = client.post(
        "/api/imports/video",
        params={"arquivo": video.name, "nome": "Vídeo enviado", "perfil": "nenhum"},
        content=video.read_bytes(),
        headers={"Content-Type": "video/mp4"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["created"] and body["project_id"] and body["job"]["kind"] == "analyze"
    assert body["job"]["status"] == "queued" and body["job"]["params"]["analysis"]["transcription"] == "none"
    workspace = client.get(f"/api/projects/{body['project_id']}").json()
    assert workspace["project"]["name"] == "Vídeo enviado"
    assert workspace["media"][0]["role"] == "original"
    tmp = app.state.settings.data_dir / "tmp"
    assert not any(tmp.glob("*")) if tmp.exists() else True


def test_envio_recusa_arquivo_que_nao_e_video_sem_deixar_sobras(app_client) -> None:
    app, client = app_client
    response = client.post("/api/imports/video", params={"arquivo": "x.mp4"}, content=b"nada de video" * 100)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "import_rejected"
    assert client.get("/api/projects").json() == []
    tmp = app.state.settings.data_dir / "tmp"
    assert not any(tmp.glob("*")) if tmp.exists() else True


def test_envio_grande_demais(video: Path, settings: Settings) -> None:
    app = create_app(replace(settings, max_video_upload_bytes=1000))
    client = TestClient(app, base_url=BASE)
    response = client.post("/api/imports/video", params={"arquivo": "v.mp4"}, content=video.read_bytes())
    assert response.status_code == 413
    assert client.get("/api/projects").json() == []


# ------------------------------------------------------------------ API: link público


@pytest.mark.parametrize(
    "url",
    ["file:///C:/video.mp4", "javascript:alert(1)", "http://127.0.0.1/v", "http://localhost:8000/v",
     "http://192.168.0.10/v", "http://[::1]/v", "ftp://exemplo.com/v", "https://", "nada"],
    ids=["file", "javascript", "loopback", "localhost", "rede-local", "ipv6-loopback", "ftp", "sem-host", "texto"],
)  # fmt: skip
def test_link_precisa_ser_http_publico(url: str, app_client) -> None:
    _, client = app_client
    response = client.post("/api/imports/url", json={"url": url})
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "invalid_url"


def test_link_sem_vtower_configurado_e_indisponivel_e_nada_entra_na_fila(app_client) -> None:
    app, client = app_client
    response = client.post("/api/imports/url", json={"url": "https://www.exemplo.com/@a/video/1"})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "not_configured"
    assert jobs.list_jobs(app.state.db) == []


@pytest.fixture
def fake_vtower_copying(tmp_path: Path, video: Path) -> Path:
    """vTower SIMULADO com o contrato real: "baixa" copiando o vídeo sintético; não acessa a internet."""
    return fake_vtower(tmp_path / "vtower", source=video, title="Título do vídeo")


def test_link_publico_baixado_pelo_vtower_vira_projeto(fake_vtower_copying: Path, settings: Settings) -> None:
    configured = replace(
        settings, vtower_dir=fake_vtower_copying, vtower_python=Path(sys.executable), tool_search_dirs=()
    )
    app = create_app(configured)
    client = TestClient(app, base_url=BASE)
    url = "https://www.exemplo.com/@autor/video/7647297738756967710?lang=pt"
    response = client.post("/api/imports/url", json={"url": url, "analysis": {"transcription": "none"}})
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["kind"] == "import_url" and job["status"] == "queued"
    again = client.post("/api/imports/url", json={"url": url, "analysis": {"transcription": "none"}})
    assert again.status_code == 202 and again.json()["id"] == job["id"]  # mesma chave, mesmo job

    app.state.worker.run_once()
    done = client.get(f"/api/jobs/{job['id']}").json()
    steps = {s["step"]: s for s in done["steps"]}
    assert steps["download"]["status"] == "done" and steps["download"]["network"] is True
    assert steps["register"]["status"] == "done"
    project_id = done["outputs"]["project_id"]
    workspace = client.get(f"/api/projects/{project_id}").json()
    assert workspace["project"]["name"] == "Título do vídeo"
    assert workspace["media"][0]["source_url"] == url
    assert workspace["imports"][0]["package_kind"] == "public_url"
    download = workspace["media"][0]["provenance"]["download"]["tool"]
    assert download["argument_types"]["destino"].endswith("Path") and "vazio" in download["cookies"]
