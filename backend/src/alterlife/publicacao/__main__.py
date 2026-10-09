"""python -m alterlife.publicacao importar <pasta> [--data-dir <banco-isolado>]."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pydantic import ValidationError

from ..config import load_settings
from ..domain.errors import DomainError
from ..storage.database import Database
from ..storage.media import MediaStore
from .importing import import_folder
from .service import human_only


def main() -> int:
    parser = argparse.ArgumentParser(description="Importação local de publicação (sem TikTok, sem geração).")
    commands = parser.add_subparsers(dest="command", required=True)
    importer = commands.add_parser(
        "importar", help="Cria só fichas ausentes; mantém edições e leituras existentes."
    )
    importer.add_argument("folder", type=Path)
    importer.add_argument(
        "--data-dir", type=Path, help="Banco de destino; omitido usa a configuração local do Estúdio."
    )
    args = parser.parse_args()
    settings = load_settings().with_overrides(data_dir=args.data_dir.resolve() if args.data_dir else None)
    try:
        human_only(settings.reviewer_kind)
        db = Database(settings.db_path)
        db.migrate(settings.backups_dir)
        result = import_folder(
            db, MediaStore(settings.projects_dir), args.folder, actor_kind=settings.reviewer_kind
        )
    except (DomainError, ValidationError, OSError) as exc:
        parser.exit(1, f"Importação recusada: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
