"""Inicia o servidor MCP do estúdio no transporte stdio (para Claude Code, Codex e outros clientes MCP).

Uso: python -m alterlife.mcp [--data-dir CAMINHO]

O stdout é do protocolo MCP: mensagens e logs saem só no stderr. O estúdio (python -m alterlife) não
precisa estar aberto, mas o banco precisa existir e estar na versão desta instalação.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .. import __version__
from ..config import load_settings
from ..storage.database import Database
from .server import SchemaNotReady, build_server, check_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m alterlife.mcp", description="AlterLife Studio — servidor MCP local (stdio)"
    )
    parser.add_argument("--data-dir", type=Path, help="pasta de dados (padrão data/alterlife)")
    parser.add_argument("--version", action="version", version=f"AlterLife Studio MCP {__version__}")
    args = parser.parse_args(argv)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

    settings = load_settings().with_overrides(data_dir=args.data_dir.resolve() if args.data_dir else None)
    db = Database(settings.db_path)
    try:
        check_database(db)
    except SchemaNotReady as exc:
        print(f"AlterLife Studio MCP: {exc}", file=sys.stderr)
        return 2
    print(f"AlterLife Studio MCP {__version__} (dados: {settings.data_dir})", file=sys.stderr)
    build_server(settings, db=db).run("stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
