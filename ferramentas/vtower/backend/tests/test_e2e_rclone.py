"""Ciclo completo contra um rclone de verdade, com remote apontando para uma pasta.

Roda com: pytest -m rclone
Exige o binario rclone no PATH. Nao exige conta nem rede.
"""

from pathlib import Path

import pytest

from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.catalog import ingerir
from vtower.config import Settings, encontrar_binario
from vtower.downloader import ResultadoDownload
from vtower.limpeza import liberar_espaco
from vtower.pipeline import baixar_item, subir_item
from vtower.states import Estado

pytestmark = pytest.mark.rclone


@pytest.fixture
def rclone_local(tmp_path, monkeypatch):
    """Cria um rclone.conf com um remote 'nuvem' apontando para um diretorio.

    Usa `type = alias` em vez de `type = local` de proposito: com `local`, o
    caminho remoto ficaria `nuvem:C:/Users/.../pasta/...`, e o `C:` mete um
    segundo dois-pontos onde o rclone espera so o separador de remote. O
    alias embute o diretorio na config e deixa o caminho remoto limpo.
    """
    if encontrar_binario("rclone") is None:
        pytest.skip("rclone nao instalado")

    destino = tmp_path / "nuvem-falsa"
    destino.mkdir()

    conf = tmp_path / "rclone.conf"
    conf.write_text(f"[nuvem]\ntype = alias\nremote = {destino}\n", encoding="utf-8")
    monkeypatch.setenv("RCLONE_CONFIG", str(conf))

    return destino


def _downloader_falso(conteudo: bytes):
    def fake(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        return ResultadoDownload(caminho=destino, bytes=len(conteudo))

    return fake


def test_ciclo_completo_baixar_subir_verificar_liberar(sessao, tmp_path, rclone_local):
    raiz = tmp_path / "raiz"
    settings = Settings.from_env(
        {
            "VTOWER_RAIZ": str(raiz),
            "VTOWER_RCLONE_REMOTE": "nuvem",
            # Prefixo vazio: o alias ja aponta para a pasta que faz de nuvem.
            "VTOWER_RCLONE_PREFIXO": "",
        }
    )

    arvore = ArvoreCapturada(
        plataforma="hotmart",
        projeto_nome="Criptocampos",
        origem_url="https://hotmart.com/club/x",
        modulos=(
            ModuloCapturado(
                ordem=1,
                nome="Primeiros Passos",
                aulas=(AulaCapturada(ordem=1, titulo="Exchanges", url="https://x/1"),),
            ),
        ),
    )
    projeto = ingerir(sessao, arvore, categoria="Cripto")
    item = projeto.modules[0].items[0]

    conteudo = b"conteudo-de-video" * 1000
    baixar_item(sessao, item, settings, downloader=_downloader_falso(conteudo))
    assert item.estado is Estado.DOWNLOADED
    local = Path(item.local_path)
    assert local.exists()

    # Upload real via rclone, com verificacao de tamanho e hash.
    subir_item(sessao, item, settings)
    assert item.estado is Estado.ARCHIVED
    assert item.bytes_remote == len(conteudo)

    # O arquivo chegou na "nuvem", no caminho espelhado.
    na_nuvem = (
        rclone_local / "Cripto" / "Criptocampos" / "01 - Primeiros Passos" / "01 - Exchanges.mp4"
    )
    assert na_nuvem.exists()
    assert na_nuvem.read_bytes() == conteudo

    # So agora a copia local pode sumir.
    r = liberar_espaco(sessao, projeto, confirmar=True)
    assert r.apagados == 1
    assert not local.exists()
    assert na_nuvem.exists()
    assert item.estado is Estado.ARCHIVED_REMOTO


def test_upload_corrompido_e_detectado(sessao, tmp_path, rclone_local):
    """Se o remoto nao bater com o local, o item nao pode virar archived."""
    from vtower.uploader import FalhaUpload, verificar

    raiz = tmp_path / "raiz"
    raiz.mkdir()
    local = raiz / "a.mp4"
    local.write_bytes(b"x" * 500)

    truncado = rclone_local / "a.mp4"
    truncado.write_bytes(b"x" * 100)

    with pytest.raises(FalhaUpload) as exc:
        verificar(local, "nuvem:a.mp4")
    assert "tamanho" in exc.value.mensagem.lower()
