"""Quadro inicial (ou final) aprovado de uma cena, para testes que montam pacote de VÍDEO.

Desde 04/10/2026 o pacote de vídeo fixa o quadro aprovado (Elementos: o inicial; Frames: inicial e final). Aqui o
quadro vem por IMPORTAÇÃO MANUAL (o caminho do Flow assistido): pacote de imagem do quadro, arquivo com o prefixo do
item, aprovação para uso provisório. Nenhuma fila, nada fala com o Flow. Desde a F2-24 a aprovação leva a conferência
de identidade de cada personagem do elenco (``identidade_ok``).
"""

from __future__ import annotations

from test_biblioteca import png


def identidade_ok(client, result_id: str) -> list[dict]:
    """Conferência de identidade (F2-24) de cada personagem do elenco, toda ok, pela folha do produto."""
    sheet = client.get(f"/api/flow-results/{result_id}/identity")
    assert sheet.status_code == 200, sheet.text
    return [
        {
            "entity_id": c["entity_id"],
            "status": "ok",
            "note": "cabeça, rosto, cor e roupa iguais à referência (teste)",
        }
        for c in sheet.json()["characters"]
    ]


def aprovar_quadro(
    client, project: str, block_id: str, which: str = "inicio", color=(200, 120, 120), **export
):
    pack = client.post(
        f"/api/projects/{project}/flow/exports",
        json={"media_kind": "image", "frame": which, "block_ids": [block_id], **export},
    )
    assert pack.status_code == 201, pack.text
    pack = pack.json()
    item = pack["items"][0]
    imported = client.post(
        f"/api/projects/{project}/flow/results",
        content=png(768, 1376, color),
        headers={"x-nome-arquivo": f"{item['file_prefix']}_tentativa1.png"},
    )
    assert imported.status_code in (200, 201), imported.text
    result = imported.json()["result"]
    decided = client.post(
        f"/api/flow-results/{result['id']}/decision",
        json={
            "expected_revision": result["revision"],
            "decision": "provisional",
            "note": f"quadro {which} aprovado (teste)",
            "replace": True,
            "identity": identidade_ok(client, result["id"]),
        },
    )
    assert decided.status_code == 200, decided.text
    return decided.json()


def aprovar_quadros(client, project: str, block_ids, which: str = "inicio", **export) -> None:
    for block_id in block_ids:
        aprovar_quadro(client, project, block_id, which, **export)


def aprovar_quadro_montado(client, project: str, block_id: str, color=(200, 120, 120)) -> dict:
    """O quadro inicial cujo pacote a Esteira já montou: importado (como quem gerou no Flow) e aprovado."""
    packs = [
        x
        for x in client.get(f"/api/projects/{project}/flow/exports").json()
        if x["frame"] == "inicio" and not x["superseded_by"]
    ]
    item = next(
        i for x in packs for i in x["items"] if i["block_id"] == block_id and not i.get("stale_reason")
    )
    imported = client.post(
        f"/api/projects/{project}/flow/results",
        content=png(768, 1376, color),
        headers={"x-nome-arquivo": f"{item['file_prefix']}_tentativa1.png"},
    )
    assert imported.status_code in (200, 201), imported.text
    result = imported.json()["result"]
    decided = client.post(
        f"/api/flow-results/{result['id']}/decision",
        json={
            "expected_revision": result["revision"],
            "decision": "provisional",
            "note": "quadro inicial aprovado (teste)",
            "replace": True,
            "identity": identidade_ok(client, result["id"]),
        },
    )
    assert decided.status_code == 200, decided.text
    return decided.json()


def aprovar_quadros_esperando(client, project: str, view: dict, block_ids) -> bool:
    """Cenas paradas em “aguarda o quadro inicial”: aprova o quadro de cada uma. Devolve se havia alguma."""
    waiting = [
        s for s in view["scenes"] if s["block_id"] in block_ids and s["production"] == "aguarda_quadro"
    ]
    for s in waiting:
        aprovar_quadro_montado(client, project, s["block_id"])
    return bool(waiting)
