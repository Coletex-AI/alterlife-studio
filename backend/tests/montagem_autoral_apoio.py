"""Apoio dos testes da montagem da obra autoral (Fase 2): obra de ensaio com clipes sintéticos (FFmpeg), importados
pelo retorno externo e aprovados para uso provisório como “agente, ensaio técnico”. Nada é gerado por modelo."""

from __future__ import annotations

import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from alterlife.authored import script as authored
from midia_sintetica import FFMPEG, make_video
from obra_autoral_apoio import (
    S,
    aprovar_roteiros,
    blocos,
    cenas_atuais,
    decidir,
    elenco,
    projeto_vazio,
    propor,
)
from quadro_aprovado import aprovar_quadro

NOTE = "agente, ensaio técnico (teste)"


def obra(db, store, cenas_fn) -> object:
    """Obra autoral aprovada com os roteiros de produção aprovados. ``cenas_fn(e)`` devolve as cenas."""
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, cenas_fn(e))
    decidir(db, e.project_id)
    aprovar_roteiros(db, e.project_id)
    return e


def clipe(tmp_path: Path, nome: str, segundos: float, som) -> Path:
    """``som``: lista de trechos (início, fim) com tom; ``[]`` trilha muda; ``None`` sem trilha; ``"ruido"`` ruído rosa."""
    path = tmp_path / f"{nome}.mp4"
    if som == "ruido":
        assert FFMPEG is not None
        subprocess.run(
            [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", str(segundos), "-i",
             "color=c=gray:s=144x256:r=30", "-f", "lavfi", "-t", str(segundos), "-i",
             "anoisesrc=color=pink:amplitude=0.3:sample_rate=16000", "-shortest", "-c:v", "libx264", "-pix_fmt",
             "yuv420p", "-c:a", "aac", str(path)],
            check=True, timeout=120,
        )  # fmt: skip
        return path
    return make_video(path, [("grade", segundos)], audio=som)


def clipe_tom(
    tmp_path: Path,
    nome: str,
    segundos: float,
    *,
    amplitude: float = 0.1,
    trechos: list[tuple[float, float]] | None = None,
    marcadores: list[float] = (),
) -> Path:
    """Clipe 144×256 a 30 fps com tom estéreo de 1 kHz de ``amplitude`` (0,1 = −20 dBFS de pico) nos ``trechos`` (padrão: o
    clipe inteiro). ``marcadores``: em cada tempo, um quadro branco (o resto é preto) e um bipe de 1 quadro, juntos —
    para medir o alinhamento de imagem e som depois de um corte."""
    assert FFMPEG is not None
    path = tmp_path / f"{nome}.mp4"
    frame = 1 / 30
    if marcadores:
        on = "+".join(f"between(t,{m:.6f},{m + frame - 1e-4:.6f})" for m in marcadores)
        video = "color=c=black:s=144x256:r=30," + ",".join(
            f"drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='between(t,{m:.6f},{m + frame - 1e-4:.6f})'"
            for m in marcadores
        )
        tone = f"if({on},{amplitude}*sin(2*PI*1000*t),0)"
        audio = f"aevalsrc='{tone}|{tone}':s=48000:d={segundos}"
    else:
        gate = "+".join(f"between(t,{a},{b})" for a, b in trechos) if trechos else "1"
        video = "testsrc2=size=144x256:rate=30"
        tone = f"if({gate},{amplitude}*sin(2*PI*1000*t),0)"
        audio = f"aevalsrc='{tone}|{tone}':s=48000:d={segundos}"
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", str(segundos), "-i", video,
         "-f", "lavfi", "-t", str(segundos), "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
         "-preset", "ultrafast", "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-t", str(segundos), str(path)],
        check=True, timeout=120,
    )  # fmt: skip
    return path


def importar(client: TestClient, project_id: str, block_id: str, path: Path, *, quadro: bool = True) -> dict:
    """Pacote de vídeo da cena (com o quadro A aprovado), arquivo importado pelo prefixo e uso provisório."""
    if quadro:
        aprovar_quadro(client, project_id, block_id)
    exported = client.post(
        f"/api/projects/{project_id}/flow/exports", json={"media_kind": "video", "block_ids": [block_id]}
    )
    assert exported.status_code == 201, exported.text
    item = exported.json()["items"][0]
    uploaded = client.post(
        f"/api/projects/{project_id}/flow/results", content=path.read_bytes(),
        headers={"x-nome-arquivo": f"{item['file_prefix']}_tentativa1.mp4"},
    )  # fmt: skip
    assert uploaded.status_code in (200, 201), uploaded.text
    result = uploaded.json()["result"]
    decided = client.post(
        f"/api/flow-results/{result['id']}/decision",
        json={
            "expected_revision": result["revision"],
            "decision": "provisional",
            "note": NOTE,
            "replace": True,
        },
    )
    assert decided.status_code == 200, decided.text
    return decided.json()


def linha(client: TestClient, project_id: str) -> dict:
    r = client.get(f"/api/projects/{project_id}/timeline")
    assert r.status_code == 200, r.text
    return r.json()


def clip_de(timeline: dict, block_id: str) -> dict:
    return next(c for c in timeline["clips"] if c["block_id"] == block_id)


def kinds(timeline: dict, block_id: str | None = None) -> set[str]:
    return {i["kind"] for i in timeline["issues"] if block_id is None or i["block_id"] == block_id}


def decidir_bloco(client, project_id, block_id, kind, *, value_us=None, note=None, expected=None, status=200):
    sha = expected or linha(client, project_id)["timeline_sha256"]
    body = {"kind": kind, "expected_timeline_sha256": sha}
    if value_us is not None:
        body["value_us"] = value_us
    if note is not None:
        body["note"] = note
    r = client.post(f"/api/projects/{project_id}/timeline/blocks/{block_id}/decisions", json=body)
    assert r.status_code == status, r.text
    return r.json()


def nova_revisao(db, e, mudar) -> None:
    """Revisão nova do roteiro autoral (o agente propõe; a decisão é do revisor de teste), aprovada."""
    scenes = cenas_atuais(authored.script_view(db, e.project_id))
    novas = mudar(scenes)
    propor(db, e, novas if novas is not None else scenes)
    decidir(db, e.project_id)


__all__ = [
    "S",
    "blocos",
    "clip_de",
    "clipe",
    "clipe_tom",
    "decidir_bloco",
    "importar",
    "kinds",
    "linha",
    "nova_revisao",
    "obra",
]
