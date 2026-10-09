"""Migração 0039 (F2-29: vez global do Flow), sobre um banco na versão 38.

A tabela das filas de pacote é refeita (o CHECK do status ganha ``queued`` e ``turn``):
- todas as linhas e ids voltam iguais, as colunas antigas na mesma ordem e as novas no fim, vazias;
- os itens da fila continuam apontando para as filas (chaves estrangeiras íntegras);
- ``queued``/``turn`` só valem com o pedido de vez registrado."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from alterlife.storage.database import Database, available_migrations
from test_migracao_0035 import _connect, _insert, _todas

STATUS = ("ready", "running", "paused", "stopped", "done")


def _fila(conn: sqlite3.Connection, run_id: str, status: str, **extra) -> None:
    _insert(conn, "asset_runs", id=run_id, project_id="p1", export_id="e1", status=status, max_attempts=1,
            expected_settings_json='{"mode": "Imagem"}', actor="Coletex", created_at="2026-10-08T09:00:00Z",
            updated_at="2026-10-08T09:00:00Z", **extra)  # fmt: skip


def _banco_v38(tmp_path: Path) -> Path:
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:38]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = OFF")
    _insert(conn, "projects", id="p1", name="Novela")
    for n, status in enumerate(STATUS):
        _fila(conn, f"r{n}", status, flow_project="proj-flow" if status != "ready" else None,
              flow_seen_json='{"cost_credits": 0}', source="scene_video" if n % 2 else "asset")  # fmt: skip
        _insert(
            conn, "asset_run_items", id=f"i{n}", run_id=f"r{n}", item_code="R01", position=1, state="waiting"
        )
    conn.commit()
    conn.close()
    return path


def test_0039_preserva_todas_as_linhas_e_ids(tmp_path: Path) -> None:
    path = _banco_v38(tmp_path)
    conn = sqlite3.connect(path)
    before = _todas(conn)
    conn.close()
    report = Database(path, migrations=available_migrations()[:39]).migrate(tmp_path / "backups")
    assert report.applied[-1] == "0039_vez_global_do_flow.sql"
    conn = _connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 39
    after = _todas(conn)
    assert set(after) == set(before)
    for table, (cols, rows) in before.items():
        if table != "asset_runs":
            assert after[table] == (cols, rows), table
    cols, rows = after["asset_runs"]
    assert cols == before["asset_runs"][0] + ["turn_requested_at", "turn_json"]
    assert [row[: len(before["asset_runs"][0])] for row in rows] == before["asset_runs"][1]
    assert all(row[-2:] == (None, None) for row in rows)
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    indexes = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE tbl_name = 'asset_runs' AND type = 'index'"
        )
    }
    assert {"asset_runs_by_project", "asset_runs_turn"} <= indexes


@pytest.fixture
def migrado(tmp_path: Path) -> sqlite3.Connection:
    path = _banco_v38(tmp_path)
    Database(path, migrations=available_migrations()[:39]).migrate(tmp_path / "backups")
    return _connect(path)


@pytest.mark.parametrize("status", ["queued", "turn"])
def test_0039_espera_so_com_o_pedido_de_vez(migrado: sqlite3.Connection, status: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _fila(migrado, "sem-pedido", status)
    _fila(migrado, "com-pedido", status, turn_requested_at="2026-10-08T10:00:00Z", turn_json="{}")
    with pytest.raises(sqlite3.IntegrityError):
        _fila(migrado, "outro", "aguardando")
