"""Servidor do smoke: app real, banco/MP4 temporários; nunca usa configuração da instalação."""

import argparse
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from datetime import date, timedelta
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--agenda-src", type=Path)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(args.agenda_src or repo / "backend" / "src"))

import uvicorn
from fastapi.responses import FileResponse, HTMLResponse

from alterlife.api.app import create_app
from alterlife.config import Settings
from alterlife.publicacao import service
from alterlife.publicacao.importing import import_folder
from alterlife.storage.database import Database
from alterlife.storage.media import MediaStore

with tempfile.TemporaryDirectory(prefix="f236-smoke-data-") as temporary:
    root = Path(temporary)
    settings = Settings(data_dir=root / "data", import_roots=(root,), tool_search_dirs=(),
                        model_cache_dirs=(), frontend_dist=root / "no-dist", reviewer_name="Pessoa smoke")
    app = create_app(settings)
    db, store = Database(settings.db_path), MediaStore(settings.projects_dir)
    production = root / "producao" / "serie-sintetica"
    production.mkdir(parents=True)
    (production / "FILA-DE-EPISODIOS.md").write_text(
        "| Ep. | Título | Estado | Arquivo |\n|---|---|---|---|\n| 1 | Coroa | Pronto | ep01/final.mp4 |\n"
        "| 2 | Troco | Pronto | ep02/final.mp4 |\n", encoding="utf-8")
    ffmpeg = os.environ.get("F236_FFMPEG") or shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg precisa estar no PATH do smoke.")
    for episode in (1, 2):
        folder = production / f"ep{episode:02}"
        folder.mkdir()
        subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x240:r=24",
                        "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(folder / "final.mp4")], check=True)
        (folder / "POSTAGEM.md").write_text(
            "**Arquivo:** `final.mp4`\n\n**Texto na tela (gancho TikTok):**\nA coroa!\n\n"
            "**Legenda:**\nA coroa entregou o disfarce.\n\n"
            "**Tags (5):**\n#historias #frutas #drama #serie #familia\n\n"
            "**Capa sugerida:** A coroa.\n", encoding="utf-8")
    import_folder(db, store, production)
    publications = [p for s in service.queue(db, store).series for p in s.episodes]
    for p in publications:
        service.mark_ready(db, store, p.project_id, p.revision, "Pessoa smoke", "human")
    scheduled_date = (date.today() + timedelta(days=1)).isoformat()
    if args.agenda_src:
        from alterlife.domain.publicacao import SlotPlan
        from alterlife.publicacao import agenda
        agenda.plan_slot(db, store, publications[0].project_id,
                         SlotPlan(expected_revision=0, planned_date=scheduled_date, planned_time="19:00"),
                         "Pessoa smoke", "human")
        # Ensaio de integração em memória: registra só a rota isolada desta entrega no app da agenda.
        spec = importlib.util.spec_from_file_location("alterlife.publicacao.f236_download", repo / "backend/src/alterlife/publicacao/download.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.register_download_route(app, db, store)

    @app.get("/studio-smoke")
    def studio_smoke():
        return HTMLResponse("<!doctype html><html lang='pt-BR'><title>Estúdio descartável</title><h1>Estúdio · banco temporário F2-36</h1></html>")

    @app.get("/tiktok-simulado.html")
    def simulated():
        return FileResponse(Path(__file__).with_name("tiktok-simulado.html"), media_type="text/html")

    @app.get("/tiktok-simulado.js")
    def simulated_script():
        return FileResponse(Path(__file__).with_name("tiktok-simulado.js"), media_type="application/javascript")

    # As páginas do ensaio precedem /{name}, rota de arquivos avulsos do frontend.
    app.router.routes[:] = app.router.routes[-3:] + app.router.routes[:-3]

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    if port in (8742, 8799):
        raise RuntimeError("Porta proibida sorteada pelo sistema.")
    print(json.dumps({"port": port, "project_id": publications[0].project_id,
                      "second_project_id": publications[1].project_id, "date": scheduled_date,
                      "agenda": bool(args.agenda_src)}), flush=True)
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))

    def stop_on_stdin():
        sys.stdin.readline()
        server.should_exit = True

    threading.Thread(target=stop_on_stdin, daemon=True).start()
    server.run(sockets=[sock])
