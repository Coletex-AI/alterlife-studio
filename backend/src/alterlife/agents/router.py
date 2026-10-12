"""Uma cadeia finita por chamada; somente cota permite trocar de modelo."""
from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..domain.errors import InvalidOperation
from ..storage.database import Database, dumps, utc_now
from .omp import ModeloFalhou, ModeloOmp

GEMINI = "google-antigravity/gemini-3.8-flash"
CODEX = "openai-codex/gpt-6.1-sol"
CLAUDE = "anthropic/claude-opus-5-5"
SHARED_CLAUDE = "google-antigravity/claude-sonnet-4-6"
SHARED_OPUS = "google-antigravity/claude-opus-4-6-thinking"
SHARED_GPT = "google-antigravity/gpt-oss-120b"
# Ambos shared comprovaram resposta JSON no pool (R01); GPT-OSS não recebe imagens.
MODELS = {
    GEMINI: {"label": "Gemini 3.8 Flash · Google", "family": "gemini", "images": True},
    CODEX: {"label": "Codex GPT 6.1 · Codex", "family": "codex", "images": True},
    CLAUDE: {"label": "Claude Opus 5.5 · Claude", "family": "claude", "images": True},
    SHARED_CLAUDE: {"label": "Claude Sonnet 4.6 · Google shared", "family": "claude", "images": True},
    SHARED_OPUS: {"label": "Claude Opus 4.6 thinking · Google (reserva; cota semanal pequena)", "family": "claude", "images": True,
                  "reserve_only": True, "tasks": ["episode_script", "video_review"]},
    SHARED_GPT: {"label": "GPT-OSS 120B · Google shared (texto)", "family": "codex", "images": False},
}
TASKS = {
    "influencer_profile": "Campos da ficha",
    "influencer_appearance": "Aparência pela imagem",
    "entity_from_image": "Cadastro pela imagem",
    "episode_script": "Roteiro do episódio",
    "video_review": "Parecer de vídeo",
    "voice_conversation": "Conversa por voz",
    "laboratory_analysis": "Análise de link do Laboratório",
}
VISUAL_TASKS = {"influencer_profile", "influencer_appearance", "entity_from_image", "video_review", "laboratory_analysis"}
DEFAULTS = {
    task: ([GEMINI, CODEX, SHARED_OPUS, CLAUDE, SHARED_CLAUDE, SHARED_GPT] if task == "episode_script"
           else [GEMINI, CODEX] + ([SHARED_OPUS] if task == "video_review" else [])
           + [CLAUDE, SHARED_CLAUDE] + ([] if task in VISUAL_TASKS else [SHARED_GPT]))
    for task in TASKS
}
# L20: análise pelo Codex na assinatura existente; não abre canal de API pago nem muda de modelo sozinho.
DEFAULTS["laboratory_analysis"] = [CODEX]
PAUSE_SECONDS = 20


class RouteSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chain: list[str] = Field(min_length=1, max_length=len(MODELS))

    @model_validator(mode="after")
    def valid_chain(self):
        if len(set(self.chain)) != len(self.chain) or any(m not in MODELS for m in self.chain):
            raise ValueError("Cadeia exige modelos conhecidos, sem repetição.")
        return self


def chain_for(db: Database, task: str) -> list[str]:
    if task not in TASKS:
        raise InvalidOperation("Tipo de tarefa desconhecido.", code="agent_task_unknown")
    with db.read() as conn:
        row = conn.execute("SELECT chain_json FROM agent_routes WHERE task = ?", (task,)).fetchone()
    return json.loads(row[0]) if row else list(DEFAULTS[task])


def save_route(db: Database, task: str, data: RouteSave) -> dict:
    chain_for(db, task)
    if SHARED_OPUS in data.chain and (data.chain[0] == SHARED_OPUS or task not in MODELS[SHARED_OPUS]["tasks"]):
        raise InvalidOperation("Opus compartilhado é somente reserva de análise, nunca padrão.", code="agent_analysis_reserve_only")
    if task in VISUAL_TASKS and any(not MODELS[m]["images"] for m in data.chain):
        raise InvalidOperation("Esta tarefa exige modelos que recebem imagens.", code="agent_images_required")
    with db.transaction() as conn:
        conn.execute("INSERT INTO agent_routes VALUES (?, ?, ?) ON CONFLICT(task) DO UPDATE SET "
                     "chain_json=excluded.chain_json, updated_at=excluded.updated_at",
                     (task, dumps(data.chain), utc_now()))
    return {"task": task, "label": TASKS[task], "chain": data.chain}


def configuration(db: Database) -> dict:
    return {"tasks": [{"task": t, "label": label, "chain": chain_for(db, t), "images": t in VISUAL_TASKS}
                      for t, label in TASKS.items()],
            "models": [{"id": key, **value} for key, value in MODELS.items()],
            "pause_seconds": PAUSE_SECONDS}


def recent(db: Database) -> list[dict]:
    with db.read() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM agent_attempts ORDER BY id DESC LIMIT 30")]


class RoutedModel:
    def __init__(self, db: Database, task: str, *, actor: str, request_id: str | None = None,
                 effort: str = "medium", factory: Callable = ModeloOmp, sleep: Callable = time.sleep):
        self.db, self.task, self.actor, self.request_id = db, task, actor, request_id
        self.effort, self.factory, self.sleep = effort, factory, sleep
        self.nome = "roteador"
        self.used_models: list[str] = []
        self.exhausted_models: set[str] = set()

    def responder(self, sistema: str, contexto: str, imagem: tuple[bytes, str] | None) -> str:
        return self.responder_imagens(sistema, contexto, [imagem] if imagem else [])

    def responder_imagens(self, sistema: str, contexto: str, imagens: list[tuple[bytes, str]]) -> str:
        chain = chain_for(self.db, self.task)
        chain = [m for m in dict.fromkeys(chain) if m not in self.exhausted_models]
        if imagens:
            chain = [m for m in chain if MODELS[m]["images"]]
        if not chain:
            if self.exhausted_models:
                raise ModeloFalhou("Reservas com cota esgotada neste pedido.", quota=True)
            raise ModeloFalhou("Não há modelo compatível com as imagens.")
        run_id = str(uuid.uuid4())
        for index, model in enumerate(chain):
            self.nome = model
            with self.db.transaction() as conn:
                attempt_id = conn.execute(
                    "INSERT INTO agent_attempts(run_id,task,request_id,actor,model,outcome,created_at) "
                    "VALUES (?,?,?,?,?,'started',?) RETURNING id",
                    (run_id, self.task, self.request_id, self.actor, model, utc_now())).fetchone()[0]
            next_model = None
            try:
                result = self.factory(model, self.effort).responder_imagens(sistema, contexto, imagens)
            except Exception as exc:
                quota = isinstance(exc, ModeloFalhou) and exc.quota
                if quota:
                    self.exhausted_models.add(model)
                outcome = "quota" if quota else "error"
                if quota and index + 1 < len(chain):
                    next_model = chain[index + 1]
                with self.db.transaction() as conn:
                    conn.execute("UPDATE agent_attempts SET outcome=?,next_model=?,finished_at=? WHERE id=?",
                                 (outcome, next_model, utc_now(), attempt_id))
                if not next_model:
                    raise
                self.sleep(PAUSE_SECONDS)
            else:
                with self.db.transaction() as conn:
                    conn.execute("UPDATE agent_attempts SET outcome='success',finished_at=? WHERE id=?",
                                 (utc_now(), attempt_id))
                self.used_models.append(model)
                return result
        raise ModeloFalhou("Cadeia esgotada.", quota=True)

    def for_task(self, task: str, request_id: str):
        return RoutedModel(self.db, task, actor=self.actor, request_id=request_id,
                           effort=self.effort, factory=self.factory, sleep=self.sleep)

