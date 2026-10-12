"""F02: ampliar origem preserva decisões, imagens, elos de variação e deduplicação."""
import sqlite3
from pathlib import Path

import pytest

from alterlife.storage.database import Database, available_migrations


@pytest.mark.parametrize("migration", ["_candidatos_fenaky.sql", "_candidatos_retirados.sql", "_gemini_web.sql"], ids=["fenaky", "retirada", "gemini-web"])
def test_migracao_preserva_candidatos_e_variacoes(tmp_path: Path, migration):
    path = tmp_path / "studio.sqlite3"
    migrations = available_migrations()
    after_version = next(v for v, file in migrations if file.name.endswith(migration))
    before_version = after_version - 1
    Database(path, migrations=migrations[:before_version]).migrate(tmp_path / "backups")
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        fields = ("id,external_id,content_sha256,origin,kind,style,name,identity_spec,style_spec,model,"
                  "prompt,license,reference_json,views_json,provenance_json,state,submitted_by,submitted_kind,created_at")
        values = ("parent", "external", "hash", "gemini", "character", "estilo", "nome", "identidade", "aparência",
                  "modelo", "prompt", "licença", "{}", '[{"file":"frente.png"}]', '{"atributos":{"hair":"bob"}}',
                  "variation", "Agente", "agent", "t")
        conn.execute(f"INSERT INTO library_candidates ({fields}) VALUES ({','.join('?' for _ in values)})", values)
        child = ("child", "external2", "hash2", *values[3:])
        conn.execute(f"INSERT INTO library_candidates ({fields}) VALUES ({','.join('?' for _ in child)})", child)
        conn.execute("UPDATE library_candidates SET variation_of='parent', state='rejected', decided_by='Pessoa', "
                     "decided_at='t2', decision_note='Recusado' WHERE id='child'")
        if migration == "_gemini_web.sql":
            conn.execute("UPDATE library_candidates SET state='withdrawn', decided_by=submitted_by, "
                         "decided_at='t3', decision_note='Retirado pelo remetente' WHERE id='child'")
        before = conn.execute("SELECT * FROM library_candidates ORDER BY id").fetchall()
    report = Database(path, migrations=migrations[:after_version]).migrate(tmp_path / "backups")
    assert report.backup_path.is_file()
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        assert conn.execute("SELECT * FROM library_candidates ORDER BY id").fetchall() == before
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        conn.execute("UPDATE library_candidates SET origin='fenaky' WHERE id='child'")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE library_candidates SET origin='desconhecida' WHERE id='child'")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE library_candidates SET variation_of='ausente' WHERE id='child'")
        if migration == "_gemini_web.sql":
            conn.execute("UPDATE library_candidates SET origin='gemini-web' WHERE id='child'")
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute("UPDATE library_candidates SET decision_note=' ' WHERE id='child'")
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute("UPDATE library_candidates SET decided_by='Outro agente' WHERE id='child'")
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute("UPDATE library_candidates SET decided_at=NULL WHERE id='child'")
        with pytest.raises(sqlite3.IntegrityError):
            duplicate = ("duplicate", *values[1:])
            conn.execute(f"INSERT INTO library_candidates ({fields}) VALUES ({','.join('?' for _ in duplicate)})", duplicate)
