import pytest

from vtower.states import (
    Estado,
    FailureKind,
    TransicaoInvalida,
    deve_retentar,
    elegivel_para_limpeza,
    estado_orfao_para_pendente,
    pode_transitar,
    validar_transicao,
)


@pytest.mark.parametrize(
    "de,para",
    [
        (Estado.PENDING, Estado.DOWNLOADING),
        (Estado.DOWNLOADING, Estado.DOWNLOADED),
        (Estado.DOWNLOADING, Estado.FAILED),
        (Estado.DOWNLOADED, Estado.UPLOADING),
        (Estado.UPLOADING, Estado.ARCHIVED),
        (Estado.UPLOADING, Estado.FAILED),
        (Estado.ARCHIVED, Estado.ARCHIVED_REMOTO),
        (Estado.FAILED, Estado.PENDING),
    ],
)
def test_transicoes_validas(de, para):
    assert pode_transitar(de, para)


@pytest.mark.parametrize(
    "de,para",
    [
        (Estado.PENDING, Estado.ARCHIVED),
        (Estado.PENDING, Estado.DOWNLOADED),
        (Estado.DOWNLOADING, Estado.ARCHIVED),
        (Estado.DOWNLOADED, Estado.ARCHIVED),
        (Estado.ARCHIVED_REMOTO, Estado.ARCHIVED),
        (Estado.FAILED, Estado.DOWNLOADED),
    ],
)
def test_transicoes_invalidas(de, para):
    assert not pode_transitar(de, para)


def test_validar_transicao_levanta_com_mensagem_util():
    with pytest.raises(TransicaoInvalida) as exc:
        validar_transicao(Estado.PENDING, Estado.ARCHIVED)
    assert "pending" in str(exc.value)
    assert "archived" in str(exc.value)


def test_validar_transicao_valida_nao_levanta():
    validar_transicao(Estado.PENDING, Estado.DOWNLOADING)


def test_so_archived_eh_elegivel_para_limpeza():
    assert elegivel_para_limpeza(Estado.ARCHIVED)
    for estado in Estado:
        if estado is not Estado.ARCHIVED:
            assert not elegivel_para_limpeza(estado), f"{estado} nao pode ser limpavel"


def test_downloaded_nunca_eh_limpavel():
    """A invariante que impede apagar arquivo que nao subiu para a nuvem."""
    assert not elegivel_para_limpeza(Estado.DOWNLOADED)


def test_drm_nunca_retenta():
    assert not deve_retentar(FailureKind.DRM, tentativas=0)


def test_auth_e_disk_nunca_retentam():
    assert not deve_retentar(FailureKind.AUTH, tentativas=0)
    assert not deve_retentar(FailureKind.DISK, tentativas=0)


def test_network_retenta_ate_o_limite():
    assert deve_retentar(FailureKind.NETWORK, tentativas=0)
    assert deve_retentar(FailureKind.NETWORK, tentativas=2)
    assert not deve_retentar(FailureKind.NETWORK, tentativas=3)


def test_orfaos_voltam_para_estado_seguro():
    assert estado_orfao_para_pendente(Estado.DOWNLOADING) is Estado.PENDING
    assert estado_orfao_para_pendente(Estado.UPLOADING) is Estado.DOWNLOADED
    assert estado_orfao_para_pendente(Estado.ARCHIVED) is Estado.ARCHIVED
