"""Mídias do Flow: grupo do mesmo conteúdo com original e cópias; uma preferida; troca registrada com autoria; o mesmo
id com outro conteúdo é recusado; outro projeto do Flow e outra versão (sha256) não reaproveitam nada."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.production.flow_media import list_media, media_group, record_media, set_preferred
from test_fila_flow import BASE
from test_prompts import piloto  # noqa: F401 - fixture

F1, F2 = "flow-a", "flow-b"
NOW = "2026-10-04T10:00:00Z"


def _rec(conn, project, file_id, sha, origin, flow=F1, at=NOW, **kw):
    return record_media(
        conn,
        project_id=project,
        flow_project=flow,
        file_id=file_id,
        sha256=sha,
        origin=origin,
        source="anexo" if origin == "enviada" else "resultado",
        now=at,
        **kw,
    )


def test_grupo_com_original_e_copia_e_uma_preferida(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        copy = _rec(conn, piloto, "c-1", "sha-1", "enviada", flow_title="alterlife-x.jpg")
        assert copy.preferred and copy.preference_reason == "regra: primeira enviada (sem original gerada)"
        gen = _rec(conn, piloto, "g-1", "sha-1", "gerada", at="2026-10-04T10:05:00Z", edit_id="e-1")
        group = media_group(conn, F1, "sha-1")
    # A original chegou depois e ninguém escolheu: pela regra, ela passa a preferida; a cópia fica equivalente.
    assert [m.file_id for m in group] == ["g-1", "c-1"]
    assert group[0].preferred and not group[1].preferred and group[1].copy_of is None
    assert gen.copy_of is None and gen.edit_id == "e-1"
    with db.transaction() as conn:
        assert media_group(conn, F2, "sha-1") == []  # outro projeto do Flow
        assert media_group(conn, F1, "sha-2") == []  # outra versão da imagem
        later = _rec(conn, piloto, "c-2", "sha-1", "enviada")
    assert later.copy_of == "g-1" and not later.preferred


def test_troca_de_preferida_registrada_e_respeitada(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "g-1", "sha-1", "gerada")
        c = _rec(conn, piloto, "c-1", "sha-1", "enviada")
    chosen = set_preferred(db, c.id, "Coletex", "a cópia tem nome legível")
    assert chosen.preferred and chosen.preference_actor == "Coletex"
    assert "Coletex" in chosen.preference_reason and "nome legível" in chosen.preference_reason
    with db.transaction() as conn:
        _rec(conn, piloto, "g-2", "sha-1", "gerada")  # nova gerada não toma a preferida escolhida por alguém
        assert media_group(conn, F1, "sha-1")[0].file_id == "c-1"
    assert [m.file_id for m in list_media(db, piloto, "sha-1")][0] == "c-1"


def test_mesmo_id_com_outro_conteudo_e_recusado(db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "x-1", "sha-1", "enviada")
        with pytest.raises(InvalidOperation) as err:
            _rec(conn, piloto, "x-1", "sha-2", "enviada")
    assert err.value.code == "flow_media_conflict"


def test_rota_lista_e_troca_preferida(settings, db, piloto):  # noqa: F811
    with db.transaction() as conn:
        _rec(conn, piloto, "g-1", "sha-1", "gerada")
        c = _rec(conn, piloto, "c-1", "sha-1", "enviada")
    client = TestClient(create_app(settings), base_url=BASE)
    listed = client.get(f"/api/projects/{piloto}/flow-media", params={"sha256": "sha-1"}).json()
    assert [m["file_id"] for m in listed] == ["g-1", "c-1"]
    out = client.post(f"/api/flow-media/{c.id}/preferida", json={"note": "teste"})
    assert out.status_code == 200 and out.json()["preferred"] is True
    history = client.get(f"/api/projects/{piloto}/history").json()
    rows = history if isinstance(history, list) else history.get("items", [])
    assert any("Mídia preferida no Flow" in h["summary"] for h in rows)
