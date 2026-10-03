"""Inspeção da tela do Flow (só leitura) mandada pela extensão vinculada.

A “extensão” é um cliente HTTP com a origem chrome-extension:// e o token do vínculo. Cobre: só a extensão vinculada
grava; o estúdio limpa de novo (query string, chaves de credencial, textos longos, data URL); captura só PNG e só de
uma inspeção existente; a lista para a interface. Nada aqui fala com o Google.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.production.inspection import clean_report
from test_fila_flow import BASE, EXT, OTHER_EXT, FakeExtension

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _ext(settings) -> tuple[TestClient, FakeExtension]:
    client = TestClient(create_app(settings), base_url=BASE)
    code = client.post("/api/flow-ponte/codigo").json()["code"]
    ext = FakeExtension(client)
    assert ext.pair(code).status_code == 201
    return client, ext


REPORT = {
    "pagina": {"endereco": "https://flow.google.com/project/abc?token=XYZ#frag", "titulo": "Flow"},
    "extensao": {"versao": "1.5.3-alterlife.2"},
    "elementos": {
        "campos_de_texto": [{"tag": "div", "role": "textbox", "aria_label": "Prompt", "texto_tamanho": 0}],
        "botoes": [{"rotulo": "Criar", "parece_enviar": True}, {"rotulo": "Modelo", "parece_enviar": False}],
        "imagens": [
            {"src": "https://lh3.googleusercontent.com/abc=w512?sig=1", "largura": 768, "altura": 1376}
        ],
    },
    "rede": {
        "observadas": [
            {"metodo": "POST", "caminho": "https://flow.google.com/fx/api/trpc/media.list?batch=1"}
        ],
        "carregadas": [{"tipo": "fetch", "caminho": "https://flow.google.com/v1/x"}],
    },
    "at_token": "segredo",
    "cookies": "a=b",
    "miniatura": "data:image/png;base64,AAAA",
    "longo": "x" * 1000,
    "conversa": {"blocos": [{"texto_longo": "Imagem de referência — " + "y" * 3000}]},
}


def test_limpeza_tira_query_credenciais_e_data_url():
    cleaned, removed = clean_report(REPORT)
    assert cleaned["pagina"]["endereco"] == "https://flow.google.com/project/abc"
    assert cleaned["elementos"]["imagens"][0]["src"] == "https://lh3.googleusercontent.com/abc=w512"
    assert cleaned["rede"]["observadas"][0]["caminho"] == "https://flow.google.com/fx/api/trpc/media.list"
    assert "at_token" not in cleaned and "cookies" not in cleaned
    assert cleaned["miniatura"] == "data:(omitido)"
    assert len(cleaned["longo"]) <= 401
    # O texto visível da conversa chega inteiro (para comparar com o texto do pacote).
    assert len(cleaned["conversa"]["blocos"][0]["texto_longo"]) == len("Imagem de referência — ") + 3000
    assert removed >= 6


def test_so_a_extensao_vinculada_grava_e_o_estudio_lista(settings):
    client, ext = _ext(settings)
    folder: Path = settings.inspection_dir
    # Página qualquer, outra extensão ou sem token: recusado; nada gravado.
    assert (
        client.post(
            "/api/ponte/inspecoes", json=REPORT, headers={"origin": "http://127.0.0.1:8742"}
        ).status_code
        == 403
    )
    assert FakeExtension(client, ext.token, OTHER_EXT).post("inspecoes", REPORT).status_code == 401
    assert FakeExtension(client).post("inspecoes", REPORT).status_code == 401
    assert not folder.exists() or not list(folder.iterdir())

    saved = ext.post("inspecoes", REPORT)
    assert saved.status_code == 201, saved.text
    body = saved.json()
    data = json.loads((folder / body["report_file"]).read_text(encoding="utf-8"))
    assert data["formato"] == "alterlife.flow_inspection/1"
    assert "segredo" not in json.dumps(data) and "XYZ" not in json.dumps(data)
    assert data["relatorio"]["elementos"]["botoes"][0]["parece_enviar"] is True

    # Captura: só PNG, só de inspeção existente, só pela extensão vinculada.
    url = f"/api/ponte/inspecoes/{body['id']}/captura"
    assert client.post(url, content=PNG, headers={"origin": EXT}).status_code == 401
    assert client.post(url, content=b"GIF89a", headers=ext.headers()).status_code == 422
    assert (
        client.post(
            "/api/ponte/inspecoes/19990101-000000-abcdef/captura", content=PNG, headers=ext.headers()
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/ponte/inspecoes/..%2F..%2Fx/captura", content=PNG, headers=ext.headers()
        ).status_code
        == 404
    )
    ok = client.post(url, content=PNG, headers=ext.headers())
    assert ok.status_code == 201 and (folder / ok.json()["file"]).read_bytes() == PNG

    listed = client.get("/api/flow-inspecoes").json()
    assert listed[0]["id"] == body["id"] and listed[0]["capture"] is True
    assert listed[0]["page"] == "https://flow.google.com/project/abc"
    assert listed[0]["counts"]["botoes"] == 2 and listed[0]["counts"]["rede_observadas"] == 1
    # A extensão não lê a lista (rota da interface).
    assert client.get("/api/flow-inspecoes", headers={"origin": EXT}).status_code == 403
