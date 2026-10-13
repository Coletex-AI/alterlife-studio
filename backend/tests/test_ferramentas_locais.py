"""Ferramentas locais (vTower, TVideo) por subprocesso, com adaptadores SIMULADOS.

As pastas "vtower" e "Tvideo" daqui são falsas, criadas em pasta temporária: imitam o que o piloto conta das
ferramentas reais (``vtower.downloader.baixar`` e ``transcribe_audio`` com saída ``segments``/``language``). Elas
rodam no Python do próprio teste, como se fosse o ambiente virtual da ferramenta. Nada aqui é a ferramenta real.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import sys
import textwrap
from dataclasses import replace
from pathlib import Path

import pytest

import ferramentas_simuladas as simuladas
from alterlife.config import REPO_ROOT, Settings, default_tool_search_dirs, load_settings
from alterlife.domain.errors import ToolFailed, ToolUnavailable
from alterlife.integrations import local_tools as tools


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")
    return path


def snapshot(folder: Path) -> dict[str, str]:
    return {
        str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


@pytest.fixture
def fake_vtower(tmp_path: Path) -> Path:
    # Contrato REAL do vTower instalado (destino: Path do arquivo final; cookies padrão sem cookiefile).
    return simuladas.fake_vtower(tmp_path / "Desktop" / "vtower")


@pytest.fixture
def record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Arquivo onde o vTower simulado registra o que recebeu (destino, cookiefile e opções do yt-dlp)."""
    path = tmp_path / "registro-vtower.json"
    monkeypatch.setenv(simuladas.VTOWER_RECORD_ENV, str(path))
    return path


@pytest.fixture
def home_with_default_cookies(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Pasta pessoal falsa com o arquivo padrão de cookies do vTower PRESENTE (como no computador do usuário)."""
    home = tmp_path / "casa"
    cookies = home / "vTower" / ".vtower" / "cookies.txt"
    cookies.parent.mkdir(parents=True)
    cookies.write_text(
        "# Netscape HTTP Cookie File\n.exemplo.com\tTRUE\t/\tTRUE\t0\tsessao\tSEGREDO-DE-TESTE\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))  # Path.home() no Windows
    return cookies


@pytest.fixture
def fake_tvideo(tmp_path: Path) -> Path:
    root = tmp_path / "Desktop" / "Tvideo"
    write(root / "app" / "__init__.py", "")
    write(
        root / "app" / "transcricao.py",
        '''
        """TVideo SIMULADO para testes: devolve falas fixas, no formato do piloto."""
        import os, time

        def transcribe_audio(audio_path, model="base", language=None, word_timestamps=False):
            if not os.path.exists(audio_path):
                raise FileNotFoundError(audio_path)
            open(audio_path + ".chamado", "w").close()  # prova de que a função foi chamada (fora da pasta)
            if model == "ausente":
                raise RuntimeError("LocalEntryNotFoundError: Cannot find the requested files in the local cache")
            if model == "lento":
                time.sleep(30)
            segs = [
                {"text": " Olá.", "start": 0.0, "end": 1.2, "speaker": None,
                 "words": [{"word": " Olá.", "start": 0.1, "end": 0.9, "probability": 0.9}] if word_timestamps else None},
                {"text": "Fora da duração", "start": 9.5, "end": 12.0, "speaker": None},
                {"text": "   ", "start": 2.0, "end": 2.5, "speaker": None},
                {"text": "Antes", "start": 1.5, "end": 1.9, "speaker": None},
                {"text": "Depois do fim", "start": 20.0, "end": 21.0, "speaker": None},
            ]
            return {"segments": segs, "language": language or "pt", "source": "whisper", "full_text": "..."}
        ''',
    )
    write(root / "models" / "base.pt", "x" * 2048)
    write(root / "README.md", "TVideo de teste\n")
    return root


@pytest.fixture
def tool_settings(settings: Settings, fake_vtower: Path, fake_tvideo: Path) -> Settings:
    return replace(
        settings,
        vtower_dir=fake_vtower,
        vtower_python=Path(sys.executable),
        tvideo_dir=fake_tvideo,
        tvideo_python=Path(sys.executable),
        tool_search_dirs=(),
    )


# ------------------------------------------------------------------ configuração


def test_configuracao_das_ferramentas(tmp_path: Path) -> None:
    config = write(
        tmp_path / "alterlife.toml",
        """
        [ferramentas]
        vtower = 'C:\\\\Users\\\\Coletex\\\\Desktop\\\\vtower'
        tvideo = 'D:\\\\Tvideo'
        tvideo_python = 'D:\\\\Tvideo\\\\venv\\\\Scripts\\\\python.exe'
        tvideo_modelo = 'base'
        tvideo_modelo_preciso = 'small'
        tempo_limite_download_s = 600
        tempo_limite_transcricao_s = 1800
        """,
    )
    settings = load_settings(env={}, config_file=config)
    assert str(settings.vtower_dir).endswith("vtower")
    assert settings.vtower_python is None
    assert str(settings.tvideo_python).endswith("python.exe")
    assert settings.tvideo_model == "base" and settings.tvideo_model_precise == "small"
    assert settings.download_timeout_s == 600 and settings.transcription_timeout_s == 1800
    defaults = load_settings(env={}, config_file=None)
    assert (
        defaults.vtower_dir is None
        and defaults.tvideo_model == "base"
        and defaults.tvideo_model_precise is None
    )


def test_testes_nunca_procuram_as_ferramentas_reais(settings: Settings, tmp_path: Path) -> None:
    # Revisão de 7509e66: a fixture procurava na Área de Trabalho e achava o vTower real do usuário.
    assert settings.tool_search_dirs == ()
    config = write(tmp_path / "sem-busca.toml", "[ferramentas]\nprocurar_na_area_de_trabalho = false\n")
    # Sem a Área de Trabalho, só a cópia que vem no clone (ferramentas/), nunca a instalação real do usuário.
    assert load_settings(env={}, config_file=config).tool_search_dirs == (REPO_ROOT / "ferramentas",)
    assert load_settings(env={}, config_file=None).tool_search_dirs  # o padrão continua procurando


def test_entrega_completa_traz_tvideo_e_vtower_em_ferramentas() -> None:
    dirs = default_tool_search_dirs()
    assert dirs[-1] == REPO_ROOT / "ferramentas"  # Área de Trabalho primeiro: instalações antigas continuam valendo
    for name, package in (("tvideo", "tvideo/core/transcriber.py"), ("vtower", "backend/vtower/downloader.py")):
        folder = REPO_ROOT / "ferramentas" / name
        assert name in tools.FOLDER_NAMES[name]
        assert (folder / "pyproject.toml").is_file() and (folder / package).is_file()
        locked = (folder / "requisitos-travados.txt").read_text(encoding="utf-8").splitlines()
        assert locked and all("==" in line and "file:" not in line for line in locked if line.strip())


def test_nao_configurado_diz_onde_configurar(settings: Settings) -> None:
    report = tools.probe_local_tools(replace(settings, tool_search_dirs=()))
    vtower = report.tool("vtower")
    assert vtower.state == "not_configured"
    assert "alterlife.toml" in (vtower.next_action or "")
    assert report.tool("tvideo").state == "not_configured"


def test_pasta_detectada_na_area_de_trabalho_e_dita_como_detectada(
    settings: Settings, fake_vtower: Path
) -> None:
    report = tools.probe_local_tools(replace(settings, tool_search_dirs=(fake_vtower.parent,)), run=False)
    vtower = report.tool("vtower")
    assert vtower.folder == str(fake_vtower) and vtower.origin == "detectado"


def test_pasta_inexistente_e_ambiente_virtual_ausente(settings: Settings, tmp_path: Path) -> None:
    missing = tools.probe_local_tools(
        replace(settings, vtower_dir=tmp_path / "nao-existe", tool_search_dirs=())
    )
    assert missing.tool("vtower").state == "unavailable"
    assert "não existe" in (missing.tool("vtower").problem or "")
    empty = tmp_path / "vtower-sem-venv"
    empty.mkdir()
    novenv = tools.probe_local_tools(replace(settings, vtower_dir=empty, tool_search_dirs=()))
    problem = novenv.tool("vtower").problem or ""
    assert novenv.tool("vtower").state == "unavailable"
    assert "ambiente virtual" in problem and ".venv" in problem


def test_ambiente_virtual_achado_dentro_da_pasta(tmp_path: Path) -> None:
    folder = tmp_path / "Tvideo"
    python = folder / ("venv/Scripts/python.exe" if sys.platform == "win32" else "venv/bin/python")
    python.parent.mkdir(parents=True)
    python.write_text("")
    assert tools.find_tool_python(folder) == python


# ------------------------------------------------------------------ diagnóstico


def test_diagnostico_mostra_funcao_assinatura_e_modelos(
    tool_settings: Settings, fake_vtower: Path, fake_tvideo: Path
) -> None:
    before = (snapshot(fake_vtower), snapshot(fake_tvideo))
    report = tools.probe_local_tools(tool_settings)
    vtower, tvideo = report.tool("vtower"), report.tool("tvideo")
    assert vtower.state == "available", vtower.problem
    assert vtower.module == "vtower.downloader" and vtower.function == "baixar"
    assert vtower.parameters == [
        "url",
        "destino",
        "formato",
        "cookiefile",
        "referer",
        "on_progress",
        "ydl_factory",
    ]
    assert (
        vtower.capabilities["destination"] == "arquivo"
        and vtower.capabilities["cookies_controllable"] is True
    )
    assert "Path" in vtower.capabilities["destination_type"]
    assert "yt-dlp" in vtower.versions
    assert tvideo.state == "available", tvideo.problem
    assert tvideo.module == "app.transcricao" and tvideo.function == "transcribe_audio"
    assert tvideo.parameters == ["audio_path", "model", "language", "word_timestamps"]
    assert any(m.name == "base" and m.size_bytes == 2048 for m in tvideo.models)
    assert tvideo.capabilities == {"model": True, "language": True, "word_timestamps": True}
    # Perfil básico com o modelo no computador; perfil preciso não configurado.
    assert [(p.profile, p.model, p.present, p.usable, p.source) for p in tvideo.profiles] == [
        ("basic", "base", True, True, "estúdio"),
        ("precise", None, False, False, "estúdio"),
    ]
    assert tvideo.python_version and tvideo.elapsed_ms is not None
    # Nenhum arquivo da ferramenta foi criado ou alterado (nem __pycache__).
    assert (snapshot(fake_vtower), snapshot(fake_tvideo)) == before


def test_perfil_preciso_configurado_sem_o_modelo_no_computador(tool_settings: Settings) -> None:
    report = tools.probe_local_tools(replace(tool_settings, tvideo_model_precise="small"))
    profiles = {p.profile: p for p in report.tool("tvideo").profiles}
    assert profiles["precise"].model == "small" and profiles["precise"].present is False
    assert profiles["basic"].present is True


def test_modulo_que_nao_importa_vira_indisponivel_com_o_erro(
    tool_settings: Settings, fake_tvideo: Path
) -> None:
    write(
        fake_tvideo / "app" / "transcricao.py",
        "import whisper_inexistente\ndef transcribe_audio(audio_path):\n    pass\n",
    )
    tvideo = tools.probe_local_tools(tool_settings).tool("tvideo")
    assert tvideo.state == "unavailable"
    assert "whisper_inexistente" in (tvideo.problem or "")


# ------------------------------------------------------------------ vTower (download)


def test_download_com_o_contrato_real_do_vtower(
    tool_settings: Settings, tmp_path: Path, record: Path
) -> None:
    # Regressão da revisão Windows de 7509e66: o vTower real exige ``destino: Path`` apontando para o ARQUIVO final
    # (texto de pasta falhava antes da rede com AttributeError: 'str' object has no attribute 'parent').
    result = tools.run_vtower_download(tool_settings, "https://www.exemplo.com/v/1", tmp_path / "baixados")
    assert result.path == tmp_path / "baixados" / tools.DOWNLOAD_FILE_NAME
    assert result.path.read_bytes() == b"conteudo-de-teste"
    got = json.loads(record.read_text(encoding="utf-8"))
    assert got["tipo_destino"].endswith("Path") and got["destino"] == str(result.path)
    assert got["opts"]["outtmpl"] == str(tmp_path / "baixados" / "video") + ".%(ext)s"
    assert result.metadata["titulo"] == "Vídeo de teste"
    assert result.tool["function"] == "baixar" and result.tool["module"] == "vtower.downloader"
    assert result.tool["argument_types"]["destino"].endswith("Path")
    assert not (tmp_path / "baixados" / "video.webm").exists()  # o produzido foi renomeado para o destino


def test_download_nunca_usa_os_cookies_padrao_do_vtower(
    tool_settings: Settings, tmp_path: Path, record: Path, home_with_default_cookies: Path
) -> None:
    default_before = home_with_default_cookies.read_bytes()
    result = tools.run_vtower_download(tool_settings, "https://www.exemplo.com/v/2", tmp_path / "b1")
    got = json.loads(record.read_text(encoding="utf-8"))
    used = got["opts"]["cookiefile"]
    # O estúdio passou um arquivo de cookies VAZIO, criado por ele: o fallback para o arquivo padrão não acontece.
    assert used != str(home_with_default_cookies)
    assert Path(used).name == "sem-cookies.txt" and got["tipo_cookiefile"].endswith("Path")
    assert got["cookies_no_arquivo"] == 0
    assert not Path(used).exists()  # apagado com a pasta temporária do estúdio
    assert home_with_default_cookies.read_bytes() == default_before  # o padrão não foi alterado
    assert "vazio" in result.tool["cookies"]


def test_o_vtower_simulado_reproduz_o_fallback_real_de_cookies(
    fake_vtower: Path,
    tmp_path: Path,
    record: Path,
    home_with_default_cookies: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Controle: sem cookiefile, o vTower (real e simulado) usa o arquivo padrão. É isso que o estúdio evita.
    monkeypatch.syspath_prepend(str(fake_vtower))
    module = importlib.import_module("vtower.downloader")
    try:
        module.baixar("https://www.exemplo.com/v/3", tmp_path / "direto" / "video.mp4")
        with pytest.raises(AttributeError):
            module.baixar("https://www.exemplo.com/v/3", str(tmp_path / "direto"))  # pasta em texto: falha
    finally:
        sys.modules.pop("vtower.downloader", None)
        sys.modules.pop("vtower", None)
    got = json.loads(record.read_text(encoding="utf-8"))
    assert got["opts"]["cookiefile"] == str(home_with_default_cookies)


def test_vtower_sem_parametro_de_cookies_nao_e_chamado(
    tool_settings: Settings, fake_vtower: Path, tmp_path: Path
) -> None:
    write(
        fake_vtower / "vtower" / "downloader.py",
        "from pathlib import Path\n\ndef baixar(url: str, destino: Path):\n    raise SystemExit('não deveria rodar')\n",
    )
    with pytest.raises(ToolUnavailable) as failure:
        tools.run_vtower_download(tool_settings, "https://www.exemplo.com/v", tmp_path / "b7")
    assert failure.value.code == "cookies_not_controllable"
    assert "cookies" in failure.value.message and "não foi chamad" in failure.value.message


def test_download_sem_retorno_acha_o_arquivo_novo(tool_settings: Settings, tmp_path: Path) -> None:
    result = tools.run_vtower_download(tool_settings, "https://www.exemplo.com/sem-retorno", tmp_path / "b2")
    assert result.path.name == tools.DOWNLOAD_FILE_NAME


def test_download_que_pede_login_e_explicado_sem_contornar(tool_settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(ToolFailed) as failure:
        tools.run_vtower_download(tool_settings, "https://www.exemplo.com/login", tmp_path / "b3")
    assert failure.value.code == "download_blocked"
    assert "login" in failure.value.message and "não contorna" in failure.value.message


def test_download_com_tempo_esgotado(tool_settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(ToolFailed) as failure:
        tools.run_vtower_download(
            replace(tool_settings, download_timeout_s=1), "https://x.com/lento", tmp_path / "b4"
        )
    assert failure.value.code == "tool_timeout"


def test_assinatura_nao_reconhecida_nao_e_chamada(
    tool_settings: Settings, fake_vtower: Path, tmp_path: Path
) -> None:
    write(
        fake_vtower / "vtower" / "downloader.py",
        "def baixar(alfa, beta, gama):\n    raise SystemExit('não deveria rodar')\n",
    )
    with pytest.raises(ToolUnavailable) as failure:
        tools.run_vtower_download(tool_settings, "https://www.exemplo.com/v", tmp_path / "b5")
    assert failure.value.code == "signature_not_recognized"
    assert "alfa, beta, gama" in failure.value.message


def test_vtower_nao_configurado_e_indisponivel(settings: Settings, tmp_path: Path) -> None:
    with pytest.raises(ToolUnavailable) as failure:
        tools.run_vtower_download(replace(settings, tool_search_dirs=()), "https://x.com/v", tmp_path / "b6")
    assert failure.value.code == "not_configured"


# ------------------------------------------------------------------ TVideo (transcrição)


def test_transcricao_simulada_e_conferida(tool_settings: Settings, tmp_path: Path, fake_tvideo: Path) -> None:
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    before = snapshot(fake_tvideo)
    result = tools.run_tvideo_transcribe(
        tool_settings, audio, duration_us=10_000_000, model="base", word_timestamps=True
    )
    assert result.language == "pt"
    assert [(s.start_us, s.end_us, s.text) for s in result.segments] == [
        (0, 1_200_000, "Olá."),
        (1_500_000, 1_900_000, "Antes"),
        (9_500_000, 10_000_000, "Fora da duração"),
    ]
    assert result.segments[0].words == [
        {"word": "Olá.", "start_us": 100_000, "end_us": 900_000, "probability": 0.9}
    ]
    assert result.words_available is True
    notes = " ".join(result.notes)
    assert "texto vazio" in notes and "depois do fim" in notes and "cortadas no fim do vídeo" in notes
    assert "fora de ordem" in notes
    assert result.method["tool"] == "TVideo" and result.method["model"] == "base"
    assert result.method["function"] == "app.transcricao.transcribe_audio"
    assert result.elapsed_s >= 0
    assert snapshot(fake_tvideo) == before


def test_modelo_ausente_nao_e_baixado_nem_chamado(tool_settings: Settings, tmp_path: Path) -> None:
    # O openai-whisper baixaria "small" sozinho: o estúdio confere antes e nem chama o TVideo.
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    with pytest.raises(ToolUnavailable) as failure:
        tools.run_tvideo_transcribe(tool_settings, audio, duration_us=10_000_000, model="small")
    assert failure.value.code == "model_missing"
    message = failure.value.message
    assert "não baixa" in message and "≈466 MB" in message and "Procurei em:" in message
    assert "tvideo_pasta_modelos" in message
    assert not (tmp_path / "audio.wav.chamado").exists()


def test_modelo_que_a_propria_ferramenta_nao_acha_e_explicado(
    tool_settings: Settings, tmp_path: Path
) -> None:
    assert tool_settings.tvideo_dir is not None
    write(tool_settings.tvideo_dir / "models" / "ausente.pt", "x")
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    with pytest.raises(ToolUnavailable) as failure:
        tools.run_tvideo_transcribe(tool_settings, audio, duration_us=10_000_000, model="ausente")
    assert failure.value.code == "model_missing"
    assert (tmp_path / "audio.wav.chamado").exists()


def test_modelo_em_pasta_extra_configurada(tool_settings: Settings, tmp_path: Path) -> None:
    write(tmp_path / "modelos" / "small.pt", "x")
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    result = tools.run_tvideo_transcribe(
        replace(tool_settings, tvideo_models_dir=tmp_path / "modelos"),
        audio,
        duration_us=10_000_000,
        model="small",
    )
    assert result.method["model"] == "small" and result.segments


def test_procura_de_modelos_do_openai_whisper_e_do_faster_whisper(tmp_path: Path) -> None:
    write(tmp_path / "whisper" / "large-v3-turbo.pt", "x")
    (tmp_path / "hub" / "models--Systran--faster-whisper-large-v3").mkdir(parents=True)
    write(tmp_path / "tool" / ".venv" / "Lib" / "medium.pt", "x")  # dentro do ambiente virtual: ignorado
    dirs = [str(tmp_path / "whisper"), str(tmp_path / "hub"), str(tmp_path / "tool")]
    assert tools.find_model("turbo", dirs) == str(tmp_path / "whisper" / "large-v3-turbo.pt")
    assert tools.find_model("large", dirs) == str(
        tmp_path / "hub" / "models--Systran--faster-whisper-large-v3"
    )
    assert tools.find_model("large-v3", dirs) is not None
    assert tools.find_model("Systran/faster-whisper-large-v3", dirs) is not None  # id do Hugging Face
    assert tools.find_model("Systran/faster-whisper-small", dirs) is None
    assert tools.find_model("medium", dirs) is None
    assert tools.find_model("base", dirs) is None
    assert tools.find_model(str(tmp_path / "whisper" / "large-v3-turbo.pt"), []) is not None


def test_transcricao_com_tempo_esgotado(tool_settings: Settings, tmp_path: Path) -> None:
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    assert tool_settings.tvideo_dir is not None
    write(tool_settings.tvideo_dir / "models" / "lento.pt", "x")
    with pytest.raises(ToolFailed) as failure:
        tools.run_tvideo_transcribe(
            replace(tool_settings, transcription_timeout_s=1), audio, duration_us=10_000_000, model="lento"
        )
    assert failure.value.code == "tool_timeout"


def test_resposta_do_runner_e_json_legivel(tool_settings: Settings, tmp_path: Path) -> None:
    """O pedido e a resposta trocados com a ferramenta ficam num arquivo JSON (nada passa pelo shell)."""
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    result = tools.run_tvideo_transcribe(tool_settings, audio, duration_us=10_000_000, model="base")
    assert json.loads(json.dumps(result.raw_summary))["segments"] == 5


def test_script_de_apoio_usa_so_sintaxe_do_python_38_e_biblioteca_padrao() -> None:
    """Ele roda no Python da ferramenta, que pode ser antigo, e não pode importar nada do estúdio."""
    import ast

    source = tools.RUNNER.read_text(encoding="utf-8")
    tree = ast.parse(source, feature_version=(3, 8))
    imported = {
        (node.module or "").split(".")[0] if isinstance(node, ast.ImportFrom) else alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    assert "alterlife" not in imported
    # torch e ctranslate2 só são importados se já estiverem instalados no ambiente da ferramenta (detecção de GPU);
    # yt_dlp, o da própria ferramenta, só no ``capture_info`` (vídeo de movimento por link).
    assert imported <= set(sys.stdlib_module_names) | {"__future__", "torch", "ctranslate2", "yt_dlp"}


# ------------------------------------------------------------------ TVideo com o contrato REAL (revisão de 7509e66)

REAL_SEGMENTS = [
    {"text": " Hey, everybody.", "start": 0.0, "end": 2.1},
    {"text": " Welcome back.", "start": 2.4, "end": 4.0},
    {"text": " Look at this.", "start": 5.0, "end": 7.5},
    {"text": " Wow.", "start": 9.0, "end": 11.8},
]


@pytest.fixture
def real_tvideo_settings(settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    root = simuladas.fake_tvideo_real(tmp_path / "Tvideo", REAL_SEGMENTS)
    monkeypatch.setenv(simuladas.TVIDEO_RECORD_ENV, str(tmp_path / "registro-tvideo.json"))
    return replace(settings, tvideo_dir=root, tvideo_python=Path(sys.executable), tool_search_dirs=())


def test_tvideo_real_capacidades_perfis_e_modelos(real_tvideo_settings: Settings) -> None:
    tvideo = tools.probe_local_tools(real_tvideo_settings).tool("tvideo")
    assert tvideo.state == "available", tvideo.problem
    assert tvideo.module == "tvideo.core.transcriber" and tvideo.parameters == ["audio_path", "language"]
    # A função não recebe modelo nem tempos por palavra: o estúdio diz isso em vez de prometer.
    assert tvideo.capabilities == {"model": False, "language": True, "word_timestamps": False}
    assert tvideo.config_model == "base" and tvideo.config_model_source == "tvideo.config.whisper_model"
    basic, precise = tvideo.profiles
    assert (basic.model, basic.source, basic.present, basic.usable) == ("base", "TVideo", True, True)
    assert precise.usable is False and "não recebe o modelo" in (precise.reason or "")
    # Só o modelo de transcrição aparece; .bin do ChromaDB e .onnx de embeddings ficam de fora.
    assert [(m.name, m.kind) for m in tvideo.models] == [("base", "Hugging Face")]
    assert tvideo.gpu is None  # nem CTranslate2 nem torch instalados aqui: nada é afirmado sobre GPU


def test_tvideo_real_transcreve_com_o_modelo_dele_e_sem_palavras(
    real_tvideo_settings: Settings, tmp_path: Path
) -> None:
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    result = tools.run_tvideo_transcribe(real_tvideo_settings, audio, duration_us=12_000_000, language=None)
    assert [s.text for s in result.segments] == ["Hey, everybody.", "Welcome back.", "Look at this.", "Wow."]
    assert result.language == "en" and result.words_available is False
    method = result.method
    assert method["model"] == "base" and method["model_source"] == "configuração do TVideo"
    assert method["model_requested"] is None and method["model_selectable"] is False
    assert (
        method["word_timestamps_requested"] is False
        and "word_timestamps" in method["word_timestamps_unavailable"]
    )
    assert method["used_parameters"] == ["audio_path"] and method["argument_types"]["audio_path"].endswith(
        "Path"
    )
    assert method["device"] is None and "não medido" in method["device_note"]
    got = json.loads((tmp_path / "registro-tvideo.json").read_text(encoding="utf-8"))
    assert got == {"tipo_audio": got["tipo_audio"], "modelo": "base", "idioma": None}


def test_tvideo_real_perfil_preciso_nao_e_chamado(real_tvideo_settings: Settings, tmp_path: Path) -> None:
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    with pytest.raises(ToolUnavailable) as failure:
        tools.run_tvideo_transcribe(real_tvideo_settings, audio, duration_us=12_000_000, profile="precise")
    assert failure.value.code == "model_not_selectable"
    assert "não recebe o modelo" in failure.value.message
    assert not (tmp_path / "registro-tvideo.json").exists()


def test_deteccao_de_dispositivo_nunca_afirma_o_dispositivo_usado() -> None:
    assert tools._device_text(None) is None and tools._device_text({}) is None
    text = tools._device_text({"ctranslate2": {"cuda_devices": 1}})
    assert text is not None and text.startswith("CTranslate2 vê 1 GPU(s) CUDA") and "não é medido" in text
    assert "torch não vê CUDA" in (tools._device_text({"torch": {"cuda": False, "device": None}}) or "")
    for phrase in ("roda na CPU", "roda na GPU"):
        assert phrase not in (tools._device_text({"ctranslate2": {"cuda_devices": 0}}) or "")


def test_testes_nao_veem_os_caches_de_modelos_do_usuario(
    tool_settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pasta pessoal falsa com modelos nos caches (como no computador do usuário): "small" do openai-whisper e
    # "medium" do faster-whisper no cache do Hugging Face.
    home = tmp_path / "casa"
    write(home / ".cache" / "whisper" / "small.pt", "x")
    (home / "hf" / "hub" / "models--Systran--faster-whisper-medium" / "snapshots" / "a").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("HF_HOME", str(home / "hf"))
    assert tool_settings.model_cache_dirs == ()  # a fixture dos testes desliga os caches do usuário
    isolated = tools.probe_local_tools(tool_settings).tool("tvideo")
    assert [m.name for m in isolated.models] == ["base"]  # só o que o próprio teste criou na pasta do TVideo
    audio = tmp_path / "audio.wav"
    audio.write_bytes(b"RIFF")
    with pytest.raises(ToolUnavailable) as failure:
        tools.run_tvideo_transcribe(tool_settings, audio, duration_us=10_000_000, model="small")
    assert failure.value.code == "model_missing"
    # Com os caches padrão (o estúdio de verdade), os mesmos modelos aparecem.
    default = tools.probe_local_tools(replace(tool_settings, model_cache_dirs=None)).tool("tvideo")
    assert {m.name for m in default.models} == {"base", "small", "medium"}
    config = write(tmp_path / "sem-caches.toml", "[ferramentas]\nprocurar_modelos_nos_caches = false\n")
    assert load_settings(env={}, config_file=config).model_cache_dirs == ()
    assert load_settings(env={}, config_file=None).model_cache_dirs is None
