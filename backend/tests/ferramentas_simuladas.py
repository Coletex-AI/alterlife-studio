"""Pastas falsas de vTower e TVideo para os testes (SIMULADAS: não são as ferramentas reais do usuário)."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path


def fake_tvideo(root: Path, segments: list[dict], language: str = "pt") -> Path:
    """TVideo SIMULADO: ``transcribe_audio`` devolve ``segments`` fixos (formato do piloto). Modelo "lento" dorme;
    modelo "ausente" falha como modelo não encontrado. Traz arquivos falsos dos modelos "base" e "lento"."""
    (root / "app").mkdir(parents=True, exist_ok=True)
    (root / "app" / "__init__.py").write_text("")
    (root / "app" / "transcricao.py").write_text(
        textwrap.dedent(
            f'''
            """TVideo SIMULADO para testes: devolve falas fixas; não roda Whisper."""
            import json, os, time

            SEGMENTS = json.loads({json.dumps(json.dumps(segments))})

            def transcribe_audio(audio_path, model="base", language=None, word_timestamps=False):
                if not os.path.exists(audio_path):
                    raise FileNotFoundError(audio_path)
                if model == "lento":
                    time.sleep(60)
                if model == "ausente":
                    raise RuntimeError("LocalEntryNotFoundError: not found locally")
                segs = []
                for s in SEGMENTS:
                    item = dict(s)
                    if not word_timestamps:
                        item.pop("words", None)
                    segs.append(item)
                return {{"segments": segs, "language": language or {language!r}, "source": "whisper", "full_text": ""}}
            '''
        ),
        encoding="utf-8",
    )
    # Modelos "presentes" (arquivos falsos): o estúdio só chama o TVideo com o modelo no computador.
    (root / "models").mkdir(exist_ok=True)
    for name in ("base", "lento"):
        (root / "models" / f"{name}.pt").write_bytes(b"modelo simulado")
    return root
