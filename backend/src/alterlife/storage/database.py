"""SQLite: conexões, transações explícitas e migrações numeradas com backup prévio."""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).with_name("migrations")


def utc_now() -> str:
    """Instante atual em ISO 8601 UTC com milissegundos, ex.: 2026-10-01T14:03:22.120Z."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def available_migrations(directory: Path = MIGRATIONS_DIR) -> list[tuple[int, Path]]:
    """Arquivos `NNNN_nome.sql` em ordem. A numeração deve ser contínua a partir de 1."""
    found = sorted((int(path.name[:4]), path) for path in directory.glob("[0-9][0-9][0-9][0-9]_*.sql"))
    for expected, (version, path) in enumerate(found, start=1):
        if version != expected:
            raise RuntimeError(f"migração fora de sequência: {path.name} (esperado {expected:04d})")
    return found


class SchemaTooNew(RuntimeError):
    """O banco foi criado por uma versão mais nova do estúdio; não há rebaixamento."""


@dataclass
class MigrationReport:
    from_version: int
    to_version: int
    applied: list[str] = field(default_factory=list)
    backup_path: Path | None = None


def backup_database(conn: sqlite3.Connection, backups_dir: Path, version: int) -> Path:
    """Cópia consistente (API de backup do SQLite) antes de qualquer migração."""
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target = backups_dir / f"studio-v{version}-{stamp}.sqlite3"
    counter = 1
    while target.exists():
        counter += 1
        target = backups_dir / f"studio-v{version}-{stamp}-{counter}.sqlite3"
    destination = sqlite3.connect(target)
    try:
        conn.backup(destination)
    finally:
        destination.close()
    return target


class Database:
    def __init__(self, path: Path, migrations: list[tuple[int, Path]] | None = None) -> None:
        self.path = path
        self._migrations = migrations if migrations is not None else available_migrations()

    @property
    def latest_version(self) -> int:
        return self._migrations[-1][0] if self._migrations else 0

    def connect(self) -> sqlite3.Connection:
        # isolation_level=None: sem transações implícitas; abrimos BEGIN explicitamente.
        conn = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        """Leitura com instantâneo consistente entre várias consultas."""
        conn = self.connect()
        try:
            conn.execute("BEGIN")
            yield conn
        finally:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Escrita atômica. BEGIN IMMEDIATE serializa escritores e evita perda de atualização."""
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
            else:
                conn.execute("COMMIT")
        finally:
            conn.close()

    def schema_version(self) -> int:
        conn = self.connect()
        try:
            return int(conn.execute("PRAGMA user_version").fetchone()[0])
        finally:
            conn.close()

    def migrate(self, backups_dir: Path) -> MigrationReport:
        """Aplica migrações pendentes. Banco existente com dados recebe backup antes."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = self.connect()
        try:
            current = int(conn.execute("PRAGMA user_version").fetchone()[0])
            if current > self.latest_version:
                raise SchemaTooNew(
                    f"O banco {self.path} está na versão {current}, mais nova que esta instalação "
                    f"({self.latest_version}). Atualize o estúdio; nada foi alterado."
                )
            report = MigrationReport(from_version=current, to_version=current)
            pending = [(version, path) for version, path in self._migrations if version > current]
            if pending and current > 0:
                report.backup_path = backup_database(conn, backups_dir, current)
                log.info("backup antes da migração: %s", report.backup_path)
            for version, path in pending:
                script = path.read_text(encoding="utf-8")
                try:
                    conn.executescript(
                        f"BEGIN IMMEDIATE;\n{script}\nPRAGMA user_version = {version};\nCOMMIT;"
                    )
                except BaseException:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                    raise
                report.applied.append(path.name)
                report.to_version = version
            return report
        finally:
            conn.close()
