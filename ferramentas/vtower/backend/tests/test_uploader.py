import json
import subprocess

import pytest

from vtower.states import FailureKind
from vtower.uploader import (
    FalhaUpload,
    classificar_erro_rclone,
    enviar,
    md5_do_arquivo,
    remotes_configurados,
    verificar,
)


@pytest.mark.parametrize(
    "stderr,esperado",
    [
        ("Failed to copy: googleapi: Error 401: Invalid Credentials", FailureKind.AUTH),
        ("oauth2: token expired and refresh token is not set", FailureKind.AUTH),
        ("Failed to copy: permission denied", FailureKind.AUTH),
        ("googleapi: Error 403: The user has exceeded their quota", FailureKind.DISK),
        ("Failed to copy: insufficient storage", FailureKind.DISK),
        ("write /tmp/x: no space left on device", FailureKind.DISK),
        ("dial tcp: lookup drive.google.com: no such host", FailureKind.NETWORK),
        ("Get https://...: net/http: TLS handshake timeout", FailureKind.NETWORK),
        ("Failed to copy: connection reset by peer", FailureKind.NETWORK),
        ("didn't find section in config file", FailureKind.UNKNOWN),
        ("", FailureKind.UNKNOWN),
    ],
)
def test_classificar_erro_rclone(stderr, esperado):
    assert classificar_erro_rclone(stderr) is esperado


def test_quota_tem_prioridade_sobre_o_403_que_a_acompanha():
    """O Google devolve 403 para quota estourada; retentar login nao resolveria."""
    erro = "googleapi: Error 403: The user has exceeded their storage quota"
    assert classificar_erro_rclone(erro) is FailureKind.DISK


def test_md5_do_arquivo(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"conteudo")
    assert md5_do_arquivo(f) == "b59853db2f3ef8f156a72e38c30ba7d2"


def test_md5_le_arquivo_grande_em_pedacos(tmp_path):
    import hashlib

    f = tmp_path / "grande.bin"
    dados = b"x" * (1024 * 1024 + 7)
    f.write_bytes(dados)
    assert md5_do_arquivo(f) == hashlib.md5(dados).hexdigest()


def _runner(respostas: dict[str, tuple[int, str, str]]):
    """Fabrica um runner falso. Chave = primeiro argumento do rclone."""
    chamadas: list[list[str]] = []

    def runner(args, *, timeout=3600):
        chamadas.append(args)
        code, out, err = respostas.get(args[0], (0, "", ""))
        return subprocess.CompletedProcess(args, code, out, err)

    runner.chamadas = chamadas  # type: ignore[attr-defined]
    return runner


def _lsjson(size: int, md5: str | None = None) -> str:
    entrada: dict = {"Name": "a.mp4", "Size": size, "IsDir": False}
    if md5 is not None:
        entrada["Hashes"] = {"md5": md5}
    return json.dumps([entrada])


def test_enviar_chama_copyto_e_verifica(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(8), "")})

    r = enviar(local, "gdrive:vtower/a.mp4", runner=runner)

    assert r.remote_path == "gdrive:vtower/a.mp4"
    assert r.bytes == 8
    assert runner.chamadas[0][0] == "copyto"
    assert runner.chamadas[0][1] == str(local)
    assert runner.chamadas[0][2] == "gdrive:vtower/a.mp4"


def test_enviar_confere_o_hash_quando_o_remoto_oferece(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    md5 = "b59853db2f3ef8f156a72e38c30ba7d2"
    runner = _runner({"lsjson": (0, _lsjson(8, md5), "")})

    r = enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert r.hash_md5 == md5


def test_enviar_falha_quando_o_hash_diverge(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(8, "0" * 32), "")})

    with pytest.raises(FalhaUpload) as exc:
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert "hash" in exc.value.mensagem.lower()


def test_enviar_falha_quando_o_tamanho_diverge(tmp_path):
    """Upload truncado e o caso que mais justifica a verificacao existir."""
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(3), "")})

    with pytest.raises(FalhaUpload) as exc:
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert "tamanho" in exc.value.mensagem.lower()


def test_enviar_falha_quando_o_remoto_nao_tem_nada(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, "[]", "")})

    with pytest.raises(FalhaUpload):
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)


def test_enviar_classifica_erro_do_copyto(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"copyto": (1, "", "googleapi: Error 401: Invalid Credentials")})

    with pytest.raises(FalhaUpload) as exc:
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert exc.value.kind is FailureKind.AUTH


def test_enviar_nao_verifica_se_o_copyto_falhou(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"copyto": (1, "", "erro qualquer")})

    with pytest.raises(FalhaUpload):
        enviar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert [c[0] for c in runner.chamadas] == ["copyto"]


def test_verificar_falha_quando_lsjson_da_erro(tmp_path):
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (1, "", "directory not found")})

    with pytest.raises(FalhaUpload):
        verificar(local, "gdrive:vtower/a.mp4", runner=runner)


def test_verificar_aceita_remoto_sem_hash(tmp_path):
    """S3 com SSE-C e alguns backends nao expoem hash; tamanho ainda vale."""
    local = tmp_path / "a.mp4"
    local.write_bytes(b"conteudo")
    runner = _runner({"lsjson": (0, _lsjson(8), "")})

    r = verificar(local, "gdrive:vtower/a.mp4", runner=runner)
    assert r.hash_md5 is None
    assert r.bytes == 8


def test_remotes_configurados():
    runner = _runner({"listremotes": (0, "gdrive:\nonedrive:\n", "")})
    assert remotes_configurados(runner=runner) == ["gdrive", "onedrive"]


def test_remotes_configurados_vazio():
    runner = _runner({"listremotes": (0, "\n", "")})
    assert remotes_configurados(runner=runner) == []


def test_remotes_configurados_com_erro_devolve_vazio():
    runner = _runner({"listremotes": (1, "", "config not found")})
    assert remotes_configurados(runner=runner) == []
