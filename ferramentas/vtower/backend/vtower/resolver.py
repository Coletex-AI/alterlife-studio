"""Resolve URLs de plataformas que o yt-dlp nao suporta nativamente.

A Hotmart e o caso: a URL que o catalogo guarda e a da pagina da aula,
nao a do video. Este modulo traduz uma na outra antes do download.
"""

from __future__ import annotations

import json
import re
import urllib.request
from typing import Sequence

from vtower.downloader import FalhaDownload
from vtower.states import FailureKind

_HOTMART_RE = re.compile(
    r"hotmart\.com/.+/content/([A-Za-z0-9]+)$"
)

_LESSONS_API = (
    "https://api-club-course-consumption-gateway-ga.cb.hotmart.com"
    "/v2/web/lessons/{hash}"
)

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


_PRODUCT_ID_RE = re.compile(r"/products/(\d+)")


def _extrair_hash(url: str) -> str | None:
    """Extrai o hash da aula de uma URL de pagina Hotmart."""
    m = _HOTMART_RE.search(url)
    return m.group(1) if m else None


def _extrair_product_id(url: str) -> str | None:
    """Extrai o ID numerico do produto da URL da Hotmart."""
    m = _PRODUCT_ID_RE.search(url)
    return m.group(1) if m else None


def _cookie_header(cookies: Sequence[Cookie]) -> str:
    """Formata cookies como string para o header Cookie.

    Envia todos direto no header em vez de depender do MozillaCookieJar,
    que falha para subdominios profundos como cb.hotmart.com.
    Filtra marcadores internos como __authorization__.
    """
    return "; ".join(
        f"{c.name}={c.value}" for c in cookies if c.name != "__authorization__"
    )


#: Nomes de cookie que a Hotmart usa para guardar o access token OAuth.
#: O frontend manda esse valor como `Authorization: Bearer <token>`.
_TOKEN_COOKIE_NAMES = (
    "access_token",
    "hotmart.token",
    "club.token",
    "token",
)


def _buscar_token_no_chrome() -> str | None:
    """Busca o token ativo da Hotmart diretamente no LevelDB do Chrome."""
    import glob
    import os

    user_data = os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data")
    ldb_files = glob.glob(
        os.path.join(user_data, "**", "Local Storage", "leveldb", "*.ldb"),
        recursive=True,
    ) + glob.glob(
        os.path.join(user_data, "**", "Local Storage", "leveldb", "*.log"),
        recursive=True,
    )
    ldb_files.sort(
        key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0,
        reverse=True,
    )
    for f in ldb_files:
        try:
            with open(f, "rb") as fp:
                content = fp.read()
                if b"https://hotmart.com" not in content:
                    continue
                idx = 0
                while True:
                    idx = content.find(b"eyJhbGci", idx)
                    if idx == -1:
                        break
                    end = idx
                    while end < len(content) and chr(content[end]) in (
                        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"
                    ):
                        end += 1
                    tok = content[idx:end].decode("latin1", errors="ignore")
                    if len(tok) > 1000 and tok.count(".") == 2:
                        return tok
                    idx = end + 1
        except Exception:
            pass
    return None


def _bearer_token(
    cookies: Sequence[Cookie],
    *,
    _buscar_chrome_fn=_buscar_token_no_chrome,
) -> str | None:
    """Extrai o Bearer token dos cookies da Hotmart ou diretamente do Chrome."""
    # 1. Header Authorization capturado diretamente pela extensao
    for c in cookies:
        if c.name == "__authorization__":
            val = c.value.strip()
            return val[7:].strip() if val.lower().startswith("bearer ") else val

    # 2. Cookies com nomes conhecidos
    for nome in _TOKEN_COOKIE_NAMES:
        for c in cookies:
            if c.name == nome and c.value:
                val = c.value.strip()
                return val[7:].strip() if val.lower().startswith("bearer ") else val

    # 3. Fallback: qualquer cookie cujo valor pareca um JWT (xxx.yyy.zzz)
    import re
    jwt_re = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
    for c in cookies:
        if len(c.value) > 30 and jwt_re.match(c.value):
            return c.value

    # 4. Fallback automatico direto do Chrome
    token_auto = _buscar_chrome_fn()
    if token_auto:
        print(f"[vTower Resolver] Token Hotmart lido automaticamente do Chrome ({len(token_auto)} chars)")
        return token_auto

    return None


def _classificar_http_erro(exc: Exception) -> FailureKind:
    """401/403 e autenticacao, nao rede."""
    texto = str(exc).lower()
    if "401" in texto or "403" in texto or "unauthorized" in texto or "forbidden" in texto:
        return FailureKind.AUTH
    return FailureKind.NETWORK


def _get_json(
    url: str,
    cookies: Sequence[Cookie] | None = None,
    *,
    product_id: str | None = None,
) -> dict:
    """GET com cookies, Bearer token e User-Agent, devolve o JSON parseado."""
    headers = {
        "User-Agent": _UA,
        "Accept": "application/json, text/html, */*",
        "Referer": "https://hotmart.com/",
        "Origin": "https://hotmart.com",
    }
    if product_id:
        headers["x-product-id"] = str(product_id)
    if cookies:
        cookie_str = _cookie_header(cookies)
        if cookie_str:
            headers["Cookie"] = cookie_str
    bearer = _bearer_token(cookies or ())
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
        print(f"[vTower Resolver] Token Bearer presente (tamanho: {len(bearer)} chars)")
    else:
        print("[vTower Resolver] AVISO: Nenhum token Bearer encontrado!")

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        corpo = ""
        try:
            corpo = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        print(f"[vTower Resolver] HTTP Error {exc.code} {exc.reason}: {corpo}")
        raise FalhaDownload(
            _classificar_http_erro(exc),
            f"falha ao acessar {url[:120]}: HTTP {exc.code} {exc.reason} - {corpo}",
        ) from exc
    except Exception as exc:
        raise FalhaDownload(
            _classificar_http_erro(exc),
            f"falha ao acessar {url[:120]}: {exc}",
        ) from exc


def _get_html(url: str) -> str:
    """GET simples que devolve o HTML como string."""
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Referer": "https://hotmart.com/",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8")
    except Exception as exc:
        raise FalhaDownload(
            FailureKind.NETWORK,
            f"falha ao acessar embed: {exc}",
        ) from exc


def _extrair_m3u8_do_embed(html: str) -> str:
    """Extrai a URL do m3u8 do __NEXT_DATA__ da pagina do player embed."""
    match = re.search(
        r'<script\s+id="__NEXT_DATA__"\s+type="application/json">(.*?)</script>',
        html,
    )
    if not match:
        raise FalhaDownload(
            FailureKind.UNKNOWN,
            "pagina do player nao contem __NEXT_DATA__",
        )

    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        raise FalhaDownload(
            FailureKind.UNKNOWN,
            f"__NEXT_DATA__ nao e JSON valido: {exc}",
        ) from exc

    page_props = data.get("props", {}).get("pageProps", {})

    # JWT expirado retorna error no pageProps
    if "error" in page_props:
        err = page_props["error"]
        code = err.get("statusCode", "?") if isinstance(err, dict) else err
        raise FalhaDownload(
            FailureKind.AUTH,
            f"player respondeu com erro {code} — JWT expirado ou sessao invalida",
        )

    app_data = page_props.get("applicationData", {})

    if app_data.get("isDrmEnabled"):
        raise FalhaDownload(
            FailureKind.DRM,
            "video protegido por DRM — fora do escopo do vTower",
        )

    assets = app_data.get("mediaAssets", [])
    if not assets:
        raise FalhaDownload(
            FailureKind.UNKNOWN,
            "applicationData nao contem mediaAssets — aula pode nao ter video",
        )

    url = assets[0].get("url", "")
    if not url:
        raise FalhaDownload(
            FailureKind.UNKNOWN,
            "mediaAssets[0].url esta vazio",
        )

    return url


def resolver_hotmart(
    url: str,
    cookies: Sequence[Cookie],
    *,
    _get_json_fn=_get_json,
    _get_html_fn=_get_html,
) -> tuple[str, str]:
    """Resolve URL de pagina Hotmart em (m3u8_url, referer).

    Raises FalhaDownload se a aula nao puder ser resolvida.
    """
    lesson_hash = _extrair_hash(url)
    if lesson_hash is None:
        raise FalhaDownload(
            FailureKind.UNKNOWN,
            f"URL nao parece ser uma aula Hotmart: {url}",
        )

    product_id = _extrair_product_id(url)
    print(f"\n[vTower Resolver] Resolvendo aula Hotmart (hash={lesson_hash}, product_id={product_id})...")

    # Passo 1: API de lessons → embed URL
    api_url = _LESSONS_API.format(hash=lesson_hash)
    try:
        lesson = _get_json_fn(api_url, cookies, product_id=product_id)
    except TypeError:
        lesson = _get_json_fn(api_url, cookies)

    medias = lesson.get("medias", [])
    if not medias:
        raise FalhaDownload(
            FailureKind.UNKNOWN,
            f"aula {lesson_hash} nao tem midias — pode ser texto ou live sem gravacao",
        )

    embed_url = medias[0].get("url", "")
    if not embed_url:
        raise FalhaDownload(
            FailureKind.UNKNOWN,
            f"aula {lesson_hash}: media sem URL de embed",
        )

    # Passo 2: Pagina do embed → m3u8
    html = _get_html_fn(embed_url)
    m3u8_url = _extrair_m3u8_do_embed(html)

    print(f"[vTower Resolver] m3u8 resolvido com sucesso!")
    return m3u8_url, "https://cf-embed.play.hotmart.com/"


def eh_hotmart(url: str) -> bool:
    """Verifica se a URL e de uma aula Hotmart."""
    return _HOTMART_RE.search(url) is not None


_SCALEUP_EMBED_RE = re.compile(
    r"player\.scaleup\.com\.br/embed/([A-Za-z0-9]+)"
)
_SCALEUP_STREAM_RE = re.compile(
    r"(?:stream\d*\.scaleup\.com\.br|stream\.smartplayer\.io)/"
)
_CADEMI_RE = re.compile(
    r"(?:cademi\.cloud|cademi\.com\.br|aluno\.enzoneto\.com)/area/conteudo/aula/(\d+)"
)


def eh_scaleup(url: str) -> bool:
    """Verifica se a URL e de um embed ou stream ScaleUp / SmartPlayer."""
    return _SCALEUP_EMBED_RE.search(url) is not None or _SCALEUP_STREAM_RE.search(url) is not None


def eh_cademi(url: str) -> bool:
    """Verifica se a URL e de uma aula da plataforma Cademi."""
    return _CADEMI_RE.search(url) is not None


def resolver_scaleup(url: str, *, _get_html_fn=_get_html) -> tuple[str, str]:
    """Resolve embed ScaleUp para master playlist m3u8 ou stream direto."""
    if _SCALEUP_STREAM_RE.search(url):
        return url, "https://player.scaleup.com.br/"

    m = _SCALEUP_EMBED_RE.search(url)
    if not m:
        raise FalhaDownload(FailureKind.UNKNOWN, f"URL nao parece ser um embed ScaleUp: {url}")

    html = _get_html_fn(url)

    match = re.search(r'id=["\']hls-prefetch-url["\'][^>]*content=["\']([^"\']+)["\']', html)
    if not match:
        match = re.search(r'content=["\']([^"\']+)["\'][^>]*id=["\']hls-prefetch-url["\']', html)
    if not match:
        match = re.search(r'(https://stream\d*\.scaleup\.com\.br/player/v1/playlists/[^\s"\'<>]+)', html)

    if match:
        playlist_url = match.group(1).replace("&amp;", "&")
        return playlist_url, "https://player.scaleup.com.br/"

    match_stream = re.search(r'(https://stream\.smartplayer\.io/[^\s"\'<>]+?\.(?:m3u8|mp4)[^\s"\'<>]*)', html)
    if match_stream:
        stream_url = match_stream.group(1).replace("&amp;", "&")
        return stream_url, "https://player.scaleup.com.br/"

    raise FalhaDownload(
        FailureKind.UNKNOWN,
        "nao foi possivel extrair o video da pagina do ScaleUp",
    )


def _baixar_html_cademi(url: str, cookies: Sequence[Cookie]) -> tuple[str, str]:
    """Devolve (html, url_final). A url final denuncia o redirecionamento."""
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Referer": "https://aluno.enzoneto.com/area/vitrine/home",
    })
    cookie_str = _cookie_header(cookies)
    if cookie_str:
        req.add_header("Cookie", cookie_str)

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8", errors="replace"), resp.url
    except Exception as exc:
        raise FalhaDownload(
            _classificar_http_erro(exc),
            f"falha ao acessar aula Cademi ({url}): {exc}",
        ) from exc


def resolver_cademi(
    url: str,
    cookies: Sequence[Cookie],
    *,
    _get_html_fn=_baixar_html_cademi,
    _resolver_scaleup_fn=resolver_scaleup,
) -> tuple[str, str | None]:
    """Resolve uma pagina de aula da Cademi achando o player embed correspondente."""
    html, url_final = _get_html_fn(url, cookies)

    # Sem sessao valida a Cademi nao responde 401: responde 200 com a pagina
    # de login. Sem esta checagem, a falta de cookie chegaria la embaixo como
    # "nenhum player reconhecido" — um erro de formato para um problema de
    # login, que manda o usuario procurar no lugar errado.
    if "/auth/login" in url_final:
        raise FalhaDownload(
            FailureKind.AUTH,
            "sessao da Cademi expirada ou ausente: entre no curso pelo navegador "
            f"e capture os cookies de novo ({url})",
        )

    match_scaleup = re.search(r'(https://player\.scaleup\.com\.br/embed/[A-Za-z0-9]+[^\s"\'<>]*)', html)
    if match_scaleup:
        embed_url = match_scaleup.group(1).replace("&amp;", "&")
        return _resolver_scaleup_fn(embed_url)

    match_stream = re.search(r'(https://stream\d*\.scaleup\.com\.br/player/v1/playlists/[^\s"\'<>]+)', html)
    if match_stream:
        return match_stream.group(1).replace("&amp;", "&"), "https://player.scaleup.com.br/"

    match_sp = re.search(r'(https://stream\.smartplayer\.io/[^\s"\'<>]+?\.(?:m3u8|mp4)[^\s"\'<>]*)', html)
    if match_sp:
        return match_sp.group(1).replace("&amp;", "&"), "https://player.scaleup.com.br/"

    match_vimeo = re.search(r'(https?://player\.vimeo\.com/video/\d+)', html)
    if match_vimeo:
        return match_vimeo.group(1), None

    match_yt = re.search(r'(https?://(?:www\.)?youtube\.com/embed/[A-Za-z0-9_-]+)', html)
    if match_yt:
        return match_yt.group(1), None

    match_panda = re.search(r'(https?://player-vz-[A-Za-z0-9-]+\.tv\.pandavideo\.com\.br/embed/\?[^\s"\'<>]+)', html)
    if match_panda:
        return match_panda.group(1), None

    raise FalhaDownload(
        FailureKind.UNKNOWN,
        f"nenhum player de video reconhecido na aula Cademi: {url}",
    )


def resolver_url(
    url: str,
    cookies: Sequence[Cookie] | None = None,
    *,
    _resolver_hotmart_fn=resolver_hotmart,
    _resolver_scaleup_fn=resolver_scaleup,
    _resolver_cademi_fn=resolver_cademi,
) -> tuple[str, str | None]:
    """Resolve a URL real do video e o referer necessario.

    Para plataformas suportadas nativamente pelo yt-dlp, devolve a URL
    original e referer None. Para Hotmart, Cademi ou ScaleUp, resolve a URL real.
    """
    if eh_scaleup(url):
        return _resolver_scaleup_fn(url)
    if eh_cademi(url):
        return _resolver_cademi_fn(url, cookies or ())
    if eh_hotmart(url):
        return _resolver_hotmart_fn(url, cookies or ())
    return url, None

