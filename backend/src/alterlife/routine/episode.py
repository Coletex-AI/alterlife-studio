"""Execução do episódio por HTTP; decisões são exclusivamente rotas do Estúdio.

Reutiliza SceneRoutine para conferência, vez global, custo, início e recuperação. O estado
que decide retomadas fica no banco; arquivos locais são somente mídia/material de revisão.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from ..analysis.visual import _ffprobe_for
from .client import ApiError, StudioApi
from .engine import RoutineConfig, RoutineStop, SceneRoutine, SceneTask
from .episode_state import GATES, STAGES
from .frames import dense_review_material
from .records import RoutineFiles
from .recovery import limit_hit


class EpisodeFiles(RoutineFiles):
    def __init__(self, episode, code: str, kind: str):
        super().__init__(episode.root / code / kind)
        self.episode, self.code, self.kind = episode, code, kind

    def load_scene(self, block_id: str) -> dict:
        return dict(self.episode.state["scenes"][self.code].get(f"{self.kind}_routine") or {})

    def save_scene(self, block_id: str, state: dict) -> None:
        self.episode.state["scenes"][self.code][f"{self.kind}_routine"] = dict(state)
        self.episode.save()


class EpisodeScene(SceneRoutine):
    def __init__(self, *args, image: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.image = image

    def _default_choice(self) -> None:
        # A rotina por cena pode aprovar a revisão que ela cria; a do episódio NUNCA aprova.
        return

    def _queue_source(self) -> str:
        return "scene_image" if self.image else super()._queue_source()

    def _expected(self) -> dict:
        if self.image:
            return {"mode": "Imagem", "aspect": "9:16", "count": 1, "model": "Nano Banana Pro", "cost_credits": 0}
        return super()._expected()
    def _our_item(self, run: dict) -> dict:
        item = super()._our_item(run)
        if limit_hit(run) and run.get("flow_project") == self.task.flow_project:
            if run["status"] not in ("done", "stopped"):
                self.api.queue_action(run["id"], {"action": "stop", "expected_revision": run["revision"]})
            raise RoutineStop("limite_imagens_flow", "Flow chegou ao limite de imagens. Troque a conta/projeto, autorize allow_copy e retome; os itens concluídos não serão repetidos.", run_id=run["id"])
        return item

    def _verify(self, run: dict, item: dict) -> str:
        raise RoutineStop("item_nao_voltou", "O item não voltou. Na Fila do Flow, procure a mesma tentativa; retome depois da recuperação. Não envie nem gere outra cópia.", run_id=run["id"], attempt_id=self.state.get("attempt_id"))

    def _existing_run(self, expected: dict) -> dict | None:
        if self.state.get("run_id"):
            run = self.api.queue(self.state["run_id"])
            item = self._our_item(run)
            if limit_hit(run) and run.get("flow_project") != self.task.flow_project:
                if any(a["may_have_spent"] for a in item["attempts"]):
                    raise RoutineStop("troca_conta_incerta", "Troca de conta com envio possivelmente gasto: procure a tentativa anterior; não reenvie.", run_id=run["id"])
                if run["status"] != "stopped":
                    self.api.queue_action(run["id"], {"action": "stop", "expected_revision": run["revision"]})
                for key in ("run_id", "attempt_id", "result_id", "verifies", "copies"):
                    self.state.pop(key, None)
                self._save()
        return super()._existing_run(expected)

    def frame_package(self) -> dict:
        exports = self.api.exports(self.task.project_id)
        export = next((e for e in exports if e.get("media_kind") == "image" and e.get("frame") == "inicio" and not e.get("superseded_by") and any(i["block_id"] == self.task.block_id and not i.get("stale_reason") for i in e["items"])), None)
        if export is None:
            export = self.api.create_export(self.task.project_id, {"media_kind": "image", "frame": "inicio", "block_ids": [self.task.block_id], "mode": "adaptation"})
        item = next(i for i in export["items"] if i["block_id"] == self.task.block_id)
        if self.state.get("export_id") != export["id"]:
            self.state = {}
        self._save(export_id=export["id"], export_code=export["code"], item_code=item["code"])
        return self._confer(export, item, step="conferencia_quadro", stop="conferencia_quadro_divergente", video_mode=None, required=self.task.required_lines)

    def generate(self) -> list[str]:
        report = self.frame_package() if self.image else self._package()
        try:
            self._queue_and_watch(report)
        except RoutineStop:
            if self.state.get("run_id"):
                run = self.api.queue(self.state["run_id"])
                if limit_hit(run):
                    raise RoutineStop("limite_imagens_flow", "Flow chegou ao limite de imagens. Troque a conta/projeto no Estúdio; autorize allow_copy e retome sem repetir itens concluídos.", run_id=run["id"]) from None
            raise
        run = self.api.queue(self.state["run_id"])
        item = self._our_item(run)
        attempt = next((a for a in item["attempts"] if a["id"] == self.state.get("attempt_id")), None)
        ids = [r["result_id"] for r in (attempt or {}).get("results", []) if r.get("result_id")]
        if len(ids) != 1:
            raise RoutineStop("item_nao_voltou", "Resultado incompleto: procure a mesma tentativa na fila; não reenvie.", run_id=run["id"], attempt_id=self.state.get("attempt_id"), results=ids)
        self._save(result_ids=ids)
        return ids


class EpisodeRoutine:
    def __init__(self, api: StudioApi, project_id: str, root: Path, config: RoutineConfig | None = None, sleep=time.sleep, monotonic=time.monotonic):
        self.api, self.project_id, self.root = api, project_id, root
        self.config = config or RoutineConfig()
        self.sleep, self.monotonic = sleep, monotonic
        self.path = f"/api/projects/{project_id}"
        self.state = api.get(self.path + "/episode")

    def save(self) -> None:
        fields = ("stage", "completed", "waiting", "scenes", "effects")
        self.state = self.api.post(self.path + "/episode/checkpoint", {"expected_revision": self.state["revision"], **{k: self.state[k] for k in fields}})

    def stop(self, code: str, message: str, **data) -> None:
        self.state["waiting"] = {"code": code, "message": message, **data}
        self.save()

    def _select(self, kind: str) -> None:
        results = {r["id"]: r for r in self.api.results(self.project_id)}
        for scene in self.state["scenes"].values():
            candidates = scene.get("frame" if kind == "quadros" else "video") or []
            approved = [r for r in candidates if results.get(r, {}).get("status") == "approved"]
            scene["selected_frame" if kind == "quadros" else "selected_video"] = approved[0] if len(approved) == 1 else None

    def gate(self, key: str) -> bool:
        if key != "postar":
            self._select(key)
        decision = self.state["decisions"].get(key)
        ids = [s.get("selected_frame" if key == "quadros" else "selected_video") for s in self.state["scenes"].values()] if key != "postar" else [self.state["effects"].get("edit_render")]
        if decision and decision["targets"] == ids:
            if key == "postar":
                render = self.api.get(f"/api/edit-renders/{ids[0]}")
                if render["status"] == "pronto_para_postar" and render["file_ok"]:
                    return True
            else:
                results = {r["id"]: r for r in self.api.results(self.project_id)}
                valid = all(results.get(r, {}).get("status") == "approved" for r in ids)
                if key == "quadros":
                    valid = valid and all(self.api.result_identity(r)["approved_now"] and self.api.result_identity(r)["passed"] for r in ids)
                else:
                    valid = valid and all(not results[r]["stale"] for r in ids)
                    timeline = self.api.get(self.path + "/timeline")
                    valid = valid and timeline["snapshots"]["adaptation"] == decision.get("snapshot")
                if valid:
                    return True
        extra = {}
        if key == "quadros":
            results = {r["id"]: r for r in self.api.results(self.project_id)}
            rejected = [code for code, scene in self.state["scenes"].items() if any(results.get(r, {}).get("status") == "rejected" for r in scene.get("frame", [])) and not scene.get("selected_frame")]
            if rejected:
                self.stop("quadro_rejeitado", "Quadro A rejeitado: " + ", ".join(rejected) + ". Use episodio <projeto> refazer Cxx --motivo … --prompt-patch …; revise o patch e retome para gerar uma imagem.", gate=key, scenes=rejected)
                return False
        if key == "videos":
            timeline = self.api.get(self.path + "/timeline")
            extra = {"junctions": timeline["new_junctions"], "blockers": timeline["final_blockers"]}
        self.stop("aprovacao_pendente", GATES[key] + ": revise e registre a decisão no Estúdio.", gate=key, **extra)
        return False

    def run(self, until: str = "edicao") -> dict:
        try:
            if self.state["stage"] == "preparo":
                self.preparo()
            # A aprovação do roteiro pode ter mudado mesmo depois de um checkpoint concluído.
            self.roteiro()
            if self.state["effects"].get("edit_render"):
                editing = self.api.get(self.path + "/editing")
                render = self.api.get("/api/edit-renders/" + self.state["effects"]["edit_render"])
                if editing["plan"]["revision"] != render["plan_revision"]:
                    self.state["completed"] = [s for s in self.state["completed"] if s != "edicao"]
                    for key in ("edit_job", "edit_render"):
                        self.state["effects"].pop(key, None)
                    self.state["decisions"].pop("postar", None)
                    self.save()
            for stage in STAGES[:STAGES.index(until) + 1]:
                self.state["stage"] = stage
                if stage == "videos" and not self.gate("quadros"):
                    return self.state
                if stage == "final" and not self.gate("videos"):
                    return self.state
                if stage not in self.state["completed"]:
                    self.state["waiting"] = None
                    self.save()
                    getattr(self, stage)()
                    self.state["completed"].append(stage)
                    self.save()
                if stage == "identidade" and not self.gate("quadros"):
                    return self.state
                if stage == "revisao" and not self.gate("videos"):
                    return self.state
                if stage == "edicao" and not self.gate("postar"):
                    return self.state
        except RoutineStop as exc:
            self.stop(exc.code, exc.message, **exc.data)
        except ApiError as exc:
            self.stop(exc.code, exc.message, path=exc.path)
        except (OSError, subprocess.SubprocessError) as exc:
            self.stop("material_indisponivel", f"Material local indisponível: {exc}; corrija e retome a mesma etapa.")
        return self.state

    def preparo(self) -> None:
        if self.state["effects"].get("preparation") and "preparo" not in self.state["completed"]:
            raise RoutineStop("preparo_incompleto", "No projeto, clique em Novo episódio e envie o mesmo roteiro para continuar o preparo.")

    def roteiro(self) -> None:
        view = self.api.get(self.path + "/authored-script")
        script = view.get("approved")
        if not script:
            raise RoutineStop("roteiro_nao_aprovado", "Aprove o roteiro autoral no Estúdio antes de iniciar.")
        if view.get("approved_changes"):
            raise RoutineStop("fonte_alterada", "Fontes do roteiro aprovado mudaram: revise no Estúdio.")
        if self.state["effects"].get("script_revision") not in (None, script["revision"]):
            raise RoutineStop("roteiro_alterado", "A revisão aprovada mudou durante o episódio; confira as cenas antes de continuar.")
        board = {e["position"]: e for e in self.api.prompts_board(self.project_id)["entries"]}
        for pos, scene in enumerate(script["scenes"], 1):
            missing = [k for k in ("where", "what", "starts", "ends", "camera", "cast") if not scene.get(k)]
            if missing:
                raise RoutineStop("lista_obrigatoria", f"C{pos:02}: falta no roteiro aprovado: {', '.join(missing)}.")
            entry = board.get(pos)
            if not entry or not entry.get("prompt"):
                raise RoutineStop("roteiro_producao_ausente", f"C{pos:02}: falta roteiro de produção materializado.")
            code = f"C{pos:02}"
            self.state["scenes"].setdefault(code, {"block_id": entry["block_id"], "prompt_id": entry["prompt"]["id"], "prompt_revision": entry["prompt"]["revision"], "starts": scene["starts"], "ends": scene["ends"]})
        self.state["effects"]["script_revision"] = script["revision"]

    def objetos(self) -> None:
        # O aceite do roteiro já materializa seus objetos e vínculos; não cria uma segunda Biblioteca.
        pipe = self.api.pipeline(self.project_id)
        for scene in pipe["scenes"]:
            for stage in scene["stages"]:
                if stage["key"] == "biblioteca" and stage["status"] in ("bloqueado", "escolha"):
                    raise RoutineStop("objetos_pendentes", stage["summary"], details=stage["details"])
        self.state["effects"]["objects"] = "Objetos e vínculos do roteiro aprovado conferidos na Biblioteca."

    def _generate(self, image: bool) -> None:
        config = self.state.get("config")
        if not config:
            raise RoutineStop("teto_ausente", "Registre no projeto o teto do episódio e o projeto do Flow antes da fila.")
        kind = "frame" if image else "video"
        for code in list(self.state["scenes"]):
            scene = self.state["scenes"][code]
            if scene.get(kind):
                continue
            prompt = self.api.prompt(scene["prompt_id"])
            if prompt["review"]["state"] != "approved":
                raise RoutineStop("prompt_pendente", f"{code}: revise o roteiro de produção {prompt['revision']} no Estúdio; a esteira não aprova.")
            if not image and not prompt.get("video_reference_choice"):
                raise RoutineStop("imagens_video_pendentes", f"{code}: escolha as imagens do vídeo no Estúdio (a esteira não decide nem aprova revisões).")
            credits = self.api.get(self.path + "/episode")["credits"]
            task = SceneTask(project_id=self.project_id, block_id=scene["block_id"], mode="completo", export_model=config["model"], required_lines=config["required_lines"], max_credits=config["ceiling"], spent_credits=credits["spent"], flow_project=config["flow_project"], allow_copy=config["allow_copy"])
            routine = EpisodeScene(self.api, task, EpisodeFiles(self, code, kind), self.config, sleep=self.sleep, monotonic=self.monotonic, image=image)
            ids = routine.generate()
            self.state["scenes"][code][kind] = ids
            self.save()

    def quadros(self) -> None:
        self._generate(True)

    def identidade(self) -> None:
        for code in list(self.state["scenes"]):
            scene = self.state["scenes"][code]
            folder = self.root / code / "identidade"
            folder.mkdir(parents=True, exist_ok=True)
            sheets = []
            for result in scene["frame"]:
                sheet = self.api.result_identity(result)
                path = folder / f"{result}.jpg"
                if not path.exists():
                    path.write_bytes(self.api._call("GET", sheet["sheet_url"]).content)
                sheets.append({"result_id": result, "url": sheet["sheet_url"], "file": str(path)})
            scene["identity"] = sheets
            scene["warnings"] = ["Confira o estado INICIAL no Quadro A, não o estado final.", "Começa: " + scene["starts"], "Termina: " + scene["ends"]]
            self.save()

    def videos(self) -> None:
        self._generate(False)

    def revisao(self) -> None:
        ffmpeg = self.config.ffmpeg or shutil.which("ffmpeg")
        ffprobe = self.config.ffprobe or (_ffprobe_for(ffmpeg) if ffmpeg else None)
        if not ffmpeg or not ffprobe:
            raise RoutineStop("ffmpeg_ausente", "Instale FFmpeg/ffprobe para a revisão densa de 0,2 s.")
        for code in list(self.state["scenes"]):
            scene = self.state["scenes"][code]
            if scene.get("review"):
                continue
            folder = self.root / code / "revisao" / scene["video"][0]
            folder.mkdir(parents=True, exist_ok=True)
            video = folder / "video.mp4"
            if not video.exists():
                self.api.download_result(scene["video"][0], video, 500 * 1024 * 1024)
            dense = dense_review_material(video, folder, scene=code, ffmpeg=ffmpeg, ffprobe=ffprobe)
            self.state["scenes"][code]["review"] = {"sheet": str(dense.dense_path), "frames": dense.frames, "timestamps": dense.timestamps, "interval_s": 0.2}
            self.save()

    def _job(self, key: str, url: str, body: dict) -> None:
        job_id = self.state["effects"].get(key)
        if not job_id:
            job_id = self.api.post(url, body, ok=(202,))["job_id"]
            self.state["effects"][key] = job_id
            self.save()
        deadline = self.monotonic() + self.config.run_timeout_s
        while True:
            job = self.api.get(f"/api/jobs/{job_id}")
            if job["status"] == "succeeded":
                return
            if job["status"] in ("failed", "cancelled"):
                raise RoutineStop("render_parado", f"Render {job_id}: {job['status']}; veja a tarefa no Estúdio.", job_id=job_id)
            if self.monotonic() > deadline:
                raise RoutineStop("render_espera", f"Render {job_id} continua no Estúdio; retome sem criar outro.", job_id=job_id)
            self.sleep(self.config.poll_s)

    def final(self) -> None:
        timeline = self.api.get(self.path + "/timeline")
        if not any(o["kind"] == "final" and o["current"] for o in timeline["outputs"]):
            decision = self.state["decisions"]["videos"]
            self.api.post(self.path + "/assembly/final", {"expected_timeline_sha256": decision["timeline_sha256"], "acknowledged_junctions": decision["acknowledged_junctions"]}, ok=(201,))
        timeline = self.api.get(self.path + "/timeline")
        self._job("final_job", self.path + "/assembly/final-mp4", {"expected_snapshot_sha256": timeline["snapshots"]["adaptation"]})
        outputs = self.api.get(self.path + "/timeline")["outputs"]
        final = next(o for o in outputs if o["kind"] == "final_mp4" and o["current"])
        self.state["effects"]["final_output"] = final["id"]

    def edicao(self) -> None:
        view = self.api.get(self.path + "/editing")
        if not view["plan"]:
            draft = self.api.get(self.path + "/editing/draft")
            view = self.api._call("PUT", self.path + "/editing/plan", {"expected_revision": 0, "plan": draft["plan"], "note": "Rascunho da esteira; revisar antes de postar."}).json()
        self._job("edit_job", self.path + "/editing/renders", {"expected_revision": view["plan"]["revision"]})
        view = self.api.get(self.path + "/editing")
        render = next(r for r in view["renders"] if r["job_id"] == self.state["effects"]["edit_job"])
        self.state["effects"]["edit_render"] = render["id"]
