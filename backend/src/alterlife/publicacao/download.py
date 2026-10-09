"""MP4 congelado da ficha pronta; sem caminho fornecido pelo cliente nem escrita."""

from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from ..domain.errors import InvalidOperation, RevisionConflict
from ..storage.database import Database
from ..storage.media import MediaStore
from . import service


def register_download_route(app: FastAPI, db: Database, store: MediaStore) -> None:
    @app.get(
        "/api/projects/{project_id}/publicacao/arquivo",
        tags=["publicação"],
        operation_id="get_publication_file",
    )
    def publication_file(project_id: str, expected_revision: int = Query(ge=1)) -> FileResponse:
        view = service.get_publication(db, store, project_id)
        if view.revision != expected_revision:
            raise RevisionConflict("A ficha mudou: releia antes de anexar.", current_revision=view.revision)
        if view.status != "pronto_para_postar":
            raise InvalidOperation("Só a ficha pronta pode ser anexada.", code="publication_not_ready")
        file = service._intact(view.file)
        path = Path(file.path)
        if path.suffix.lower() != ".mp4":
            raise InvalidOperation("O arquivo da ficha precisa ser MP4.", code="publication_not_mp4")
        return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "no-store"})
