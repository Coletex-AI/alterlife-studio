"""Montagem fina, Tarefa 0: referência de ouro da obra autoral SEM ajuste (gravada com o código da `main` anterior à
montagem fina). Sem nenhum ajuste, a linha do tempo, o snapshot, os conflitos e os argumentos do FFmpeg têm de ficar
iguais aos de antes.

Os ids e as datas mudam a cada execução; por isso o ouro guarda a estrutura normalizada (ids, hashes e datas trocados
por marcadores, na ordem em que aparecem). O hash da linha do tempo é conferido, na mesma execução, contra a fórmula
anterior (copiada abaixo, congelada). A prova com ids fixos é o piloto na cópia (ensaio).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.exports.ffmpeg import final_size, montage_args, preview_size
from alterlife.production.audio_measure import SoundMeasure
from alterlife.projects.service import get_workspace
from alterlife.timeline.final_export import montage_mode
from alterlife.timeline.outputs import clip_files
from alterlife.timeline.service import build_timeline
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import blocos, clipe, decidir_bloco, importar, obra
from obra_autoral_apoio import cena

OURO = Path(__file__).parent / "dados" / "montagem_autoral_ouro.json"
BASE = "http://127.0.0.1:8742"
pytestmark = needs_ffmpeg

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:\+00:00|Z)?")


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def normalizar(data: Any, tmp: Path) -> Any:
    """Troca ids, hashes, datas e caminhos temporários por marcadores estáveis, na ordem em que aparecem."""
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    for root in {str(tmp), str(tmp).replace("\\", "/"), json.dumps(str(tmp))[1:-1]}:
        text = text.replace(root, "<TMP>")
    seen: dict[str, str] = {}

    def token(prefix: str):
        def sub(m: re.Match) -> str:
            key = m.group(0)
            if key not in seen:
                seen[key] = f"<{prefix}{sum(1 for v in seen.values() if v.startswith('<' + prefix))}>"
            return seen[key]

        return sub

    text = _UUID.sub(token("ID"), text)
    text = _HEX64.sub(token("H"), text)
    text = _TIME.sub("<T>", text)
    return json.loads(text)


def hash_anterior(conn, timeline) -> str:
    """Fórmula de ``authored._hash`` antes da montagem fina (congelada aqui): o ``extra`` de cada clipe."""
    data: list[Any] = ["autoral", timeline.duration_us, timeline.script_revision]
    for c in timeline.clips:
        valid = sorted(d.id for d in c.decisions if d.valid)
        if c.status in ("ready", "short"):
            row = conn.execute(
                "SELECT revision, speech_measure_json FROM generation_results WHERE id = ?", (c.result_id,)
            ).fetchone()
            measure = SoundMeasure.from_json(row["speech_measure_json"])
            more = [row["revision"], measure.sha256() if measure else None, valid]
        else:
            more = [None, valid]
        data.append([c.block_id, c.block_revision, c.timeline_start_us, c.timeline_end_us, c.result_id,
                     c.result_sha256, c.source_out_us, c.fill_mode, c.audio_policy, *more])  # fmt: skip
    return hashlib.sha256(json.dumps(data, separators=(",", ":"), default=str).encode()).hexdigest()


def obra_de_referencia(client, db, store, tmp_path: Path):
    """Três cenas: certa (6 s, clipe de 6,016 s), curta com congelar (4 s, clipe de 3 s) e longa (3 s, clipe de 4 s)."""
    e = obra(db, store, lambda e: [
        cena(e, "Certa", 6, [("Mãe, chegamos.", 0.5, 2.0)]),
        cena(e, "Curta", 4),
        cena(e, "Longa", 3),
    ])  # fmt: skip
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "certa", 6.016, [(0.4, 2.2)]))
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "curta", 3.0, [(0.2, 2.0)]))
    importar(client, e.project_id, b["c03"]["id"], clipe(tmp_path, "longa", 4.0, [(0.2, 2.0)]))
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_freeze")
    return e


def estado(db, store, project_id: str, tmp_path: Path) -> tuple[dict, str, str]:
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
        anterior = hash_anterior(conn, timeline)
    files = clip_files(db, store, timeline)
    args = {}
    for profile, size in (("preview", preview_size(None, None)), ("final", final_size(None, None))):
        argv = montage_args("ffmpeg", timeline, None, False, files, size, tmp_path / "saida.mp4",
                            audio_mode=montage_mode(timeline, "adaptation"), profile=profile)  # fmt: skip
        args[profile] = [str(a).replace("\\", "/") for a in argv]
    with db.read() as conn:
        from alterlife.timeline.snapshot import snapshot_of  # noqa: PLC0415

        snapshot, doc = snapshot_of(conn, ws, timeline, "adaptation")
    assert snapshot == timeline.snapshots["adaptation"]
    data = {
        "duration_us": timeline.duration_us,
        "complete": timeline.complete,
        "issues": [[i.kind, i.severity, i.block_position, i.message] for i in timeline.issues],
        "clips": [
            [
                c.block_position,
                c.timeline_start_us,
                c.timeline_end_us,
                c.source_in_us,
                c.source_out_us,
                c.fill_us,
                c.trimmed_us,
                c.fill_mode,
                c.audio_policy,
                c.status,
            ]
            for c in timeline.clips
        ],  # fmt: skip
        "snapshot_doc": doc,
        "args": args,
    }
    return normalizar(data, tmp_path), timeline.timeline_sha256, anterior


def test_sem_ajuste_hash_snapshot_e_conflitos_iguais_ao_ouro(client, db, store, tmp_path: Path) -> None:
    """Com ALTERLIFE_GERAR_OURO_AUTORAL=1 grava a referência (UMA vez, com o código da `main` anterior)."""
    e = obra_de_referencia(client, db, store, tmp_path)
    atual, sha, anterior = estado(db, store, e.project_id, tmp_path)
    assert sha == anterior, "o hash da linha do tempo sem ajuste mudou de fórmula"
    if os.environ.get("ALTERLIFE_GERAR_OURO_AUTORAL") == "1":
        OURO.parent.mkdir(exist_ok=True)
        OURO.write_text(json.dumps(atual, ensure_ascii=False, indent=1), encoding="utf-8")
    assert OURO.is_file(), "referência de ouro ausente"
    assert atual == json.loads(OURO.read_text(encoding="utf-8"))
