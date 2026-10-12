"""Diagnóstico V05 usado também pela montagem do Estúdio (sem alterar a fonte)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend" / "src"))
from alterlife.timeline.lip_sync_measure import main  # noqa: E402

if __name__ == "__main__":
    main()
