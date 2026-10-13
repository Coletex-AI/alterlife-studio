from pathlib import Path

from vtower.config import FORMATO_PADRAO, Settings, encontrar_binario


def test_encontrar_binario_ausente_retorna_none(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: None)
    assert encontrar_binario("binario-que-nao-existe") is None


def test_encontrar_binario_presente_retorna_caminho(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda nome: f"/usr/bin/{nome}")
    assert encontrar_binario("ffmpeg") == "/usr/bin/ffmpeg"


def test_settings_usa_defaults_quando_env_vazio(tmp_path):
    s = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    assert s.raiz_local == tmp_path
    assert s.concorrencia == 2
    assert s.formato_preferido == FORMATO_PADRAO
    assert s.rclone_prefixo == "vtower"


def test_settings_le_env(tmp_path):
    s = Settings.from_env(
        {
            "VTOWER_RAIZ": str(tmp_path),
            "VTOWER_CONCORRENCIA": "4",
            "VTOWER_RCLONE_REMOTE": "gdrive",
        }
    )
    assert s.concorrencia == 4
    assert s.rclone_remote == "gdrive"


def test_db_path_fica_sob_a_raiz(tmp_path):
    s = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    assert s.db_path == tmp_path / ".vtower" / "vtower.db"


def test_settings_eh_imutavel(tmp_path):
    import dataclasses

    import pytest

    s = Settings.from_env({"VTOWER_RAIZ": str(tmp_path)})
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.concorrencia = 9  # type: ignore[misc]


def test_formato_de_qualidade_traduz_os_rotulos_conhecidos():
    from vtower.config import formato_de_qualidade

    assert "height<=720" in formato_de_qualidade("720p", "PADRAO")
    assert "height<=1080" in formato_de_qualidade("1080p", "PADRAO")
    assert "height<=480" in formato_de_qualidade("480p", "PADRAO")
    assert "bestaudio" in formato_de_qualidade("audio", "PADRAO")


def test_formato_de_qualidade_cai_no_padrao():
    """Vazio, ausente ou estranho: o download acontece, com o formato global."""
    from vtower.config import formato_de_qualidade

    assert formato_de_qualidade("", "PADRAO") == "PADRAO"
    assert formato_de_qualidade(None, "PADRAO") == "PADRAO"
    assert formato_de_qualidade("4k-ultra-hd", "PADRAO") == "PADRAO"


def test_qualidade_audio_nao_pede_video():
    from vtower.config import formato_de_qualidade

    assert "bestvideo" not in formato_de_qualidade("audio", "PADRAO")
