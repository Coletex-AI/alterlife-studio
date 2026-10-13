"""A extensao nao tem test runner, entao o que se verifica aqui e o contrato:
o manifesto declara o que precisa, e o codigo nao carrega logica que deveria
morar no backend.
"""

import json
import re
from pathlib import Path

import pytest

EXT = Path(__file__).resolve().parents[2] / "extension"


@pytest.fixture
def manifesto() -> dict:
    return json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))


def test_manifesto_e_mv3(manifesto):
    assert manifesto["manifest_version"] == 3


def test_permissoes_minimas(manifesto):
    """Cookies para a sessao, storage para token, activeTab/scripting para captura universal."""
    assert set(manifesto["permissions"]) == {"cookies", "storage", "activeTab", "scripting"}


def test_host_permissions_cobrem_backend(manifesto):
    hosts = " ".join(manifesto["host_permissions"])
    assert "127.0.0.1" in hosts



def test_interceptor_roda_no_mundo_principal(manifesto):
    """Content script no mundo isolado nao enxerga o fetch da pagina."""
    principal = [s for s in manifesto["content_scripts"] if s.get("world") == "MAIN"]
    assert len(principal) == 1
    assert principal[0]["js"] == ["interceptor.js"]
    assert principal[0]["run_at"] == "document_start"


def test_ponte_roda_isolada(manifesto):
    isolados = [s for s in manifesto["content_scripts"] if s.get("world") != "MAIN"]
    assert len(isolados) == 1
    assert isolados[0]["js"] == ["ponte.js"]


def test_todos_os_arquivos_declarados_existem(manifesto):
    citados = set(re.findall(r'"([\w./-]+\.(?:js|html|css|png))"', json.dumps(manifesto)))
    assert citados, "o manifesto nao declara arquivo nenhum"
    for arquivo in citados:
        assert (EXT / arquivo).is_file(), f"declarado no manifesto e ausente: {arquivo}"


def test_interceptor_nao_interpreta_o_curso():
    """Toda a logica de achar modulo mora no backend, em Python testavel."""
    codigo = (EXT / "interceptor.js").read_text(encoding="utf-8").lower()
    for palavra in ("modules", "lessons", "pages", "modulo", "aula"):
        assert palavra not in codigo, f"interceptor nao deve conhecer {palavra!r}"


def test_background_nao_interpreta_o_curso():
    codigo = (EXT / "background.js").read_text(encoding="utf-8").lower()
    for palavra in ("modules", "lessons", "pages"):
        assert palavra not in codigo, f"background nao deve conhecer {palavra!r}"


def test_interceptor_preserva_a_resposta_da_pagina():
    """Ler o corpo sem clonar quebraria o site do usuario."""
    assert ".clone()" in (EXT / "interceptor.js").read_text(encoding="utf-8")


def test_extensao_manda_authorization():
    codigo = (EXT / "background.js").read_text(encoding="utf-8")
    assert "Authorization" in codigo
    assert "Bearer" in codigo


def test_popup_permite_exportar_a_captura():
    """Quando a heuristica falhar, o JSON bruto precisa sair com um clique."""
    assert "baixar" in (EXT / "popup.js").read_text(encoding="utf-8").lower()


def test_popup_reconhece_os_dominios_do_youtube():
    """A deteccao mora no popup, nao no backend."""
    fonte = (EXT / "popup.js").read_text(encoding="utf-8")
    for dominio in ("youtube.com", "m.youtube.com", "youtu.be"):
        assert dominio in fonte, f"popup.js nao reconhece {dominio}"


def test_popup_monta_o_link_de_adicionar_a_partir_do_servidor_configurado():
    """Sem endereco fixo no codigo: o servidor vem do storage."""
    fonte = (EXT / "popup.js").read_text(encoding="utf-8")
    assert "adicionar=" in fonte
    assert "encodeURIComponent" in fonte
    assert "chrome.storage.local.get" in fonte
    # O unico endereco literal aceito e o padrao de fallback.
    literais = re.findall(r"https?://(?!127\.0\.0\.1)[\w.-]+", fonte)
    assert not literais, f"endereco fixo no codigo: {literais}"


def test_popup_tem_o_botao_do_youtube():
    marcado = (EXT / "popup.html").read_text(encoding="utf-8")
    assert 'id="youtube"' in marcado
