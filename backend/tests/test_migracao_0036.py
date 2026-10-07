"""Migração 0036 (F2-20: final de um trecho), sobre um banco na versão 35.

- ``assembly_outputs`` aceita ``segment_final`` (marcação, sem arquivo, sempre com snapshot) e ``segment_final_mp4``
  (arquivo e snapshot obrigatórios);
- as linhas antigas (inclusive o snapshot das saídas da Fase 2) e os índices ficam como estavam;
- as regras dos tipos antigos não mudam."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from alterlife.storage.database import Database, available_migrations
from test_migracao_0035 import _connect, _insert, _todas

H = "b" * 64


def _saida(conn: sqlite3.Connection, output_id: str, kind: str, **extra) -> None:
    values = dict(
        id=output_id, project_id="p1", kind=kind, complete=1, timeline_sha256=H, manifest_json="{}",
        relative_path=None, sha256=None, size_bytes=None, job_id=None, actor="Coletex",
        created_at="2026-10-07T00:00:00Z", snapshot_sha256=None,
    )  # fmt: skip
    values.update(extra)
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    conn.execute(f"INSERT INTO assembly_outputs ({cols}) VALUES ({marks})", list(values.values()))  # noqa: S608


def _banco_v35(tmp_path: Path) -> Path:
    path = tmp_path / "studio.sqlite3"
    Database(path, migrations=available_migrations()[:35]).migrate(tmp_path / "backups")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("PRAGMA ignore_check_constraints = ON")  # só o projeto mínimo; as saídas semeadas são válidas
    _insert(conn, "projects", id="p1", name="Novela")
    _saida(conn, "o1", "preview", complete=0, relative_path="montagem/previas/a.mp4")
    _saida(conn, "o2", "final")  # marcação anterior à 0034 (sem snapshot)
    _saida(conn, "o3", "final", snapshot_sha256=H)
    _saida(conn, "o4", "final_mp4", relative_path="montagem/finais/b.mp4", sha256=H, size_bytes=10, snapshot_sha256=H)
    conn.commit()
    conn.close()
    return path


def test_0036_preserva_todas_as_linhas_ids_e_indices(tmp_path: Path) -> None:
    path = _banco_v35(tmp_path)
    conn = sqlite3.connect(path)
    before = _todas(conn)
    indexes = sorted(conn.execute("SELECT name, sql FROM sqlite_master WHERE tbl_name = 'assembly_outputs' "
                                  "AND type = 'index'").fetchall())  # fmt: skip
    conn.close()
    report = Database(path, migrations=available_migrations()[:36]).migrate(tmp_path / "backups")
    assert report.applied[-1] == "0036_final_do_trecho.sql"
    conn = _connect(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 36
    assert _todas(conn) == before
    after = sorted(conn.execute("SELECT name, sql FROM sqlite_master WHERE tbl_name = 'assembly_outputs' "
                                "AND type = 'index'").fetchall())  # fmt: skip
    assert after == indexes
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.fixture
def migrado(tmp_path: Path) -> sqlite3.Connection:
    path = _banco_v35(tmp_path)
    Database(path, migrations=available_migrations()[:36]).migrate(tmp_path / "backups")
    return _connect(path)


ACEITOS = {
    "marcacao_do_trecho": ("segment_final", dict(snapshot_sha256=H)),
    "mp4_do_trecho": (
        "segment_final_mp4",
        dict(relative_path="montagem/finais/t.mp4", sha256=H, size_bytes=1, snapshot_sha256=H),
    ),
}
RECUSADOS = {
    "marcacao_sem_snapshot": ("segment_final", {}),
    "marcacao_incompleta": ("segment_final", dict(snapshot_sha256=H, complete=0)),
    "mp4_sem_arquivo": ("segment_final_mp4", dict(snapshot_sha256=H)),
    "mp4_sem_snapshot": ("segment_final_mp4", dict(relative_path="x.mp4")),
    "mp4_incompleto": ("segment_final_mp4", dict(relative_path="x.mp4", snapshot_sha256=H, complete=0)),
    "tipo_desconhecido": ("trecho", dict(snapshot_sha256=H)),
}


@pytest.mark.parametrize("caso", sorted(ACEITOS))
def test_0036_aceita_os_tipos_do_trecho(migrado: sqlite3.Connection, caso: str) -> None:
    kind, extra = ACEITOS[caso]
    _saida(migrado, "novo", kind, **extra)


@pytest.mark.parametrize("caso", sorted(RECUSADOS))
def test_0036_checks_do_trecho_recusam(migrado: sqlite3.Connection, caso: str) -> None:
    kind, extra = RECUSADOS[caso]
    with pytest.raises(sqlite3.IntegrityError):
        _saida(migrado, "novo", kind, **extra)


def test_0036_regras_antigas_continuam(migrado: sqlite3.Connection) -> None:
    _saida(migrado, "f-antiga", "final")  # a marcação do projeto inteiro continua podendo não ter snapshot
    with pytest.raises(sqlite3.IntegrityError):
        _saida(migrado, "mp4", "final_mp4", relative_path="x.mp4")
    with pytest.raises(sqlite3.IntegrityError):
        _saida(migrado, "prev", "preview")
