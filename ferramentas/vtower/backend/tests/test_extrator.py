from contextlib import contextmanager

import pytest

from vtower.downloader import FalhaDownload
from vtower.extrator import extrair_arvore, plataforma_de
from vtower.states import FailureKind


@pytest.mark.parametrize(
    "url,esperado",
    [
        ("https://www.youtube.com/watch?v=abc", "youtube"),
        ("https://youtu.be/abc", "youtube"),
        ("https://hotmart.com/pt-BR/club/x/products/1/content/y", "hotmart"),
        ("https://vimeo.com/123", "generico"),
    ],
)
def test_plataforma_de(url, esperado):
    assert plataforma_de(url) == esperado


def _fake_ydl(info, erro=None):
    @contextmanager
    def factory(opts):
        class FakeYDL:
            def extract_info(self, url, download=False):
                if erro is not None:
                    raise erro
                return info

        yield FakeYDL()

    return factory


def test_video_unico_vira_projeto_de_uma_aula():
    info = {
        "_type": "video",
        "id": "abc",
        "title": "Como usar o Binance",
        "duration": 630,
        "webpage_url": "https://www.youtube.com/watch?v=abc",
    }
    arvore = extrair_arvore("https://www.youtube.com/watch?v=abc", ydl_factory=_fake_ydl(info))

    assert arvore.plataforma == "youtube"
    assert arvore.projeto_nome == "Como usar o Binance"
    assert len(arvore.modulos) == 1
    assert arvore.modulos[0].nome == "Geral"
    aula = arvore.modulos[0].aulas[0]
    assert aula.ordem == 1
    assert aula.titulo == "Como usar o Binance"
    assert aula.duracao_s == 630


def test_playlist_vira_projeto_com_varias_aulas():
    info = {
        "_type": "playlist",
        "title": "Curso de Cripto",
        "webpage_url": "https://www.youtube.com/playlist?list=PL1",
        "entries": [
            {"title": "Aula 1", "url": "https://youtu.be/a", "duration": 100},
            {"title": "Aula 2", "url": "https://youtu.be/b", "duration": 200},
        ],
    }
    arvore = extrair_arvore("https://www.youtube.com/playlist?list=PL1", ydl_factory=_fake_ydl(info))

    assert arvore.projeto_nome == "Curso de Cripto"
    aulas = arvore.modulos[0].aulas
    assert [a.ordem for a in aulas] == [1, 2]
    assert [a.titulo for a in aulas] == ["Aula 1", "Aula 2"]
    assert [a.url for a in aulas] == ["https://youtu.be/a", "https://youtu.be/b"]


def test_playlist_ignora_entradas_nulas():
    """Video removido ou privado aparece como None na lista do yt-dlp."""
    info = {
        "_type": "playlist",
        "title": "Curso",
        "webpage_url": "https://x/pl",
        "entries": [None, {"title": "Aula 2", "url": "https://youtu.be/b"}],
    }
    arvore = extrair_arvore("https://x/pl", ydl_factory=_fake_ydl(info))
    aulas = arvore.modulos[0].aulas
    assert len(aulas) == 1
    assert aulas[0].ordem == 1


def test_entrada_sem_url_usa_o_id():
    info = {
        "_type": "playlist",
        "title": "Curso",
        "webpage_url": "https://x/pl",
        "entries": [{"title": "Aula", "id": "xyz"}],
    }
    arvore = extrair_arvore("https://x/pl", ydl_factory=_fake_ydl(info))
    assert arvore.modulos[0].aulas[0].url == "xyz"


def test_nome_do_modulo_e_configuravel():
    info = {"_type": "video", "title": "T", "webpage_url": "https://x/1"}
    arvore = extrair_arvore("https://x/1", modulo="Introducao", ydl_factory=_fake_ydl(info))
    assert arvore.modulos[0].nome == "Introducao"


def test_sem_titulo_usa_placeholder():
    info = {"_type": "video", "webpage_url": "https://x/1"}
    arvore = extrair_arvore("https://x/1", ydl_factory=_fake_ydl(info))
    assert arvore.projeto_nome == "Sem titulo"


def test_erro_do_ytdlp_vira_falha_classificada():
    factory = _fake_ydl(None, erro=Exception("HTTP Error 403: Forbidden"))
    with pytest.raises(FalhaDownload) as exc:
        extrair_arvore("https://x/1", ydl_factory=factory)
    assert exc.value.kind is FailureKind.AUTH


def test_info_vazia_vira_falha():
    with pytest.raises(FalhaDownload):
        extrair_arvore("https://x/1", ydl_factory=_fake_ydl(None))


def test_hotmart_avisa_que_precisa_da_extensao():
    """yt-dlp nao le a Hotmart Club: e SPA atras de login, sem extrator.

    A mensagem precisa dizer o que fazer, e nao so que falhou.
    """
    url = "https://hotmart.com/pt-br/club/cripto/products/3228102"
    with pytest.raises(FalhaDownload) as exc:
        extrair_arvore(url)

    mensagem = exc.value.mensagem.lower()
    assert "extens" in mensagem
    assert "hotmart" in mensagem


def test_hotmart_nao_chega_a_consultar_o_ytdlp():
    """Sabemos de antemao que nao vai funcionar: falhar rapido e mais honesto."""
    chamou = {"sim": False}

    @contextmanager
    def nao_deveria(opts):
        chamou["sim"] = True
        yield None

    with pytest.raises(FalhaDownload):
        extrair_arvore("https://hotmart.com/club/x", ydl_factory=nao_deveria)
    assert chamou["sim"] is False


def test_youtube_continua_passando_pelo_ytdlp():
    info = {"_type": "video", "title": "T", "webpage_url": "https://youtu.be/a"}
    arvore = extrair_arvore("https://youtu.be/a", ydl_factory=_fake_ydl(info))
    assert arvore.projeto_nome == "T"


def test_mensagem_da_hotmart_manda_usar_a_extensao():
    """A extensao existe desde a Fase 4. A mensagem dizia que nao."""
    from vtower.extrator import PLATAFORMAS_COM_EXTENSAO

    recado = PLATAFORMAS_COM_EXTENSAO["hotmart"]
    assert "extensao" in recado.lower() or "extensão" in recado.lower()
    assert "nao existe" not in recado.lower()
    assert "não existe" not in recado.lower()


def test_extrair_arvore_com_cookiefile_explicito(tmp_path):
    arquivo = tmp_path / "cookies.txt"
    arquivo.write_text("test cookies")
    opts_capturados = {}

    @contextmanager
    def fake_factory(opts):
        opts_capturados.update(opts)
        class FakeYDL:
            def extract_info(self, url, download=False):
                return {"_type": "video", "title": "Vídeo VIP", "webpage_url": url}
        yield FakeYDL()

    arvore = extrair_arvore(
        "https://www.youtube.com/watch?v=vip",
        cookiefile=arquivo,
        ydl_factory=fake_factory,
    )
    assert arvore.projeto_nome == "Vídeo VIP"
    assert opts_capturados.get("cookiefile") == str(arquivo)


def test_extrair_arvore_usa_cookiefile_padrao_se_existir(tmp_path, monkeypatch):
    fake_padrao = tmp_path / "cookies.txt"
    fake_padrao.write_text("padrao cookies")
    monkeypatch.setattr("vtower.extrator._cookiefile_padrao", lambda: fake_padrao)
    opts_capturados = {}

    @contextmanager
    def fake_factory(opts):
        opts_capturados.update(opts)
        class FakeYDL:
            def extract_info(self, url, download=False):
                return {"_type": "video", "title": "Vídeo VIP 2", "webpage_url": url}
        yield FakeYDL()

    arvore = extrair_arvore(
        "https://www.youtube.com/watch?v=vip2",
        ydl_factory=fake_factory,
    )
    assert arvore.projeto_nome == "Vídeo VIP 2"
    assert opts_capturados.get("cookiefile") == str(fake_padrao)
