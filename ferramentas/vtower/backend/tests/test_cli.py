from contextlib import contextmanager

import pytest
from typer.testing import CliRunner

from vtower.cli import app
from vtower.downloader import ResultadoDownload

runner = CliRunner()


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("VTOWER_RAIZ", str(tmp_path))
    return tmp_path


def _fake_info(titulo="Aula unica"):
    return {"_type": "video", "title": titulo, "duration": 60, "webpage_url": "https://x/1"}


@pytest.fixture
def ytdlp_falso(monkeypatch):
    """Substitui o yt-dlp tanto no extrator quanto no downloader."""

    @contextmanager
    def extrator_factory(opts):
        class Fake:
            def extract_info(self, url, download=False):
                return _fake_info()

        yield Fake()

    def baixar_falso(url, destino, formato, **kwargs):
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"conteudo")
        return ResultadoDownload(destino, 8)

    monkeypatch.setattr("vtower.extrator._ydl_real", extrator_factory)
    monkeypatch.setattr("vtower.cli.baixar_url", baixar_falso)


def test_checar_reporta_binarios(env):
    r = runner.invoke(app, ["checar"])
    assert r.exit_code == 0
    assert "ffmpeg" in r.stdout
    assert "rclone" in r.stdout


def test_add_cria_projeto(env, ytdlp_falso):
    r = runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    assert r.exit_code == 0, r.stdout
    assert "Aula unica" in r.stdout
    assert "1 aula" in r.stdout


def test_listar_mostra_o_projeto(env, ytdlp_falso):
    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    r = runner.invoke(app, ["listar"])
    assert r.exit_code == 0
    assert "Cripto" in r.stdout
    assert "Aula unica" in r.stdout
    assert "pending" in r.stdout


def test_baixar_grava_no_caminho_certo(env, ytdlp_falso):
    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    r = runner.invoke(app, ["baixar", "1"])
    assert r.exit_code == 0, r.stdout

    esperado = env / "Cripto" / "Aula unica" / "01 - Geral" / "01 - Aula unica.mp4"
    assert esperado.exists()
    assert esperado.read_bytes() == b"conteudo"


def test_baixar_e_idempotente(env, ytdlp_falso):
    runner.invoke(app, ["add", "https://x/1", "--categoria", "Cripto"])
    runner.invoke(app, ["baixar", "1"])
    r = runner.invoke(app, ["baixar", "1"])
    assert r.exit_code == 0
    assert "nada a fazer" in r.stdout.lower()


def test_add_permite_nome_de_projeto_e_modulo(env, ytdlp_falso):
    r = runner.invoke(
        app,
        [
            "add",
            "https://x/1",
            "--categoria",
            "Cripto",
            "--projeto",
            "Meu Curso",
            "--modulo",
            "Intro",
        ],
    )
    assert r.exit_code == 0
    runner.invoke(app, ["baixar", "1"])
    assert (env / "Cripto" / "Meu Curso" / "01 - Intro" / "01 - Aula unica.mp4").exists()


def test_baixar_projeto_inexistente_falha_com_mensagem(env):
    r = runner.invoke(app, ["baixar", "99"])
    assert r.exit_code == 1
    assert "nao encontrado" in r.stdout.lower()
