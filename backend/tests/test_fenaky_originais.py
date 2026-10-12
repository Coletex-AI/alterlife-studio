"""T62: scripts/fenaky_originais.py com pasta e Downloads sintéticos (vídeos de teste; nada da pasta real)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from alterlife.influencer.referencias import ORIGINALS_MANIFEST
from alterlife.storage.media import sha256_file
from influencer_apoio import FFMPEG, make_clip

ARQUIVO = Path(__file__).resolve().parents[2] / "scripts" / "fenaky_originais.py"
_spec = importlib.util.spec_from_file_location("fenaky_originais_t62", ARQUIVO)
script = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = script
_spec.loader.exec_module(script)

pytestmark = pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")


def test_copia_so_o_mesmo_video_preserva_o_que_ja_estava_e_nunca_move(settings, tmp_path: Path):
    folder, downloads = tmp_path / "referencias-fenaky", tmp_path / "Downloads"
    for key in ("a", "b", "c", "d"):
        make_clip(folder / "videos" / "playback" / f"{key}.mp4", 3, audio=False)
    (folder / "recipes.json").write_text(json.dumps([{"id": k} for k in "abcd"]), encoding="utf-8")
    old = make_clip(folder / "videos" / "originais" / "a.mp4", 3, size="288x512", audio=False)
    previous = {
        "itens": [{"id": "a", "arquivo": "videos/originais/a.mp4", "sha256": "velho", "origem": "API da Fenaky",
                   "baixado_em": "2026-10-11T21:33:12.180Z"}],
        "faltando": ["b", "c"],
        "substituicoes": [{"id": "b", "arquivo": "videos/originais/b-copia-leve.mp4", "sha256": "x"},
                          {"id": "c", "arquivo": "videos/originais/c-copia-leve.mp4", "sha256": "y"}],
    }  # fmt: skip
    manifest = folder / ORIGINALS_MANIFEST
    manifest.write_text(json.dumps(previous), encoding="utf-8")
    new = make_clip(downloads / "fenaky-original-b.mp4", 3, size="288x512", audio=False)
    make_clip(downloads / "fenaky-original-c.mp4", 5, size="288x512", audio=False)  # outro vídeo: 5 s ≠ 3 s

    dry = script.run(folder, downloads, settings, write=False)
    assert (dry["copiados"], dry["manifesto_mudou"]) == (["b"], True)
    assert (
        not (folder / "videos" / "originais" / "b.mp4").exists()
        and json.loads(manifest.read_text()) == previous
    )

    report = script.run(folder, downloads, settings, write=True)
    assert (report["ja_na_pasta"], report["copiados"], report["faltando"]) == (["a"], ["b"], ["c", "d"])
    assert "não é o mesmo vídeo" in report["recusados"]["c"] and "d" not in report["recusados"]
    copied = folder / "videos" / "originais" / "b.mp4"
    assert new.is_file() and sha256_file(copied)[0] == sha256_file(new)[0]  # copiado, não movido
    saved = json.loads(manifest.read_text(encoding="utf-8"))
    a, b = saved["itens"]
    assert (a["sha256"], a["origem"], a["baixado_em"]) == (
        sha256_file(old)[0],
        "API da Fenaky",
        "2026-10-11T21:33:12.180Z",
    )
    assert (b["arquivo"], b["largura"], b["altura"]) == ("videos/originais/b.mp4", 288, 512)
    assert b["duracao_s"] == pytest.approx(3, abs=0.1)
    assert saved["faltando"] == ["c", "d"] and [s["id"] for s in saved["substituicoes"]] == ["c"]
    assert (
        json.loads(next(manifest.parent.glob("manifesto-originais.anterior-*.json")).read_text()) == previous
    )

    # Rodar de novo não muda nada; um download diferente do que já está na pasta não a sobrescreve.
    make_clip(downloads / "fenaky-original-a.mp4", 3, size="144x256", audio=False)
    again = script.run(folder, downloads, settings, write=True)
    assert (again["copiados"], again["divergentes"], again["manifesto_mudou"]) == ([], ["a"], False)
    assert sha256_file(old)[0] == a["sha256"]
