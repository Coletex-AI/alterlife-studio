"""Motor da rotina por cena e por lote. Ver ``alterlife.routine``.

Cada etapa consulta o estado antes de agir (retomada sem reenvio) e grava o id do efeito logo depois dele:
0. ``escolha_padrao`` — em Elementos, cena SEM escolha das imagens do vídeo, roteiro aprovado e escolha padrão
   disponível: aplica a escolha padrão (``POST /api/prompts/{id}/video-references/default``, modelo da tarefa) e aprova
   SÓ a revisão nova por ``autonomia/decidir``, exigindo delegação válida de prompt para o agente identificado.
   Uma escolha existente (de pessoa, mesmo “só o Quadro A”, ou da regra) nunca é trocada; o motivo fica no passo;
1. ``pacote`` — usa o pacote de vídeo atual da cena (no modo pedido) ou monta um pela Esteira (``exportar``) ou, se o
   atual é de outro modo, pela exportação direta; qualquer outra pendência da Esteira é exceção (``esteira_pendente``).
   Cena que espera o Quadro A (F2-25): monta o pacote do quadro pela Esteira se faltar (``exportar_quadro``, nada é
   gerado) e o confere pela mesma conferência do produto ANTES da fila do quadro (``conferencia_quadro``):
   ``conferencia_quadro_divergente`` ou, conferido, ``quadro_a_pendente`` (a rotina não cria a fila do quadro);
1b. ``quadro_a`` (F2-24) — o quadro fixado no item (Quadro A; em Frames, também o B) precisa estar aprovado AGORA
   (``quadro_a_nao_aprovado``: rejeitado, substituído, de volta à revisão ou outro aprovado depois) e com a conferência
   de identidade de cada personagem do elenco registrada, toda ok (``identidade_nao_conferida``). Nada vai à fila antes;
2. ``conferencia`` — a do produto (``GET /api/flow-exports/{id}/check``): segue só com ``ok``; senão, exceção com os
   itens ``falta``/``diverge``. À parte, só as linhas obrigatórias da chamada (``--linha``), que o produto não conhece;
   no modo ``ate_fila`` a rotina para aqui com ``pronto_para_fila``;
3. ``fila`` — duração e custo pela tabela do modelo; teto de créditos (informado na chamada); uma fila aberta de
   outro pacote é conflito; cria só se não houver a desta cena;
4. ``leitura`` — espera a leitura sem envio da extensão e confere projeto do Flow, agente, custo e configurações;
   com outra fila ativa ou à frente (vez global, F2-29), pede a vez já (``vez``) e espera; a leitura que vale é a feita
   na vez, conferida pelo estúdio (projeto trocado → ``projeto_flow_trocado``; caixa diferente → ``leitura_divergente``);
5. ``inicio`` — só com a leitura conferida e sem tentativa que possa ter gasto;
6. ``acompanhamento`` — espera do provedor; ``uncertain`` → ``verify`` da MESMA tentativa (nunca reenvio);
   ``not_located`` → exceção (ou ``allow_copy`` se a chamada permitir); falha/recusa → exceção (nada segue sozinho,
   nem com "Não houve cobrança");
7. ``resultado`` — alvo exato da tentativa (R1d) e material de revisão; desfecho ``revisao_pendente``.
A rotina só aprova a revisão da escolha padrão que criou, com delegação explícita; não confirma gasto."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..analysis.visual import _ffprobe_for
from ..domain.asset_queue import AssetRunView
from ..domain.flow_capabilities import CAPABILITIES
from ..domain.production import GenerationResultView
from ..production.review_target import ReviewRefusal, ReviewTask, select_review_target
from .client import ApiError, StudioApi
from .frames import dense_review_material
from .records import Execution, RoutineFiles, utc_now
from .recovery import copy_request
from .review import VIDEO, ReviewStop, materialize

TOLERANCE_US = 40_000  # mesma tolerância da linha do tempo para clipe mais curto que o bloco
CURRENT_PACKAGE = {"pacote_pronto", "video_em_revisao", "video_provisorio", "video_validado"}
FRAME_NAMES = {"inicio": "Quadro A", "fim": "Quadro B"}
# Código do produto (trava no envio da fila) → código da rotina.
API_CODES = {"start_frame_not_approved": "quadro_a_nao_aprovado"}
# Vez global do Flow (F2-29): a fila aguardando a vez ou na vez; desfecho da vez (do estúdio) → código da rotina.
TURN_WAIT = ("queued", "turn")
TURN_STOPS = {"flow_project_changed": "projeto_flow_trocado", "flow_settings_differ": "leitura_divergente",
              "left": "vez_retirada", "stopped": "fila_parada"}  # fmt: skip


class SceneTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str
    block_id: str
    mode: Literal["ate_fila", "completo"] = "ate_fila"
    export_model: str = "video-omni"
    video_mode: Literal["Elementos", "Frames"] = "Elementos"
    required_lines: list[str] = Field(default_factory=list)
    max_credits: int | None = Field(
        default=None, ge=0, description="Teto informado na chamada (obrigatório no completo)."
    )
    spent_credits: int = Field(default=0, ge=0, description="Já gastos (possíveis) antes desta cena.")
    flow_project: str | None = Field(
        default=None, description="Projeto do Flow esperado na leitura (completo)."
    )
    allow_copy: bool = Field(
        default=False, description="Autoriza subir cópia de imagem não localizada (decisão do agente)."
    )
    actor: str = "rotina (Claude Code — agente)"


@dataclass
class RoutineConfig:
    poll_s: float = 2.0
    reading_timeout_s: float = 180.0
    run_timeout_s: float = 40 * 60.0
    turn_timeout_s: float = 3 * 60 * 60.0  # espera da vez global (outra fila de qualquer projeto na frente)
    max_verify: int = 3
    verify_wait_s: float = 25.0
    ffmpeg: str | None = None  # None: o do PATH
    ffprobe: str | None = None


class RoutineStop(Exception):
    """Parada por exceção: volta ao agente com o motivo e os dados para decidir."""

    def __init__(self, code: str, message: str, **data: Any) -> None:
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


@dataclass
class SceneOutcome:
    status: Literal["pronto_para_fila", "revisao_pendente", "excecao"]
    block_id: str
    execution_id: str
    ids: dict = field(default_factory=dict)
    exception: dict | None = None
    package: dict | None = None
    review: dict | None = None
    possible_credits: int = 0

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _capability(key: str):
    cap = next((c for c in CAPABILITIES if c.key == key), None)
    if cap is None or not cap.flow_label or not cap.costs_720p:
        raise RoutineStop("modelo_desconhecido", f"modelo {key} sem rótulo/custos de vídeo na tabela")
    return cap


def choose_duration(cap, planned_us: int | None) -> tuple[int, int]:
    """Menor duração do modelo que cobre o bloco (com a tolerância de 0,04 s) e o custo dela."""
    if not planned_us:
        raise RoutineStop("duracao_desconhecida", "o item do pacote não tem duração planejada")
    costs = dict(cap.costs_720p)
    for seconds in sorted(costs):
        if seconds * 1_000_000 >= planned_us - TOLERANCE_US:
            return seconds, costs[seconds]
    raise RoutineStop(
        "duracao_nao_cabe", f"{planned_us / 1e6:.3f} s não cabe em {max(costs)} s de {cap.flow_label}"
    )


class SceneRoutine:
    def __init__(self, api: StudioApi, task: SceneTask, files: RoutineFiles, config: RoutineConfig | None = None,
                 sleep: Callable[[float], None] = time.sleep, monotonic: Callable[[], float] = time.monotonic) -> None:  # fmt: skip
        self.api, self.task, self.files = api, task, files
        self.config = config or RoutineConfig()
        self.sleep, self.monotonic = sleep, monotonic
        self.state = files.load_scene(task.block_id)
        self.execution = Execution(files, task.model_dump(mode="json"))
        self.possible = 0
        self._model_key: str | None = None  # do pacote conferido: modelo e duração planejada para a fila
        self._planned_us: int | None = None

    # ------------------------------------------------------------------ estado
    def _save(self, **ids: Any) -> None:
        self.state.update({k: v for k, v in ids.items()})
        self.state["updated_at"] = utc_now()
        self.files.save_scene(self.task.block_id, self.state)

    def _ids(self) -> dict:
        keys = ("export_id", "export_code", "item_code", "run_id", "attempt_id", "result_id")
        return {k: self.state.get(k) for k in keys if self.state.get(k)}

    # ------------------------------------------------------------------ execução
    def run(self) -> SceneOutcome:
        try:
            self._default_choice()
            report = self._package()
            outcome = SceneOutcome("pronto_para_fila", self.task.block_id, self.execution.id, package=report)
            if self.task.mode == "completo":
                self._queue_and_watch(report)
                outcome = SceneOutcome("revisao_pendente", self.task.block_id, self.execution.id, package=report,
                                       review=self._review())  # fmt: skip
        except RoutineStop as stop:
            outcome = SceneOutcome("excecao", self.task.block_id, self.execution.id,
                                   exception={"code": stop.code, "message": stop.message, "data": stop.data})  # fmt: skip
        except ApiError as err:
            outcome = SceneOutcome("excecao", self.task.block_id, self.execution.id,
                                   exception={"code": API_CODES.get(err.code, "erro_api"), "message": err.message,
                                              "data": {"status": err.status, "api_code": err.code, "path": err.path}})  # fmt: skip
        outcome.ids = self._ids()
        outcome.possible_credits = self.possible
        self.execution.finish(outcome.as_dict())
        return outcome

    # ------------------------------------------------------------------ 0. escolha padrão das imagens do vídeo
    def _default_choice(self) -> None:
        with self.execution.step("escolha_padrao") as entry:
            entry["result"] = self._apply_default_choice(entry)

    def _apply_default_choice(self, entry: dict) -> str:
        if self.task.video_mode != "Elementos":
            return "não se aplica: Frames leva só os quadros Início e Fim"
        board = self.api.prompts_board(self.task.project_id)
        found = next((e for e in board["entries"] if e["block_id"] == self.task.block_id), None)
        if found is None or found.get("prompt") is None:
            return "cena sem roteiro de produção: segue a Esteira"
        prompt = self.api.prompt(found["prompt"]["id"])
        entry["ids"].update(prompt_id=prompt["id"], prompt_revision=prompt["revision"])
        approved = prompt["review"]["state"] == "approved"
        choice = prompt.get("video_reference_choice")
        if choice is not None:
            mine = choice["origin"] == "regra_padrao" and choice.get("revision") == prompt["revision"]
            if mine and not approved and self.state.get("default_revision") == prompt["revision"]:
                if refusal := self._not_agent():
                    return refusal
                self._approve(prompt)  # queda entre aplicar e aprovar: aprova a revisão que esta rotina criou
                return f"escolha padrão da revisão {prompt['revision']} (aplicada pela rotina) aprovada na retomada"
            who = "escolha padrão (regra do agente)" if choice["origin"] == "regra_padrao" else f"escolha de {choice['actor']}"  # fmt: skip
            return f"mantida: a cena já tem {who}" + (f", revisão {choice['revision']}" if choice.get("revision") else "")  # fmt: skip
        if not ((prompt.get("video_reference_default") or {}).get("candidates")):
            return "sem escolha padrão: nenhum essencial com imagem utilizável (a conferência decide)"
        if not approved:
            return (f"não aplicada: a revisão {prompt['revision']} do roteiro não está aprovada (a rotina só aprova a "
                    "revisão que ela cria sobre um roteiro aprovado)")  # fmt: skip
        if refusal := self._not_agent():
            return refusal
        applied = self.api.apply_default_video_references(
            prompt["id"], {"expected_revision": prompt["revision"], "model": self.task.export_model}
        )
        self._save(default_revision=applied["revision"])
        entry["ids"]["prompt_revision"] = applied["revision"]
        self._approve(applied)
        reasons = (applied.get("video_reference_choice") or {}).get("reasons") or []
        return (f"aplicada e aprovada (regra do agente, {self.task.export_model}): revisão {applied['revision']}"
                + (" — " + "; ".join(reasons) if reasons else ""))  # fmt: skip

    def _not_agent(self) -> str | None:
        """A aprovação da rotina é de agente: numa instância que decide como usuário, não aplica nem aprova."""
        who = self.api.reviewer()
        if who.get("kind") == "agent":
            return None
        return (f"não aplicada: esta instância decide como usuário ({who.get('name')}); a rotina só aprova como agente "
                "(instância de agente, 8799)")  # fmt: skip

    def _approve(self, prompt: dict) -> None:
        """Aprova a revisão exata pela autonomia; a validação final do escopo é do serviço."""
        why = None
        try:
            granted = next((d for d in self.api.delegations()["delegations"]
                            if d["active"] and d["project_id"] == self.task.project_id
                            and "prompt_cena" in d["decision_types"]), None)
            if granted is None:
                why = "sem delegação válida de prompt para este agente e projeto"
            else:
                self.api.decide_delegated({
                    "delegation_id": granted["id"], "project_id": self.task.project_id,
                    "decision_type": "prompt_cena", "subject_id": prompt["id"], "action": "approved",
                    "payload": {"expected_revision": prompt["revision"]},
                    "note": "Revisão da escolha padrão criada pela rotina.",
                })
        except ApiError as err:
            why = err.message
        if why:
            raise RoutineStop("aprovacao_escolha_padrao", f"a revisão {prompt['revision']} com a escolha padrão ficou "
                              f"em rascunho: {why}", prompt_id=prompt["id"], revision=prompt["revision"])  # fmt: skip

    # ------------------------------------------------------------------ 1–2. pacote e conferência
    def _scene(self) -> dict:
        pipe = self.api.pipeline(self.task.project_id)
        scenes = [s for s in pipe["scenes"] if s["block_id"] == self.task.block_id]
        if len(scenes) != 1:
            raise RoutineStop(
                "cena_inexistente", f"bloco {self.task.block_id} não está na Esteira do projeto"
            )
        return {**scenes[0], "_defaults": pipe.get("export_defaults") or {}}

    def _current_exports(self) -> tuple[dict | None, dict | None]:
        """(pacote de vídeo atual da cena no modo pedido, pacote atual em outro modo) — o mais recente de cada, só com o
        item desta cena sem motivo de desatualização."""

        def fresh(e: dict) -> bool:
            return (e.get("media_kind") == "video" and not e.get("frame") and any(
                i.get("block_id") == self.task.block_id and not i.get("stale_reason") for i in e.get("items", [])))  # fmt: skip

        videos = sorted(
            (e for e in self.api.exports(self.task.project_id) if fresh(e)), key=lambda e: e["created_at"]
        )
        same = [e for e in videos if e.get("video_mode") == self.task.video_mode]
        other = [e for e in videos if e.get("video_mode") != self.task.video_mode]
        return (same[-1] if same else None), (other[-1] if other else None)

    def _package(self) -> dict:
        with self.execution.step("pacote") as entry:
            scene = self._scene()
            current, other = self._current_exports()
            nxt = scene.get("next") or {}
            waiting_frame = False
            if current:  # pacote de vídeo da cena, no modo pedido, sem item desatualizado: reaproveita (não monta outro)
                export_id, entry["result"] = current["id"], f"reutilizado (pacote {current['code']})"
            elif nxt.get("kind") == "exportar":
                bid = self.task.block_id
                self.api.run_pipeline(self.task.project_id, {"block_ids": [bid], "expected": {bid: "exportar"},
                                                             "export_model": self.task.export_model})  # fmt: skip
                export_id = (self._scene().get("package") or {}).get("export_id")
                entry["result"] = "montado pela Esteira (exportar)"
            elif other is not None or scene.get("production") in CURRENT_PACKAGE:
                # pacote atual em outro modo (ex.: Frames): exportação direta no modo pedido, com o roteiro aprovado
                created = self.api.create_export(self.task.project_id, {
                    "media_kind": "video", "video_mode": self.task.video_mode, "model": self.task.export_model,
                    "block_ids": [self.task.block_id], "mode": scene["_defaults"].get("mode") or "adaptation"})  # fmt: skip
                export_id = created["id"]
                entry["result"] = f"montado direto (o atual era {other.get('video_mode') if other else '?'})"
            elif nxt.get("kind") == "exportar_quadro" or scene.get("production") == "aguarda_quadro":
                export_id, waiting_frame = None, True
                entry["result"] = "a cena espera o Quadro A: confere o pacote do quadro antes da fila dele"
            else:
                raise RoutineStop("esteira_pendente", nxt.get("label") or scene.get("blocker") or "cena sem pacote",
                                  next=nxt, production=scene.get("production"), blocker=scene.get("blocker"))  # fmt: skip
            if not waiting_frame:
                if not export_id:
                    raise RoutineStop("pacote_ausente", "a Esteira não devolveu o pacote da cena")
                if (
                    self.state.get("export_id") != export_id
                ):  # pacote novo: a cadeia anterior não vale mais para ele
                    for key in ("run_id", "attempt_id", "result_id", "verifies", "copies"):
                        self.state.pop(key, None)
                entry["ids"]["export_id"] = export_id
                export = next((e for e in self.api.exports(self.task.project_id) if e["id"] == export_id), None)
                items = [i for i in (export or {}).get("items", []) if i.get("block_id") == self.task.block_id]
                if export is None or len(items) != 1:
                    raise RoutineStop("pacote_inconsistente",
                                      f"o pacote {export_id} não tem exatamente um item desta cena",
                                      export_id=export_id, items=len(items))  # fmt: skip
                item = items[0]
                entry["ids"].update(export_code=export["code"], item_code=item["code"])
        if waiting_frame:
            self._frame_package(nxt)
        with self.execution.step("quadro_a", export_id=export_id, item_code=item["code"]) as entry:
            entry["result"] = self._frame_gate(item, entry)
        summary = self._confer(export, item, step="conferencia", stop="conferencia_divergente",
                               video_mode=self.task.video_mode, required=self.task.required_lines)  # fmt: skip
        self._model_key = (export.get("flow_model") or {}).get("key")
        self._planned_us = item["planned_duration_us"]
        return summary

    def _confer(self, export: dict, item: dict, *, step: str, stop: str, video_mode: str | None,
                required: list[str]) -> dict:  # fmt: skip
        """Conferência do produto (``GET /api/flow-exports/{id}/check``) pelo texto exato do zip: segue só com ``ok``;
        senão, ``RoutineStop(stop)`` com os itens ``falta``/``diverge``. O texto exato fica gravado ao lado."""
        with self.execution.step(step, export_id=export["id"], item_code=item["code"]) as entry:
            check = self.api.check_export(export["id"], item["code"], video_mode)
            text = item["text"]  # o texto exato do zip quando a conferência dá "texto" ok
            path = self.files.package_text_path(export["code"], item["code"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            if video_mode is not None:  # o estado da cena segue o pacote de vídeo; o do quadro não entra nele
                self._save(export_id=export["id"], export_code=export["code"], item_code=item["code"])
            wrong = [e for c in check["items"] for e in c["entries"] if e["status"] != "ok"]
            problems = [f"arquivo do pacote: {check['package_file']}"] if check["package_file"] != "ok" else []  # fmt: skip
            problems += [f"{e['label']} ({e['status']})" + (f": {e['detail']}" if e.get("detail") else "") for e in wrong]  # fmt: skip
            problems += [f"linha obrigatória ausente do texto exato: {line!r}" for line in required if line not in text]
            summary = {"export_id": export["id"], "export_code": export["code"], "item_code": item["code"],
                       "prompt_revision": item["prompt_revision"], "planned_duration_us": item["planned_duration_us"],
                       "reference_mode": item.get("reference_mode"), "video_mode": check["video_mode"],
                       "check_status": check["status"], "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                       "warnings": [w for c in check["items"] for w in c["warnings"]], "text_file": str(path)}  # fmt: skip
            entry["result"] = check["status"]
            if problems:
                raise RoutineStop(stop, "; ".join(problems), package=summary,
                                  itens=[{k: e.get(k) for k in ("key", "label", "status", "expected", "found", "detail")}
                                         for e in wrong])  # fmt: skip
        return summary

    def _frame_package(self, nxt: dict) -> None:
        """A cena espera o Quadro A (F2-25): monta o pacote do quadro pela Esteira, se faltar (``exportar_quadro``; nada é
        gerado), e o confere como o de vídeo, ANTES da fila do quadro. Divergência → ``conferencia_quadro_divergente``;
        conferido → ``quadro_a_pendente`` (a rotina não cria a fila do quadro: gere-o e aprove na tela da cena)."""
        with self.execution.step("pacote_quadro") as entry:
            bid = self.task.block_id
            if nxt.get("kind") == "exportar_quadro":
                self.api.run_pipeline(self.task.project_id, {"block_ids": [bid], "expected": {bid: "exportar_quadro"}})
                entry["result"] = "montado pela Esteira (exportar_quadro)"
            frames = sorted(
                (e for e in self.api.exports(self.task.project_id)
                 if e.get("media_kind") == "image" and e.get("frame") == "inicio" and not e.get("superseded_by")
                 and any(i.get("block_id") == bid and not i.get("stale_reason") for i in e.get("items", []))),
                key=lambda e: e["created_at"],
            )  # fmt: skip
            if not frames:
                raise RoutineStop("pacote_ausente", "a cena espera o Quadro A, mas não há pacote do quadro em dia")
            export = frames[-1]
            item = next(i for i in export["items"] if i.get("block_id") == bid)
            entry["ids"].update(export_id=export["id"], export_code=export["code"], item_code=item["code"])
            entry["result"] = entry["result"] or f"pacote do quadro {export['code']} (já montado)"
        summary = self._confer(export, item, step="conferencia_quadro", stop="conferencia_quadro_divergente",
                               video_mode=None, required=[])  # fmt: skip
        raise RoutineStop(
            "quadro_a_pendente",
            f"pacote do Quadro A {export['code']}/{item['code']} conferido (ok): gere o quadro pela fila do quadro e "
            "aprove na tela da cena; depois a rotina segue para o vídeo (nada foi gerado)",
            package=summary,
        )

    def _frame_gate(self, item: dict, entry: dict) -> str:
        """F2-24: o vídeo só segue com o quadro fixado aprovado AGORA e com a identidade de cada personagem do elenco
        conferida (ok) na aprovação dele. Lê a folha de identidade do produto; nada é gravado nem enviado."""
        pins = {p["role"]: p for p in item.get("pinned_frames") or []}
        continued = bool((pins.get("inicio") or {}).get("continuation"))  # F2-34: em Frames, o Fim é opcional
        roles = ("inicio",) if self.task.video_mode == "Elementos" or (continued and "fim" not in pins) else (
            "inicio", "fim")  # fmt: skip
        if missing := [FRAME_NAMES[r] for r in roles if r not in pins]:
            raise RoutineStop("quadro_a_nao_aprovado", f"o pacote não fixou {', '.join(missing)}: monte um pacote novo",
                              item_code=item["code"])  # fmt: skip
        done = []
        for role in roles:
            sheet = self.api.result_identity(pins[role]["result_id"])
            name = f"{FRAME_NAMES[role]} {sheet['result_id'][:8]}"
            entry["ids"][f"quadro_{role}"] = sheet["result_id"]
            if not sheet["approved_now"]:
                raise RoutineStop("quadro_a_nao_aprovado", f"{name} {sheet['problem']}: aprove um quadro NOVO e monte um "
                                  "pacote novo (nada foi para a fila)", result_id=sheet["result_id"], frame=role)  # fmt: skip
            if not sheet["passed"]:
                pending = [c["entity_name"] for c in sheet["characters"] if not c.get("check")]
                failed = [
                    c["entity_name"]
                    for c in sheet["characters"]
                    if (c.get("check") or {}).get("status") == "falha"
                ]
                raise RoutineStop(
                    "identidade_nao_conferida",
                    f"{name} aprovado sem a conferência de identidade lado a lado"
                    + (f" de {', '.join(pending)}" if pending else "")
                    + (f"; falha em {', '.join(failed)}" if failed else "")
                    + f": compare com as referências aprovadas ({sheet['sheet_url']}) e registre ok/falha + nota de cada "
                    "personagem numa decisão nova do quadro (nada foi para a fila)",
                    result_id=sheet["result_id"], frame=role, sem_conferencia=pending, falha=failed,
                    folha=sheet["sheet_url"],
                )  # fmt: skip
            checked = ", ".join(f"{c['entity_name']} ok" for c in sheet["characters"])
            done.append(
                f"{name} aprovado agora; "
                + (f"identidade conferida: {checked}" if checked else "sem personagens")
            )
        return "; ".join(done)

    # ------------------------------------------------------------------ 3–6. fila
    def _expected(self) -> dict:
        cap = _capability(self._model_key or self.task.export_model)
        seconds, cost = choose_duration(cap, self._planned_us)
        return {"mode": "Vídeo", "video_mode": self.task.video_mode, "aspect": "9:16", "count": 1,
                "model": cap.flow_label, "resolution": "720p", "duration_s": seconds, "cost_credits": cost}  # fmt: skip

    def _our_item(self, run: dict) -> dict:
        items = [i for i in run["items"] if i["item_code"] == self.state.get("item_code")]
        if len(items) != 1:
            raise RoutineStop("fila_inconsistente", f"a fila {run['id']} não tem exatamente um item da cena")
        return items[0]

    def _exclusive_item(self, run: dict) -> dict:
        if len(run["items"]) != 1:
            raise RoutineStop(
                "fila_nao_exclusiva",
                "a rotina da cena não inicia nem adota fila com outros itens",
                run_id=run["id"],
                item_codes=[i["item_code"] for i in run["items"]],
            )
        item = self._our_item(run)
        if item.get("block_id") != self.task.block_id:
            raise RoutineStop("fila_inconsistente", "o item da fila é de outra cena", run_id=run["id"])
        return item

    def _ceiling(self, cost: int) -> None:
        if self.task.max_credits is None:
            raise RoutineStop("teto_ausente", "o modo completo exige o teto de créditos na chamada")
        if self.task.spent_credits + cost > self.task.max_credits:
            raise RoutineStop("teto_creditos", f"{self.task.spent_credits} + {cost} passaria do teto {self.task.max_credits}",
                              spent=self.task.spent_credits, cost=cost, max=self.task.max_credits)  # fmt: skip

    def _queue_source(self) -> str:
        return "scene_video"

    def _queue_and_watch(self, report: dict) -> None:
        if not self.task.flow_project:
            raise RoutineStop("flow_project_ausente", "o modo completo exige o projeto do Flow esperado")
        expected = self._expected()
        with self.execution.step(
            "fila", export_id=self.state["export_id"], item_code=self.state["item_code"]
        ) as entry:
            run = self._existing_run(expected)
            if run is None:
                self._ceiling(expected["cost_credits"])
                run = self.api.create_queue(self.task.project_id, {
                    "export_id": self.state["export_id"], "item_codes": [self.state["item_code"]], "max_attempts": 1,
                    "expected": expected, "source": self._queue_source()})  # fmt: skip
                self._save(run_id=run["id"])
                entry["result"] = "criada"
            else:
                entry["result"] = "retomada (fila já existente da cena)"
            entry["ids"]["run_id"] = run["id"]
        while True:
            run = self.api.queue(self.state["run_id"])
            item = self._our_item(run)
            # Só inicia a fila pronta/pausada com o item esperando; em curso ou já terminada, só acompanha e avalia.
            if run["status"] in ("ready", "paused") and item["state"] == "waiting":
                self._start(run, expected)
            elif run["status"] in TURN_WAIT:  # retomada com a fila já aguardando a vez
                self._await_turn(run["id"])
            if self._watch() == "done":
                return
            # not_located com cópia autorizada: volta ao início com leitura nova (a mesma fila)

    def _existing_run(self, expected: dict) -> dict | None:
        if self.state.get("run_id"):
            run = self.api.queue(self.state["run_id"])
            if run["export_id"] != self.state["export_id"]:
                raise RoutineStop("fila_inconsistente", "a fila gravada é de outro pacote")
            self._exclusive_item(run)
            return run
        runs = self.api.runs(self.task.project_id)
        mine = [r for r in runs if r["export_id"] == self.state["export_id"] and r["status"] != "stopped"
                and any(i["item_code"] == self.state["item_code"] for i in r["items"])]  # fmt: skip
        if mine:  # a desta cena, criada antes de gravar o id (queda): adota a mais nova, não cria outra
            self._exclusive_item(mine[0])
            self._save(run_id=mine[0]["id"])
            return mine[0]
        busy = [r for r in runs if r["status"] in ("ready", "queued", "turn", "running", "paused")]
        if busy:
            raise RoutineStop("fila_ocupada", "há outra fila aberta no projeto", run_id=busy[0]["id"],
                              export_code=busy[0].get("export_code"))  # fmt: skip
        return None

    def _start(self, run: dict, expected: dict) -> None:
        item = self._exclusive_item(run)
        if run["status"] not in ("ready", "paused") or item["state"] != "waiting":
            raise RoutineStop("fila_parada", f"fila {run['status']}, item {item['state']}: decisão do agente",
                              run_id=run["id"], pause_reason=run.get("pause_reason"), item=item.get("status_label"))  # fmt: skip
        if any(a["may_have_spent"] for a in item["attempts"]):
            raise RoutineStop("tentativa_com_gasto", "o item já tem tentativa que pode ter gasto: não reinicia sozinho",
                              run_id=run["id"])  # fmt: skip
        self._ceiling(expected["cost_credits"])
        turn = self.api.flow_turn()
        active = turn.get("active") or {}
        others = [w for w in [active, *turn.get("waiting", [])] if w and w.get("run_id") != run["id"]]
        if others:
            # Vez global (F2-29): outra fila (de qualquer projeto) está ativa ou chegou antes. Pede a vez agora, com a
            # confirmação de gasto; a leitura que vale é a feita na vez, conferida pelo estúdio.
            with self.execution.step("vez", wait="vez", run_id=run["id"]) as entry:
                queued = self.api.queue_action(run["id"], {"action": "start", "expected_revision": run["revision"],
                                                           "confirm_spend": True, "flow_project": self.task.flow_project})  # fmt: skip
                entry["result"] = f"pedida: {queued['status_label']}"
            self._await_turn(run["id"])
            return
        with self.execution.step("leitura", wait="leitura", run_id=run["id"]) as entry:
            deadline = self.monotonic() + self.config.reading_timeout_s
            while True:
                run = self.api.queue(run["id"])
                self._exclusive_item(run)  # a leitura atual também precisa continuar sendo só desta cena
                seen = run.get("flow_seen") or {}
                problems = self._reading_problems(seen, expected) if seen else ["sem leitura"]
                if not problems:
                    started = self.api.queue_action(run["id"], {"action": "start", "expected_revision": run["revision"],
                                                                "confirm_spend": True, "flow_project": seen["flow_project"]})  # fmt: skip
                    entry["result"] = ("iniciada com a leitura conferida" if started["status"] == "running"
                                       else f"pedida: {started['status_label']}")  # fmt: skip
                    break
                if seen and problems != ["sem leitura"] and seen.get("cost_credits") is not None:
                    raise RoutineStop("leitura_divergente", "; ".join(problems), run_id=run["id"], seen=seen,
                                      expected=expected)  # fmt: skip
                if self.monotonic() > deadline:
                    raise RoutineStop("leitura_ausente", "a extensão não leu a caixa do Flow a tempo (extensão online?)",
                                      run_id=run["id"])  # fmt: skip
                self.sleep(self.config.poll_s)
        if started["status"] in TURN_WAIT:  # outra fila chegou entre a leitura e o início
            self._await_turn(run["id"])

    def _await_turn(self, run_id: str) -> None:
        """Espera a vez global; só a leitura feita na vez decide (o estúdio confere). Desfecho diferente de “começou”
        volta ao agente com o motivo; a fila continua como o estúdio a deixou (nada é retirado da espera aqui)."""
        with self.execution.step("vez", wait="vez", run_id=run_id) as entry:
            deadline = self.monotonic() + self.config.turn_timeout_s
            while True:
                run = self.api.queue(run_id)
                if run["status"] not in TURN_WAIT:
                    break
                if self.monotonic() > deadline:
                    raise RoutineStop("vez_esgotada", "a fila não recebeu a vez a tempo (continua aguardando a vez)",
                                      run_id=run_id, position=(run.get("turn") or {}).get("position"))  # fmt: skip
                self.sleep(self.config.poll_s)
            outcome = ((run.get("turn") or {}).get("outcome") or {}).get("code")
            entry["result"] = outcome or run["status"]
        if outcome in ("started", "followed_open_project"):
            return
        raise RoutineStop(TURN_STOPS.get(outcome or "", "fila_parada"), run.get("pause_reason") or f"fila {run['status']}",
                          run_id=run_id, turn_outcome=outcome)  # fmt: skip

    def _reading_problems(self, seen: dict, expected: dict) -> list[str]:
        problems = []
        if seen.get("flow_project") != self.task.flow_project:
            problems.append(f"projeto do Flow {seen.get('flow_project')} ≠ {self.task.flow_project}")
        if seen.get("agent_on"):
            problems.append("agente do Flow ligado")
        if seen.get("cost_credits") != expected["cost_credits"]:
            problems.append(f"custo lido {seen.get('cost_credits')} ≠ {expected['cost_credits']}")
        for key, value in (seen.get("settings") or seen.get("settings_seen") or {}).items():
            if key in expected and expected[key] != value:
                problems.append(f"{key}: lido {value} ≠ {expected[key]}")
        return problems

    def _watch(self) -> str:
        with self.execution.step(
            "acompanhamento", actor="provedor", wait="provedor", run_id=self.state["run_id"]
        ) as entry:
            deadline = self.monotonic() + self.config.run_timeout_s
            while True:
                run = self.api.queue(self.state["run_id"])
                item = self._our_item(run)
                last = item["attempts"][-1] if item["attempts"] else None
                if last:
                    if last["may_have_spent"] and self.state.get("charged_attempt") != last["id"]:
                        self.possible += run["expected"].get("cost_credits") or 0
                        self._save(charged_attempt=last["id"])
                    self._save(attempt_id=last["id"])
                    entry["ids"]["attempt_id"] = last["id"]
                if run["status"] in (
                    "done",
                    "stopped",
                    "paused",
                ):  # a fila para sozinha em incerto/não localizada
                    break
                if self.monotonic() > deadline:
                    raise RoutineStop("tempo_esgotado", "a fila não terminou a tempo", run_id=run["id"])
                self.sleep(self.config.poll_s)
            state = last["state"] if last else None
            entry["result"] = state
        if state == "done":
            return "done"
        if state == "uncertain":
            return self._verify(run, item)
        if state == "not_located":
            return self._not_located(run, item)
        raise RoutineStop("recusa" if state == "failed" else "tentativa_parada",
                          (last or {}).get("message") or item.get("blocked_reason") or f"fila {run['status']}",
                          run_id=run["id"], attempt_id=(last or {}).get("id"), state=state,
                          may_have_spent=(last or {}).get("may_have_spent"))  # fmt: skip

    def _verify(self, run: dict, item: dict) -> str:
        done = int(self.state.get("verifies", 0))
        if done >= self.config.max_verify:
            raise RoutineStop("incerto", f"envio incerto depois de {done} procura(s) sem reenvio", run_id=run["id"],
                              attempt_id=self.state.get("attempt_id"))  # fmt: skip
        with self.execution.step(
            "recuperacao", wait="recuperacao", run_id=run["id"], attempt_id=self.state.get("attempt_id")
        ) as entry:
            self.sleep(self.config.verify_wait_s)
            run = self.api.queue(run["id"])
            item = self._our_item(run)
            if "verify" not in item.get("actions", []):
                raise RoutineStop(
                    "incerto", "envio incerto sem a ação de procura disponível", run_id=run["id"]
                )
            self.api.item_action(
                run["id"], item["id"], {"action": "verify", "expected_revision": run["revision"]}
            )
            self._save(verifies=done + 1)
            entry["result"] = f"procura {done + 1} do mesmo envio (sem reenvio)"
        return self._watch()

    def _not_located(self, run: dict, item: dict) -> str:
        miss = (item.get("recovery") or {}).get("not_located") or {}
        if not self.task.allow_copy:
            raise RoutineStop("imagem_nao_localizada", item.get("blocked_reason") or "imagem não localizada no Flow",
                              run_id=run["id"], entity=miss.get("entity_name"), index=miss.get("index"),
                              reason=miss.get("reason"), actions=item.get("actions"))  # fmt: skip
        copies = int(self.state.get("copies", 0))
        if copies >= 6:
            raise RoutineStop(
                "imagem_nao_localizada", "cópias demais autorizadas nesta cena", run_id=run["id"]
            )
        with self.execution.step("recuperacao", wait="recuperacao", run_id=run["id"]) as entry:
            body = copy_request(run, item)
            if body is None:
                raise RoutineStop("imagem_nao_localizada", "A fila não oferece allow_copy para esta imagem.")
            self.api.item_action(run["id"], item["id"], body)
            self._save(copies=copies + 1)
            entry["result"] = f"cópia autorizada de {miss.get('entity_name')} (índice {miss.get('index')})"
        return "again"

    # ------------------------------------------------------------------ 7. resultado exato
    def _review(self) -> dict:
        with self.execution.step(
            "resultado", run_id=self.state["run_id"], attempt_id=self.state.get("attempt_id")
        ) as entry:
            run = AssetRunView.model_validate(self.api.queue(self.state["run_id"]))
            results = [GenerationResultView.model_validate(r) for r in self.api.results(self.task.project_id)]
            item = next(i for i in run.items if i.item_code == self.state["item_code"])
            task = ReviewTask(task_id=f"rotina:{self.task.project_id}:{self.task.block_id}:{self.state['attempt_id']}",
                              project_id=self.task.project_id, run_id=run.id, export_id=run.export_id,
                              export_code=run.export_code, item_code=self.state["item_code"],
                              block_id=item.block_id or "", attempt_id=self.state["attempt_id"])  # fmt: skip
            target = select_review_target(task, run, results)
            if isinstance(target, ReviewRefusal):
                raise RoutineStop(
                    "alvo_recusado", target.message, refusal=target.code, attempt_id=task.attempt_id
                )
            try:
                material = materialize(self.api, target, self.files.review_root, created_by=self.task.actor,
                                       now=datetime.now(UTC).isoformat())  # fmt: skip
            except ReviewStop as stop:
                raise RoutineStop(
                    stop.code, stop.message, folder=stop.path, result_id=target.result_id
                ) from None
            self._save(result_id=target.result_id)
            entry["ids"]["result_id"] = target.result_id
            entry["result"] = "releitura" if material.reread else "material publicado"
        return {"result_id": target.result_id, "sha256": target.sha256, "folder": material.folder,
                "reread": material.reread, "folha_densa": self._dense_sheet(Path(material.folder)),
                "note": "revisão e decisão ficam com o agente ou Coletex"}  # fmt: skip

    def _dense_sheet(self, folder: Path) -> dict:
        """Folha densa (0,2 s, com tempo) e lista de 6 itens ao lado do vídeo exato. Falha vira aviso: o material
        já está publicado e a revisão continua obrigatória (ver dramatika-revisao-de-cena)."""
        ffmpeg = self.config.ffmpeg or shutil.which("ffmpeg")
        if not ffmpeg or not (Path(ffmpeg).is_file() or shutil.which(ffmpeg)):
            return {"erro": "FFmpeg não encontrado: gere a folha densa à mão antes de revisar"}
        ffprobe = self.config.ffprobe or _ffprobe_for(ffmpeg)
        if not ffprobe:
            return {"erro": "ffprobe não encontrado: gere a folha densa à mão antes de revisar"}
        try:
            dense = dense_review_material(folder / VIDEO, folder, scene=self.state["item_code"], ffmpeg=ffmpeg,
                                          ffprobe=ffprobe)  # fmt: skip
        except (OSError, subprocess.SubprocessError) as exc:
            return {"erro": f"folha densa não gerada: {exc}"[:300]}
        return {"folha": str(dense.dense_path), "visao_geral": str(dense.overview_path), "lista": str(dense.checklist_path),
                "quadros": dense.frames, "tempo_nos_quadros": dense.timestamps}  # fmt: skip


def run_scene(api: StudioApi, task: SceneTask, files: RoutineFiles, **kw: Any) -> SceneOutcome:
    return SceneRoutine(api, task, files, **kw).run()


def run_batch(api: StudioApi, tasks: list[SceneTask], files: RoutineFiles, **kw: Any) -> list[SceneOutcome]:
    """Cenas em sequência; o gasto possível de cada cena soma no teto das seguintes; para na primeira exceção."""
    outcomes: list[SceneOutcome] = []
    spent = tasks[0].spent_credits if tasks else 0
    for task in tasks:
        outcome = run_scene(api, task.model_copy(update={"spent_credits": spent}), files, **kw)
        outcomes.append(outcome)
        spent += outcome.possible_credits
        if outcome.status == "excecao":
            break
    return outcomes
