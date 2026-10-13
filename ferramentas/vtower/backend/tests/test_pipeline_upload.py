from pathlib import Path

import pytest

from vtower.config import Settings
from vtower.downloader import ResultadoDownload
from vtower.models import Item, Module, Project
from vtower.pipeline import (
    RaizDivergente,
    baixar_item,
    caminho_remoto_do_item,
    subir_item,
)
from vtower.states import Estado, FailureKind, TransicaoInvalida
from vtower.uploader import FalhaUpload, ResultadoUpload


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings.from_env(
        {
            "VTOWER_RAIZ": str(tmp_path),
            "VTOWER_RCLONE_REMOTE": "gdrive",
            "VTOWER_RCLONE_PREFIXO": "vtower",
        }
    )


@pytest.fixture
def item(sessao) -> Item:
    p = Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart")
    m = Module(project=p, ordem=1, nome="Primeiros Passos")
    i = Item(module=m, ordem=2, titulo="Exchanges", source_url="https://x/1")
    sessao.add(i)
    sessao.flush()
    return i


def _downloader_ok(conteudo=b"video"):
    def fake(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return ResultadoDownload(caminho=destino, bytes=len(conteudo))

    return fake


def _uploader_ok(md5="abc"):
    enviados: list[tuple[Path, str]] = []

    def fake(local, remote_path, **kwargs):
        enviados.append((local, remote_path))
        return ResultadoUpload(remote_path=remote_path, bytes=local.stat().st_size, hash_md5=md5)

    fake.enviados = enviados  # type: ignore[attr-defined]
    return fake


def test_caminho_remoto_espelha_o_local(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    remoto = caminho_remoto_do_item(item, settings)
    assert remoto == "gdrive:vtower/Cripto/Criptocampos/01 - Primeiros Passos/02 - Exchanges.mp4"


def test_caminho_remoto_usa_barra_normal_mesmo_no_windows(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    assert "\\" not in caminho_remoto_do_item(item, settings)


def test_caminho_remoto_preserva_sufixo_de_colisao(sessao, item, settings):
    """Remontar pelo titulo perderia o ' (2)'. Derivar do local nao perde."""
    irmao = Item(module=item.module, ordem=2, titulo="Exchanges", source_url="https://x/2")
    sessao.add(irmao)
    sessao.flush()

    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    baixar_item(sessao, irmao, settings, downloader=_downloader_ok())

    assert caminho_remoto_do_item(irmao, settings).endswith("02 - Exchanges (2).mp4")


def test_caminho_remoto_sem_arquivo_local_levanta(sessao, item, settings):
    with pytest.raises(RaizDivergente):
        caminho_remoto_do_item(item, settings)


def test_caminho_remoto_com_local_fora_da_raiz_levanta(sessao, item, settings):
    item.local_path = "Z:/outro/lugar/a.mp4"
    sessao.flush()
    with pytest.raises(RaizDivergente):
        caminho_remoto_do_item(item, settings)


def test_subir_item_arquiva_e_registra(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    uploader = _uploader_ok(md5="deadbeef")

    subir_item(sessao, item, settings, uploader=uploader)

    assert item.estado == Estado.ARCHIVED
    assert item.remote_path.startswith("gdrive:vtower/Cripto/")
    assert item.bytes_remote == 5
    assert item.hash_local == "deadbeef"
    assert item.failure_kind is None


def test_subir_item_exige_estado_downloaded(sessao, item, settings):
    with pytest.raises(TransicaoInvalida):
        subir_item(sessao, item, settings, uploader=_uploader_ok())


def test_falha_de_upload_devolve_para_downloaded_nao_failed(sessao, item, settings):
    """Do spec: o arquivo local esta intacto, entao 'failed' seria mentira."""
    baixar_item(sessao, item, settings, downloader=_downloader_ok())

    def falha(local, remote_path, **kwargs):
        raise FalhaUpload(FailureKind.AUTH, "token expired")

    with pytest.raises(FalhaUpload):
        subir_item(sessao, item, settings, uploader=falha)

    assert item.estado == Estado.DOWNLOADED
    assert item.failure_kind is FailureKind.AUTH
    assert "token" in item.failure_msg
    assert item.tentativas == 1
    assert item.remote_path is None


def test_item_com_upload_falho_nao_e_limpavel(sessao, item, settings):
    from vtower.states import elegivel_para_limpeza

    baixar_item(sessao, item, settings, downloader=_downloader_ok())

    def falha(local, remote_path, **kwargs):
        raise FalhaUpload(FailureKind.NETWORK, "dial tcp")

    with pytest.raises(FalhaUpload):
        subir_item(sessao, item, settings, uploader=falha)

    assert not elegivel_para_limpeza(item.estado)


def test_subir_item_falha_se_o_arquivo_sumiu(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    Path(item.local_path).unlink()

    with pytest.raises(FalhaUpload) as exc:
        subir_item(sessao, item, settings, uploader=_uploader_ok())
    assert item.estado == Estado.DOWNLOADED
    assert "local" in exc.value.mensagem.lower()


def test_subir_item_limpa_falha_anterior(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    item.failure_kind = FailureKind.NETWORK
    item.failure_msg = "caiu antes"
    sessao.flush()

    subir_item(sessao, item, settings, uploader=_uploader_ok())
    assert item.failure_kind is None
    assert item.failure_msg is None


def test_subir_item_exige_remote_configurado(sessao, item, tmp_path):
    sem_remote = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    baixar_item(sessao, item, sem_remote, downloader=_downloader_ok())

    with pytest.raises(FalhaUpload) as exc:
        subir_item(sessao, item, sem_remote, uploader=_uploader_ok())
    assert "remote" in exc.value.mensagem.lower()
