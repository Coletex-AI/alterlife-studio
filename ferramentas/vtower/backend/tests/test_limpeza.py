from pathlib import Path

import pytest

from vtower.limpeza import candidatos_para_limpeza, liberar_espaco
from vtower.models import Item, Module, Project
from vtower.states import Estado


@pytest.fixture
def projeto(sessao) -> Project:
    p = Project(nome="Curso", categoria="Cripto", plataforma="hotmart")
    m = Module(project=p, ordem=1, nome="Geral")
    sessao.add(m)
    sessao.flush()
    return p


def _item(sessao, projeto, tmp_path, *, ordem, estado, conteudo=b"12345", com_arquivo=True):
    caminho = tmp_path / f"{ordem}.mp4"
    if com_arquivo:
        caminho.write_bytes(conteudo)
    i = Item(
        module=projeto.modules[0],
        ordem=ordem,
        titulo=f"Aula {ordem}",
        source_url=f"https://x/{ordem}",
    )
    i.estado = estado
    i.local_path = str(caminho) if com_arquivo else None
    i.bytes_local = len(conteudo) if com_arquivo else None
    sessao.add(i)
    sessao.flush()
    return i


def test_so_archived_entra_na_lista(sessao, projeto, tmp_path):
    arquivado = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    _item(sessao, projeto, tmp_path, ordem=2, estado=Estado.DOWNLOADED)
    _item(sessao, projeto, tmp_path, ordem=3, estado=Estado.PENDING, com_arquivo=False)
    _item(sessao, projeto, tmp_path, ordem=4, estado=Estado.FAILED)

    candidatos = candidatos_para_limpeza(sessao, projeto)
    assert [c.item_id for c in candidatos] == [arquivado.id]


def test_downloaded_nunca_entra_mesmo_com_arquivo_grande(sessao, projeto, tmp_path):
    """A invariante central da fase: baixado mas nao confirmado na nuvem nao se apaga."""
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.DOWNLOADED, conteudo=b"x" * 5000)
    assert candidatos_para_limpeza(sessao, projeto) == ()


def test_archived_sem_arquivo_em_disco_nao_entra(sessao, projeto, tmp_path):
    item = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    Path(item.local_path).unlink()
    assert candidatos_para_limpeza(sessao, projeto) == ()


def test_archived_remoto_nao_entra_de_novo(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED_REMOTO, com_arquivo=False)
    assert candidatos_para_limpeza(sessao, projeto) == ()


def test_liberar_sem_confirmar_nao_apaga_nada(sessao, projeto, tmp_path):
    item = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)

    r = liberar_espaco(sessao, projeto)

    assert r.apagados == 0
    assert r.bytes_total == 5
    assert len(r.candidatos) == 1
    assert Path(item.local_path).exists()
    assert item.estado == Estado.ARCHIVED


def test_liberar_com_confirmar_apaga_e_marca(sessao, projeto, tmp_path):
    item = _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    item.remote_path = "gdrive:vtower/a.mp4"
    sessao.flush()
    caminho = Path(item.local_path)

    r = liberar_espaco(sessao, projeto, confirmar=True)

    assert r.apagados == 1
    assert not caminho.exists()
    assert item.estado == Estado.ARCHIVED_REMOTO
    assert item.local_path is None
    assert item.bytes_local is None
    assert item.remote_path == "gdrive:vtower/a.mp4"


def test_liberar_soma_os_bytes(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED, conteudo=b"a" * 100)
    _item(sessao, projeto, tmp_path, ordem=2, estado=Estado.ARCHIVED, conteudo=b"b" * 250)

    r = liberar_espaco(sessao, projeto)
    assert r.bytes_total == 350


def test_liberar_em_projeto_sem_candidatos(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.DOWNLOADED)
    r = liberar_espaco(sessao, projeto, confirmar=True)
    assert r.apagados == 0
    assert r.candidatos == ()


def test_liberar_e_idempotente(sessao, projeto, tmp_path):
    _item(sessao, projeto, tmp_path, ordem=1, estado=Estado.ARCHIVED)
    liberar_espaco(sessao, projeto, confirmar=True)
    r = liberar_espaco(sessao, projeto, confirmar=True)
    assert r.apagados == 0
