"""Passos da análise (3A–3C) como passos de job: cada um devolve JSON e pode ser reaproveitado numa nova tentativa.

preparar → medir o áudio → transcrever → ler as imagens → sugerir blocos → escolher e extrair frames → pontos de
atenção → gravar para revisão → comparar com a referência.

Só "gravar" escreve no projeto, numa transação; cancelar antes disso não deixa nada no projeto. Transcrição
indisponível ou com falha não derruba a análise: os blocos e frames saem só das imagens e do áudio.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..domain.analysis import AnalysisParams
from ..domain.errors import InvalidOperation, ToolFailed, ToolUnavailable
from ..domain.jobs import JobView
from ..integrations import local_tools
from ..jobs.worker import Step, StepContext, StepUnavailable
from ..media.compat import media_file
from ..media.probe import find_ffmpeg, find_ffprobe, probe_media
from ..projects.service import get_workspace
from . import audio, boundaries, compare, frames, points, store, visual, voice

if TYPE_CHECKING:
    from .jobs import Handlers


def _with_voice(wav_path: str | None, segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Acrescenta às medidas de cada fala a evidência de voz (altura, fração vozeada, energia) do WAV da análise."""
    if not wav_path or not segments:
        return segments
    measures = voice.measure_segments(Path(wav_path), segments)
    return [
        {**s, "quality": {**(s.get("quality") or {}), **m}} for s, m in zip(segments, measures, strict=True)
    ]


def analysis_steps(handlers: Handlers, job: JobView, *, from_register: bool) -> list[Step]:
    settings, db, media_store = handlers.settings, handlers.db, handlers.store
    params = AnalysisParams(**job.params.get("analysis", {}))

    def target(ctx: StepContext) -> tuple[str | None, str | None, str]:
        if from_register:
            reg = ctx.outputs.get("register", {})
            return reg.get("project_id"), reg.get("media_id") if reg.get("created") else None, "initial"
        return job.params["project_id"], job.params["media_id"], job.params.get("mode", "initial")

    def skipped(ctx: StepContext) -> dict[str, Any] | None:
        project_id, media_id, _ = target(ctx)
        ctx.result.setdefault("project_id", project_id)
        if media_id is None:
            return {"skipped": "O vídeo já estava num projeto; nada foi analisado de novo."}
        return None

    def work_dir(ctx: StepContext) -> Path:
        project_id, _, _ = target(ctx)
        return media_store.project_dir(project_id) / "analysis" / job.id  # type: ignore[arg-type]

    # ------------------------------------------------------------ 1. preparar

    def prepare(ctx: StepContext) -> dict[str, Any]:
        if (skip := skipped(ctx)) is not None:
            return skip
        _, media_id, _ = target(ctx)
        ffmpeg = find_ffmpeg(settings)
        if ffmpeg is None:
            raise ToolUnavailable(
                "A análise precisa do FFmpeg, que não foi encontrado. Instale-o (ex.: winget install Gyan.FFmpeg) ou "
                "informe o caminho em alterlife.toml ([ferramentas] ffmpeg).",
                code="ffmpeg_missing",
            )
        path, _ = media_file(db, media_store, media_id)  # type: ignore[arg-type]
        info = probe_media(path, settings)
        tracks = info.audio_tracks
        if tracks and params.audio_track >= len(tracks):
            raise InvalidOperation(
                f"A trilha de áudio {params.audio_track + 1} não existe (o vídeo tem {len(tracks)}).",
                code="audio_track_missing",
            )
        wav = None
        if tracks:
            ctx.progress(0.3, "Extraindo o áudio…", force=True)
            wav = audio.extract_wav(
                ffmpeg,
                path,
                params.audio_track,
                work_dir(ctx) / "audio.wav",
                tracks=len(tracks),
                cancel=ctx.cancelled,
            )
        summary = info.summary()
        return {
            "media_path": str(path),
            "ffmpeg": ffmpeg,
            "wav_path": str(wav) if wav else None,
            "duration_us": info.duration_us,
            "fps": info.fps,
            "width": info.width,
            "height": info.height,
            "media": {**summary, "audio_track": params.audio_track if tracks else None},
        }

    def prepare_reusable(ctx: StepContext, output: dict[str, Any]) -> bool:
        if output.get("skipped"):
            return True
        return Path(output["media_path"]).is_file() and (
            output["wav_path"] is None or Path(output["wav_path"]).is_file()
        )

    # ------------------------------------------------------------ 2. áudio

    def measure_audio(ctx: StepContext) -> dict[str, Any]:
        prep = ctx.outputs["prepare"]
        if prep.get("skipped"):
            return {"skipped": True}
        if not prep["wav_path"]:
            return {"available": False, "reason": "O vídeo não tem trilha de áudio."}
        env = audio.envelope(Path(prep["wav_path"]))
        pauses = audio.find_pauses(env)
        return {"available": True, "envelope": env.to_json(), "pauses": [p.to_json() for p in pauses]}

    # ------------------------------------------------------------ 3. transcrever

    def transcribe(ctx: StepContext) -> dict[str, Any]:
        prep = ctx.outputs["prepare"]
        if prep.get("skipped"):
            return {"skipped": True}
        profile = params.transcription
        if profile == "none":
            return {"available": False, "profile": profile, "reason": "Transcrição desligada nesta análise."}
        if profile == "keep":
            project_id, _, _ = target(ctx)
            ws = get_workspace(db, media_store, project_id)  # type: ignore[arg-type]
            return {
                "available": bool(ws.segments),
                "profile": profile,
                "reason": None if ws.segments else "O projeto não tinha falas para manter.",
                "segments": _with_voice(
                    prep["wav_path"],
                    [
                        {
                            "start_us": s.start_us,
                            "end_us": s.end_us,
                            "text": s.text,
                            "words": None,
                            "quality": {},
                        }
                        for s in ws.segments
                    ],
                ),
                "language": ws.project.language,
                "method": {"tool": "falas atuais do projeto", "function": "", "model": None},
                "words_available": False,
                "notes": ["As falas atuais do projeto foram mantidas; nada foi transcrito de novo."],
            }
        if not prep["wav_path"]:
            return {
                "available": False,
                "profile": profile,
                "reason": "O vídeo não tem áudio para transcrever.",
            }
        ctx.progress(0.05, "Transcrevendo com o TVideo…", force=True)
        try:
            result = local_tools.run_tvideo_transcribe(
                settings,
                Path(prep["wav_path"]),
                duration_us=prep["duration_us"],
                profile=profile,
                language=params.speech_language,
                word_timestamps=True,
                cancel=ctx.cancelled,
            )
        except ToolUnavailable as exc:
            raise StepUnavailable(exc.message, code=exc.code, details={"profile": profile}) from exc
        except ToolFailed as exc:
            raise StepUnavailable(
                f"A transcrição falhou: {exc.message}", code=exc.code, details={"profile": profile}
            ) from exc
        return {
            "available": True,
            "profile": profile,
            "segments": _with_voice(
                prep["wav_path"],
                [
                    {
                        "start_us": s.start_us,
                        "end_us": s.end_us,
                        "text": s.text,
                        "words": s.words,
                        "quality": s.quality,
                    }
                    for s in result.segments
                ],
            ),
            "language": result.language,
            "language_source": "informado" if params.speech_language else "detectado pela ferramenta",
            "words_available": result.words_available,
            "words_requested": bool(result.method.get("word_timestamps_requested")),
            "words_unavailable_reason": result.method.get("word_timestamps_unavailable"),
            "notes": result.notes,
            "method": result.method,
            "elapsed_s": round(result.elapsed_s, 3),
            "peak_memory_bytes": result.peak_memory_bytes,
        }

    # ------------------------------------------------------------ 4. imagens

    def scan(ctx: StepContext) -> dict[str, Any]:
        prep = ctx.outputs["prepare"]
        if prep.get("skipped"):
            return {"skipped": True}
        result = visual.scan_video(
            prep["ffmpeg"],
            Path(prep["media_path"]),
            duration_us=prep["duration_us"],
            width=prep["width"],
            height=prep["height"],
            fps=prep["fps"],
            cancel=ctx.cancelled,
            progress=lambda f: ctx.progress(0.8 * f, "Lendo as imagens…"),
        )
        ctx.progress(0.85, "Conferindo as mudanças na taxa original…", force=True)
        result = visual.refine_changes(
            prep["ffmpeg"], Path(prep["media_path"]), result, prep["fps"], cancel=ctx.cancelled
        )
        return result.to_json()

    # ------------------------------------------------------------ 5. blocos

    def speech_of(ctx: StepContext) -> dict[str, Any]:
        out = ctx.outputs.get("transcribe", {})
        return (
            out if out.get("available") else {"available": False, "reason": out.get("reason"), "segments": []}
        )

    def suggest(ctx: StepContext) -> dict[str, Any]:
        prep = ctx.outputs["prepare"]
        if prep.get("skipped"):
            return {"skipped": True}
        speech = speech_of(ctx)
        pauses = [audio.Span(**p) for p in ctx.outputs["audio"].get("pauses", [])]
        result = boundaries.suggest_blocks(
            prep["duration_us"],
            visual.VisualScan.from_json(ctx.outputs["scan"]).changes,
            [(s["start_us"], s["end_us"]) for s in speech.get("segments", [])],
            pauses,
            min_us=int(params.min_block_s * 1_000_000),
            target_us=int(params.target_block_s * 1_000_000),
            max_us=int(params.max_block_s * 1_000_000),
        )
        return result.to_json()

    # ------------------------------------------------------------ 6. frames

    def pick_frames(ctx: StepContext) -> dict[str, Any]:
        prep = ctx.outputs["prepare"]
        if prep.get("skipped"):
            return {"skipped": True}
        scan_result = visual.VisualScan.from_json(ctx.outputs["scan"])
        plan = boundaries.BlockPlan.from_json(ctx.outputs["blocks"])
        interval = int(params.sample_interval_s * 1_000_000) if params.sample_interval_s else None
        # Onde há quadro de fato: o último quadro decodificável, não o fim (exclusivo) do contêiner. Calculado aqui,
        # e não no preparo, para uma tarefa antiga retomar daqui sem refazer os passos anteriores.
        ctx.progress(0.05, "Conferindo o último quadro do vídeo…", force=True)
        timeline = visual.video_timeline(
            find_ffprobe(settings), Path(prep["media_path"]), duration_us=prep["duration_us"], fps=prep["fps"]
        )
        selection = frames.select_frames(
            scan_result, plan, prep["duration_us"], interval_us=interval, last_frame_us=timeline.last_us
        )
        selection.params["frame_timeline"] = timeline.to_json()
        target_dir = work_dir(ctx) / "frames"
        if target_dir.exists():
            shutil.rmtree(target_dir)
        ctx.progress(0.1, f"Extraindo {len(selection.candidates)} frames…", force=True)
        extracted = visual.extract_frames(
            prep["ffmpeg"],
            Path(prep["media_path"]),
            [c.time_us for c in selection.candidates],
            target_dir,
            fps=prep["fps"],
            cancel=ctx.cancelled,
            timeline=timeline,
        )
        by_time = {e.time_us: e for e in extracted}
        project_dir = media_store.project_dir(target(ctx)[0])  # type: ignore[arg-type]
        merged: dict[int, dict[str, Any]] = {}
        for c in selection.candidates:
            t = timeline.snap(c.time_us)  # o mesmo arredondamento da extração: o instante do quadro extraído
            e = by_time[t]
            if t in merged:
                item = merged[t]
                item["reasons"] += [r for r in c.reasons if r not in item["reasons"]]
                item["block_position"] = item["block_position"] or c.block_position
                continue
            merged[t] = {
                "time_us": t,
                "reasons": list(c.reasons),
                "measures": c.measures,
                "group": c.group,
                "block_position": c.block_position,
                "relative_path": e.path.relative_to(project_dir).as_posix(),
                "sha256": e.sha256,
                "size_bytes": e.size_bytes,
                "width": e.width,
                "height": e.height,
            }
        return {"frames": [merged[t] for t in sorted(merged)], "selection": selection.to_json()}

    def frames_reusable(ctx: StepContext, output: dict[str, Any]) -> bool:
        if output.get("skipped"):
            return True
        project_dir = media_store.project_dir(target(ctx)[0])  # type: ignore[arg-type]
        return all((project_dir / f["relative_path"]).is_file() for f in output.get("frames", []))

    # ------------------------------------------------------------ 7. pontos

    def find_points(ctx: StepContext) -> dict[str, Any]:
        prep = ctx.outputs["prepare"]
        if prep.get("skipped"):
            return {"skipped": True}
        speech = speech_of(ctx)
        plan = boundaries.BlockPlan.from_json(ctx.outputs["blocks"])
        selection = frames.FrameSelection.from_json(ctx.outputs["frames"]["selection"])
        sounds: list[audio.Span] = []
        audio_out = ctx.outputs["audio"]
        if speech.get("available") and audio_out.get("available"):
            env = audio.AudioEnvelope.from_json(audio_out["envelope"])
            sounds = audio.sound_without_speech(
                env, [(s["start_us"], s["end_us"]) for s in speech["segments"]]
            )
        transcription = {
            "available": bool(speech.get("available")),
            "reason": speech.get("reason") or ctx.outputs.get("transcribe", {}).get("reason"),
            "words_requested": bool(speech.get("words_requested")),
            "words_unavailable_reason": speech.get("words_unavailable_reason"),
        }
        found = points.attention_points(
            prep["duration_us"],
            plan,
            selection,
            speech.get("segments", []),
            sounds=sounds,
            transcription=transcription,
        )
        return {"points": [p.to_json() for p in found], "sounds": [s.to_json() for s in sounds]}

    # ------------------------------------------------------------ 8. gravar

    def save(ctx: StepContext) -> dict[str, Any]:
        prep = ctx.outputs["prepare"]
        if prep.get("skipped"):
            return {"skipped": True}
        project_id, media_id, mode = target(ctx)
        speech = speech_of(ctx)
        transcribe_out = ctx.outputs.get("transcribe", {})
        if not speech.get("available"):
            speech = {
                "available": False,
                "reason": transcribe_out.get("reason"),
                "code": transcribe_out.get("code"),
                "profile": params.transcription,
            }
        scan_json = ctx.outputs["scan"]
        audio_out = ctx.outputs["audio"]
        limitations = [*scan_json.get("limitations", []), *ctx.outputs["blocks"].get("limitations", [])]
        if not audio_out.get("available"):
            limitations.append(audio_out.get("reason") or "Sem áudio.")
        elif audio_out["envelope"]["params"].get("range_db", 0) < audio.MIN_RANGE_DB:
            limitations.append(
                "O volume do áudio varia pouco (música ou ruído contínuo): pausas não puderam ser medidas."
            )
        timings = {s.step: s.duration_ms for s in handlers_steps(ctx) if s.duration_ms is not None}
        saved = store.save_analysis(
            db,
            media_store,
            project_id=project_id,  # type: ignore[arg-type]
            media_id=media_id,  # type: ignore[arg-type]
            job_id=job.id,
            mode=mode,
            params=params.summary(),
            media=prep["media"],
            speech=speech,
            audio={
                "available": audio_out.get("available", False),
                "reason": audio_out.get("reason"),
                "params": audio_out.get("envelope", {}).get("params", {}),
                "pauses": audio_out.get("pauses", []),
                "sounds_without_speech": ctx.outputs["points"].get("sounds", []),
            },
            visual={
                "params": scan_json["params"],
                "stats": scan_json["stats"],
                "changes": scan_json["changes"],
                "analysis_fps": scan_json["analysis_fps"],
                "selection": ctx.outputs["frames"]["selection"]["params"],
                "weak_blocks": ctx.outputs["frames"]["selection"]["weak_blocks"],
            },
            plan=ctx.outputs["blocks"],
            frames=ctx.outputs["frames"]["frames"],
            points=ctx.outputs["points"]["points"],
            limitations=limitations,
            timings=timings,
            actor=handlers.actor,
        )
        wav = prep.get("wav_path")
        if wav:
            Path(wav).unlink(missing_ok=True)
        ctx.result["project_id"] = project_id
        ctx.result["analysis_id"] = saved["run_id"]
        return saved

    def save_reusable(ctx: StepContext, output: dict[str, Any]) -> bool:
        return True

    # ------------------------------------------------------------ 9. comparar

    def compare_step(ctx: StepContext) -> dict[str, Any]:
        saved = ctx.outputs["save"]
        if saved.get("skipped"):
            return {"skipped": True}
        if saved["mode"] != "proposal":
            return {"skipped": "Projeto novo: ainda não há referência para comparar."}
        project_id = target(ctx)[0]
        ws = get_workspace(db, media_store, project_id)  # type: ignore[arg-type]
        run = store.get_run(db, saved["run_id"])
        source_url = next((m.source_url for m in ws.media if m.role == "original" and m.source_url), None)
        if source_url is None:
            source_url = next((i.source_url for i in ws.imports if i.source_url), None)
        report = compare.compare(
            reference_blocks=[
                {"start_us": b.source_start_us, "end_us": b.source_end_us, "state": b.review.state.value}
                for b in ws.blocks
            ],
            reference_segments=[
                {"start_us": s.start_us, "end_us": s.end_us, "text": s.text, "state": s.review.state.value}
                for s in ws.segments
            ],
            proposed_blocks=[(a, b) for a, b in run.blocks],
            proposed_boundaries=[b.model_dump() for b in run.boundaries],
            frames=[f.model_dump() for f in run.frames],
            speech={**run.speech, "segments": [s.model_dump() for s in run.segments]},
            points=[p.model_dump() for p in run.points],
            source_url=source_url,
        )
        report["timings_ms"] = run.timings
        store.set_comparison(db, saved["run_id"], report)
        return {"compared": True, "reference": report["reference"]["kind"]}

    def handlers_steps(ctx: StepContext):
        from ..jobs import service as jobs_service  # noqa: PLC0415

        return jobs_service.get_job(db, job.id).steps

    return [
        Step(
            "prepare",
            "Preparar a mídia (identificar e extrair o áudio)",
            prepare,
            weight=1,
            reusable=prepare_reusable,
        ),
        Step("audio", "Medir o áudio (pausas e volume)", measure_audio, weight=0.5),
        Step("transcribe", "Transcrever as falas (TVideo)", transcribe, weight=4),
        Step("scan", "Ler as imagens (mudanças, exposição, nitidez)", scan, weight=3),
        Step("blocks", "Sugerir blocos (limites com evidência)", suggest, weight=0.5),
        Step("frames", "Escolher e extrair os frames", pick_frames, weight=2, reusable=frames_reusable),
        Step("points", "Listar os pontos de atenção", find_points, weight=0.3),
        Step("save", "Gravar para revisão (nada é aprovado)", save, weight=0.5, reusable=save_reusable),
        Step("compare", "Comparar com a referência do projeto", compare_step, weight=0.5),
    ]
