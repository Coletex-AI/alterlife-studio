"""Apoio dos testes do módulo Influencer (F2-26): projeto com um personagem humano de exemplo (dados fictícios),
imagens aprovadas na Biblioteca, ficha aprovada e movimentos sintéticos (FFmpeg lavfi). Nada vem do banco real."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from alterlife.domain.influencer import ProfileDecision, ProfileSave
from alterlife.domain.library import EntityCreate, EntityKind, ReferenceAttach
from alterlife.domain.models import Decision, ProjectCreate, SubjectType
from alterlife.influencer import profiles
from alterlife.library.service import (
    attach_reference,
    create_entity,
    record_library_decision,
    upload_reference_image,
)
from alterlife.projects.service import create_project
from test_biblioteca import png

ACTOR = "Revisor de teste"
FFMPEG = shutil.which("ffmpeg")

# Exemplo fictício (não é a persona em definição na frente I03).
FIELDS = {
    "handle": "@bigode.do.teste",
    "adult_age": "uns 40 anos",
    "persona": "Professor de academia exagerado que trata tudo como treino olímpico.",
    "niche": "humor de academia",
    "catchphrases": ["Mais uma série!", "O bigode não cansa.", "Isso é aquecimento."],
    "signature_dance": "Agacha, gira o bigode com dois dedos e aponta para a câmera.",
    "recurring_bit": "Carrega objetos absurdos como se fossem halteres.",
    "limits": "Nada de dieta perigosa nem promessa de resultado.",
    "face": "Rosto largo, sobrancelhas grossas, sorriso de dentes à mostra.",
    "hair": "Cabelo preto penteado para trás, com brilho.",
    "beard": "Bigode preto gigante, pontas enroladas até as orelhas.",
    "skin": "Pele morena clara, levemente bronzeada.",
    "body": "Ombros largos, braços grossos, altura mediana.",
    "signature_trait": "Bigode gigante com pontas em espiral.",
}


def character(db, store, name: str = "Zeca Bigode", *, project_id: str | None = None) -> tuple[str, str]:  # noqa: ANN001
    if project_id is None:
        project_id = create_project(db, ProjectCreate(name="Influencer — teste"), ACTOR).id
    entity = create_entity(
        db, store, project_id,
        EntityCreate(kind=EntityKind.CHARACTER, name=name, identity_spec="Homem adulto de bigode gigante."),
        ACTOR,
    )  # fmt: skip
    return project_id, entity.id


def approve_entity(db, store, entity_id: str) -> None:  # noqa: ANN001
    with db.read() as conn:
        revision = conn.execute(
            "SELECT revision FROM library_entities WHERE id = ?", (entity_id,)
        ).fetchone()[0]
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, entity_id, revision, Decision.APPROVED, ACTOR
    )


def reference(db, store, project_id: str, entity_id: str, caption: str, color: tuple[int, int, int],
              approve: bool = True, variant_id: str | None = None) -> str:  # fmt: skip  # noqa: ANN001
    asset = upload_reference_image(db, store, project_id, png(9, 16, color), f"{caption}.png", ACTOR).asset
    ref = attach_reference(
        db,
        store,
        entity_id,
        ReferenceAttach(asset_id=asset.id, caption=caption, variant_id=variant_id),
        ACTOR,
    )
    if approve:
        record_library_decision(
            db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, ACTOR
        )
    return ref.id


def save(db, store, entity_id: str, look: dict, fields: dict | None = None, read=None):  # noqa: ANN001
    view = profiles.profile_view(db, store, entity_id)
    options = read or view.options
    sources_read = [
        {"kind": "identidade", "ref_id": entity_id, "revision": options.entity_revision,
         "state": options.entity_state, "decision_id": options.entity_decision_id},
        *[{"kind": "aparencia", "ref_id": v.id, "revision": v.revision, "state": v.state, "decision_id": v.decision_id}
          for v in options.variants],
        *[{"kind": "imagem", "ref_id": r.id, "revision": r.revision, "state": r.state, "decision_id": r.decision_id}
          for r in options.references],
    ]  # fmt: skip
    data = ProfileSave.model_validate({
        "expected_revision": view.current.revision if view.current else 0,
        "fields": fields if fields is not None else FIELDS, "look": look, "sources_read": sources_read,
    })  # fmt: skip
    return profiles.save_profile(db, store, entity_id, data, ACTOR, "human")


def decide(db, store, entity_id: str, revision: int, decision: str = "approved"):  # noqa: ANN001
    return profiles.decide_profile(
        db, store, entity_id, ProfileDecision(expected_revision=revision, decision=decision), ACTOR, "human"
    )


def approved_influencer(db, store, *, project_id: str | None = None) -> tuple[str, str, dict]:  # noqa: ANN001
    """Projeto, personagem e as imagens (mestra, perfil, corpo), tudo aprovado, com a ficha aprovada (rev. 1)."""
    project_id, entity_id = character(db, store, project_id=project_id)
    approve_entity(db, store, entity_id)
    refs = {
        "mestra": reference(db, store, project_id, entity_id, "frente", (200, 40, 40)),
        "perfil": reference(db, store, project_id, entity_id, "perfil", (40, 200, 40)),
        "corpo": reference(db, store, project_id, entity_id, "corpo inteiro", (40, 40, 200)),
    }
    look = {
        "master_reference_id": refs["mestra"],
        "views": [{"reference_id": refs["perfil"], "view": "perfil"},
                  {"reference_id": refs["corpo"], "view": "corpo_inteiro"}],
    }  # fmt: skip
    save(db, store, entity_id, look)
    decide(db, store, entity_id, 1)
    return project_id, entity_id, refs


def make_clip(path: Path, seconds: float, size: str = "144x256", audio: bool = True, pattern: str = "testsrc2") -> Path:
    """Vídeo sintético (grade de teste, ou ``pattern="color"`` liso e preto) com tom de áudio opcional. A grade engana o
    detector de rosto Haar em alguns quadros (T60); o liso nunca tem rosto."""
    assert FFMPEG is not None
    path.parent.mkdir(parents=True, exist_ok=True)
    args = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
            f"{pattern}=size={size}:rate=25:duration={seconds}"]  # fmt: skip
    if audio:
        args += [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:sample_rate=16000:duration={seconds}",
            "-c:a",
            "aac",
        ]
    args += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-shortest", str(path)]
    subprocess.run(args, check=True, timeout=120)
    return path


def audio_streams(path: Path) -> int:
    ffprobe = shutil.which("ffprobe")
    assert ffprobe is not None
    out = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
         str(path)],
        capture_output=True, text=True, check=True, timeout=60,
    )  # fmt: skip
    return len([line for line in out.stdout.splitlines() if line.strip()])
