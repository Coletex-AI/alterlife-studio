"""Esteira do episódio: checkpoints e decisões no histórico imutável do projeto, sem migração."""
from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import InvalidOperation, RevisionConflict
from ..domain.prompts import PromptFieldsPatch
from ..production import identity
from ..projects.service import get_workspace
from ..prompts import service as prompts
from ..storage.database import Database
from ..storage.history import record_history
from ..storage.media import MediaStore

STAGES = ("preparo", "roteiro", "objetos", "quadros", "identidade", "videos", "revisao", "final", "edicao")
GATES = {"quadros": "Aprovação dos quadros A", "videos": "Aprovação dos vídeos", "postar": "Pronto para postar"}
EVENT = "episode_checkpoint"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EpisodeConfig(Strict):
    expected_revision: int = Field(ge=0)
    ceiling: int = Field(ge=0)
    flow_project: str = Field(min_length=1, max_length=80)
    model: str = "video-omni"
    allow_copy: bool = False
    required_lines: list[str] = Field(default_factory=list, max_length=100)


class Checkpoint(Strict):
    expected_revision: int = Field(ge=0)
    stage: Literal["preparo", "roteiro", "objetos", "quadros", "identidade", "videos", "revisao", "final", "edicao"]
    completed: list[str] = Field(default_factory=list)
    waiting: dict | None = None
    scenes: dict[str, Any] = Field(default_factory=dict)
    effects: dict[str, Any] = Field(default_factory=dict)


class EpisodeDecision(Strict):
    expected_revision: int = Field(ge=0)
    gate: Literal["quadros", "videos", "postar"]
    note: str = Field(min_length=1, max_length=1000)
    acknowledged_junctions: list[str] = Field(default_factory=list, max_length=500)


class EpisodeRedo(Strict):
    expected_revision: int = Field(ge=0)
    scene: str = Field(pattern=r"^[Cc][0-9]{2,3}$")
    reason: str = Field(min_length=1, max_length=1000)
    prompt_patch: str = Field(min_length=1, max_length=12000)


def _load(conn, project_id: str) -> dict:
    row = conn.execute("SELECT details_json FROM history WHERE project_id = ? AND event_kind = ? ORDER BY id DESC LIMIT 1", (project_id, EVENT)).fetchone()
    return json.loads(row[0])["state"] if row else {
        "project_id": project_id, "revision": 0, "stage": "roteiro", "completed": [],
        "waiting": None, "config": None, "scenes": {}, "effects": {}, "decisions": {}, "redos": [],
    }


def current_waiting(db: Database, store: MediaStore, state: dict) -> dict | None:
    """A espera vigente: a do checkpoint ou, depois do “pronto para postar”, a edição que mudou desde a decisão."""
    if state["decisions"].get("postar"):
        from ..editing.service import get_render
        render = get_render(db, store, state["effects"]["edit_render"])
        with db.read() as conn:
            plan = conn.execute("SELECT MAX(revision) FROM edit_plans WHERE project_id = ?", (state["project_id"],)).fetchone()[0]
        if render.status != "pronto_para_postar" or not render.file_ok or plan != render.plan_revision:
            return {"code": "edicao_alterada", "gate": "postar", "message": "Edição mudou ou revisão foi retirada. Retome para renderizar o plano atual e confira antes de postar."}
    return state["waiting"]


def _check(state: dict, revision: int) -> None:
    if state["revision"] != revision:
        raise RevisionConflict("A esteira mudou; releia antes de decidir.")


def _save(conn, state: dict, actor: str, summary: str) -> dict:
    state["revision"] += 1
    record_history(conn, state["project_id"], EVENT, summary, actor,
                   subject_type="episode", subject_id=state["project_id"], subject_revision=state["revision"], details={"state": state})
    return state


def _credits(conn, project_id: str) -> dict:
    rows = conn.execute("SELECT r.expected_settings_json, a.may_have_spent FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id JOIN asset_runs r ON r.id = i.run_id WHERE r.project_id = ?", (project_id,)).fetchall()
    spent = sum((json.loads(r["expected_settings_json"]).get("cost_credits") or 0) for r in rows if r["may_have_spent"])
    # A leitura da fila é o rótulo observado no Flow; gasto é conservador, inclusive tentativas incertas.
    runs = conn.execute("SELECT flow_seen_json FROM asset_runs WHERE project_id = ? AND flow_seen_json IS NOT NULL ORDER BY created_at DESC LIMIT 1", (project_id,)).fetchone()
    seen = json.loads(runs[0]) if runs else {}
    return {"spent": spent, "read": seen.get("cost_credits")}


def view(db: Database, store: MediaStore, project_id: str) -> dict:
    get_workspace(db, store, project_id)
    with db.read() as conn:
        state = _load(conn, project_id)
        state["credits"] = _credits(conn, project_id)
    state["steps"] = [{"key": k, "status": "espera" if state["waiting"] and k == state["stage"] else "feito" if k in state["completed"] else "agora" if k == state["stage"] else "espera"} for k in STAGES]
    state["waiting"] = current_waiting(db, store, state)
    state["status"] = "pronto_para_postar" if state["decisions"].get("postar") and not state["waiting"] else "espera" if state["waiting"] else "em_andamento"
    return state


def configure(db, store, project_id: str, body: EpisodeConfig, actor: str, kind: str) -> dict:
    get_workspace(db, store, project_id)
    with db.transaction() as conn:
        state = _load(conn, project_id)
        _check(state, body.expected_revision)
        config = body.model_dump(exclude={"expected_revision"})
        config.update(actor=actor, actor_kind=kind)
        if body.ceiling < _credits(conn, project_id)["spent"]:
            raise InvalidOperation("O teto não pode ficar abaixo do gasto possível registrado.")
        state["config"] = config
        _save(conn, state, actor, "Teto e projeto do Flow do episódio registrados no Estúdio.")
    return view(db, store, project_id)


def checkpoint(db, store, project_id: str, body: Checkpoint, actor: str) -> dict:
    get_workspace(db, store, project_id)
    if any(k not in STAGES for k in body.completed):
        raise InvalidOperation("Etapa desconhecida.")
    with db.transaction() as conn:
        state = _load(conn, project_id)
        _check(state, body.expected_revision)
        for key in ("stage", "completed", "waiting", "scenes", "effects"):
            state[key] = getattr(body, key)
        _save(conn, state, actor, f"Esteira: {body.stage}" + (f" — {body.waiting.get('message')}" if body.waiting else ""))
    return view(db, store, project_id)


def _targets(state: dict, gate: str) -> list[str | None]:
    key = "selected_frame" if gate == "quadros" else "selected_video"
    candidates_key = "frame" if gate == "quadros" else "video"
    targets = []
    for scene in state["scenes"].values():
        target = scene.get(key)
        candidates = scene.get(candidates_key, [])
        if target is None and len(candidates) == 1:
            target = candidates[0]
        targets.append(target)
    return targets


def decide(db, store, project_id: str, body: EpisodeDecision, actor: str, kind: str) -> dict:
    current = view(db, store, project_id)
    from ..pipeline.service import build_pipeline
    blocks = {s.block_id for s in build_pipeline(db, store, project_id).scenes}
    if blocks != {s["block_id"] for s in current["scenes"].values()}:
        raise InvalidOperation("A esteira precisa cobrir todas as cenas atuais do projeto.")
    if (current.get("waiting") or {}).get("gate") != body.gate:
        raise InvalidOperation("Esta aprovação não está pendente.")
    if body.gate == "postar":
        from ..editing.service import get_render
        render = get_render(db, store, current["effects"].get("edit_render", ""))
        if render.status != "pronto_para_postar" or not render.file_ok:
            raise InvalidOperation("Revise os sete itens do MP4 editado e marque pronto na Edição profissional.")
        targets = [render.id]
        from ..editing.service import editing_view
        editing = editing_view(db, store, project_id)
        if editing.plan.revision != render.plan_revision:
            raise InvalidOperation("O plano mudou: retome a esteira para renderizar e revisar a edição atual.")
    else:
        targets = _targets(current, body.gate)
        if not targets or not all(targets):
            raise InvalidOperation("Falta resultado selecionado em alguma cena.")
        from ..production.flow import list_results
        results = {r.id: r for r in list_results(db, project_id)}
        for target in targets:
            result = results.get(target)
            if result is None or result.status != "approved" or result.stale_reason:
                raise InvalidOperation("Todos os resultados selecionados precisam de aprovação atual no Estúdio.")
            if body.gate == "quadros":
                sheet = identity.identity_sheet(db, target)
                if not sheet.approved_now or not sheet.passed:
                    raise InvalidOperation("Falta conferência de identidade por personagem.")
    timeline = None
    if body.gate == "videos":
        from ..timeline.service import get_timeline
        timeline = get_timeline(db, store, project_id)
        if timeline.final_blockers:
            raise InvalidOperation("Antes de aprovar os vídeos, resolva a montagem: " + " ".join(timeline.final_blockers), code="episode_video_review_pending")
        if sorted(body.acknowledged_junctions) != sorted(j.key for j in timeline.new_junctions):
            raise InvalidOperation("Confira e confirme as emendas novas na parada dos vídeos.", code="junctions_not_confirmed")
    with db.transaction() as conn:
        state = _load(conn, project_id)
        _check(state, body.expected_revision)
        if body.gate != "postar":
            key = "selected_frame" if body.gate == "quadros" else "selected_video"
            for scene, target in zip(state["scenes"].values(), targets, strict=True):
                scene[key] = target  # só depois da aprovação/identidade atual ter sido validada
        state["decisions"][body.gate] = {"actor": actor, "actor_kind": kind, "note": body.note, "targets": targets}
        if timeline is not None:
            state["decisions"][body.gate].update(timeline_sha256=timeline.timeline_sha256, snapshot=timeline.snapshots["adaptation"], acknowledged_junctions=body.acknowledged_junctions)
        state["waiting"] = None
        _save(conn, state, actor, f"Decisão registrada: {GATES[body.gate]} — {body.note}")
    return view(db, store, project_id)


def redo(db, store, project_id: str, body: EpisodeRedo, actor: str) -> dict:
    state = view(db, store, project_id)
    _check(state, body.expected_revision)
    scene = body.scene.upper()
    previous = next((r for r in reversed(state["redos"]) if r["scene"] == scene), None)
    if previous and previous["reason"] == body.reason and previous["prompt_patch"] == body.prompt_patch:
        return state  # repetição do MESMO pedido, não uma nova refação
    data = state["scenes"].get(scene)
    if data is None:
        raise InvalidOperation("Cena não encontrada na esteira; execute até roteiro primeiro.")
    prompt = prompts.get_prompt(db, data["prompt_id"])
    kind = "video" if state["decisions"].get("quadros") else "quadro"
    old = prompt.fields.action if kind == "video" else (prompt.fields.still or data["starts"])
    patch = body.prompt_patch
    # O patch do quadro não altera a ação do vídeo nem confunde o final com o começo.
    fields = {"action" if kind == "video" else "still": patch}
    with db.transaction() as conn:
        state = _load(conn, project_id)
        _check(state, body.expected_revision)
        updated = prompts.update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(**fields), actor, conn=conn)
        state["redos"].append({"scene": scene, "kind": kind, "reason": body.reason, "culprit": old, "prompt_patch": patch, "prompt_revision": updated.revision, "actor": actor})
        data = state["scenes"][scene]
        data.update(prompt_revision=updated.revision)
        for key in (("video", "selected_video", "review") if kind == "video" else ("frame", "selected_frame", "identity", "video", "selected_video", "review")):
            data.pop(key, None)
        start = "videos" if kind == "video" else "quadros"
        state["completed"] = [k for k in state["completed"] if STAGES.index(k) < STAGES.index(start)]
        state["stage"] = start
        state["waiting"] = {"code": "refacao_prompt", "message": f"{scene}: patch em rascunho; revise o roteiro de produção no Estúdio antes de retomar."}
        state["decisions"].pop("videos", None)
        state["decisions"].pop("postar", None)
        if kind == "quadro":
            state["decisions"].pop("quadros", None)
        state["effects"] = {k: v for k, v in state["effects"].items() if k in ("script_revision", "objects")}
        _save(conn, state, actor, f"Refação {scene} ({kind}): {body.reason}")
    return view(db, store, project_id)
