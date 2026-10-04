"""Migração 0030 sobre um banco na versão 29 com filas e anexos como os de 03–04/10: nada se perde, nada se escolhe ao
acaso. Gerada + cópia do mesmo conteúdo ficam ligadas (copy_of) com a gerada preferida; duas enviadas sem gerada →
a mais antiga preferida; modo do pacote vem das filas (uma só → fila; divergentes → sem modo; nenhuma → sem_registro)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from alterlife.storage.database import Database, available_migrations

FLOW = "5a878cfb-17c5-49bf-b624-6ad44a5fb5aa"


def _insert(conn: sqlite3.Connection, table: str, **values) -> None:
    """Preenche as colunas NOT NULL sem padrão com valores neutros e grava os valores dados."""
    row = {}
    for _cid, name, kind, notnull, default, pk in conn.execute(f"PRAGMA table_info({table})"):  # noqa: S608
        if notnull and default is None and not pk:
            row[name] = 0 if "INT" in (kind or "").upper() else "x"
    row.update(values)
    cols = ", ".join(row)
    marks = ", ".join("?" for _ in row)
    conn.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(row.values()))  # noqa: S608


def _run(conn, run_id, export_id, mode, source="scene_video", created="2026-10-04T01:00:00Z"):
    settings = {"mode": "Vídeo", "video_mode": mode} if source == "scene_video" else {"mode": "Imagem"}
    _insert(conn, "asset_runs", id=run_id, project_id="p1", export_id=export_id, status="done", max_attempts=1,
            expected_settings_json=json.dumps(settings), actor="t", created_at=created, updated_at=created,
            source=source, flow_project=FLOW)  # fmt: skip
    _insert(
        conn,
        "asset_run_items",
        id=f"i-{run_id}",
        run_id=run_id,
        item_code="B01",
        position=1,
        state="finished",
    )


def _attempt(conn, attempt_id, run_id, created, attached=None):
    _insert(conn, "asset_attempts", id=attempt_id, run_item_id=f"i-{run_id}", number=1, state="done",
            created_at=created, updated_at=created, references_json="[]",
            attached_json=json.dumps(attached) if attached is not None else None)  # fmt: skip


def _banco_v29(tmp_path: Path) -> Path:
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:29]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    _insert(conn, "projects", id="p1")
    for code, kind in (("v-fila", "video"), ("v-div", "video"), ("v-sem", "video"), ("img", "image")):
        _insert(conn, "flow_exports", id=code, project_id="p1", code=code, media_kind=kind, manifest_json="{}",
                package_relative_path="x.zip", package_sha256="0", actor="t", created_at="2026-10-04T00:00:00Z")  # fmt: skip
    _run(conn, "r1", "v-fila", "Frames")
    _run(conn, "r2", "v-div", "Frames")
    _run(conn, "r3", "v-div", "Elementos")
    # Quadro gerado no Flow (id g-1) e depois subido como cópia (c-1) no vídeo; a sala subiu duas vezes (s-1, s-2).
    _run(conn, "rq", "img", None, source="scene_image", created="2026-10-04T00:30:00Z")
    _attempt(conn, "aq", "rq", "2026-10-04T00:30:00Z")
    _insert(conn, "asset_attempt_options", attempt_id="aq", option_key="https://flow-content.google/image/g-1",
            ordinal=1, file_id="g-1", edit_id="e-1", sha256="sha-quadro", mime="image/jpeg", result_id="res-1",
            created_at="2026-10-04T00:31:00Z")  # fmt: skip
    _attempt(conn, "a1", "r1", "2026-10-04T01:00:00Z", [
        {"index": 0, "sha256": "sha-quadro", "name": "alterlife-quadro-inicio-cena-01-x.jpg", "file_id": "c-1",
         "metodo": "soltar no espaço Início"},
        {"index": 1, "sha256": "sha-sala", "name": "alterlife-sala-principal-x.jpg", "file_id": "s-1",
         "metodo": "soltar na caixa"}])  # fmt: skip
    _attempt(conn, "a2", "r2", "2026-10-04T02:00:00Z", [
        {"index": 0, "sha256": "sha-sala", "name": "alterlife-sala-dia-x.jpg", "file_id": "s-2", "metodo": "soltar na caixa"},
        {"index": 1, "sha256": "sha-quadro", "name": "alterlife-quadro-inicio-cena-01-x.jpg", "file_id": "c-1",
         "metodo": "já no projeto (nome exato)"}])  # fmt: skip
    conn.commit()
    conn.close()
    return path


def test_carga_inicial_guarda_original_e_copias_com_preferida_explicita(tmp_path: Path) -> None:
    path = _banco_v29(tmp_path)
    Database(path).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    media = {r["file_id"]: r for r in conn.execute("SELECT * FROM flow_media")}
    assert set(media) == {"g-1", "c-1", "s-1", "s-2"}  # c-1 aparece duas vezes nos anexos: uma linha só
    assert media["g-1"]["origin"] == "gerada" and media["g-1"]["edit_id"] == "e-1"
    assert media["g-1"]["result_id"] == "res-1"
    assert media["c-1"]["origin"] == "enviada" and media["c-1"]["copy_of"] == "g-1"
    assert media["c-1"]["flow_title"] == "alterlife-quadro-inicio-cena-01-x.jpg"
    assert media["g-1"]["preferred"] == 1 and media["c-1"]["preferred"] == 0
    assert media["g-1"]["preference_reason"] == "regra: original gerada pelo Flow"
    assert (
        media["s-1"]["preferred"] == 1 and media["s-2"]["preferred"] == 0 and media["s-2"]["copy_of"] == "s-1"
    )
    assert media["s-1"]["copy_of"] is None
    assert media["s-1"]["preference_reason"] == "regra: primeira enviada (sem original gerada)"
    assert all(
        r["flow_project"] == FLOW and r["source"] == "carga_inicial" and r["project_id"] == "p1"
        for r in media.values()
    )


def test_modo_do_pacote_vem_das_filas_e_ambiguos_ficam_sinalizados(tmp_path: Path) -> None:
    path = _banco_v29(tmp_path)
    Database(path).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    got = {
        r[0]: (r[1], r[2]) for r in conn.execute("SELECT id, video_mode, video_mode_origin FROM flow_exports")
    }
    assert got["v-fila"] == ("Frames", "fila")
    assert got["v-div"] == (None, "filas_divergentes")
    assert got["v-sem"] == (None, "sem_registro")
    assert got["img"] == (None, None)


def test_manifestos_e_anexos_anteriores_nao_mudam(tmp_path: Path) -> None:
    path = _banco_v29(tmp_path)
    conn = sqlite3.connect(path)
    before = (
        conn.execute("SELECT id, manifest_json FROM flow_exports ORDER BY id").fetchall(),
        conn.execute("SELECT id, attached_json FROM asset_attempts ORDER BY id").fetchall(),
    )
    conn.close()
    Database(path).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    after = (
        conn.execute("SELECT id, manifest_json FROM flow_exports ORDER BY id").fetchall(),
        conn.execute("SELECT id, attached_json FROM asset_attempts ORDER BY id").fetchall(),
    )
    assert before == after
