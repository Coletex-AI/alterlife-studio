"""Testes do resolver de URL."""

from __future__ import annotations

import json

import pytest

from vtower.credentials import Cookie
from vtower.downloader import FalhaDownload
from vtower.resolver import (
    _extrair_hash,
    _extrair_m3u8_do_embed,
    eh_hotmart,
    resolver_hotmart,
    resolver_url,
)
from vtower.states import FailureKind


# ---------------------------------------------------------------- _extrair_hash


def test_extrair_hash_url_padrao():
    url = "https://hotmart.com/pt-br/club/criptocampos-comunidade/products/3228102/content/RO9javlv4P"
    assert _extrair_hash(url) == "RO9javlv4P"


def test_extrair_hash_url_sem_content():
    assert _extrair_hash("https://hotmart.com/pt-br/club/curso") is None


def test_extrair_hash_url_youtube():
    assert _extrair_hash("https://www.youtube.com/watch?v=abc123") is None


def test_extrair_hash_url_vazia():
    assert _extrair_hash("") is None


# ---------------------------------------------------------------- _extrair_product_id


def test_extrair_product_id_sucesso():
    from vtower.resolver import _extrair_product_id

    url = "https://hotmart.com/pt-br/club/criptocampos-comunidade/products/3228102/content/RO9javlv4P"
    assert _extrair_product_id(url) == "3228102"


def test_extrair_product_id_sem_products():
    from vtower.resolver import _extrair_product_id

    assert _extrair_product_id("https://hotmart.com/pt-br/club/curso/content/RO9") is None


# ---------------------------------------------------------------- eh_hotmart


def test_eh_hotmart_verdadeiro():
    assert eh_hotmart(
        "https://hotmart.com/pt-br/club/curso/products/123/content/ABC123"
    )


def test_eh_hotmart_falso():
    assert not eh_hotmart("https://www.youtube.com/watch?v=abc")


# --------------------------------------------------------- _extrair_m3u8_do_embed


def _montar_html(page_props: dict) -> str:
    data = {"props": {"pageProps": page_props}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script></html>'


def test_extrair_m3u8_sucesso():
    html = _montar_html({
        "applicationData": {
            "isDrmEnabled": False,
            "mediaAssets": [{"url": "https://vod-akm.play.hotmart.com/video/X/hls/master.m3u8?hdnts=abc"}],
        }
    })
    assert _extrair_m3u8_do_embed(html) == "https://vod-akm.play.hotmart.com/video/X/hls/master.m3u8?hdnts=abc"


def test_extrair_m3u8_jwt_expirado():
    html = _montar_html({"error": {"statusCode": 401, "title": "Unauthorized"}})
    with pytest.raises(FalhaDownload) as exc_info:
        _extrair_m3u8_do_embed(html)
    assert exc_info.value.kind is FailureKind.AUTH


def test_extrair_m3u8_drm():
    html = _montar_html({
        "applicationData": {
            "isDrmEnabled": True,
            "mediaAssets": [{"url": "https://x/drm.mpd"}],
        }
    })
    with pytest.raises(FalhaDownload) as exc_info:
        _extrair_m3u8_do_embed(html)
    assert exc_info.value.kind is FailureKind.DRM


def test_extrair_m3u8_sem_assets():
    html = _montar_html({
        "applicationData": {"isDrmEnabled": False, "mediaAssets": []}
    })
    with pytest.raises(FalhaDownload):
        _extrair_m3u8_do_embed(html)


def test_extrair_m3u8_sem_next_data():
    with pytest.raises(FalhaDownload):
        _extrair_m3u8_do_embed("<html><body>nada</body></html>")


# --------------------------------------------------------- resolver_hotmart


def _fake_cookies() -> tuple[Cookie, ...]:
    return (Cookie(name="session", value="abc123", domain=".hotmart.com"),)


def test_resolver_hotmart_fluxo_completo():
    m3u8 = "https://vod-akm.play.hotmart.com/video/X/hls/master.m3u8?hdnts=tok"
    embed = "https://cf-embed.play.hotmart.com/embed/CODE?jwtToken=xyz"

    def fake_get_json(url, jar=None):
        return {"medias": [{"url": embed, "type": "VIDEO"}]}

    def fake_get_html(url):
        return _montar_html({
            "applicationData": {
                "isDrmEnabled": False,
                "mediaAssets": [{"url": m3u8}],
            }
        })

    url = "https://hotmart.com/pt-br/club/curso/products/123/content/ABC123"
    resultado, referer = resolver_hotmart(
        url, _fake_cookies(),
        _get_json_fn=fake_get_json,
        _get_html_fn=fake_get_html,
    )
    assert resultado == m3u8
    assert referer == "https://cf-embed.play.hotmart.com/"


def test_resolver_hotmart_sem_midias():
    def fake_get_json(url, jar=None):
        return {"medias": []}

    url = "https://hotmart.com/pt-br/club/curso/products/123/content/ABC123"
    with pytest.raises(FalhaDownload):
        resolver_hotmart(
            url, _fake_cookies(),
            _get_json_fn=fake_get_json,
            _get_html_fn=lambda u: "",
        )


def test_resolver_hotmart_url_invalida():
    with pytest.raises(FalhaDownload):
        resolver_hotmart(
            "https://youtube.com/watch?v=x",
            _fake_cookies(),
        )


# --------------------------------------------------------- resolver_url


def test_resolver_url_hotmart():
    m3u8 = "https://vod.play.hotmart.com/m.m3u8?t=1"

    def fake_resolver(url, cookies):
        return m3u8, "https://cf-embed.play.hotmart.com/"

    url = "https://hotmart.com/pt-br/club/c/products/1/content/HASH"
    resultado, referer = resolver_url(
        url, _fake_cookies(), _resolver_hotmart_fn=fake_resolver
    )
    assert resultado == m3u8
    assert referer is not None


def test_resolver_url_youtube_passa_direto():
    url = "https://www.youtube.com/watch?v=abc123"
    resultado, referer = resolver_url(url)
    assert resultado == url
    assert referer is None


def test_resolver_url_hotmart_sem_cookies_chama_resolver():
    m3u8 = "https://vod.play.hotmart.com/m.m3u8?t=1"

    def fake_resolver(url, cookies):
        return m3u8, "https://cf-embed.play.hotmart.com/"

    url = "https://hotmart.com/pt-br/club/c/products/1/content/HASH"
    resultado, referer = resolver_url(
        url, cookies=None, _resolver_hotmart_fn=fake_resolver
    )
    assert resultado == m3u8
    assert referer == "https://cf-embed.play.hotmart.com/"


# --------------------------------------------------------- _bearer_token


def test_bearer_token_com_authorization_header():
    from vtower.resolver import _bearer_token

    cookies = (
        Cookie(name="outro", value="123"),
        Cookie(name="__authorization__", value="Bearer meutoken123"),
    )
    assert _bearer_token(cookies) == "meutoken123"


def test_bearer_token_com_authorization_sem_prefixo_bearer():
    from vtower.resolver import _bearer_token

    cookies = (Cookie(name="__authorization__", value="token_direto"),)
    assert _bearer_token(cookies) == "token_direto"


def test_bearer_token_cookie_nome_conhecido():
    from vtower.resolver import _bearer_token

    cookies = (Cookie(name="hotmart.token", value="tok123"),)
    assert _bearer_token(cookies) == "tok123"


def test_bearer_token_jwt_fallback():
    from vtower.resolver import _bearer_token

    jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgN_p"
    cookies = (Cookie(name="cookie_estranho", value=jwt),)
    assert _bearer_token(cookies) == jwt


def test_bearer_token_nenhum():
    from vtower.resolver import _bearer_token

    cookies = (Cookie(name="normal", value="valor_curto"),)
    assert _bearer_token(cookies, _buscar_chrome_fn=lambda: None) is None


def test_bearer_token_chrome_fallback():
    from vtower.resolver import _bearer_token

    cookies = (Cookie(name="normal", value="valor_curto"),)
    fake_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIn0.sig"
    assert _bearer_token(cookies, _buscar_chrome_fn=lambda: fake_jwt) == fake_jwt


# --------------------------------------------------- ScaleUp & Cademi


def test_eh_scaleup():
    from vtower.resolver import eh_scaleup

    assert eh_scaleup("https://player.scaleup.com.br/embed/a4c1ca08a03bbf10130f6fc228cc9c456553001b")
    assert eh_scaleup("https://stream4.scaleup.com.br/player/v1/playlists/a4c1ca08a03bbf10130f6fc228cc9c456553001b?token=123")
    assert eh_scaleup("https://stream.smartplayer.io/xyz/123/video.mp4")
    assert not eh_scaleup("https://hotmart.com/content/abc")


def test_eh_cademi():
    from vtower.resolver import eh_cademi

    assert eh_cademi("https://aluno.enzoneto.com/area/conteudo/aula/7643874")
    assert eh_cademi("https://curso.cademi.com.br/area/conteudo/aula/12345")
    assert not eh_cademi("https://aluno.enzoneto.com/area/vitrine/home")
    assert not eh_cademi("https://hotmart.com/content/abc")


def test_resolver_scaleup_html_com_prefetch():
    from vtower.resolver import resolver_scaleup

    fake_html = """
    <html><head>
    <meta id="hls-prefetch-url" content="https://stream4.scaleup.com.br/player/v1/playlists/abc?token=xyz" />
    </head></html>
    """
    url, referer = resolver_scaleup(
        "https://player.scaleup.com.br/embed/abc",
        _get_html_fn=lambda u: fake_html,
    )
    assert url == "https://stream4.scaleup.com.br/player/v1/playlists/abc?token=xyz"
    assert referer == "https://player.scaleup.com.br/"


def test_resolver_scaleup_ja_e_stream():
    from vtower.resolver import resolver_scaleup

    stream = "https://stream.smartplayer.io/123/456/master.m3u8?token=abc"
    url, referer = resolver_scaleup(stream)
    assert url == stream
    assert referer == "https://player.scaleup.com.br/"


def test_resolver_url_scaleup():
    from vtower.resolver import resolver_url

    embed = "https://player.scaleup.com.br/embed/test123"
    fake_resolved = ("https://stream4.scaleup.com.br/playlist.m3u8", "https://player.scaleup.com.br/")
    url, referer = resolver_url(embed, _resolver_scaleup_fn=lambda u: fake_resolved)
    assert url == "https://stream4.scaleup.com.br/playlist.m3u8"
    assert referer == "https://player.scaleup.com.br/"


# ------------------------------------------------- Cademi: sessao vs formato

#: A Cademi nao devolve 401 para quem nao esta logado: devolve 200 com a
#: pagina de login, depois de redirecionar. O corpo abaixo e o esqueleto do
#: que ela mandou de verdade em 22/09/2026.
_HTML_LOGIN = """
<html><head><title>Login - ESCOLA CHEF ENZON NETO</title></head>
<body><form action="/auth/login" method="post">
<input type="email" name="email"><input type="password" name="senha">
</form></body></html>
"""

_URL_AULA = "https://aluno.enzoneto.com/area/conteudo/aula/8968845"
_URL_LOGIN = "https://aluno.enzoneto.com/auth/login?redirect=%2Farea%2Fconteudo%2Faula%2F8968845"


def test_resolver_cademi_sessao_expirada_e_falha_de_auth():
    """Sem sessao a pagina nao tem player — mas o motivo e login, nao formato."""
    from vtower.resolver import resolver_cademi

    with pytest.raises(FalhaDownload) as erro:
        resolver_cademi(_URL_AULA, (), _get_html_fn=lambda u, c: (_HTML_LOGIN, _URL_LOGIN))

    assert erro.value.kind is FailureKind.AUTH
    assert "sess" in erro.value.mensagem.lower()
    assert "player" not in erro.value.mensagem.lower()


def test_resolver_cademi_acha_o_embed_do_scaleup():
    from vtower.resolver import resolver_cademi

    html = '<div><iframe src="https://player.scaleup.com.br/embed/abc123"></iframe></div>'
    url, referer = resolver_cademi(
        _URL_AULA,
        (),
        _get_html_fn=lambda u, c: (html, _URL_AULA),
        _resolver_scaleup_fn=lambda u: (u, "https://player.scaleup.com.br/"),
    )
    assert url == "https://player.scaleup.com.br/embed/abc123"
    assert referer == "https://player.scaleup.com.br/"


def test_resolver_cademi_logado_mas_sem_player_continua_desconhecido():
    """Estando logado, nao achar player e mesmo um formato que nao conhecemos."""
    from vtower.resolver import resolver_cademi

    html = "<html><body><h1>Ebook</h1><p>Sem video nenhum aqui.</p></body></html>"
    with pytest.raises(FalhaDownload) as erro:
        resolver_cademi(_URL_AULA, (), _get_html_fn=lambda u, c: (html, _URL_AULA))

    assert erro.value.kind is FailureKind.UNKNOWN
    assert "player" in erro.value.mensagem.lower()



