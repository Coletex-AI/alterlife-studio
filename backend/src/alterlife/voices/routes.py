"""Rotas da biblioteca de vozes. Ler e propor voz de personagem: qualquer um. Cadastrar, gerar (inclui gasto do
ElevenLabs), ligar motores, mudar o teto e ligar voz a personagem: só a pessoa."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from ..domain.errors import InvalidOperation
from ..request_agent import current_agent
from . import engines
from . import service as voices

UPLOAD_PATH = "/api/voices/reference"


class CapBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    elevenlabs_monthly_cap: int = Field(ge=0, le=100_000_000)


class ElevenImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    voice_ids: list[str] = Field(min_length=1, max_length=50)


class CharacterVoiceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    voice_id: str | None


class ProposalBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    voice_id: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=600)


class DecisionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "rejected"]


class SpeakBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_id: str | None = Field(default=None, max_length=80)
    speaker: str | None = Field(default=None, max_length=80)
    text: str = Field(min_length=1, max_length=voices.MAX_TEXT)
    line_ref: str | None = Field(default=None, max_length=120)
    params: voices.TakeParams = Field(default_factory=voices.TakeParams)


def register_routes(app, settings, db):
    def human() -> str:
        if settings.reviewer_kind != "human" or current_agent():
            raise InvalidOperation("Só a pessoa faz isto na biblioteca de vozes; o agente pode propor a voz de um "
                                   "personagem.", code="voices_human_required")  # fmt: skip
        return settings.reviewer_name

    def audio(path, mime) -> FileResponse:
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "no-store"})

    @app.get("/api/voices", tags=["vozes"], operation_id="list_voices")
    def listing() -> list[voices.VoiceView]:
        return voices.list_voices(db)

    @app.get("/api/voices/engines", tags=["vozes"], operation_id="voice_engines")
    def engines_state() -> dict:
        return voices.engines_view(db, settings)

    @app.post("/api/voices/engines/local/start", tags=["vozes"], operation_id="start_voice_engine")
    def start_engine() -> dict:
        human()
        return engines.start_local(settings)

    @app.post("/api/voices/engines/local/stop", tags=["vozes"], operation_id="stop_voice_engine")
    def stop_engine() -> dict:
        human()
        return engines.stop_local(settings)

    @app.put("/api/voices/settings", tags=["vozes"], operation_id="set_voice_settings")
    def cap(body: CapBody) -> dict:
        human()
        voices.set_monthly_cap(db, body.elevenlabs_monthly_cap)
        return voices.engines_view(db, settings)["elevenlabs"]

    @app.post(UPLOAD_PATH, tags=["vozes"], operation_id="upload_voice_reference", status_code=201,
              openapi_extra={"requestBody": {"required": True, "content": {
                  "audio/wav": {"schema": {"type": "string", "format": "binary"}}}}})  # fmt: skip
    async def upload(request: Request, name: Annotated[str, Query(min_length=1, max_length=80)],
                     origin: Annotated[str, Query(min_length=1, max_length=300)],
                     license: Annotated[str, Query(min_length=1, max_length=300)],  # noqa: A002
                     gender: str = "", apparent_age: str = "", tone: str = "", language: str = "pt-BR",
                     tags: str = "") -> voices.VoiceView:
        actor = human()
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > voices.MAX_REFERENCE_BYTES:
                raise InvalidOperation("O WAV de referência passa de 20 MB.", code="voice_reference_too_large")
        meta = voices.VoiceMeta(name=name, gender=gender, apparent_age=apparent_age, tone=tone, language=language,
                                tags=[t for t in tags.split(",") if t.strip()])  # fmt: skip
        return await run_in_threadpool(voices.add_reference_voice, db, settings, bytes(body), meta, origin, license,
                                       actor)  # fmt: skip

    @app.post("/api/voices/import/elton", tags=["vozes"], operation_id="import_elton_voices")
    def import_elton() -> dict:
        return voices.import_elton(db, settings, human())

    @app.post("/api/voices/import/edge", tags=["vozes"], operation_id="import_edge_voices")
    def import_edge() -> dict:
        return voices.import_edge(db, human())

    @app.get("/api/voices/elevenlabs/account-voices", tags=["vozes"], operation_id="list_elevenlabs_voices")
    def eleven_voices() -> list[dict]:
        human()
        with db.read() as conn:
            known = {r[0] for r in conn.execute("SELECT engine_ref FROM voices WHERE engine = 'elevenlabs'")}
        return [{**v, "imported": v["voice_id"] in known} for v in engines.eleven_voices(settings)]

    @app.post("/api/voices/import/elevenlabs", tags=["vozes"], operation_id="import_elevenlabs_voices")
    def import_eleven(body: ElevenImport) -> dict:
        return voices.import_elevenlabs(db, settings, body.voice_ids, human())

    @app.patch("/api/voices/{voice_id}", tags=["vozes"], operation_id="update_voice")
    def patch(voice_id: str, body: voices.VoicePatch) -> voices.VoiceView:
        human()
        return voices.update_voice(db, voice_id, body)

    @app.get("/api/voices/{voice_id}/sample", tags=["vozes"], operation_id="voice_sample")
    def sample(voice_id: str):
        return audio(*voices.sample_file(db, settings, voice_id))

    @app.get("/api/voices/{voice_id}/takes", tags=["vozes"], operation_id="list_voice_takes")
    def takes(voice_id: str) -> list[voices.TakeView]:
        return voices.list_takes(db, settings, voice_id)

    @app.post("/api/voices/{voice_id}/takes", tags=["vozes"], operation_id="generate_voice_take", status_code=201)
    def generate(voice_id: str, body: voices.TakeRequest) -> voices.TakeView:
        return voices.generate_take(db, settings, voice_id, body, human())

    @app.get("/api/voices/takes/{take_id}/audio", tags=["vozes"], operation_id="voice_take_audio")
    def take_audio(take_id: str):
        return audio(*voices.take_file(db, settings, take_id))

    @app.get("/api/projects/{project_id}/character-voices", tags=["vozes"], operation_id="project_character_voices")
    def character_voices(project_id: str) -> list[dict]:
        return voices.project_character_voices(db, project_id)

    @app.put("/api/library/entities/{entity_id}/voice", tags=["vozes"], operation_id="set_character_voice")
    def link(entity_id: str, body: CharacterVoiceBody) -> dict:
        return voices.set_character_voice(db, entity_id, body.voice_id, human())

    @app.post("/api/library/entities/{entity_id}/voice-proposals", tags=["vozes"], status_code=201,
              operation_id="propose_character_voice")  # fmt: skip
    def propose(entity_id: str, body: ProposalBody) -> dict:
        return voices.propose_character_voice(db, entity_id, body.voice_id, body.reason,
                                              current_agent() or settings.reviewer_name)  # fmt: skip

    @app.post("/api/voices/proposals/{proposal_id}/decision", tags=["vozes"], operation_id="decide_voice_proposal")
    def decide(proposal_id: str, body: DecisionBody) -> dict:
        return voices.decide_proposal(db, proposal_id, body.decision == "approved", human())

    @app.get("/api/projects/{project_id}/voice-lines", tags=["vozes"], operation_id="project_voice_lines")
    def lines(project_id: str) -> dict:
        return voices.project_lines(db, project_id)

    @app.post("/api/projects/{project_id}/voice-lines/speak", tags=["vozes"], status_code=201,
              operation_id="speak_voice_line")  # fmt: skip
    def speak(project_id: str, body: SpeakBody) -> voices.TakeView:
        actor = human()
        entity_id, voice_id = voices.resolve_speaker(db, project_id, body.entity_id, body.speaker)
        return voices.generate_take(db, settings, voice_id, voices.TakeRequest(text=body.text, params=body.params),
                                    actor, project_id=project_id, entity_id=entity_id, line_ref=body.line_ref)
