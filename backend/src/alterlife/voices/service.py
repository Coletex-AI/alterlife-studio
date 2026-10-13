"""Biblioteca de vozes (V05): cadastro, testes gravados, voz do personagem e propostas do agente.

Vozes valem para todos os projetos. Arquivos em ``<dados>/vozes``: ``referencias/<sha256>.wav`` (clonagem pelo
Chatterbox; cópia, a origem nunca é alterada), ``amostras/`` (prévias do ElevenLabs) e ``falas/<id>`` (testes e falas
geradas). Cada fala gerada guarda motor, parâmetros e SHA-256. Ligar voz a personagem é da pessoa; o agente propõe.
"""

from __future__ import annotations

import hashlib
import io
import json
import secrets
import sqlite3
import time
import unicodedata
import wave
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..config import Settings
from ..domain.errors import InvalidOperation, NotFound
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from . import engines

Engine = Literal["chatterbox-local", "elevenlabs", "edge"]
ENGINE_LABELS = {"chatterbox-local": "Chatterbox local", "elevenlabs": "ElevenLabs", "edge": "Edge (Microsoft)"}
MAX_REFERENCE_BYTES = 20 * 1024 * 1024
MIN_REFERENCE_S, MAX_REFERENCE_S = 2.0, 60.0
MAX_TEXT = 1000
ELTON_AUTHORIZATION = "uso autorizado por Coletex em 11/10/2026"
# Teto mensal de caracteres do ElevenLabs quando a pessoa ainda não mudou (autorizado por Coletex em 11/10/2026).
DEFAULT_ELEVENLABS_CAP = 2000
FREE_PLAN_LICENSE = "Plano grátis do ElevenLabs: uso comercial exige plano pago e atribuição."
DEFAULT_ELTON_DIR = Path.home() / "Downloads" / "ELTON-VOICE-WINDOWS" / "ELTON-VOICE" / "vozes"
EDGE_NATURAL = (
    ("Francisca", "pt-BR-FranciscaNeural", "feminina", "adulta"),
    ("Antonio", "pt-BR-AntonioNeural", "masculina", "adulto"),
    ("Thalita", "pt-BR-ThalitaMultilingualNeural", "feminina", "jovem adulta"),
)

# Controles que cada motor aceita (a página monta os ajustes a partir daqui).
CONTROLS: dict[str, list[dict]] = {
    "chatterbox-local": [
        {"key": "exaggeration", "label": "Intensidade da emoção", "min": 0.25, "max": 2.0, "step": 0.05,
         "default": 0.5},
        {"key": "cfg_weight", "label": "Aderência ao ritmo da referência", "min": 0.0, "max": 1.0, "step": 0.05,
         "default": 0.5},
    ],
    "edge": [
        {"key": "rate", "label": "Velocidade (%)", "min": -50, "max": 50, "step": 5, "default": 0},
        {"key": "pitch", "label": "Tom (Hz)", "min": -20, "max": 20, "step": 1, "default": 0},
    ],
    "elevenlabs": [
        {"key": "stability", "label": "Estabilidade (menos = mais emoção)", "min": 0.0, "max": 1.0, "step": 0.05,
         "default": 0.5},
        {"key": "style", "label": "Estilo/intensidade", "min": 0.0, "max": 1.0, "step": 0.05, "default": 0.0},
        {"key": "similarity_boost", "label": "Fidelidade à voz", "min": 0.0, "max": 1.0, "step": 0.05,
         "default": 0.75},
    ],
}


# ------------------------------------------------------------------ modelos


class VoiceMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    gender: str = Field(default="", max_length=40)
    apparent_age: str = Field(default="", max_length=40)
    tone: str = Field(default="", max_length=120)
    language: str = Field(default="pt-BR", min_length=2, max_length=16)
    tags: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("name", "gender", "apparent_age", "tone", "language")
    @classmethod
    def _clean(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("tags")
    @classmethod
    def _tags(cls, value: list[str]) -> list[str]:
        out: list[str] = []
        for tag in value:
            tag = " ".join(tag.split())[:30]
            if tag and tag not in out:
                out.append(tag)
        return out


class VoicePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=80)
    gender: str | None = Field(default=None, max_length=40)
    apparent_age: str | None = Field(default=None, max_length=40)
    tone: str | None = Field(default=None, max_length=120)
    language: str | None = Field(default=None, min_length=2, max_length=16)
    tags: list[str] | None = Field(default=None, max_length=12)
    origin: str | None = Field(default=None, min_length=1, max_length=300)
    license: str | None = Field(default=None, min_length=1, max_length=300)


class TakeParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exaggeration: float | None = Field(default=None, ge=0.25, le=2.0)
    cfg_weight: float | None = Field(default=None, ge=0.0, le=1.0)
    seed: int | None = Field(default=None, ge=0, le=2**31 - 1)
    rate: int | None = Field(default=None, ge=-50, le=50)
    pitch: int | None = Field(default=None, ge=-20, le=20)
    stability: float | None = Field(default=None, ge=0.0, le=1.0)
    style: float | None = Field(default=None, ge=0.0, le=1.0)
    similarity_boost: float | None = Field(default=None, ge=0.0, le=1.0)


class TakeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    params: TakeParams = Field(default_factory=TakeParams)


class VoiceView(BaseModel):
    id: str
    name: str
    engine: Engine
    engine_label: str
    gender: str
    apparent_age: str
    tone: str
    language: str
    tags: list[str]
    origin: str
    license: str
    engine_ref: str
    reference_sha256: str | None
    has_sample: bool
    takes: int
    characters: int
    created_by: str
    created_at: str


class TakeView(BaseModel):
    id: str
    voice_id: str
    voice_name: str
    engine: Engine
    text: str
    characters: int
    params: dict
    mime: str
    sha256: str
    bytes: int
    duration_s: float | None
    elapsed_ms: int
    project_id: str | None
    entity_id: str | None
    line_ref: str | None
    created_by: str
    created_at: str


# ------------------------------------------------------------------ leitura


def _voice_view(conn: sqlite3.Connection, row: sqlite3.Row) -> VoiceView:
    takes = conn.execute("SELECT COUNT(*) FROM voice_takes WHERE voice_id = ?", (row["id"],)).fetchone()[0]
    characters = conn.execute(
        "SELECT COUNT(*) FROM character_voices WHERE voice_id = ?", (row["id"],)
    ).fetchone()[0]
    return VoiceView(
        id=row["id"], name=row["name"], engine=row["engine"], engine_label=ENGINE_LABELS[row["engine"]],
        gender=row["gender"], apparent_age=row["apparent_age"], tone=row["tone"], language=row["language"],
        tags=json.loads(row["tags_json"]), origin=row["origin"], license=row["license"], engine_ref=row["engine_ref"],
        reference_sha256=row["reference_sha256"], has_sample=bool(row["sample_path"]), takes=takes,
        characters=characters, created_by=row["created_by"], created_at=row["created_at"],
    )  # fmt: skip


def _voice_row(conn: sqlite3.Connection, voice_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM voices WHERE id = ?", (voice_id,)).fetchone()
    if row is None:
        raise NotFound("Voz não encontrada.", code="voice_not_found")
    return row


def list_voices(db: Database) -> list[VoiceView]:
    with db.read() as conn:
        rows = conn.execute(
            # T67: voz arquivada pela pessoa sai da biblioteca e da escolha; abrir pelo id continua.
            "SELECT * FROM voices v WHERE NOT EXISTS (SELECT 1 FROM archived_items a WHERE a.kind = 'voz' "
            "AND a.item_id = v.id AND a.state = 'archived') ORDER BY name COLLATE NOCASE, created_at"
        ).fetchall()
        return [_voice_view(conn, r) for r in rows]


def get_voice(db: Database, voice_id: str) -> VoiceView:
    with db.read() as conn:
        return _voice_view(conn, _voice_row(conn, voice_id))


def _wav_duration(data: bytes) -> float | None:
    try:
        with wave.open(io.BytesIO(data)) as handle:
            return handle.getnframes() / float(handle.getframerate())
    except (wave.Error, EOFError, ZeroDivisionError):
        return None


def _take_view(row: sqlite3.Row, voice_name: str, settings: Settings) -> TakeView:
    duration = None
    if row["mime"] == "audio/wav":
        try:
            duration = _wav_duration((settings.voices_dir / row["relative_path"]).read_bytes())
        except OSError:
            duration = None
    return TakeView(
        id=row["id"], voice_id=row["voice_id"], voice_name=voice_name, engine=row["engine"], text=row["text"],
        characters=row["characters"], params=json.loads(row["params_json"]), mime=row["mime"], sha256=row["sha256"],
        bytes=row["bytes"], duration_s=round(duration, 3) if duration is not None else None,
        elapsed_ms=row["elapsed_ms"], project_id=row["project_id"], entity_id=row["entity_id"],
        line_ref=row["line_ref"], created_by=row["created_by"], created_at=row["created_at"],
    )  # fmt: skip


def list_takes(db: Database, settings: Settings, voice_id: str, limit: int = 20) -> list[TakeView]:
    with db.read() as conn:
        voice = _voice_row(conn, voice_id)
        rows = conn.execute(
            "SELECT * FROM voice_takes WHERE voice_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (voice_id, limit),
        ).fetchall()
        return [_take_view(r, voice["name"], settings) for r in rows]


def take_file(db: Database, settings: Settings, take_id: str) -> tuple[Path, str]:
    with db.read() as conn:
        row = conn.execute("SELECT relative_path, mime FROM voice_takes WHERE id = ?", (take_id,)).fetchone()
    if row is None:
        raise NotFound("Fala gerada não encontrada.", code="voice_take_not_found")
    return settings.voices_dir / row["relative_path"], row["mime"]


def sample_file(db: Database, settings: Settings, voice_id: str) -> tuple[Path, str]:
    with db.read() as conn:
        row = _voice_row(conn, voice_id)
    if not row["sample_path"]:
        raise NotFound("Esta voz ainda não tem amostra: gere um teste.", code="voice_sample_missing")
    path = settings.voices_dir / row["sample_path"]
    mime = {".wav": "audio/wav", ".mp3": "audio/mpeg"}.get(path.suffix.lower(), "application/octet-stream")
    return path, mime


# ------------------------------------------------------------------ cadastro


def _insert_voice(conn: sqlite3.Connection, meta: VoiceMeta, engine: str, origin: str, license_: str, actor: str,
                  *, engine_ref: str = "", reference: tuple[str, str, int] | None = None,
                  sample_path: str | None = None) -> str:
    voice_id = str(uuid4())
    now = utc_now()
    conn.execute(
        "INSERT INTO voices (id, name, engine, gender, apparent_age, tone, language, tags_json, origin, license, "
        "engine_ref, reference_path, reference_sha256, reference_bytes, sample_path, created_by, created_at, "
        "updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (voice_id, meta.name, engine, meta.gender, meta.apparent_age, meta.tone, meta.language,
         json.dumps(meta.tags, ensure_ascii=False), origin, license_, engine_ref,
         reference[0] if reference else None, reference[1] if reference else None,
         reference[2] if reference else None, sample_path, actor, now, now),
    )  # fmt: skip
    return voice_id


def _check_reference(data: bytes) -> float:
    if len(data) > MAX_REFERENCE_BYTES:
        raise InvalidOperation("O WAV de referência passa de 20 MB.", code="voice_reference_too_large")
    try:
        with wave.open(io.BytesIO(data)) as handle:
            frames, rate = handle.getnframes(), handle.getframerate()
    except (wave.Error, EOFError) as exc:
        raise InvalidOperation(
            "Envie um WAV (PCM) de referência; outros formatos não são aceitos.", code="voice_reference_not_wav"
        ) from exc
    seconds = frames / float(rate or 1)
    if not MIN_REFERENCE_S <= seconds <= MAX_REFERENCE_S:
        raise InvalidOperation(
            f"A referência tem {seconds:.1f} s; use de {MIN_REFERENCE_S:.0f} a {MAX_REFERENCE_S:.0f} s de fala limpa.",
            code="voice_reference_duration",
        )
    return seconds


def _store_reference(settings: Settings, data: bytes) -> tuple[str, str, int]:
    digest = hashlib.sha256(data).hexdigest()
    relative = f"referencias/{digest}.wav"
    target = settings.voices_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        temporary = target.with_suffix(".tmp")
        temporary.write_bytes(data)
        temporary.replace(target)
    return relative, digest, len(data)


def _existing_reference(conn: sqlite3.Connection, digest: str) -> sqlite3.Row | None:
    return conn.execute("SELECT id, name FROM voices WHERE reference_sha256 = ?", (digest,)).fetchone()


def add_reference_voice(db: Database, settings: Settings, data: bytes, meta: VoiceMeta, origin: str,
                        license_: str, actor: str) -> VoiceView:
    origin, license_ = " ".join(origin.split()), " ".join(license_.split())
    if not origin or not license_:
        raise InvalidOperation(
            "Informe a origem da voz e a licença/consentimento.", code="voice_provenance_required"
        )
    _check_reference(data)
    digest = hashlib.sha256(data).hexdigest()
    with db.read() as conn:
        same = _existing_reference(conn, digest)
    if same is not None:
        raise InvalidOperation(f"Esta referência já está na biblioteca como “{same['name']}”.",
                               code="voice_duplicate", voice_id=same["id"])
    reference = _store_reference(settings, data)
    with db.transaction() as conn:
        voice_id = _insert_voice(conn, meta, "chatterbox-local", origin[:300], license_[:300], actor,
                                 reference=reference, sample_path=reference[0])
        return _voice_view(conn, _voice_row(conn, voice_id))


def import_elton(db: Database, settings: Settings, actor: str) -> dict:
    """Copia os WAVs do ELTON-VOICE (a pasta original só é lida) e cadastra cada um como voz do Chatterbox."""
    folder = settings.elton_voices_dir or DEFAULT_ELTON_DIR
    if not folder.is_dir():
        raise NotFound(f"Pasta de vozes do ELTON-VOICE não encontrada: {folder}", code="elton_dir_missing")
    imported, skipped = [], []
    for wav in sorted(folder.glob("*.wav"), key=lambda p: p.name.casefold()):
        data = wav.read_bytes()
        name = wav.stem
        try:
            _check_reference(data)
        except InvalidOperation as exc:
            skipped.append({"name": name, "reason": exc.message})
            continue
        sidecar: dict = {}
        try:
            sidecar = json.loads(wav.with_suffix(".json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            sidecar = {}
        tags = [str(t) for t in sidecar.get("tags") or [] if str(t).strip()]
        if sidecar.get("favorita"):
            tags.append("favorita")
        meta = VoiceMeta(name=name, gender=str(sidecar.get("genero") or ""), tags=["ELTON", *tags])
        digest = hashlib.sha256(data).hexdigest()
        with db.read() as conn:
            same = _existing_reference(conn, digest)
        if same is not None:
            skipped.append({"name": name, "reason": f"já está na biblioteca como “{same['name']}”"})
            continue
        reference = _store_reference(settings, data)
        with db.transaction() as conn:
            voice_id = _insert_voice(
                conn, meta, "chatterbox-local", f"ELTON-VOICE, vozes/{wav.name} ({ELTON_AUTHORIZATION})",
                "Referência do ELTON-VOICE só para clonagem no Estúdio, por autorização de Coletex; motor Chatterbox (MIT)",
                actor, reference=reference, sample_path=reference[0],
            )
        imported.append({"id": voice_id, "name": name, "sha256": digest})
    return {"folder": str(folder), "imported": imported, "skipped": skipped}


def import_edge(db: Database, actor: str) -> dict:
    imported, skipped = [], []
    with db.transaction() as conn:
        for name, short, gender, age in EDGE_NATURAL:
            if conn.execute("SELECT 1 FROM voices WHERE engine = 'edge' AND engine_ref = ?", (short,)).fetchone():
                skipped.append({"name": name, "reason": "já está na biblioteca"})
                continue
            meta = VoiceMeta(name=f"{name} (Edge)", gender=gender, apparent_age=age, tone="natural",
                             tags=["agentes", "natural"])  # fmt: skip
            voice_id = _insert_voice(
                conn, meta, "edge", "Voz natural da Microsoft pelo Edge, a mesma família dos agentes (P37)",
                "Serviço online da Microsoft, sem chave; termos de uso comercial não verificados", actor,
                engine_ref=short,
            )
            imported.append({"id": voice_id, "name": meta.name})
    return {"imported": imported, "skipped": skipped}


def import_elevenlabs(db: Database, settings: Settings, voice_ids: list[str], actor: str) -> dict:
    available = {v["voice_id"]: v for v in engines.eleven_voices(settings)}
    tier = (engines.eleven_subscription(settings).get("tier") or "").lower()
    license_ = FREE_PLAN_LICENSE if tier == "free" else "Conforme o plano e os termos da conta ElevenLabs"
    imported, skipped = [], []
    for voice_id in voice_ids:
        info = available.get(voice_id)
        if info is None:
            skipped.append({"voice_id": voice_id, "reason": "não está na conta"})
            continue
        with db.read() as conn:
            if conn.execute("SELECT 1 FROM voices WHERE engine = 'elevenlabs' AND engine_ref = ?",
                            (voice_id,)).fetchone():  # fmt: skip
                skipped.append({"voice_id": voice_id, "reason": "já está na biblioteca"})
                continue
        sample = None
        preview = engines.eleven_preview(info["preview_url"]) if info["preview_url"] else None
        if preview:
            sample = f"amostras/elevenlabs-{hashlib.sha256(preview).hexdigest()}.mp3"
            path = settings.voices_dir / sample
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(preview)
        meta = VoiceMeta(name=info["name"][:80], gender=info["gender"][:40], apparent_age=info["age"][:40],
                         tone=info["description"][:120], language="pt-BR",
                         tags=[t for t in ("ElevenLabs", info["category"], info["accent"]) if t])  # fmt: skip
        with db.transaction() as conn:
            new_id = _insert_voice(
                conn, meta, "elevenlabs", f"Conta ElevenLabs de Coletex ({info['category'] or 'voz'})",
                license_, actor, engine_ref=voice_id, sample_path=sample,
            )
        imported.append({"id": new_id, "name": meta.name})
    return {"imported": imported, "skipped": skipped}


def update_voice(db: Database, voice_id: str, patch: VoicePatch) -> VoiceView:
    changes = patch.model_dump(exclude_none=True)
    with db.transaction() as conn:
        row = _voice_row(conn, voice_id)
        meta = VoiceMeta(
            name=changes.get("name", row["name"]), gender=changes.get("gender", row["gender"]),
            apparent_age=changes.get("apparent_age", row["apparent_age"]), tone=changes.get("tone", row["tone"]),
            language=changes.get("language", row["language"]),
            tags=changes.get("tags", json.loads(row["tags_json"])),
        )  # fmt: skip
        conn.execute(
            "UPDATE voices SET name = ?, gender = ?, apparent_age = ?, tone = ?, language = ?, tags_json = ?, "
            "origin = ?, license = ?, updated_at = ? WHERE id = ?",
            (meta.name, meta.gender, meta.apparent_age, meta.tone, meta.language,
             json.dumps(meta.tags, ensure_ascii=False), " ".join(changes.get("origin", row["origin"]).split()),
             " ".join(changes.get("license", row["license"]).split()), utc_now(), voice_id),
        )  # fmt: skip
        return _voice_view(conn, _voice_row(conn, voice_id))


# ------------------------------------------------------------------ geração


def get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM voice_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_monthly_cap(db: Database, cap: int) -> None:
    if cap < 0:
        raise InvalidOperation("O teto mensal não pode ser negativo.", code="voice_cap_invalid")
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO voice_settings (key, value) VALUES ('elevenlabs_monthly_cap', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (str(cap),),
        )


def month_usage(conn: sqlite3.Connection, now: datetime | None = None) -> int:
    start = (now or datetime.now(UTC)).strftime("%Y-%m-01")
    return conn.execute(
        "SELECT COALESCE(SUM(characters), 0) FROM voice_takes WHERE engine = 'elevenlabs' AND created_at >= ?",
        (start,),
    ).fetchone()[0]


def _language_code(language: str) -> str:
    return (language.split("-")[0] or "pt").lower()


def _resolve_params(engine: str, given: TakeParams) -> dict:
    values = given.model_dump(exclude_none=True)
    params = {c["key"]: values.get(c["key"], c["default"]) for c in CONTROLS[engine]}
    if engine == "chatterbox-local":
        params["seed"] = values.get("seed") or secrets.randbelow(2**31 - 1) + 1  # gravado: dá para refazer igual
    return params


def generate_take(db: Database, settings: Settings, voice_id: str, body: TakeRequest, actor: str, *,
                  project_id: str | None = None, entity_id: str | None = None,
                  line_ref: str | None = None) -> TakeView:
    text = " ".join(body.text.split())
    if not text:
        raise InvalidOperation("Digite a frase a gerar.", code="voice_text_empty")
    with db.read() as conn:
        voice = _voice_row(conn, voice_id)
        engine = voice["engine"]
        if engine == "elevenlabs":
            cap = int(get_setting(conn, "elevenlabs_monthly_cap", str(DEFAULT_ELEVENLABS_CAP)))
            used = month_usage(conn)
            if cap <= 0:
                raise InvalidOperation(
                    "Teto mensal do ElevenLabs em 0 (desligado). Defina o teto em Vozes › Motores para gerar.",
                    code="elevenlabs_cap_off",
                )
            if used + len(text) > cap:
                raise InvalidOperation(
                    f"Passaria do teto mensal do ElevenLabs ({used} + {len(text)} > {cap} caracteres).",
                    code="elevenlabs_cap_reached", used=used, cap=cap,
                )
    params = _resolve_params(engine, body.params)
    started = time.perf_counter()
    if engine == "chatterbox-local":
        reference = settings.voices_dir / voice["reference_path"]
        audio, mime, info = engines.local_generate(settings, "/chatterbox", {
            "texto": text, "referencia": str(reference), "idioma": _language_code(voice["language"]), **params,
        })  # fmt: skip
        params.update({"model": "Chatterbox Multilingual (chatterbox-tts 0.1.7)",
                       "reference_sha256": voice["reference_sha256"], "device": info.get("dispositivo")})
    elif engine == "edge":
        audio, mime, info = engines.local_generate(settings, "/edge", {
            "texto": text, "voz": voice["engine_ref"], "rate": f"{params['rate']:+d}%",
            "pitch": f"{params['pitch']:+d}Hz",
        })  # fmt: skip
        params["voice"] = voice["engine_ref"]
    else:
        audio, mime = engines.eleven_generate(settings, voice["engine_ref"], text, params)
        params.update({"model": engines.ELEVEN_MODEL, "voice_id": voice["engine_ref"]})
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    mime = mime.split(";")[0].strip().lower()
    take_id = str(uuid4())
    relative = f"falas/{take_id}{'.wav' if mime == 'audio/wav' else '.mp3'}"
    target = settings.voices_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(audio)
    digest = hashlib.sha256(audio).hexdigest()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO voice_takes (id, voice_id, engine, text, characters, params_json, relative_path, mime, "
            "sha256, bytes, elapsed_ms, project_id, entity_id, line_ref, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (take_id, voice_id, engine, text, len(text), json.dumps(params, ensure_ascii=False), relative, mime,
             digest, len(audio), elapsed_ms, project_id, entity_id, line_ref, actor, utc_now()),
        )  # fmt: skip
        if not voice["sample_path"]:
            conn.execute("UPDATE voices SET sample_path = ? WHERE id = ?", (relative, voice_id))
        row = conn.execute("SELECT * FROM voice_takes WHERE id = ?", (take_id,)).fetchone()
        return _take_view(row, voice["name"], settings)


def engines_view(db: Database, settings: Settings) -> dict:
    with db.read() as conn:
        cap = int(get_setting(conn, "elevenlabs_monthly_cap", str(DEFAULT_ELEVENLABS_CAP)))
        used = month_usage(conn)
    source = engines.key_source(settings)
    account, account_error = None, None
    if source:
        try:
            account = engines.eleven_subscription(settings)
        except Exception as exc:  # noqa: BLE001 - mostra o motivo sem a chave
            account_error = getattr(exc, "message", type(exc).__name__)
    return {
        "local": engines.local_status(settings),
        "elevenlabs": {"configured": source is not None, "key_source": source, "monthly_cap": cap,
                       "used_this_month": used, "account": account, "account_error": account_error},
        "controls": CONTROLS,
        "elton_dir": str(settings.elton_voices_dir or DEFAULT_ELTON_DIR),
    }


# ------------------------------------------------------------------ personagens


def _character(conn: sqlite3.Connection, entity_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT id, project_id, name, kind, revision FROM library_entities WHERE id = ? AND deleted = 0", (entity_id,)
    ).fetchone()
    if row is None:
        raise NotFound("Personagem não encontrado.", code="entity_not_found")
    if row["kind"] != "character":
        raise InvalidOperation("Só personagens têm voz.", code="voice_not_character")
    return row


def _link(conn: sqlite3.Connection, entity: sqlite3.Row, voice_id: str | None, actor: str, how: str) -> None:
    now = utc_now()
    if voice_id is None:
        conn.execute("DELETE FROM character_voices WHERE entity_id = ?", (entity["id"],))
        summary = f"{entity['name']}: voz retirada."
    else:
        voice = _voice_row(conn, voice_id)
        conn.execute(
            "INSERT INTO character_voices (entity_id, voice_id, decided_by, decided_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(entity_id) DO UPDATE SET voice_id = excluded.voice_id, decided_by = excluded.decided_by, "
            "decided_at = excluded.decided_at", (entity["id"], voice_id, actor, now),
        )
        summary = f"{entity['name']}: voz “{voice['name']}” ({ENGINE_LABELS[voice['engine']]}){how}."
    record_history(conn, entity["project_id"], "character_voice", summary, actor, subject_type="library_entity",
                   subject_id=entity["id"], subject_revision=entity["revision"], now=now)  # fmt: skip


def set_character_voice(db: Database, entity_id: str, voice_id: str | None, actor: str) -> dict:
    with db.transaction() as conn:
        entity = _character(conn, entity_id)
        _link(conn, entity, voice_id, actor, "")
        conn.execute(
            "UPDATE character_voice_proposals SET state = 'rejected', decided_by = ?, decided_at = ? "
            "WHERE entity_id = ? AND state = 'pending'", (actor, utc_now(), entity_id),
        )
    return character_voice(db, entity_id)


def propose_character_voice(db: Database, entity_id: str, voice_id: str, reason: str, actor: str) -> dict:
    reason = " ".join(reason.split())
    if not reason:
        raise InvalidOperation("Explique por que esta voz combina com o personagem.", code="voice_reason_required")
    with db.transaction() as conn:
        entity = _character(conn, entity_id)
        _voice_row(conn, voice_id)
        if conn.execute("SELECT 1 FROM character_voice_proposals WHERE entity_id = ? AND state = 'pending'",
                        (entity_id,)).fetchone():  # fmt: skip
            raise InvalidOperation("Já há uma proposta de voz esperando a pessoa para este personagem.",
                                   code="voice_proposal_pending")
        proposal_id = str(uuid4())
        conn.execute(
            "INSERT INTO character_voice_proposals (id, entity_id, voice_id, reason, state, proposed_by, created_at) "
            "VALUES (?, ?, ?, ?, 'pending', ?, ?)", (proposal_id, entity_id, voice_id, reason[:600], actor, utc_now()),
        )
        record_history(conn, entity["project_id"], "character_voice_proposed",
                       f"{entity['name']}: voz proposta (aguarda a pessoa).", actor, subject_type="library_entity",
                       subject_id=entity_id, subject_revision=entity["revision"])  # fmt: skip
    return {"id": proposal_id, "state": "pending", "entity_id": entity_id, "voice_id": voice_id}


def decide_proposal(db: Database, proposal_id: str, approve: bool, actor: str) -> dict:
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM character_voice_proposals WHERE id = ?", (proposal_id,)).fetchone()
        if row is None:
            raise NotFound("Proposta de voz não encontrada.", code="voice_proposal_not_found")
        if row["state"] != "pending":
            raise InvalidOperation("Esta proposta já foi decidida.", code="voice_proposal_decided")
        entity = _character(conn, row["entity_id"])
        conn.execute("UPDATE character_voice_proposals SET state = ?, decided_by = ?, decided_at = ? WHERE id = ?",
                     ("approved" if approve else "rejected", actor, utc_now(), proposal_id))  # fmt: skip
        if approve:
            _link(conn, entity, row["voice_id"], actor, f" — proposta de {row['proposed_by']} aceita")
    return character_voice(db, row["entity_id"])


def _voice_summary(conn: sqlite3.Connection, voice_id: str) -> dict:
    row = _voice_row(conn, voice_id)
    return {"id": row["id"], "name": row["name"], "engine": row["engine"], "engine_label": ENGINE_LABELS[row["engine"]]}


def _character_voice_in(conn: sqlite3.Connection, entity: sqlite3.Row) -> dict:
    link = conn.execute("SELECT * FROM character_voices WHERE entity_id = ?", (entity["id"],)).fetchone()
    proposal = conn.execute(
        "SELECT * FROM character_voice_proposals WHERE entity_id = ? AND state = 'pending'", (entity["id"],)
    ).fetchone()
    return {
        "entity_id": entity["id"], "name": entity["name"],
        "voice": _voice_summary(conn, link["voice_id"]) if link else None,
        "decided_by": link["decided_by"] if link else None,
        "proposal": {"id": proposal["id"], "voice": _voice_summary(conn, proposal["voice_id"]),
                     "reason": proposal["reason"], "proposed_by": proposal["proposed_by"]} if proposal else None,
    }  # fmt: skip


def character_voice(db: Database, entity_id: str) -> dict:
    with db.read() as conn:
        return _character_voice_in(conn, _character(conn, entity_id))


def project_character_voices(db: Database, project_id: str) -> list[dict]:
    with db.read() as conn:
        rows = conn.execute(
            "SELECT id, project_id, name, kind, revision FROM library_entities "
            "WHERE project_id = ? AND kind = 'character' AND deleted = 0 ORDER BY name COLLATE NOCASE", (project_id,),
        ).fetchall()
        return [_character_voice_in(conn, r) for r in rows]


# ------------------------------------------------------------------ falas do roteiro


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)).strip()


def project_lines(db: Database, project_id: str) -> dict:
    """Falas do roteiro autoral (a revisão aprovada mais nova; senão a mais nova) com a voz de cada personagem."""
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
            raise NotFound("Projeto não encontrado.", code="project_not_found")
        rows = conn.execute(
            "SELECT revision, status, scenes_json FROM authored_scripts WHERE project_id = ? ORDER BY revision DESC",
            (project_id,),
        ).fetchall()
        chosen = next((r for r in rows if r["status"] == "approved"), rows[0] if rows else None)
        voices = {c["entity_id"]: c for c in (_character_voice_in(conn, e) for e in conn.execute(
            "SELECT id, project_id, name, kind, revision FROM library_entities "
            "WHERE project_id = ? AND kind = 'character' AND deleted = 0", (project_id,)).fetchall())}  # fmt: skip
        lines = []
        if chosen is not None:
            for scene in json.loads(chosen["scenes_json"]):
                for line in scene.get("lines") or []:
                    speaker = line.get("speaker_entity_id")
                    info = voices.get(speaker) if speaker else None
                    lines.append({
                        "scene_key": scene.get("key"), "scene_title": scene.get("title"), "line_key": line.get("key"),
                        "speaker_entity_id": speaker, "speaker": info["name"] if info else line.get("speaker_label"),
                        "text": line.get("text"), "voice": info["voice"] if info else None,
                    })  # fmt: skip
        return {"project_id": project_id, "script_revision": chosen["revision"] if chosen else None,
                "script_status": chosen["status"] if chosen else None, "lines": lines}


def resolve_speaker(db: Database, project_id: str, entity_id: str | None, speaker: str | None) -> tuple[str, str]:
    """Personagem do projeto (por id ou pelo nome escrito na fala) → (entity_id, voice_id)."""
    with db.read() as conn:
        rows = conn.execute(
            "SELECT id, name FROM library_entities WHERE project_id = ? AND kind = 'character' AND deleted = 0",
            (project_id,),
        ).fetchall()
        if entity_id:
            match = [r for r in rows if r["id"] == entity_id]
        else:
            wanted = _fold(speaker or "")
            match = [r for r in rows if _fold(r["name"]) == wanted] or [
                r for r in rows if wanted and _fold(r["name"]).split(" ")[0] == wanted.split(" ")[0]
            ]
        if len(match) != 1:
            raise InvalidOperation(
                f"Não achei um único personagem “{speaker or entity_id}” na Biblioteca deste projeto.",
                code="voice_speaker_unknown",
            )
        link = conn.execute("SELECT voice_id FROM character_voices WHERE entity_id = ?", (match[0]["id"],)).fetchone()
        if link is None:
            raise InvalidOperation(
                f"{match[0]['name']} ainda não tem voz. Escolha a voz na Biblioteca.", code="voice_not_linked"
            )
        return match[0]["id"], link["voice_id"]
