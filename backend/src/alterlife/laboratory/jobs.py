"""L20: fila durável existente, download vTower/proxy → quadros/Whisper → proposta fundamentada."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

from ..agents.router import RoutedModel
from ..config import Settings
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict, ToolFailed, ToolUnavailable
from ..domain.jobs import JobView
from ..imports.url import validate_public_url
from ..integrations.local_tools import locate
from ..jobs import service as jobs
from ..jobs.process import run_process
from ..jobs.worker import Step, StepContext
from ..storage.database import Database
from .link_analysis import analisar
from .material import _obter_caminho_ffmpeg, _obter_python_extrator
from .service import (
    PropostaExistente,
    get_connection,
    init_laboratory_db,
    obter_referencia,
    salvar_ficha_proposta,
    utc_iso_now,
)


def _lab_python(settings: Settings) -> str:
    """Python com faster-whisper e Pillow para o material do Laboratório. Ordem: o ambiente de pesquisa já conhecido;
    o ambiente do TVideo (tem os dois e vem na entrega completa, em ``ferramentas/``); por último o do estúdio."""
    found = _obter_python_extrator()
    if found != sys.executable:
        return found
    tvideo = locate(settings, "tvideo").python
    return str(tvideo) if tvideo is not None else found


KIND = "laboratory_link_analysis"
UNAVAILABLE = "laboratory_link_unavailable"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def download_dir(settings: Settings, url: str) -> Path:
    return settings.data_dir / "lab-downloads" / _hash(url)


def check_download_allowed(settings: Settings, url: str) -> None:
    marker = download_dir(settings, url) / "download-status.json"
    if marker.is_file() and json.loads(marker.read_text(encoding="utf-8")).get("definitivo"):
        raise InvalidOperation("Post apagado, privado ou indisponível definitivamente: não tentar novamente.", code=UNAVAILABLE)


def _key(settings: Settings, ref_id: int, url: str) -> str:
    return _hash(f"{settings.laboratory_db_path.resolve()}:{ref_id}:{url}")


def latest_job(db: Database, settings: Settings, codigo: str) -> JobView | None:
    init_laboratory_db(settings.laboratory_db_path)
    with get_connection(settings.laboratory_db_path) as conn:
        ref = obter_referencia(conn, codigo)
        if ref is None:
            raise NotFound("Referência não encontrada.")
    if not ref.url_publica:
        return None
    key = _key(settings, ref.id, validate_public_url(ref.url_publica))
    with db.read() as conn:
        row = conn.execute("SELECT id FROM jobs WHERE kind=? AND idempotency_key=?", (KIND, key)).fetchone()
    return jobs.get_job(db, row["id"]) if row else None


def enqueue(db: Database, settings: Settings, codigo: str) -> JobView:
    init_laboratory_db(settings.laboratory_db_path)
    with get_connection(settings.laboratory_db_path) as conn:
        ref = obter_referencia(conn, codigo)
        if ref is None:
            raise NotFound("Referência não encontrada.")
        if ref.tem_ficha:
            raise RevisionConflict("Já existe uma ficha: análise não iniciada, proposta preservada.")
    url = validate_public_url(ref.url_publica)
    check_download_allowed(settings, url)
    driver = settings.workspace_root / "pesquisa" / "lab-baixar" / "baixar.py"
    location = locate(settings, "vtower")
    if not driver.is_file() or location.problem or location.python is None:
        raise ToolUnavailable("Configure vTower e pesquisa/lab-baixar/baixar.py (cookies/proxies); nada foi enviado.")
    return jobs.enqueue_job(db, kind=KIND, project_id=None, input_revision=None,
        idempotency_key=_key(settings, ref.id, url),
        params={"referencia_id": ref.id, "codigo": ref.codigo, "url": url})[0]


class LinkAnalysisHandlers:
    def __init__(self, db: Database, settings: Settings, actor: str):
        self.db, self.settings, self.actor = db, settings, actor

    def as_dict(self):
        return {KIND: self.steps}

    def steps(self, job: JobView) -> list[Step]:
        settings = self.settings
        params = job.params
        out = settings.data_dir / "leituras" / f"link-{params['referencia_id']}-{job.id}"
        video = download_dir(settings, params["url"]) / "video.mp4"

        def preserved():
            with get_connection(settings.laboratory_db_path) as conn:
                ref = obter_referencia(conn, params["codigo"])
            if ref is None:
                raise NotFound("Referência removida durante análise.")
            if ref.tem_ficha:
                raise RevisionConflict("Uma ficha já existe: preservada, sem sobrescrita.")
            if validate_public_url(ref.url_publica) != params["url"]:
                raise RevisionConflict("Link mudou durante análise; resultado não aplicado.")

        def download(ctx: StepContext):
            preserved()
            check_download_allowed(settings, params["url"])
            location = locate(settings, "vtower")
            if location.problem or location.python is None or location.folder is None:
                raise ToolUnavailable("vTower não disponível.")
            video.parent.mkdir(parents=True, exist_ok=True)
            proc = run_process([str(location.python), "-B", "-X", "utf8", str(Path(__file__).with_name("download_runner.py")),
                str(settings.workspace_root / "pesquisa" / "lab-baixar" / "baixar.py"), str(location.folder),
                params["url"], str(video)], timeout_s=settings.download_timeout_s, cancel=ctx.cancelled)
            if proc.returncode:
                # Não publicar stderr que possa conter segredo do proxy ou cookie.
                raise ToolFailed("Baixador vTower não concluiu; confira arquivos/cookies/proxies locais.")
            marker = video.parent / "download-status.json"
            got = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else {}
            if not got.get("sucesso"):
                raise ToolFailed(got.get("erro", "Download sem vídeo."), code=UNAVAILABLE if got.get("definitivo") else "laboratory_download_failed")
            return {"video": str(video), "download_s": round(proc.duration_s, 3), "proxy": got.get("proxy"),
                    "tentativas": got.get("tentativas"), "reaproveitado": got.get("reaproveitado", False)}

        def material(ctx: StepContext):
            preserved()
            out.mkdir(parents=True, exist_ok=True)
            python = str(settings.laboratory_python) if settings.laboratory_python else _lab_python(settings)
            ffmpeg = settings.ffmpeg_path or _obter_caminho_ffmpeg()
            probe_name = "ffprobe.exe" if sys.platform == "win32" else "ffprobe"
            ffprobe = str(Path(ffmpeg).with_name(probe_name)) if Path(ffmpeg).is_file() else shutil.which("ffprobe")
            if not ffprobe:
                raise ToolUnavailable("FFprobe ausente; duração não será estimada por quadros.")
            proc = run_process([python, "-B", "-X", "utf8", str(Path(__file__).with_name("media_runner.py")), str(video),
                str(out), settings.tvideo_model, ffmpeg, ffprobe], timeout_s=settings.transcription_timeout_s,
                cancel=ctx.cancelled, env={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
            if proc.returncode:
                raise ToolFailed("Extração/Whisper local falhou: " + proc.stderr_tail[-1000:])
            info = json.loads((out / "material_info.json").read_text(encoding="utf-8"))
            return {"material": str(out), "duracao_s": info["duracao_s"], "quadros": info["total_quadros"],
                    "segmentos": info["total_segmentos"], "extracao_s": info["extracao_s"], "asr_s": info["asr_s"]}

        def proposal(ctx: StepContext):
            preserved()
            model = RoutedModel(self.db, "laboratory_analysis", actor=self.actor, request_id=job.id)
            proposta = analisar(params["codigo"], out, model,
                lambda n, msg: ctx.progress(n, msg, force=True), ctx.check_cancel)
            ctx.check_cancel()
            proposal_file = out / "analise.json"
            proposta.origem_sessao = f"L20 automática · {model.nome}"
            proposta.origem_arquivo = str(proposal_file)
            proposta.origem_hash = hashlib.sha256(proposal_file.read_bytes()).hexdigest()
            # Ficha e vínculo com material na mesma transação; trava impede a corrida com outro proponente.
            with get_connection(settings.laboratory_db_path) as conn:
                conn.execute("BEGIN IMMEDIATE")
                preserved()
                try:
                    ficha = salvar_ficha_proposta(conn, proposta, commit=False)
                except PropostaExistente as exc:
                    raise RevisionConflict(str(exc)) from exc
                ref = obter_referencia(conn, params["codigo"])
                dados = {**ref.dados_analise_json, "analise_link": {"job_id": job.id, "url": params["url"],
                    "duracao_s": ctx.outputs["lab_material"]["duracao_s"], "step_s": 0.2,
                    "arquivo": str(proposal_file), "sha256": proposta.origem_hash}}
                conn.execute("UPDATE referencias SET estado='analise_disponivel', caminho_dados_analise=?, "
                             "dados_analise_json=?, atualizado_em=? WHERE id=?", (str(out), json.dumps(dados, ensure_ascii=False),
                             utc_iso_now(), params["referencia_id"]))
            ctx.result.update(codigo=params["codigo"], ficha_id=ficha.id, material=str(out), estado_revisao="proposta")
            return {"ficha_id": ficha.id}

        return [
            Step("lab_download", "Baixar pelo vTower + proxy", download, network=True, manual_resume=True,
                 reusable=lambda ctx, got: Path(got.get("video", "")).is_file()),
            Step("lab_material", "Quadros 0,2 s e Whisper local", material, manual_resume=True,
                 reusable=lambda ctx, got: (Path(got.get("material", "")) / "material_info.json").is_file()),
            Step("lab_proposal", "Inspecionar evidências e salvar proposta", proposal, network=True, manual_resume=True, weight=4),
        ]
