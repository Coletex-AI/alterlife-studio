"""Configuração local: valores padrão ← alterlife.toml ← variáveis de ambiente ← argumentos.

Nada aqui guarda segredo. Caminhos relativos são resolvidos a partir da raiz do repositório.
"""

from __future__ import annotations

import getpass
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PORT = 8742
DEFAULT_AGENT_PORT = 8799
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
# Pasta das inspeções do Flow de quem já usava o estúdio antes de ela ir para os dados (a instalação de Coletex).
# Só é usada se já existir: uma instalação nova grava em data_dir/inspecao-flow e nada cria ao lado do repositório.
BESIDE_REPO_INSPECTION_DIR = REPO_ROOT.parent / "pesquisa" / "inspecao-flow"
# Conjunto Fenaky de vídeos de referência (originais em alta, playback e receitas), baixado ao lado do repositório.
BESIDE_REPO_FENAKY_DIR = REPO_ROOT.parent / "producao" / "referencias-fenaky"
# Na entrega completa (13/10), o instalar-tudo.bat põe o mesmo conjunto dentro do clone (fora do Git).
IN_REPO_FENAKY_DIR = REPO_ROOT / "referencias" / "fenaky"


def default_fenaky_dir() -> Path:
    """Pasta do conjunto Fenaky sem configuração: a de quem já a tinha ao lado do repositório; senão a do clone."""
    if (BESIDE_REPO_FENAKY_DIR / "recipes.json").is_file():
        return BESIDE_REPO_FENAKY_DIR
    return IN_REPO_FENAKY_DIR


def default_tool_search_dirs(desktop: bool = True) -> tuple[Path, ...]:
    """Onde procurar as pastas do vTower e do TVideo quando não configuradas: a Área de Trabalho (instalações que já
    existiam; ``desktop=False`` desliga) e, por último e sempre, a cópia que vem no clone, em ``ferramentas/``
    (entrega completa, 13/10)."""
    home = Path.home()
    found = (
        (
            home / "Desktop",
            home / "OneDrive" / "Desktop",
            home / "OneDrive" / "Área de Trabalho",
            home / "Área de Trabalho",
        )
        if desktop
        else ()
    )
    return (*found, REPO_ROOT / "ferramentas")


def _default_reviewer() -> str:
    try:
        name = getpass.getuser().strip()
    except Exception:  # noqa: BLE001 - getuser falha sem variáveis de usuário em alguns sistemas
        name = ""
    return name or "revisor local"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    import_roots: tuple[Path, ...]
    frontend_dist: Path
    host: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    # Portas dos serviços (painel Serviços e ligar-tudo.ps1): a do estúdio é a configurada, mesmo quando esta
    # instância roda com --port (a do agente); a do agente vem de [servidor] porta_agente.
    studio_port: int = DEFAULT_PORT
    agent_port: int = DEFAULT_AGENT_PORT
    ffmpeg_path: str | None = None
    ffmpeg_timeout_s: int = 900
    max_import_file_bytes: int = 100 * 1024 * 1024
    reviewer_name: str = field(default_factory=_default_reviewer)
    # Quem decide nesta instância: "human" (padrão) ou "agent" (instância do agente, numa delegação).
    reviewer_kind: str = "human"
    extra_allowed_hosts: tuple[str, ...] = ()
    # Etapa 3: ferramentas locais do usuário (nunca alteradas pelo estúdio) e importação de vídeo.
    vtower_dir: Path | None = None
    vtower_python: Path | None = None
    tvideo_dir: Path | None = None
    tvideo_python: Path | None = None
    tvideo_model: str = "base"
    tvideo_model_precise: str | None = None
    tvideo_models_dir: Path | None = None
    # Caches de modelos do usuário (~/.cache/whisper, Hugging Face): None = os padrões; () = nenhum (testes, E2E).
    model_cache_dirs: tuple[Path, ...] | None = None
    download_timeout_s: int = 1800
    transcription_timeout_s: int = 3600
    tool_probe_timeout_s: int = 120
    max_video_upload_bytes: int = 4 * 1024 * 1024 * 1024
    tool_search_dirs: tuple[Path, ...] = field(default_factory=default_tool_search_dirs)
    dev_origins: tuple[str, ...] = ("http://127.0.0.1:5173", "http://localhost:5173")
    config_file: Path | None = None
    # Inspeções da tela do Flow (só leitura) mandadas pela extensão. None = dentro de data_dir (instalação nova e
    # testes); load_settings usa ALTERLIFE_INSPECTION_DIR ou, se já existir, a pasta ao lado do repositório.
    inspection_dir_override: Path | None = None
    laboratory_db_override: Path | None = None
    # Python com faster-whisper local; None reutiliza o ambiente do extrator do Laboratório.
    laboratory_python: Path | None = None
    workspace_root_override: Path | None = None
    # Pastas de onde um agente pode importar movimentos do Influencer pelo MCP (caminho local). Vazio = nenhuma.
    motion_roots: tuple[Path, ...] = ()
    # Biblioteca de vozes (V05): porta do serviço local de voz (só 127.0.0.1) e a pasta das vozes do ELTON-VOICE
    # (só lida: o estúdio copia os WAVs). None = ~/Downloads/ELTON-VOICE-WINDOWS/ELTON-VOICE/vozes.
    voice_engine_port: int = 8793
    elton_voices_dir: Path | None = None
    # Pasta do conjunto Fenaky (recipes.json + videos/originais ou videos/playback). None = nenhuma (testes).
    fenaky_dir: Path | None = None

    @property
    def voices_dir(self) -> Path:
        return self.data_dir / "vozes"

    @property
    def voice_engine_dir(self) -> Path:
        return self.data_dir / "motores" / "voz"

    @property
    def inspection_dir(self) -> Path:
        return self.inspection_dir_override or self.data_dir / "inspecao-flow"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "studio.sqlite3"

    @property
    def projects_dir(self) -> Path:
        return self.data_dir / "projects"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"
    @property
    def workspace_root(self) -> Path:
        if self.workspace_root_override is not None:
            return self.workspace_root_override
        env_ws = os.environ.get("ALTERLIFE_WORKSPACE_ROOT")
        if env_ws:
            p = Path(env_ws).resolve()
            if not p.is_dir():
                raise FileNotFoundError(
                    f"ALTERLIFE_WORKSPACE_ROOT aponta para diretório inexistente: {env_ws}"
                )
            return p
        # Procura ancestral que contém pesquisa/ e entrega-claude/ (funciona no checkout principal e em worktrees)
        current = REPO_ROOT.resolve()
        for parent in [current, *current.parents]:
            if (parent / "pesquisa").is_dir() and (parent / "entrega-claude").is_dir():
                return parent
        if current.parent.name == "worktrees":
            cand = current.parent.parent
            if (cand / "pesquisa").is_dir() or (cand / "entrega-claude").is_dir():
                return cand
        raise RuntimeError(
            "Raiz do workspace não configurada ou não localizada. Defina a variável de ambiente "
            "ALTERLIFE_WORKSPACE_ROOT ou configure 'workspace.raiz' no alterlife.toml."
        )
    @property
    def laboratory_db_path(self) -> Path:
        if self.laboratory_db_override is not None:
            return self.laboratory_db_override
        # Por padrão estrito, fica sempre dentro de data_dir do ambiente configurado.
        # NUNCA aponta automaticamente para bases de outras frentes ou da L13 compartilhada.
        return self.data_dir / "laboratorio.sqlite3"

    @property
    def is_loopback(self) -> bool:
        return self.host in LOOPBACK_HOSTS

    @property
    def allowed_hosts(self) -> list[str]:
        hosts = {"127.0.0.1", "localhost", "[::1]", *self.extra_allowed_hosts}
        if not self.is_loopback:
            hosts.add(self.host)
        return sorted(hosts)

    @property
    def allowed_origins(self) -> list[str]:
        port = self.port
        origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}", f"http://[::1]:{port}"}
        origins.update(self.dev_origins)
        if not self.is_loopback:
            origins.add(f"http://{self.host}:{port}")
        return sorted(origins)

    def with_overrides(self, **changes: Any) -> Settings:
        return replace(self, **{k: v for k, v in changes.items() if v is not None})


def _resolve(path_text: str, base: Path) -> Path:
    path = Path(os.path.expandvars(os.path.expanduser(path_text)))
    return path if path.is_absolute() else (base / path)


def _read_toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _inspection_dir_override(env: Mapping[str, str]) -> Path | None:
    """ALTERLIFE_INSPECTION_DIR; senão a pasta ao lado do repositório, se já existir; senão None (= data_dir)."""
    configured = env.get("ALTERLIFE_INSPECTION_DIR")
    if configured:
        return _resolve(configured, REPO_ROOT)
    if BESIDE_REPO_INSPECTION_DIR.is_dir():
        return BESIDE_REPO_INSPECTION_DIR
    return None


def load_settings(env: Mapping[str, str] | None = None, config_file: Path | None = None) -> Settings:
    """Monta a configuração. Ordem: padrão, alterlife.toml, ambiente (ALTERLIFE_*)."""
    env = os.environ if env is None else env
    if config_file is None:
        configured = env.get("ALTERLIFE_CONFIG")
        candidate = Path(configured) if configured else REPO_ROOT / "alterlife.toml"
        config_file = candidate if candidate.is_file() else None
    data = _read_toml(config_file) if config_file else {}

    server = data.get("servidor", {})
    storage = data.get("dados", {})
    imports = data.get("importacao", {})
    tools = data.get("ferramentas", {})
    reviewer = data.get("revisor", {})

    data_dir = _resolve(
        env.get("ALTERLIFE_DATA_DIR") or storage.get("diretorio") or "data/alterlife", REPO_ROOT
    )
    roots_env = env.get("ALTERLIFE_IMPORT_ROOTS")
    if roots_env:
        root_texts = [item for item in roots_env.split(os.pathsep) if item.strip()]
    else:
        root_texts = list(imports.get("raizes") or ["pacote/piloto"])
    import_roots = tuple(_resolve(text, REPO_ROOT) for text in root_texts)
    motion_env = env.get("ALTERLIFE_MOTION_ROOTS")
    motion_texts = (
        [item for item in motion_env.split(os.pathsep) if item.strip()]
        if motion_env
        else list(imports.get("movimentos_mcp") or [])
    )

    max_mb = float(imports.get("tamanho_maximo_mb", 100))
    if max_mb <= 0:
        raise ValueError("importacao.tamanho_maximo_mb deve ser positivo")

    ffmpeg = env.get("ALTERLIFE_FFMPEG") or tools.get("ffmpeg") or None

    def optional_path(key: str) -> Path | None:
        text = str(tools.get(key) or "").strip()
        return _resolve(text, REPO_ROOT) if text else None

    video_mb = float(imports.get("tamanho_maximo_video_mb", 4096))
    if video_mb <= 0:
        raise ValueError("importacao.tamanho_maximo_video_mb deve ser positivo")
    frontend_dist = _resolve(env.get("ALTERLIFE_FRONTEND_DIST") or "frontend/dist", REPO_ROOT)

    lab_db_env = env.get("ALTERLIFE_LABORATORY_DB")
    lab_db_override = _resolve(lab_db_env, REPO_ROOT) if lab_db_env else None
    ws_env = env.get("ALTERLIFE_WORKSPACE_ROOT")
    ws_toml = data.get("workspace", {}).get("raiz") or data.get("workspace_root")
    ws_text = ws_env or ws_toml
    ws_override = _resolve(str(ws_text), REPO_ROOT) if ws_text else None
    voices = data.get("vozes", {})
    elton_text = env.get("ALTERLIFE_ELTON_VOICES_DIR") or voices.get("pasta_elton")
    settings = Settings(
        data_dir=data_dir,
        import_roots=import_roots,
        frontend_dist=frontend_dist,
        host=env.get("ALTERLIFE_HOST") or server.get("host") or "127.0.0.1",
        port=int(env.get("ALTERLIFE_PORT") or server.get("porta") or DEFAULT_PORT),
        studio_port=int(env.get("ALTERLIFE_PORT") or server.get("porta") or DEFAULT_PORT),
        agent_port=int(env.get("ALTERLIFE_AGENT_PORT") or server.get("porta_agente") or DEFAULT_AGENT_PORT),
        ffmpeg_path=str(ffmpeg) if ffmpeg else None,
        ffmpeg_timeout_s=int(tools.get("tempo_limite_ffmpeg_s", 900)),
        max_import_file_bytes=int(max_mb * 1024 * 1024),
        vtower_dir=optional_path("vtower"),
        vtower_python=optional_path("vtower_python"),
        tvideo_dir=optional_path("tvideo"),
        tvideo_python=optional_path("tvideo_python"),
        tvideo_model=str(tools.get("tvideo_modelo") or "base").strip() or "base",
        tvideo_model_precise=str(tools.get("tvideo_modelo_preciso") or "").strip() or None,
        tvideo_models_dir=optional_path("tvideo_pasta_modelos"),
        model_cache_dirs=None if tools.get("procurar_modelos_nos_caches", True) else (),
        tool_search_dirs=default_tool_search_dirs(bool(tools.get("procurar_na_area_de_trabalho", True))),
        download_timeout_s=int(tools.get("tempo_limite_download_s", 1800)),
        transcription_timeout_s=int(tools.get("tempo_limite_transcricao_s", 3600)),
        max_video_upload_bytes=int(video_mb * 1024 * 1024),
        reviewer_name=(env.get("ALTERLIFE_REVIEWER") or reviewer.get("nome") or "").strip()
        or _default_reviewer(),
        reviewer_kind="agent"
        if (env.get("ALTERLIFE_REVIEWER_KIND") or reviewer.get("tipo") or "").strip().lower() in ("agent", "agente")
        else "human",
        config_file=config_file,
        inspection_dir_override=_inspection_dir_override(env),
        laboratory_db_override=lab_db_override,
        laboratory_python=optional_path("laboratorio_python"),
        workspace_root_override=ws_override,
        motion_roots=tuple(_resolve(text, REPO_ROOT) for text in motion_texts),
        voice_engine_port=int(env.get("ALTERLIFE_VOICE_ENGINE_PORT") or voices.get("porta_motor") or 8793),
        elton_voices_dir=_resolve(elton_text, REPO_ROOT) if elton_text else None,
        fenaky_dir=_resolve(env.get("ALTERLIFE_FENAKY_DIR") or imports.get("fenaky") or str(default_fenaky_dir()),
                            REPO_ROOT),  # fmt: skip
    )
    return settings
