"""INT3: v39 → v41 preserva dados, faz backup e cria apenas as três tabelas novas."""

import sqlite3
from pathlib import Path

from alterlife.storage.database import Database, available_migrations
from test_migracao_0035 import _connect, _insert, _todas


def test_v39_para_final_preserva_linhas_e_backup(tmp_path: Path) -> None:
    path = tmp_path / "studio.sqlite3"
    migrations = available_migrations()
    Database(path, migrations=migrations[:39]).migrate(tmp_path / "backups")
    with sqlite3.connect(path) as conn:
        _insert(conn, "projects", id="p-int3", name="Preservar INT3")
        before = _todas(conn)
    report = Database(path, migrations=migrations[:41]).migrate(tmp_path / "backups")
    assert report.applied == ["0040_publicacao.sql", "0041_continuar_do_video.sql"]
    with _connect(path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 41
        after = _todas(conn)
        assert set(after) - set(before) == {"publications", "publication_readings", "scene_continuations"}
        for table, content in before.items():
            assert after[table] == content, table
        for table in set(after) - set(before):
            assert after[table][1] == [], table
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    backups = list((tmp_path / "backups").glob("studio-v39-*.sqlite3"))
    assert len(backups) == 1
    with _connect(backups[0]) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 39
        assert _todas(conn) == before
