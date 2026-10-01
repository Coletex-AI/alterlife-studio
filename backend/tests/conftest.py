from __future__ import annotations

import hashlib
import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from alterlife.config import REPO_ROOT, Settings
from alterlife.storage.database import Database
from alterlife.storage.media import MediaStore

PACOTE = REPO_ROOT / "pacote"
PILOT = PACOTE / "piloto"
# O pytest põe o nome do caso em PYTEST_CURRENT_TEST; no Windows uma variável de ambiente não passa de 32 767
# caracteres. Parâmetros com bytes inteiros (ex.: um JPEG) viram nomes gigantes: use ids= curtos.
MAX_NODEID = 1_000


def pytest_collection_modifyitems(
    session: pytest.Session, config: pytest.Config, items: list[pytest.Item]
) -> None:
    longos = [item.nodeid[:120] + "…" for item in items if len(item.nodeid) > MAX_NODEID]
    if longos:
        raise pytest.UsageError(
            f"Nomes de caso com mais de {MAX_NODEID} caracteres (quebram no Windows; use ids= curtos): {longos}"
        )


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """O pacote é somente leitura: qualquer alteração de bytes falha a sessão."""
    manifest = json.loads((PACOTE / "manifesto-arquivos.json").read_text(encoding="utf-8"))
    changed = []
    for entry in manifest:
        data = (PACOTE / entry["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"] or len(data) != entry["bytes"]:
            changed.append(entry["path"])
    if changed:
        print(f"\nERRO: arquivos do pacote alterados durante os testes: {changed}")
        session.exitstatus = 1


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        import_roots=(PILOT,),
        frontend_dist=tmp_path / "dist-inexistente",
        reviewer_name="Revisor de teste",
        # Nunca procurar ferramentas na Área de Trabalho de quem roda os testes (o vTower/TVideo reais do usuário)
        # nem modelos nos caches dele (~/.cache/whisper, Hugging Face): os testes só veem o que eles mesmos criam.
        tool_search_dirs=(),
        model_cache_dirs=(),
    )


@pytest.fixture
def db(settings: Settings) -> Database:
    database = Database(settings.db_path)
    database.migrate(settings.backups_dir)
    return database


@pytest.fixture
def store(settings: Settings) -> MediaStore:
    return MediaStore(settings.projects_dir)


def _plain(value: object) -> object:
    """Decimal vira número JSON (float com repr curto preserva 5.76, 69.4...)."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_plain(data), ensure_ascii=False, indent=2), encoding="utf-8")


class MiniPackage:
    """Pacote sintético no formato do piloto, pequeno e editável por teste."""

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.media_bytes = b"\x00\x00\x00\x18ftypisom" + b"conteudo-ficticio" * 64
        (root / "referencia.mp4").write_bytes(self.media_bytes)
        sha = hashlib.sha256(self.media_bytes).hexdigest()
        self.media = {
            "duration_seconds": Decimal("10"),
            "width": 576,
            "height": 1024,
            "fps": Decimal("30.0"),
            "sha256": sha,
            "audio_streams": 1,
        }
        self.frames = [
            {"time": Decimal("0.0"), "path": "frames/f_000.jpg"},
            {"time": Decimal("6.0"), "path": "frames\\f_006.jpg"},
        ]
        for name in ("f_000.jpg", "f_006.jpg"):
            (root / "frames").mkdir(exist_ok=True)
            (root / "frames" / name).write_bytes(b"\xff\xd8\xff\xe0" + name.encode() * 20)
        self.segments = [
            {"text": "Primeira fala.", "start": Decimal("0.0"), "end": Decimal("2.5"), "speaker": None},
            {
                "text": "Fala que cruza o limite.",
                "start": Decimal("4.0"),
                "end": Decimal("6.5"),
                "speaker": None,
            },
            {"text": "Última fala.", "start": Decimal("7.0"), "end": Decimal("9.0"), "speaker": None},
        ]
        self.scenes = [
            self._scene(1, "0", "5", "frames/f_000.jpg", "0.0", [0, 1]),
            self._scene(2, "5", "10", "frames\\f_006.jpg", "6.0", [1, 2]),
        ]
        self.write()

    def _scene(self, sid: int, start: str, end: str, frame: str, ftime: str, seg_idx: list[int]) -> dict:
        return {
            "id": sid,
            "start": Decimal(start),
            "end": Decimal(end),
            "boundary_status": "approximate_editorial_group",
            "title": f"Bloco {sid}",
            "frame_candidate": {"time": Decimal(ftime), "path": frame},
            "visual_observed": f"Visual observado {sid}.",
            "narrative_inference": f"Leitura {sid}.",
            "transcript_segments": [],  # preenchido em write()
            "uncertainties": f"Incerteza {sid}.",
            "approved": False,
            "_seg_idx": seg_idx,
        }

    def write(self) -> None:
        scenes = []
        for scene in self.scenes:
            data = {k: v for k, v in scene.items() if k != "_seg_idx"}
            data["transcript_segments"] = [
                {**self.segments[i], "review_status": "automatic_unreviewed"} for i in scene["_seg_idx"]
            ]
            scenes.append(data)
        _write_json(
            self.root / "storyboard.json",
            {
                "source_url": "https://exemplo.invalid/video/123",
                "media": self.media,
                "method": "pacote sintético de teste",
                "original_anchor_images_recovered": False,
                "scene_count_is_original_shot_count": False,
                "scenes": scenes,
            },
        )
        _write_json(
            self.root / "transcricao_whisper.json",
            {"segments": self.segments, "language": "en", "source": "whisper", "full_text": ""},
        )
        _write_json(self.root / "frames.json", self.frames)
        _write_json(self.root / "media.json", self.media)


@pytest.fixture
def mini_package(tmp_path: Path) -> MiniPackage:
    return MiniPackage(tmp_path / "pacotes" / "mini")


@pytest.fixture
def pilot_copy(tmp_path: Path) -> Path:
    """Cópia descartável do piloto real, para testes que precisam alterar arquivos."""
    target = tmp_path / "piloto-copia"
    shutil.copytree(PILOT, target)
    return target
