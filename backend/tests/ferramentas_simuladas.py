"""Pastas falsas de vTower e TVideo para os testes (SIMULADAS: não são as ferramentas reais do usuário)."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path


def fake_tvideo(root: Path, segments: list[dict], language: str = "pt") -> Path:
    """TVideo SIMULADO: ``transcribe_audio`` devolve ``segments`` fixos (formato do piloto). Modelo "lento" dorme;
    modelo "ausente" falha como modelo não encontrado. Traz arquivos falsos dos modelos "base" e "lento"."""
    (root / "app").mkdir(parents=True, exist_ok=True)
    (root / "app" / "__init__.py").write_text("")
    (root / "app" / "transcricao.py").write_text(
        textwrap.dedent(
            f'''
            """TVideo SIMULADO para testes: devolve falas fixas; não roda Whisper."""
            import json, os, time

            SEGMENTS = json.loads({json.dumps(json.dumps(segments))})

            def transcribe_audio(audio_path, model="base", language=None, word_timestamps=False):
                if not os.path.exists(audio_path):
                    raise FileNotFoundError(audio_path)
                if model == "lento":
                    time.sleep(60)
                if model == "ausente":
                    raise RuntimeError("LocalEntryNotFoundError: not found locally")
                segs = []
                for s in SEGMENTS:
                    item = dict(s)
                    if not word_timestamps:
                        item.pop("words", None)
                    segs.append(item)
                return {{"segments": segs, "language": language or {language!r}, "source": "whisper", "full_text": ""}}
            '''
        ),
        encoding="utf-8",
    )
    # Modelos "presentes" (arquivos falsos): o estúdio só chama o TVideo com o modelo no computador.
    (root / "models").mkdir(exist_ok=True)
    for name in ("base", "lento"):
        (root / "models" / f"{name}.pt").write_bytes(b"modelo simulado")
    return root


# Registro do que o vTower simulado recebeu (só quando a variável aponta para um arquivo do teste).
VTOWER_RECORD_ENV = "ALTERLIFE_TESTE_VTOWER_REGISTRO"

VTOWER_REAL_CONTRACT = '''
"""vTower SIMULADO com o CONTRATO REAL do vTower instalado (revisão Windows de 7509e66, backend/vtower/downloader.py):

    def baixar(url: str, destino: Path, formato: str = FORMATO_PADRAO,
               *, cookiefile: Path | None = None, referer: str | None = None,
               on_progress=None, ydl_factory=None) -> ResultadoDownload

- ``destino`` é o ARQUIVO final e precisa ser Path: ``destino.parent.mkdir(...)`` (texto falha com AttributeError);
- o yt-dlp grava em ``destino.parent / destino.stem`` + extensão e o produzido é renomeado para ``destino``;
- sem ``cookiefile`` (ou None), usa ``~/vTower/.vtower/cookies.txt`` se existir.
Não acessa a internet: "baixa" copiando um vídeo local. NÃO lê o arquivo padrão de cookies.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

FORMATO_PADRAO = "bv*+ba/b"
FONTE = __FONTE__
TITULO = __TITULO__


@dataclass
class ResultadoDownload:
    arquivo: Path
    titulo: str | None
    id: str | None
    webpage_url: str


def _registrar(dados):
    alvo = os.environ.get("ALTERLIFE_TESTE_VTOWER_REGISTRO")
    if alvo:
        Path(alvo).write_text(json.dumps(dados), encoding="utf-8")


def _contar(nome):
    alvo = os.environ.get("ALTERLIFE_TESTE_CHAMADAS")
    if alvo:
        with open(alvo, "a", encoding="utf-8") as handle:
            handle.write(nome + "\\n")


def baixar(url: str, destino: Path, formato: str = FORMATO_PADRAO,
           *, cookiefile: Path | None = None, referer: str | None = None,
           on_progress=None, ydl_factory=None) -> ResultadoDownload:
    destino.parent.mkdir(parents=True, exist_ok=True)
    cfile = cookiefile
    if cfile is None:
        padrao = Path.home() / "vTower" / ".vtower" / "cookies.txt"
        if padrao.is_file():
            cfile = padrao
    opts = {"format": formato, "outtmpl": str(destino.parent / destino.stem) + ".%(ext)s"}
    if cfile is not None:
        opts["cookiefile"] = str(cfile)
    registro = {"opts": opts, "destino": str(destino), "tipo_destino": type(destino).__name__,
                "tipo_cookiefile": type(cookiefile).__name__}
    if cookiefile is not None:
        # Só o arquivo passado explicitamente é lido (como o yt-dlp leria); o padrão nunca é aberto aqui.
        linhas = Path(cookiefile).read_text(encoding="utf-8").splitlines()
        registro["cookies_no_arquivo"] = len([l for l in linhas if l.strip() and not l.startswith("#")])
    _registrar(registro)
    _contar("vtower")
    if "login" in url:
        raise RuntimeError("ERROR: [TikTok] 123: This video requires login. Use --cookies for the authentication.")
    if "lento" in url:
        time.sleep(30)
    produzido = destino.parent / (destino.stem + ".webm")
    if ydl_factory is not None:
        # Como o real: o yt-dlp (aqui, o simulado da pasta da ferramenta) grava em outtmpl.
        with ydl_factory(opts) as ydl:
            ydl.download([url])
    elif FONTE:
        shutil.copyfile(FONTE, produzido)
    else:
        produzido.write_bytes(b"conteudo-de-teste")
    produzido.replace(destino)
    if "sem-retorno" in url:  # variação só de teste: exercita a busca do arquivo novo na pasta
        return None
    return ResultadoDownload(arquivo=destino, titulo=TITULO, id="abc", webpage_url=url)
'''


YT_DLP_FAKE = '''
"""yt-dlp SIMULADO (pasta da ferramenta de teste): “baixa” copiando um vídeo local; extract_info devolve dados fixos."""
import shutil

FONTE = __FONTE__
TITULO = __TITULO__


class YoutubeDL:
    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=True):
        if download:
            alvo = self.opts["outtmpl"].replace("%(ext)s", "webm")
            if FONTE:
                shutil.copyfile(FONTE, alvo)
            else:
                open(alvo, "wb").write(b"conteudo-de-teste")
        return {"id": "abc123", "title": TITULO, "uploader": "Canal de Teste", "upload_date": "20261009",
                "webpage_url": url, "formats": [{"url": "https://cdn.exemplo/segredo"}], "http_headers": {"Cookie": "x"}}

    def download(self, urls):
        for url in urls:
            self.extract_info(url, download=True)
        return 0
'''


def fake_vtower(root: Path, source: Path | None = None, title: str = "Vídeo de teste") -> Path:
    """vTower SIMULADO com o contrato real (ver ``VTOWER_REAL_CONTRACT``); ``source`` é o vídeo "baixado". Traz também
    um yt-dlp simulado na pasta (o ``ydl_factory`` do estúdio usa o yt-dlp da ferramenta)."""
    (root / "vtower").mkdir(parents=True, exist_ok=True)
    (root / "vtower" / "__init__.py").write_text("")
    (root / "yt_dlp").mkdir(parents=True, exist_ok=True)
    fonte, titulo = repr(str(source)) if source else "None", repr(title)
    code = VTOWER_REAL_CONTRACT.replace("__FONTE__", fonte).replace("__TITULO__", titulo)
    (root / "vtower" / "downloader.py").write_text(code, encoding="utf-8")
    (root / "yt_dlp" / "__init__.py").write_text(
        YT_DLP_FAKE.replace("__FONTE__", fonte).replace("__TITULO__", titulo), encoding="utf-8"
    )
    return root


TVIDEO_RECORD_ENV = "ALTERLIFE_TESTE_TVIDEO_REGISTRO"
# Uma linha por chamada ("vtower" / "tvideo"): prova de que retomar não baixa nem transcreve de novo.
CALLS_ENV = "ALTERLIFE_TESTE_CHAMADAS"

TVIDEO_REAL_CONTRACT = '''
"""TVideo SIMULADO com o CONTRATO REAL do TVideo instalado (revisão Windows de 7509e66, tvideo/core/transcriber.py):

    def transcribe_audio(audio_path: Union[str, Path], language: Optional[str] = None) -> Transcript:
        model_size = getattr(config, 'whisper_model', 'base')

Não recebe modelo nem word_timestamps; o modelo vem da configuração do próprio TVideo. Não roda Whisper.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Union

from tvideo import config


@dataclass
class Segment:
    text: str
    start: float
    end: float
    speaker: Optional[str] = None


@dataclass
class Transcript:
    segments: List[Segment] = field(default_factory=list)
    language: Optional[str] = None
    source: str = "whisper"
    full_text: str = ""


SEGMENTS = __SEGMENTS__


def transcribe_audio(audio_path: Union[str, Path], language: Optional[str] = None) -> Transcript:
    model_size = getattr(config, "whisper_model", "base")
    if not Path(audio_path).exists():
        raise FileNotFoundError(str(audio_path))
    contagem = os.environ.get("ALTERLIFE_TESTE_CHAMADAS")
    if contagem:
        with open(contagem, "a", encoding="utf-8") as handle:
            handle.write("tvideo\\n")
    alvo = os.environ.get("ALTERLIFE_TESTE_TVIDEO_REGISTRO")
    if alvo:
        Path(alvo).write_text(json.dumps({"tipo_audio": type(audio_path).__name__, "modelo": model_size,
                                          "idioma": language}), encoding="utf-8")
    return Transcript(segments=[Segment(**s) for s in SEGMENTS], language=language or "en")
'''


def fake_tvideo_real(root: Path, segments: list[dict], *, config_model: str = "base") -> Path:
    """TVideo SIMULADO com o contrato real; a pasta também traz arquivos .bin/.onnx que NÃO são modelos Whisper
    (como os do ChromaDB e de embeddings no computador do usuário) e o modelo do faster-whisper no formato do
    cache do Hugging Face."""
    (root / "tvideo" / "core").mkdir(parents=True, exist_ok=True)
    (root / "tvideo" / "__init__.py").write_text("")
    (root / "tvideo" / "core" / "__init__.py").write_text("")
    (root / "tvideo" / "config.py").write_text(f"whisper_model = {config_model!r}\n", encoding="utf-8")
    code = TVIDEO_REAL_CONTRACT.replace("__SEGMENTS__", repr(segments))
    (root / "tvideo" / "core" / "transcriber.py").write_text(code, encoding="utf-8")
    snapshot = root / "models" / f"models--Systran--faster-whisper-{config_model}" / "snapshots" / "abc"
    snapshot.mkdir(parents=True, exist_ok=True)
    (snapshot / "model.bin").write_bytes(b"x" * 4096)
    (snapshot / "config.json").write_text("{}")
    (root / "chroma").mkdir(exist_ok=True)
    (root / "chroma" / "data_level0.bin").write_bytes(b"chromadb")
    (root / "onnx_models" / "all-MiniLM-L6-v2").mkdir(parents=True, exist_ok=True)
    (root / "onnx_models" / "all-MiniLM-L6-v2" / "model.onnx").write_bytes(b"onnx")
    return root
