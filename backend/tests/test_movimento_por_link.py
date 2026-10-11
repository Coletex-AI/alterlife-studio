"""T40, retomada 1: vídeo de movimento por link (vTower SIMULADO, sem rede) e corte 9:16 centrado.

O vTower e o yt-dlp daqui são falsos (``ferramentas_simuladas``): rodam no Python do teste e “baixam” copiando um vídeo
sintético. Nada acessa a internet."""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

import ferramentas_simuladas as simuladas
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.influencer import MotionLinkImport
from alterlife.influencer import motion_link, motions
from alterlife.integrations import local_tools as tools
from influencer_apoio import ACTOR, FFMPEG, character, make_clip
from test_ferramentas_locais import home_with_default_cookies, record  # noqa: F401 - fixtures

SHORT = "https://www.youtube.com/shorts/abc123"


@pytest.fixture
def vertical(tmp_path: Path) -> Path:
    return make_clip(tmp_path / "fonte-vertical.mp4", 6, size="144x256")


@pytest.fixture
def link_settings(settings, tmp_path: Path, vertical: Path):  # noqa: ANN001
    root = simuladas.fake_vtower(tmp_path / "Desktop" / "vtower", source=vertical, title="Dança viral")
    return replace(settings, vtower_dir=root, vtower_python=Path(sys.executable), tool_search_dirs=())


pytestmark = pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")


def test_baixa_com_os_cookies_do_proprio_vtower_e_traz_autor_e_data(
    link_settings,
    tmp_path,
    record,  # noqa: F811
    home_with_default_cookies,  # noqa: F811
):
    before = home_with_default_cookies.read_bytes()
    result = tools.run_vtower_motion_download(link_settings, SHORT, tmp_path / "baixado")
    got = json.loads(record.read_text(encoding="utf-8"))
    # O estúdio não passa cookiefile: o vTower cai no arquivo dele, que o estúdio não lê nem altera.
    assert got["tipo_cookiefile"] == "NoneType" and got["opts"]["cookiefile"] == str(
        home_with_default_cookies
    )
    assert home_with_default_cookies.read_bytes() == before
    assert "próprio vTower" in result.tool["cookies"]
    assert {k: result.metadata[k] for k in ("title", "uploader", "upload_date", "webpage_url")} == {
        "title": "Dança viral", "uploader": "Canal de Teste", "upload_date": "20261009", "webpage_url": SHORT,
    }  # fmt: skip
    assert "formats" not in result.metadata and "http_headers" not in result.metadata
    # O caminho de “projeto a partir de link” continua sem cookies (arquivo vazio do estúdio).
    tools.run_vtower_download(link_settings, SHORT, tmp_path / "projeto")
    assert (
        Path(json.loads(record.read_text(encoding="utf-8"))["opts"]["cookiefile"]).name == "sem-cookies.txt"
    )


def test_link_entra_como_referencia_de_terceiro_pelo_caminho_de_sempre(
    db,
    store,
    link_settings,
    vertical,
    record,  # noqa: F811
):
    project, _ = character(db, store)
    motion = motion_link.import_from_link(
        db, store, link_settings, project, MotionLinkImport(url=SHORT + "#t=2", kind="danca"), ACTOR
    )
    assert (
        motion.rights == "third_party"
        and motion.title == "Dança viral"
        and motion.performer == "Canal de Teste"
    )
    assert motion.origin.startswith(
        f"Link: {SHORT}; Autor/canal: Canal de Teste; Publicado em: 09/10/2026; Título: Dança viral"
    )
    assert "Baixado pelo vTower em" in motion.origin
    assert motion.original_sha256 == motions.sha256_file(vertical)[0] and motion.derived is not None
    assert motion.compat.aspect_ok and not any("direit" in b.lower() for b in motion.compat.blockers)


def test_link_local_e_recusado_antes_do_vtower(db, store, link_settings, record):  # noqa: F811
    project, _ = character(db, store)
    with pytest.raises(Exception, match="(?i)link|endereço|servidor"):
        motion_link.import_from_link(
            db, store, link_settings, project, MotionLinkImport(url="http://127.0.0.1:8742/x"), ACTOR
        )
    assert not record.exists()


def test_horizontal_ganha_um_corte_9_16_centrado_e_o_original_fica(db, store, settings, tmp_path):
    project, _ = character(db, store)
    wide = motions.import_motion(
        db, store, settings, project, make_clip(tmp_path / "largo.mp4", 6, size="320x180"), original_name="largo.mp4",
        title="Dança larga", kind="danca", rights="third_party", origin="Link: https://exemplo.com/v", performer="Canal",
        rights_note="", actor=ACTOR,
    )  # fmt: skip
    assert not wide.compat.aspect_ok and any("9:16" in b for b in wide.compat.blockers)
    tall = motion_link.vertical_copy(db, store, settings, wide.id, ACTOR)
    assert (tall.width, tall.height) == (100, 180) and tall.compat.aspect_ok
    assert tall.rights == "third_party" and tall.performer == "Canal" and tall.title == "Dança larga (9:16)"
    assert (
        "Corte 9:16 centrado (100×180 de 320×180)" in tall.origin and wide.original_sha256[:12] in tall.origin
    )
    assert (
        tall.checks.full_body is None
    )  # o corte pode tirar o corpo: a conferência visual é de novo da pessoa
    same = motions.get_motion(db, wide.id)
    assert (same.original_sha256, same.revision) == (wide.original_sha256, wide.revision)
    with pytest.raises(InvalidOperation, match="já é vertical"):
        motion_link.vertical_copy(db, store, settings, tall.id, ACTOR)


def test_retangulo_9_16_do_centro():
    assert motion_link.center_crop(1920, 1080) == (606, 1080, 657, 0)
    assert motion_link.center_crop(1080, 1080) == (606, 1080, 237, 0)
    assert motion_link.center_crop(720, 1600) == (720, 1280, 0, 160)
