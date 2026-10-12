"""F2-37 smoke: app real/worker, SQLite temporário, painel real + Flow JSDOM. Nunca inicia navegador.

Uso: backend\\.venv\\Scripts\\python scripts\\smoke-flow-omni.py --portrait <retrato de teste> --report <pasta>
O retrato só compõe a saída do provedor SIMULADO para exercitar o detector; não é enviado a serviço.
"""
from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend" / "src"), str(ROOT / "backend" / "tests")]

import httpx2 as httpx
import uvicorn
from alterlife.api.app import create_app
from alterlife.config import Settings
from alterlife.domain.influencer import MotionChecks, MotionPatch, PostWrite
from alterlife.influencer import motions, posts
from alterlife.influencer.motions import _ffmpeg
from alterlife.media.probe import probe_media
from alterlife.storage.database import Database
from alterlife.storage.media import MediaStore
from influencer_apoio import approved_influencer, make_clip


def run(portrait: Path, report: Path):
    report.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="f237-smoke-") as temp:
        root = Path(temp)
        settings = Settings(data_dir=root / "data", import_roots=(), frontend_dist=root / "dist",
                            reviewer_name="Pessoa de teste", reviewer_kind="human", tool_search_dirs=(), model_cache_dirs=())
        db = Database(settings.db_path)
        db.migrate(settings.backups_dir)
        store = MediaStore(settings.projects_dir)
        project, entity, _ = approved_influencer(db, store)
        # T60: vídeo liso (a grade de teste engana o detector de rosto), então a emenda cai no ponto mais tardio que
        # deixa o último trecho com 4 s: 13 s = 9 s + 4 s (antes: 10 s + 3 s).
        clip = make_clip(root / "source.mp4", 13, size="720x1280", pattern="color")
        motion = motions.import_motion(db, store, settings, project, clip, original_name="source.mp4", title="Dança sintética de 13 s", kind="danca", rights="third_party", origin="https://exemplo.invalid/f237 — Autor sintético — 10/10/2026", performer="", rights_note="", actor="Pessoa de teste")
        motion = motions.update_motion(db, store, settings, motion.id, MotionPatch(expected_revision=1, trim_end_us=13_000_000, checks=MotionChecks(full_body=True, single_person=True, no_cuts=True, anonymous_person=True)), "Pessoa de teste")
        assert motion.compat.usable and motion.compat.warnings == ["Trecho maior que 10 s: use Flow Omni em Trocar a pessoa; outros motores exigem corte até 10 s."]
        post = posts.save_post(db, store, project, None, PostWrite(entity_id=entity, profile_revision=1, route="guided_motion", motion_id=motion.id, motion_revision=motion.revision, hook="Teste"), "Pessoa de teste")
        downloads = []
        for index, seconds in enumerate((9, 4)):
            dest = root / f"provider-simulated-{index}.mp4"
            _ffmpeg(settings, ["-loop", "1", "-i", str(portrait), "-t", str(seconds), "-vf", "scale=720:720,pad=720:1280:0:0:color=gray", "-r", "25", "-an", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(dest)])
            downloads.append(str(dest))
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        assert port not in (8742, 8797, 8799)
        server = uvicorn.Server(uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            assert server.started
            url = f"http://127.0.0.1:{port}"
            with httpx.Client(base_url=url, timeout=60) as client:
                def call(method, endpoint, **kwargs):
                    result = client.request(method, endpoint, **kwargs)
                    result.raise_for_status()
                    return result.json()
                call("PUT", f"/api/projects/{project}/influencer-swaps/config", json={"flow_ceiling_credits": 80})
                code = call("POST", "/api/flow-ponte/codigo")["code"]
                origin = "chrome-extension://" + "a" * 32
                paired = call("POST", "/api/ponte/vincular", headers={"origin": origin}, json={"code": code, "label": "F2-37 DOM simulado"})
                headers = {"origin": origin, "authorization": "Bearer " + paired["token"]}
                evidence = []
                quote = call("GET", f"/api/projects/{project}/influencer-swaps/quote", params={"motion_id": motion.id, "engine": "flow_omni"})
                seams_us = [s["time_us"] for s in quote["seams"]]
                assert seams_us == [9_000_000] and quote["segments"] == 2 and quote["estimate_credits"] == 40
                for refused in (False, True):
                    request_id = str(uuid.uuid4())
                    proposed = call("POST", f"/api/projects/{project}/influencer-swaps", headers={"X-Alterlife-Agente": "Agente de teste"}, json={"id": request_id, "post_id": post.id, "motion_id": motion.id, "motion_revision": motion.revision, "engine": "flow_omni", "keep_audio": True, "people": [{"entity_id": entity, "profile_revision": 1, "replace": "the dancing man"}]})
                    assert proposed["estimate_credits"] == 40 and proposed["state"] == "awaiting_confirmation"
                    sent = call("POST", f"/api/influencer-swaps/{request_id}/send", json={"amount": "40"})
                    assert sent["reserved_credits"] == 40
                    config = {"url": url, "headers": headers, "request_id": request_id, "downloads": downloads, "refuse": refused, "seams_us": seams_us, "report": str(report / ("smoke-refusal.json" if refused else "smoke-success.json"))}
                    config_path = root / "node-config.json"
                    config_path.write_text(json.dumps(config), encoding="utf-8")
                    subprocess.run(["node", str(ROOT / "scripts" / "tests" / "flow-video-smoke.cjs"), str(config_path)], check=True, timeout=120)
                    result = call("GET", f"/api/influencer-swaps/{request_id}")
                    if not refused:
                        folder = settings.projects_dir / project / "influencer" / "trocas" / request_id
                        measured = probe_media(folder / "video.mp4", settings)
                        assert abs(measured.duration_us - 13_000_000) < 100_000 and measured.audio_tracks
                        for name in ("package.json", "prompt.txt", "seams.json"):
                            (report / name).write_bytes((folder / name).read_bytes())
                        (report / "continuity.json").write_bytes((folder / "segment-001" / "continuity.json").read_bytes())
                        evidence.append({"state": result["state"], "review": result["review"], "duration_us": measured.duration_us, "audio_tracks": len(measured.audio_tracks), "seams_us": result["seams_us"], "quote_seams_us": seams_us, "segments_us": [s["duration_us"] for s in result["segments"]]})
                    else:
                        evidence.append({"state": result["state"], "review": result["review"], "segment_state": result["segments"][0]["state"], "reserved_credits": result["reserved_credits"]})
                (report / "smoke.json").write_text(json.dumps({"database": "temporary, deleted after run", "port": port, "browser": "none", "provider": "simulated local MP4", "portrait": str(portrait), "evidence": evidence}, indent=2), encoding="utf-8")
                print(json.dumps({"smoke": "passed", "evidence": evidence}))
        finally:
            server.should_exit = True
            thread.join(timeout=30)
            sock.close()
            if thread.is_alive():
                raise RuntimeError("Servidor temporário não encerrou.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--portrait", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    run(args.portrait, args.report)
