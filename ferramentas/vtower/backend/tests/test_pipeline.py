from pathlib import Path

import pytest

from vtower.config import Settings
from vtower.downloader import FalhaDownload, ResultadoDownload
from vtower.models import Item, Module, Project
from vtower.pipeline import (
    baixar_item,
    caminho_do_item,
    recuperar_orfaos,
    revalidar_arquivos,
)
from vtower.states import Estado, FailureKind


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})


@pytest.fixture
def item(sessao) -> Item:
    p = Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart")
    m = Module(project=p, ordem=1, nome="Primeiros Passos")
    i = Item(module=m, ordem=2, titulo="Quais Exchanges utilizar?", source_url="https://x/1")
    sessao.add(i)
    sessao.flush()
    return i


def test_caminho_do_item_segue_a_hierarquia(sessao, item, settings):
    caminho = caminho_do_item(item, settings)
    esperado = (
        settings.raiz_local
        / "Cripto"
        / "Criptocampos"
        / "01 - Primeiros Passos"
        / "02 - Quais Exchanges utilizar-.mp4"
    )
    assert caminho == esperado


def test_caminho_do_item_expande_prefixo_com_muitas_aulas(sessao, item, settings):
    modulo = item.module
    for n in range(3, 120):
        sessao.add(Item(module=modulo, ordem=n, titulo=f"Aula {n}", source_url=f"https://x/{n}"))
    sessao.flush()
    assert caminho_do_item(item, settings).name.startswith("002 - ")


def _downloader_ok(conteudo=b"video"):
    def fake(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return ResultadoDownload(caminho=destino, bytes=len(conteudo))

    return fake


def test_baixar_item_grava_arquivo_e_atualiza_estado(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())

    assert item.estado == Estado.DOWNLOADED
    assert item.local_path is not None
    assert Path(item.local_path).exists()
    assert item.bytes_local == 5
    assert item.failure_kind is None


def test_baixar_item_repassa_o_formato_configurado(sessao, item, tmp_path):
    settings = Settings.from_env({"VTOWER_RAIZ": str(tmp_path), "VTOWER_FORMATO": "worst"})
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["formato"] = formato
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert capturado["formato"] == "worst"


def test_baixar_item_registra_falha_classificada(sessao, item, settings):
    def fake(url, destino, formato, **kwargs):
        raise FalhaDownload(FailureKind.DRM, "This video is DRM protected")

    with pytest.raises(FalhaDownload):
        baixar_item(sessao, item, settings, downloader=fake)

    assert item.estado == Estado.FAILED
    assert item.failure_kind is FailureKind.DRM
    assert "DRM" in item.failure_msg
    assert item.tentativas == 1


def test_baixar_item_limpa_falha_anterior_ao_ter_sucesso(sessao, item, settings):
    item.estado = Estado.FAILED
    item.failure_kind = FailureKind.NETWORK
    item.failure_msg = "timeout"
    sessao.flush()

    item.estado = Estado.PENDING
    sessao.flush()

    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    assert item.estado == Estado.DOWNLOADED
    assert item.failure_kind is None
    assert item.failure_msg is None


def test_baixar_item_rejeita_estado_invalido(sessao, item, settings):
    from vtower.states import TransicaoInvalida

    item.estado = Estado.ARCHIVED_REMOTO
    sessao.flush()
    with pytest.raises(TransicaoInvalida):
        baixar_item(sessao, item, settings, downloader=_downloader_ok())


def test_baixar_item_resolve_colisao_de_nome(sessao, item, settings):
    irmao = Item(module=item.module, ordem=2, titulo=item.titulo, source_url="https://x/2")
    sessao.add(irmao)
    sessao.flush()

    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    baixar_item(sessao, irmao, settings, downloader=_downloader_ok())

    assert item.local_path != irmao.local_path
    assert Path(irmao.local_path).name.endswith(" (2).mp4")


def test_recuperar_orfaos_devolve_itens_presos(sessao, item):
    item.estado = Estado.DOWNLOADING
    outro = Item(module=item.module, ordem=3, titulo="B", source_url="https://x/3")
    outro.estado = Estado.UPLOADING
    intacto = Item(module=item.module, ordem=4, titulo="C", source_url="https://x/4")
    intacto.estado = Estado.ARCHIVED
    sessao.add_all([outro, intacto])
    sessao.flush()

    assert recuperar_orfaos(sessao) == 2
    assert item.estado == Estado.PENDING
    assert outro.estado == Estado.DOWNLOADED
    assert intacto.estado == Estado.ARCHIVED


def test_revalidar_rebaixa_item_cujo_arquivo_sumiu(sessao, item, settings):
    """Arquivo apagado a mao fora do app nao pode deixar o catalogo mentindo."""
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    Path(item.local_path).unlink()

    assert revalidar_arquivos(sessao) == 1
    assert item.estado == Estado.PENDING
    assert item.local_path is None


def test_revalidar_nao_mexe_em_item_com_arquivo_presente(sessao, item, settings):
    baixar_item(sessao, item, settings, downloader=_downloader_ok())
    assert revalidar_arquivos(sessao) == 0
    assert item.estado == Estado.DOWNLOADED


def test_revalidar_ignora_item_que_so_existe_na_nuvem(sessao, item):
    """archived_remoto nao tem copia local por definicao: nao e inconsistencia."""
    item.estado = Estado.ARCHIVED_REMOTO
    item.local_path = None
    sessao.flush()
    assert revalidar_arquivos(sessao) == 0
    assert item.estado == Estado.ARCHIVED_REMOTO


def test_baixar_item_usa_a_qualidade_do_projeto(sessao, item, settings):
    """O formato vem do projeto, nao mais so das preferencias globais."""
    item.module.project.qualidade = "720p"
    sessao.flush()
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["formato"] = formato
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert "height<=720" in capturado["formato"]


def test_baixar_item_sem_qualidade_usa_o_formato_global(sessao, item, tmp_path):
    settings = Settings.from_env({"VTOWER_RAIZ": str(tmp_path), "VTOWER_FORMATO": "worst"})
    assert item.module.project.qualidade == ""
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["formato"] = formato
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert capturado["formato"] == "worst"


def test_baixar_item_so_audio_escreve_m4a(sessao, item, settings):
    """Sem video nao faz sentido nomear .mp4."""
    item.module.project.qualidade = "audio"
    sessao.flush()
    capturado = {}

    def fake(url, destino, formato, **kwargs):
        capturado["destino"] = destino
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"x")
        return ResultadoDownload(destino, 1)

    baixar_item(sessao, item, settings, downloader=fake)
    assert capturado["destino"].suffix == ".m4a"
    assert Path(item.local_path).suffix == ".m4a"
