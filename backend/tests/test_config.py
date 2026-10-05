"""Configuração: arquivo TOML, variáveis de ambiente e padrões seguros."""

from __future__ import annotations

from pathlib import Path

import pytest

from alterlife import config
from alterlife.config import REPO_ROOT, load_settings


def test_padroes_sem_arquivo(tmp_path: Path):
    settings = load_settings(env={}, config_file=None)
    assert settings.host == "127.0.0.1" and settings.is_loopback
    assert settings.port == 8742
    assert settings.data_dir == REPO_ROOT / "data" / "alterlife"
    assert settings.import_roots == (REPO_ROOT / "pacote" / "piloto",)
    assert settings.max_import_file_bytes == 100 * 1024 * 1024
    assert "127.0.0.1" in settings.allowed_hosts and "http://127.0.0.1:8742" in settings.allowed_origins


def test_arquivo_toml_e_ambiente(tmp_path: Path):
    config = tmp_path / "alterlife.toml"
    config.write_text(
        "[servidor]\nporta = 8750\n[dados]\ndiretorio = 'dados-teste'\n"
        "[importacao]\nraizes = ['pacote/piloto', 'C:\\\\Pilotos']\ntamanho_maximo_mb = 5\n"
        "[ferramentas]\nffmpeg = '/opt/ffmpeg'\n[revisor]\nnome = 'Coletex'\n",
        encoding="utf-8",
    )
    settings = load_settings(env={}, config_file=config)
    assert settings.port == 8750
    assert settings.data_dir == REPO_ROOT / "dados-teste"
    assert len(settings.import_roots) == 2
    assert settings.max_import_file_bytes == 5 * 1024 * 1024
    assert settings.ffmpeg_path == "/opt/ffmpeg" and settings.reviewer_name == "Coletex"
    override = load_settings(
        env={
            "ALTERLIFE_PORT": "8800",
            "ALTERLIFE_DATA_DIR": str(tmp_path / "d"),
            "ALTERLIFE_REVIEWER": "Outro",
        },
        config_file=config,
    )
    assert override.port == 8800 and override.data_dir == tmp_path / "d" and override.reviewer_name == "Outro"


def test_host_fora_do_loopback_e_explicito():
    settings = load_settings(env={"ALTERLIFE_HOST": "0.0.0.0"}, config_file=None)  # noqa: S104
    assert not settings.is_loopback
    assert "0.0.0.0" in settings.allowed_hosts


# ------------------------------------------------------------- pasta das inspeções do Flow
# Ordem: ALTERLIFE_INSPECTION_DIR > pasta pesquisa/inspecao-flow ao lado do repositório, se já existir (a instalação
# de Coletex) > data_dir/inspecao-flow (instalação nova). A pasta "ao lado" é trocada por uma temporária nos testes.


def test_inspecoes_pela_variavel_de_ambiente(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ao_lado = tmp_path / "pesquisa" / "inspecao-flow"
    ao_lado.mkdir(parents=True)
    monkeypatch.setattr(config, "BESIDE_REPO_INSPECTION_DIR", ao_lado)
    escolhida = tmp_path / "minhas-inspecoes"
    settings = load_settings(env={"ALTERLIFE_INSPECTION_DIR": str(escolhida)}, config_file=None)
    assert settings.inspection_dir == escolhida


def test_inspecoes_na_pasta_ao_lado_quando_ela_ja_existe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ao_lado = tmp_path / "pesquisa" / "inspecao-flow"
    ao_lado.mkdir(parents=True)
    monkeypatch.setattr(config, "BESIDE_REPO_INSPECTION_DIR", ao_lado)
    settings = load_settings(env={"ALTERLIFE_DATA_DIR": str(tmp_path / "dados")}, config_file=None)
    assert settings.inspection_dir == ao_lado


def test_instalacao_nova_guarda_inspecoes_nos_dados(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ao_lado = tmp_path / "pesquisa" / "inspecao-flow"  # não existe
    monkeypatch.setattr(config, "BESIDE_REPO_INSPECTION_DIR", ao_lado)
    settings = load_settings(env={"ALTERLIFE_DATA_DIR": str(tmp_path / "dados")}, config_file=None)
    assert settings.inspection_dir == tmp_path / "dados" / "inspecao-flow"
    assert not ao_lado.exists()  # nada é criado ao lado do repositório
    # --data-dir (python -m alterlife / alterlife.mcp) troca a pasta de dados depois: as inspeções acompanham.
    outra = settings.with_overrides(data_dir=tmp_path / "outra")
    assert outra.inspection_dir == tmp_path / "outra" / "inspecao-flow"
