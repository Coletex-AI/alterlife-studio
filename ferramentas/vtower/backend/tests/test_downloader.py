from contextlib import contextmanager
from pathlib import Path

import pytest

from vtower.downloader import (
    FalhaDownload,
    Progresso,
    baixar,
    classificar_erro,
)
from vtower.states import FailureKind


@pytest.mark.parametrize(
    "mensagem,esperado",
    [
        ("This video is DRM protected", FailureKind.DRM),
        ("Widevine license required", FailureKind.DRM),
        ("PlayReady content cannot be downloaded", FailureKind.DRM),
        ("HTTP Error 403: Forbidden", FailureKind.AUTH),
        ("Please sign in to view this video", FailureKind.AUTH),
        ("Use --cookies to pass cookies", FailureKind.AUTH),
        ("The read operation timed out", FailureKind.NETWORK),
        ("Connection reset by peer", FailureKind.NETWORK),
        ("HTTP Error 503: Service Unavailable", FailureKind.NETWORK),
        ("[Errno 28] No space left on device", FailureKind.DISK),
        ("algo completamente inesperado", FailureKind.UNKNOWN),
    ],
)
def test_classificar_erro(mensagem, esperado):
    assert classificar_erro(Exception(mensagem)) is esperado


def test_drm_tem_prioridade_sobre_auth():
    """Mensagem que cita DRM e login ao mesmo tempo e DRM: o retry nao ajudaria."""
    assert classificar_erro(Exception("DRM protected, please sign in")) is FailureKind.DRM


def test_progresso_calcula_fracao():
    assert Progresso(baixados=50, total=100, velocidade_bps=None, eta_s=None).fracao == 0.5


def test_progresso_sem_total_e_zero():
    assert Progresso(baixados=50, total=None, velocidade_bps=None, eta_s=None).fracao == 0.0


def test_progresso_nunca_passa_de_um():
    assert Progresso(baixados=150, total=100, velocidade_bps=None, eta_s=None).fracao == 1.0


def _fake_ydl(conteudo=b"video", ext=".mp4", erro=None, progressos=()):
    """Fabrica um YoutubeDL falso que escreve um arquivo em vez de baixar."""

    @contextmanager
    def factory(opts: dict):
        class FakeYDL:
            def download(self, urls):
                if erro is not None:
                    raise erro
                for hook in opts.get("progress_hooks", []):
                    for p in progressos:
                        hook(p)
                alvo = Path(opts["outtmpl"].replace("%(ext)s", ext.lstrip(".")))
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_bytes(conteudo)

        yield FakeYDL()

    return factory


def test_baixar_grava_no_destino_exato(tmp_path):
    destino = tmp_path / "cat" / "proj" / "01 - Aula.mp4"
    resultado = baixar("https://x/1", destino, ydl_factory=_fake_ydl())
    assert resultado.caminho == destino
    assert destino.read_bytes() == b"video"
    assert resultado.bytes == 5


def test_baixar_renomeia_quando_a_extensao_difere(tmp_path):
    destino = tmp_path / "01 - Aula.mp4"
    resultado = baixar("https://x/1", destino, ydl_factory=_fake_ydl(ext=".mkv"))
    assert resultado.caminho == destino
    assert destino.exists()
    assert not (tmp_path / "01 - Aula.mkv").exists()


def test_baixar_repassa_o_formato(tmp_path):
    capturado = {}

    @contextmanager
    def factory(opts):
        capturado.update(opts)

        class FakeYDL:
            def download(self, urls):
                Path(opts["outtmpl"].replace("%(ext)s", "mp4")).write_bytes(b"x")

        yield FakeYDL()

    baixar("https://x/1", tmp_path / "a.mp4", formato="worst", ydl_factory=factory)
    assert capturado["format"] == "worst"
    assert capturado["continuedl"] is True


def test_baixar_emite_progresso(tmp_path):
    vistos: list[Progresso] = []
    progressos = [
        {
            "status": "downloading",
            "downloaded_bytes": 50,
            "total_bytes": 100,
            "speed": 1000.0,
            "eta": 3,
        },
        {"status": "finished", "downloaded_bytes": 100, "total_bytes": 100},
    ]
    baixar(
        "https://x/1",
        tmp_path / "a.mp4",
        on_progress=vistos.append,
        ydl_factory=_fake_ydl(progressos=progressos),
    )
    assert len(vistos) == 1
    assert vistos[0].fracao == 0.5
    assert vistos[0].velocidade_bps == 1000
    assert vistos[0].eta_s == 3


def test_baixar_converte_erro_em_falha_classificada(tmp_path):
    factory = _fake_ydl(erro=Exception("This video is DRM protected"))
    with pytest.raises(FalhaDownload) as exc:
        baixar("https://x/1", tmp_path / "a.mp4", ydl_factory=factory)
    assert exc.value.kind is FailureKind.DRM
    assert "DRM" in exc.value.mensagem


def test_baixar_falha_quando_nada_foi_escrito(tmp_path):
    @contextmanager
    def factory(opts):
        class FakeYDL:
            def download(self, urls):
                pass

        yield FakeYDL()

    with pytest.raises(FalhaDownload) as exc:
        baixar("https://x/1", tmp_path / "a.mp4", ydl_factory=factory)
    assert exc.value.kind is FailureKind.UNKNOWN


def test_baixar_ignora_arquivos_part(tmp_path):
    destino = tmp_path / "a.mp4"
    (tmp_path / "a.mp4.part").write_bytes(b"parcial")
    resultado = baixar("https://x/1", destino, ydl_factory=_fake_ydl())
    assert resultado.caminho == destino
    assert resultado.bytes == 5


@pytest.mark.rede
def test_baixar_de_verdade_do_youtube(tmp_path):
    """Roda com: pytest -m rede

    O seletor precisa do fallback '/worst': em video DASH, imagem e som vem
    em faixas separadas, e um seletor que exija formato ja combinado numa
    resolucao especifica simplesmente nao encontra nada.
    """
    destino = tmp_path / "teste.mp4"
    resultado = baixar(
        "https://www.youtube.com/watch?v=aqz-KE-bpKQ",
        destino,
        formato="worstvideo[height<=360]+worstaudio/worst",
    )
    assert resultado.caminho.exists()
    assert resultado.bytes > 0
