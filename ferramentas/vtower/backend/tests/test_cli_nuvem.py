from contextlib import contextmanager

import pytest
from typer.testing import CliRunner

from vtower.cli import app
from vtower.downloader import ResultadoDownload
from vtower.states import FailureKind
from vtower.uploader import FalhaUpload, ResultadoUpload

runner = CliRunner()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("VTOWER_RAIZ", str(tmp_path))
    monkeypatch.setenv("VTOWER_RCLONE_REMOTE", "gdrive")
    monkeypatch.setenv("VTOWER_RCLONE_PREFIXO", "vtower")
    return tmp_path


@pytest.fixture
def com_projeto_baixado(env, monkeypatch):
    @contextmanager
    def extrator_factory(opts):
        class Fake:
            def extract_info(self, url, download=False):
                return {
                    "_type": "video",
                    "title": "Aula unica",
                    "duration": 60,
                    "webpage_url": "https://x/1",
                }

        yield Fake()

    def baixar_falso(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"conteudo")
        return ResultadoDownload(destino, 8)

    monkeypatch.setattr("vtower.extrator._ydl_real", extrator_factory)
    monkeypatch.setattr("vtower.cli.baixar_url", baixar_falso)

    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    runner.invoke(app, ["baixar", "1"])
    return env


def _enviar_ok(local, remote_path, **kwargs):
    return ResultadoUpload(remote_path=remote_path, bytes=local.stat().st_size, hash_md5="abc")


def test_checar_lista_remotes(env, monkeypatch):
    monkeypatch.setattr("vtower.cli.remotes_configurados", lambda: ["gdrive", "onedrive"])
    r = runner.invoke(app, ["checar"])
    assert r.exit_code == 0
    assert "gdrive" in r.stdout


def test_checar_avisa_quando_nao_ha_remote(env, monkeypatch):
    monkeypatch.setattr("vtower.cli.remotes_configurados", lambda: [])
    r = runner.invoke(app, ["checar"])
    assert r.exit_code == 0
    assert "rclone config" in r.stdout


def test_subir_arquiva_o_projeto(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    r = runner.invoke(app, ["subir", "1"])
    assert r.exit_code == 0, r.stdout
    assert "1/1" in r.stdout

    listagem = runner.invoke(app, ["listar"])
    assert "archived" in listagem.stdout


def test_subir_sem_nada_pendente(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    runner.invoke(app, ["subir", "1"])
    r = runner.invoke(app, ["subir", "1"])
    assert r.exit_code == 0
    assert "nada a subir" in r.stdout.lower()


def test_subir_reporta_falha_classificada(com_projeto_baixado, monkeypatch):
    def falha(local, remote_path, **kwargs):
        raise FalhaUpload(FailureKind.AUTH, "token expired")

    monkeypatch.setattr("vtower.cli.enviar", falha)
    r = runner.invoke(app, ["subir", "1"])
    assert r.exit_code == 1
    assert "auth" in r.stdout


def test_subir_projeto_inexistente(env):
    r = runner.invoke(app, ["subir", "99"])
    assert r.exit_code == 1
    assert "nao encontrado" in r.stdout.lower()


def test_liberar_espaco_sem_confirmar_apenas_lista(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    runner.invoke(app, ["subir", "1"])

    r = runner.invoke(app, ["liberar-espaco", "1"])
    assert r.exit_code == 0
    assert "Aula unica" in r.stdout
    assert "--confirmar" in r.stdout

    esperado = com_projeto_baixado / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()


def test_liberar_espaco_com_confirmar_apaga(com_projeto_baixado, monkeypatch):
    monkeypatch.setattr("vtower.cli.enviar", _enviar_ok)
    runner.invoke(app, ["subir", "1"])

    esperado = com_projeto_baixado / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()

    r = runner.invoke(app, ["liberar-espaco", "1", "--confirmar"])
    assert r.exit_code == 0
    assert not esperado.exists()


def test_liberar_espaco_recusa_item_nao_arquivado(com_projeto_baixado):
    """Baixado mas nao subido: a CLI nao pode oferecer isso para apagar."""
    r = runner.invoke(app, ["liberar-espaco", "1", "--confirmar"])
    assert r.exit_code == 0
    assert "nada" in r.stdout.lower()

    esperado = com_projeto_baixado / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()
