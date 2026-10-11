"""Cronologia observada, sem migração, relógio corrente ou inferência de esforço.

Parcelas são tempo decorrido comprovado, não CPU/tokens nem trabalho humano ativo.
Intervalos da mesma parcela são unidos; concorrência entre parcelas é não medida.
Limites de etapas são primeiro/último registro, não início/fim presumidos do trabalho.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from ..domain.errors import NotFound
from ..storage.database import Database
from ..storage.media import MediaStore

STAGES = {
    "preparo": "Preparo",
    "roteiro": "Roteiro",
    "biblioteca": "Biblioteca",
    "quadros": "Quadros A",
    "videos": "Vídeos",
    "montagem": "Montagem",
    "publicacao": "Publicação",
}
PARTS = ("agente", "provedor", "recuperacao", "humano", "testes")
CHECKPOINT_STAGES = {
    "objetos": "biblioteca",
    "identidade": "quadros",
    "revisao": "videos",
    "final": "montagem",
    "edicao": "montagem",
}
NOTE = (
    "Limites de etapas: primeiro e último registro observado; não comprovam o início ou a conclusão do trabalho. "
    "Parcelas são intervalos decorridos, não esforço ativo. Provedor = enviado até resultados concluídos observados; "
    "humano = candidato/parada até decisão humana registrada (inclui noite e espera). Rotina local não mede "
    "tempo do modelo. Testes só entram com intervalo explícito de testes. Lacunas e concorrência de parcelas "
    "ficam não medidas; totais são união de intervalos, nunca soma de cenas paralelas."
)


class Part(BaseModel):
    key: Literal["agente", "provedor", "recuperacao", "humano", "testes"]
    seconds: float | None
    intervals: int


class Evidence(BaseModel):
    stage: str
    part: str | None
    started_at: str
    finished_at: str | None
    source: str
    reason: str


class TimingSpan(BaseModel):
    started_at: str | None
    finished_at: str | None
    elapsed_seconds: float | None
    measured_seconds: float | None
    unmeasured_seconds: float | None
    parts: list[Part]


class StageTiming(TimingSpan):
    key: str
    label: str
    missing: list[str]


class EpisodeTiming(TimingSpan):
    project_id: str
    project_name: str
    completed: bool
    completion_at: str | None
    stages: list[StageTiming]
    slowest_stage: str | None
    slowest_basis: str = (
        "maior união de parcelas medidas; comparação parcial, não gargalo comprovado nem culpa do modelo"
    )
    evidence: list[Evidence]
    notes: list[str]


class TimingAverage(BaseModel):
    count: int
    window: int = 5
    mean_elapsed_seconds: float | None
    episode_ids: list[str]
    missing_episode_ids: list[str]
    note: str


def instant(value: str | None) -> datetime | None:
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None
        return result if result and result.tzinfo else None
    except (ValueError, TypeError):
        return None


def stamp(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


@contextmanager
def snapshot(db: Database):
    # Não abre/migra/cria banco, inclusive na calibração e no MCP.
    conn = sqlite3.connect(db.path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA query_only = ON")
        conn.execute("BEGIN")
        yield conn
    finally:
        conn.close()


@dataclass(frozen=True)
class Interval:
    stage: str
    part: str
    start: datetime
    end: datetime


class Observations:
    def __init__(self, earliest: datetime | None = None):
        self.earliest = earliest
        self.points = defaultdict(list)
        self.intervals: list[Interval] = []
        self.evidence: list[Evidence] = []
        self.missing = defaultdict(set)

    def point(self, stage, value):
        at = instant(value)
        if stage in STAGES and at and (not self.earliest or at >= self.earliest):
            self.points[stage].append(at)

    def add(self, stage, part, start, end, source, reason):
        a, b = instant(start), instant(end)
        self.point(stage, start)
        self.point(stage, end)
        valid = bool(a and b and b >= a and (not self.earliest or a >= self.earliest))
        self.evidence.append(
            Evidence(
                stage=stage,
                part=part if valid else None,
                started_at=start or "",
                finished_at=end,
                source=source,
                reason=reason,
            )
        )
        if valid and part in PARTS:
            self.intervals.append(Interval(stage, part, a, b))
        else:
            self.missing[stage].add(reason)


def partition(start: datetime | None, end: datetime | None, intervals: list[Interval]) -> dict:
    counts = Counter(i.part for i in intervals if start and end and i.start <= end and i.end >= start)
    if not start or not end:
        return dict(
            started_at=None,
            finished_at=None,
            elapsed_seconds=None,
            measured_seconds=None,
            unmeasured_seconds=None,
            parts=[Part(key=k, seconds=None, intervals=0) for k in PARTS],
        )
    changes = defaultdict(Counter)
    changes[start]
    changes[end]
    for i in intervals:
        a, b = max(start, i.start), min(end, i.end)
        if b > a:
            changes[a][i.part] += 1
            changes[b][i.part] -= 1
    active, seconds = Counter(), Counter()
    previous = start
    for time, delta in sorted(changes.items()):
        categories = [key for key, n in active.items() if n > 0]
        if len(categories) == 1:
            seconds[categories[0]] += (time - previous).total_seconds()
        active.update(delta)
        previous = time
    elapsed = (end - start).total_seconds()
    measured = sum(seconds.values())
    return dict(
        started_at=stamp(start),
        finished_at=stamp(end),
        elapsed_seconds=elapsed,
        measured_seconds=measured,
        unmeasured_seconds=max(0, elapsed - measured),
        parts=[Part(key=k, seconds=seconds[k] if counts[k] else None, intervals=counts[k]) for k in PARTS],
    )


def stage_for(event: str, subject: str | None = None) -> str | None:
    if event.startswith(("publication_",)):
        return "publicacao"
    if event.startswith(("assembly_", "timeline_", "edit_")):
        return "montagem"
    if event.startswith(("library_", "asset_result_", "asset_export_", "appearance_", "dramatic_profile_")):
        return "biblioteca"
    if event.startswith(
        ("authored_", "story_", "narrative_", "block_", "segment_", "adaptation_", "analysis_", "prompt_")
    ):
        return "biblioteca" if event.startswith("narrative_library_") else "roteiro"
    if event in ("project_created", "project_derived", "pilot_imported", "media_imported"):
        return "preparo"
    if event == "decision_recorded":
        return "biblioteca" if (subject or "").startswith("library_") else "roteiro"
    return None


def _calculate(conn, store: MediaStore, project_id: str) -> EpisodeTiming:
    project = conn.execute("SELECT id,name,created_at FROM projects WHERE id=?", (project_id,)).fetchone()
    if project is None:
        raise NotFound("Projeto não encontrado.")
    obs = Observations(instant(project["created_at"]))
    obs.point("preparo", project["created_at"])
    history = conn.execute(
        "SELECT * FROM history WHERE project_id=? ORDER BY created_at,id", (project_id,)
    ).fetchall()
    results = {
        r["id"]: dict(r)
        for r in conn.execute("SELECT * FROM generation_results WHERE project_id=?", (project_id,))
    }
    assets = {
        r["id"]: dict(r)
        for r in conn.execute("SELECT * FROM asset_results WHERE project_id=?", (project_id,))
    }
    exports = {
        r["id"]: r["media_kind"]
        for r in conn.execute("SELECT id,media_kind FROM flow_exports WHERE project_id=?", (project_id,))
    }
    queues = {}
    attempts = conn.execute(
        "SELECT a.*,r.id AS run_id,r.source,r.export_id FROM asset_attempts a JOIN asset_run_items i ON i.id=a.run_item_id JOIN asset_runs r ON r.id=i.run_id WHERE r.project_id=?",
        (project_id,),
    ).fetchall()
    for run in conn.execute("SELECT * FROM asset_runs WHERE project_id=?", (project_id,)):
        stage = (
            "biblioteca"
            if run["source"] == "asset"
            else "quadros"
            if run["source"] == "scene_image"
            else "videos"
        )
        queues[run["id"]] = stage
        obs.point(stage, run["created_at"])
    options_by_attempt = defaultdict(list)
    for option in conn.execute(
        "SELECT o.* FROM asset_attempt_options o JOIN asset_attempts a ON a.id=o.attempt_id JOIN asset_run_items i ON i.id=a.run_item_id JOIN asset_runs r ON r.id=i.run_id WHERE r.project_id=? AND o.result_id IS NOT NULL",
        (project_id,),
    ):
        options_by_attempt[option["attempt_id"]].append(option)
    for a in attempts:
        stage = queues[a["run_id"]]
        source = f"asset_attempts:{a['id']}"
        done = instant(a["results_done_at"])
        options = options_by_attempt[a["id"]]
        overwritten = any(
            instant(o["delivered_at"]) and done and instant(o["delivered_at"]) < done for o in options
        )
        obs.add(
            stage,
            None if overwritten else "provedor",
            a["submitted_at"],
            a["results_done_at"],
            source,
            "Conclusão posterior à entrega: rechecagem/recuperação misturada, provedor não medido."
            if overwritten
            else "Envio → resultados concluídos observados (results_done_at). first_result_at também marca generating, não conclusão. Sem ambos os horários: não medido.",
        )
        for option in options:
            obs.add(
                stage,
                "recuperacao",
                a["results_done_at"],
                option["delivered_at"],
                f"asset_attempt_options:{a['id']}:{option['option_key']}",
                "Resultados concluídos → entrega/importação do arquivo; não inclui geração nem mede trabalho ativo.",
            )
        if a["number"] > 1:
            obs.add(
                stage,
                "recuperacao",
                a["created_at"],
                a["submitted_at"],
                source,
                "Nova tentativa explícita: criação → reenvio (tempo decorrido de refação, não trabalho ativo).",
            )
    for r in results.values():
        obs.point("quadros" if r["media_kind"] == "image" else "videos", r["created_at"])
    for r in assets.values():
        obs.point("biblioteca", r["created_at"])

    seen_review = set()
    waiting = {}
    previous_redos = 0
    checkpoints = 0
    for h in history:
        event, details = h["event_kind"], json.loads(h["details_json"])
        stage = stage_for(event, h["subject_type"])
        if event.startswith("asset_run"):
            stage = queues.get(h["subject_id"])
        if event.startswith("flow_export"):
            kind = exports.get(h["subject_id"])
            stage = "quadros" if kind == "image" else "videos" if kind == "video" else None
        result = (
            results.get(h["subject_id"])
            if event.startswith("generation_result_")
            else assets.get(h["subject_id"])
            if event == "asset_result_reviewed"
            else None
        )
        if result:
            stage = (
                "biblioteca"
                if event == "asset_result_reviewed"
                else "quadros"
                if result["media_kind"] == "image"
                else "videos"
            )
            if details.get("actor_kind") == "human" and (stage, result["id"]) not in seen_review:
                obs.add(
                    stage,
                    "humano",
                    result["created_at"],
                    h["created_at"],
                    f"history:{h['id']}",
                    "Candidato importado → primeira decisão humana; inclui espera, não mede revisão ativa.",
                )
                seen_review.add((stage, result["id"]))
        if event == "episode_checkpoint":
            checkpoints += 1
            state = details.get("state", {})
            stage = CHECKPOINT_STAGES.get(state.get("stage"), state.get("stage"))
            gate = (state.get("waiting") or {}).get("gate")
            if gate and gate not in waiting:
                waiting[gate] = h["created_at"]
            for key, decision in state.get("decisions", {}).items():
                if key in waiting:
                    gate_stage = "publicacao" if key == "postar" else key
                    obs.add(
                        gate_stage,
                        "humano" if decision.get("actor_kind") == "human" else None,
                        waiting.pop(key),
                        h["created_at"],
                        f"history:{h['id']}",
                        "Parada de aprovação → decisão com autoria registrada.",
                    )
            redos = state.get("redos", [])
            if len(redos) > previous_redos:
                obs.missing[stage].add(
                    "Refação registrada sem intervalo explícito de início/fim; duração não medida."
                )
            previous_redos = len(redos)
        if stage:
            obs.point(stage, h["created_at"])

    # A autoria real vive em decision_actor_kinds; o CHECK antigo de approvals não prova pessoa.
    revisions = {
        "library_entity": "SELECT created_at FROM library_entity_revisions WHERE entity_id=? AND revision=?",
        "library_reference": "SELECT created_at FROM library_reference_revisions WHERE reference_id=? AND revision=?",
        "library_variant": "SELECT created_at FROM library_variant_revisions WHERE variant_id=? AND revision=?",
        "prompt": "SELECT created_at FROM prompt_revisions WHERE prompt_id=? AND revision=?",
        "storyboard_block": "SELECT created_at FROM storyboard_block_revisions WHERE block_id=? AND revision=?",
        "transcript_segment": "SELECT created_at FROM transcript_segment_revisions WHERE segment_id=? AND revision=?",
    }
    approvals = conn.execute(
        "SELECT a.*,k.actor_kind AS real_kind FROM approvals a LEFT JOIN decision_actor_kinds k ON k.decision_id=a.id WHERE a.project_id=? ORDER BY a.created_at,a.seq",
        (project_id,),
    ).fetchall()
    first_decisions = set()
    for a in approvals:
        stage = "biblioteca" if a["subject_type"].startswith("library_") else "roteiro"
        obs.point(stage, a["created_at"])
        key = (a["subject_type"], a["subject_id"], a["subject_revision"])
        if key in first_decisions:
            continue
        first_decisions.add(key)
        sql = revisions.get(a["subject_type"])
        if sql and a["real_kind"] == "human":
            row = conn.execute(sql, (a["subject_id"], a["subject_revision"])).fetchone()
            obs.add(
                stage,
                "humano",
                row[0] if row else None,
                a["created_at"],
                f"approvals:{a['id']}",
                "Revisão registrada → primeira decisão humana nessa revisão; espera, não esforço ativo.",
            )
        elif not a["real_kind"]:
            obs.missing[stage].add(
                "Decisão antiga sem autoria real registrada; não atribuída à pessoa nem ao agente."
            )
    for s in conn.execute("SELECT * FROM authored_scripts WHERE project_id=?", (project_id,)):
        obs.point("roteiro", s["created_at"])
        obs.point("roteiro", s["decided_at"])
        if s["decided_kind"] == "human":
            obs.add(
                "roteiro",
                "humano",
                s["created_at"],
                s["decided_at"],
                f"authored_scripts:{s['revision']}",
                "Proposta de roteiro → decisão humana.",
            )

    # Apenas telemetria explícita. A duração de uma rotina não é a duração do modelo que a chamou.
    folder = store.project_dir(project_id) / "rotina"
    for path in sorted(folder.glob("**/execucoes/*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            obs.missing["preparo"].add("Registro de execução ilegível; não medido.")
            continue
        if (doc.get("task") or {}).get("project_id") != project_id:
            continue
        for n, step in enumerate(doc.get("steps", [])):
            ids = step.get("ids") or {}
            stage = CHECKPOINT_STAGES.get(step.get("step"), step.get("step"))
            if stage not in STAGES:
                stage = queues.get(ids.get("run_id"))
            if not stage:
                kind = exports.get(ids.get("export_id"))
                stage = "quadros" if kind == "image" else "videos" if kind == "video" else None
            if not stage:
                obs.missing["preparo"].add(
                    "Execução sem etapa/cadeia identificável; não atribuída a uma etapa."
                )
                continue
            wait = step.get("wait")
            part = (
                "recuperacao"
                if wait == "recuperacao"
                else "testes"
                if wait == "testes"
                else "agente"
                if step.get("actor") == "agent" and not wait
                else None
            )
            if wait == "provedor":
                # O watcher inclui fila, recuperação e importação: nunca substitui envio → resultado.
                continue
            obs.add(
                stage,
                part,
                step.get("started_at"),
                step.get("ended_at"),
                f"rotina:{path.relative_to(folder).as_posix()}:{n}",
                "Intervalo explícito de execução."
                if part
                else "Execução local/espera de fila não mede esforço do agente/modelo.",
            )

    # Jobs gravam trabalho local. Não são tempo de agente, provedor Flow ou testes de desenvolvimento.
    for j in conn.execute(
        "SELECT s.*,j.kind FROM job_steps s JOIN jobs j ON j.id=s.job_id WHERE j.project_id=?", (project_id,)
    ):
        stage = "montagem" if j["kind"].startswith("render_") else "preparo"
        obs.add(
            stage,
            None,
            j["started_at"],
            j["finished_at"],
            f"job_steps:{j['job_id']}:{j['step']}",
            "Processamento local registrado; não atribuível às cinco parcelas (não é tempo do modelo/teste de desenvolvimento).",
        )
    publication = conn.execute("SELECT * FROM publications WHERE project_id=?", (project_id,)).fetchone()
    completion = publication["posted_at"] if publication and publication["status"] == "postado" else None
    if publication:
        for field in ("created_at", "ready_at", "posted_at"):
            obs.point("publicacao", publication[field])
    points = [p for values in obs.points.values() for p in values]
    start, last = instant(project["created_at"]), max(points) if points else None
    # Publicações importadas e retrabalho posterior não alteram a data de conclusão; último registro continua observado.
    end = instant(completion) or last
    completed = bool(instant(completion) and start and instant(completion) >= start)
    if not completed:
        completion = None
        end = last
    stages = []
    for key, label in STAGES.items():
        points = [p for p in obs.points[key] if not end or p <= end]
        selected = [
            Interval(i.stage, i.part, i.start, min(i.end, end))
            for i in obs.intervals
            if i.stage == key and end and i.start <= end
        ]
        points.extend(i.end for i in selected)
        span = partition(min(points) if points else None, max(points) if points else None, selected)
        missing = sorted(obs.missing[key])
        for part in span["parts"]:
            if part.seconds is None:
                missing.append(f"{part.key}: não medido (sem intervalo atribuível).")
        stages.append(StageTiming(key=key, label=label, missing=missing, **span))
    span = partition(start, end, obs.intervals)
    slowest = max(
        (s for s in stages if s.measured_seconds and s.measured_seconds > 0),
        key=lambda s: s.measured_seconds,
        default=None,
    )
    notes = [NOTE]
    if completed:
        notes.append("Registros posteriores à publicação são excluídos da janela do episódio e das barras.")
    if not checkpoints:
        notes.append(
            "Sem episode_checkpoint: limites vêm dos eventos existentes, não de transições comprovadas de etapa."
        )
    if not completed:
        notes.append(
            "Episódio sem conclusão de publicação válida; total até o último registro, não até agora. Meta de um episódio/dia não comprovada."
        )
    return EpisodeTiming(
        project_id=project_id,
        project_name=project["name"],
        completed=completed,
        completion_at=completion,
        stages=stages,
        slowest_stage=slowest.key if slowest else None,
        evidence=obs.evidence,
        notes=notes,
        **span,
    )


def episode_timing(db: Database, store: MediaStore, project_id: str) -> EpisodeTiming:
    with snapshot(db) as conn:
        return _calculate(conn, store, project_id)


def recent_average(db: Database, store: MediaStore) -> TimingAverage:
    with snapshot(db) as conn:
        rows = conn.execute(
            "SELECT project_id FROM publications WHERE status='postado' AND posted_at IS NOT NULL ORDER BY posted_at DESC,project_id LIMIT 5"
        ).fetchall()
        episodes = [_calculate(conn, store, r[0]) for r in rows]
    measured = [
        e for e in episodes if e.completed and e.elapsed_seconds is not None and e.elapsed_seconds > 0
    ]
    return TimingAverage(
        count=len(measured),
        mean_elapsed_seconds=sum(e.elapsed_seconds for e in measured) / len(measured) if measured else None,
        episode_ids=[e.project_id for e in measured],
        missing_episode_ids=[e.project_id for e in episodes if e not in measured],
        note="Últimos até cinco episódios postados: média só dos intervalos válidos, com tamanho da amostra e faltas explícitos. Tempo decorrido observado, não esforço ativo nem prova de cadência diária.",
    )
