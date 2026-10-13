import time

import pytest

from vtower.credentials import (
    Cookie,
    CredentialStore,
    cookiefile_temporario,
    escrever_cookiefile,
)


def _cookie(nome="sessao", valor="abc", domain=".hotmart.com", **kw) -> Cookie:
    return Cookie(name=nome, value=valor, domain=domain, **kw)


def _linhas_de_dados(caminho) -> list[str]:
    return [
        linha
        for linha in caminho.read_text(encoding="utf-8").splitlines()
        if linha and not linha.startswith("#")
    ]


# ------------------------------------------------------------------ store


def test_guardar_e_obter():
    store = CredentialStore()
    store.guardar(1, [_cookie()])
    guardados = store.obter(1)
    assert guardados is not None
    assert guardados[0].name == "sessao"


def test_projeto_sem_credencial_devolve_none():
    assert CredentialStore().obter(99) is None


def test_guardar_de_novo_substitui():
    store = CredentialStore()
    store.guardar(1, [_cookie(valor="velho")])
    store.guardar(1, [_cookie(valor="novo")])
    assert store.obter(1)[0].value == "novo"


def test_projetos_nao_se_misturam():
    store = CredentialStore()
    store.guardar(1, [_cookie(valor="um")])
    store.guardar(2, [_cookie(valor="dois")])
    assert store.obter(1)[0].value == "um"
    assert store.obter(2)[0].value == "dois"


def test_esquecer_remove():
    store = CredentialStore()
    store.guardar(1, [_cookie()])
    store.esquecer(1)
    assert store.obter(1) is None


def test_esquecer_projeto_inexistente_nao_levanta():
    CredentialStore().esquecer(99)


def test_expira_depois_do_ttl():
    store = CredentialStore()
    store.guardar(1, [_cookie()], ttl_s=0)
    time.sleep(0.01)
    assert store.obter(1) is None


def test_nao_expira_antes_do_ttl():
    store = CredentialStore()
    store.guardar(1, [_cookie()], ttl_s=3600)
    assert store.obter(1) is not None


def test_limpar_expirados_conta_e_remove():
    store = CredentialStore()
    store.guardar(1, [_cookie()], ttl_s=0)
    store.guardar(2, [_cookie()], ttl_s=3600)
    time.sleep(0.01)
    assert store.limpar_expirados() == 1
    assert store.obter(2) is not None


def test_repr_nao_vaza_valor():
    """Credencial nao pode aparecer em log nem em traceback."""
    store = CredentialStore()
    store.guardar(1, [_cookie(valor="segredo-do-usuario")])
    assert "segredo-do-usuario" not in repr(store)
    assert "segredo-do-usuario" not in str(store)


def test_cookie_repr_nao_vaza_valor():
    assert "segredo" not in repr(_cookie(valor="segredo"))


# ------------------------------------------------------------- cookiefile


def test_cookiefile_tem_cabecalho_netscape(tmp_path):
    destino = escrever_cookiefile([_cookie()], tmp_path / "c.txt")
    assert destino.read_text(encoding="utf-8").startswith("# Netscape HTTP Cookie File")


def test_cookiefile_usa_tabs_e_sete_campos(tmp_path):
    destino = escrever_cookiefile(
        [_cookie(nome="s", valor="v", domain=".hotmart.com", secure=True, expires=99)],
        tmp_path / "c.txt",
    )
    campos = _linhas_de_dados(destino)[0].split("\t")
    assert len(campos) == 7
    assert campos == [".hotmart.com", "TRUE", "/", "TRUE", "99", "s", "v"]


def test_dominio_sem_ponto_nao_inclui_subdominios(tmp_path):
    destino = escrever_cookiefile([_cookie(domain="hotmart.com")], tmp_path / "c.txt")
    assert _linhas_de_dados(destino)[0].split("\t")[1] == "FALSE"


def test_httponly_ganha_prefixo(tmp_path):
    """Sem o prefixo, o yt-dlp descarta o cookie httpOnly — e sao justamente
    esses que carregam a sessao."""
    destino = escrever_cookiefile([_cookie(http_only=True)], tmp_path / "c.txt")
    assert "#HttpOnly_.hotmart.com" in destino.read_text(encoding="utf-8")


def test_cookiefile_temporario_apaga_no_fim():
    with cookiefile_temporario([_cookie()]) as caminho:
        assert caminho.exists()
        visto = caminho
    assert not visto.exists()


def test_cookiefile_temporario_apaga_mesmo_com_excecao():
    visto = None
    with pytest.raises(RuntimeError):
        with cookiefile_temporario([_cookie()]) as caminho:
            visto = caminho
            raise RuntimeError("download explodiu")
    assert visto is not None
    assert not visto.exists()


def test_cookiefile_temporario_sem_cookies_devolve_none():
    with cookiefile_temporario([]) as caminho:
        assert caminho is None


def test_cookiefile_ignora_apenas_authorization_e_preserva_secure(tmp_path):
    """Garante que cookies do Google/YouTube como __Secure-3PSID nao sao descartados."""
    cookies = [
        _cookie(nome="__authorization__", valor="token_ignorado"),
        _cookie(nome="__Secure-3PSID", valor="segredo_youtube", domain=".youtube.com"),
        _cookie(nome="__Secure-1PSID", valor="segredo_google", domain=".google.com"),
        _cookie(nome="LOGIN_INFO", valor="info_login", domain=".youtube.com"),
    ]
    destino = escrever_cookiefile(cookies, tmp_path / "cookies.txt")
    conteudo = destino.read_text(encoding="utf-8")
    assert "__authorization__" not in conteudo
    assert "__Secure-3PSID" in conteudo
    assert "__Secure-1PSID" in conteudo
    assert "LOGIN_INFO" in conteudo
    assert "segredo_youtube" in conteudo

