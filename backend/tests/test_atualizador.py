"""baixar-ou-atualizar.bat em repositórios temporários: nunca na cópia real nem nos dados reais.

A parte PowerShell é executada do mesmo jeito que o trecho de lote faz (o -Command é lido do próprio .bat).
No Windows usa o powershell.exe, o mesmo do .bat; nos outros sistemas, o pwsh. Sem PowerShell ou Git, os
testes que executam o atualizador são pulados (ALTERLIFE_POWERSHELL aponta um PowerShell específico).
O Git roda isolado: sem configuração do usuário nem do sistema, sem proxy e sem janela de login.
O .bat inteiro, pelo cmd.exe (trecho de lote + PowerShell, como num duplo clique), só roda no Windows: nos
outros sistemas esses testes ficam como não executados (pulados). A abertura do scripts\\iniciar.cmd não é testada.
"""

from __future__ import annotations

import http.server
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
BAT = RAIZ / "baixar-ou-atualizar.bat"
BRANCH = "main"
# Outra branch do mesmo repositório: a da entrega antiga, onde estão as cópias feitas antes da troca para a main.
OUTRA = "claude/brave-fermat-zuqffm"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _powershell() -> str | None:
    escolhido = os.environ.get("ALTERLIFE_POWERSHELL")
    if escolhido:
        return escolhido
    for nome in ("powershell", "pwsh") if os.name == "nt" else ("pwsh",):
        caminho = shutil.which(nome)
        if caminho:
            return caminho
    return None


POWERSHELL = _powershell()
precisa_powershell = pytest.mark.skipif(
    POWERSHELL is None or shutil.which("git") is None,
    reason="precisa de PowerShell (pwsh ou powershell.exe) e Git; ALTERLIFE_POWERSHELL aponta um PowerShell",
)


def _comando_do_bat() -> str:
    """O mesmo -Command que o trecho de lote passa ao powershell.exe."""
    linha = next(x for x in BAT.read_text(encoding="utf-8").splitlines() if x.startswith("powershell.exe "))
    return linha[linha.index('-Command "') + len('-Command "') : linha.rindex('" & exit /b')]


# ------------------------------------------------------------- formato do .bat


def test_bat_e_lote_e_powershell_num_arquivo_so():
    dados = BAT.read_bytes()
    assert not dados.startswith(b"\xef\xbb\xbf")  # BOM estragaria a primeira linha para o cmd
    assert b"\n" not in dados.replace(b"\r\n", b"")  # CRLF em todas as linhas, também no download avulso
    lote, powershell = dados.decode("utf-8").split("\r\n#>\r\n", 1)
    assert lote.startswith("<# :")  # para o cmd é um rótulo; para o PowerShell abre um comentário
    assert lote.isascii()  # o cmd lê o trecho de lote na página de código do console
    assert f'set "ALTERLIFE_BRANCH={BRANCH}"' in lote
    principais = [linha for linha in lote.splitlines() if linha.startswith("powershell.exe ")]
    # Tudo o que o cmd faz depois do PowerShell está na mesma linha: se a atualização trocar o próprio
    # .bat, o cmd não lê mais nada do arquivo.
    assert len(principais) == 1 and '" & exit /b' in principais[0]
    assert "$Repositorio = 'https://github.com/Coletex-AI/alterlife-studio.git'" in powershell
    assert "baixar-ou-atualizar.bat -text" in (RAIZ / ".gitattributes").read_text(encoding="utf-8")


def test_bat_devolve_ao_cmd_o_codigo_de_saida_do_powershell():
    # Achado no Windows: com "& exit /b" sem número, cmd.exe /c devolvia 0 mesmo quando o PowerShell saía
    # com 1 ou 2. O código precisa ir explícito no exit, lido depois que o PowerShell termina (expansão
    # atrasada); %ERRORLEVEL% na mesma linha seria expandido antes de o PowerShell rodar.
    linhas = BAT.read_bytes().decode("utf-8").split("\r\n#>\r\n", 1)[0].split("\r\n")
    principal = next(i for i, linha in enumerate(linhas) if linha.startswith("powershell.exe "))
    assert linhas[principal].endswith('" & exit /b !ERRORLEVEL!')
    assert not any("%ERRORLEVEL%" in linha.upper() for linha in linhas)
    atrasada = [
        i for i, linha in enumerate(linhas) if linha.strip().lower() == "setlocal enabledelayedexpansion"
    ]
    caminho = next(i for i, linha in enumerate(linhas) if linha.startswith('set "ALTERLIFE_BAT=%~f0"'))
    # O caminho do .bat é guardado antes de ligar a expansão atrasada (um "!" no caminho não se perde) e
    # o -Command não tem "!" (não muda com ela).
    assert len(atrasada) == 1 and caminho < atrasada[0] < principal
    assert "!" not in _comando_do_bat()
    # Uma variável de ambiente chamada ERRORLEVEL esconderia o código de verdade.
    limpa = [i for i, linha in enumerate(linhas) if linha.strip().upper() == 'SET "ERRORLEVEL="']
    assert len(limpa) == 1 and limpa[0] < principal


def test_bat_nao_tem_comandos_destrutivos_nem_sintaxe_so_do_powershell_7():
    powershell = BAT.read_text(encoding="utf-8").split("#>", 1)[1]
    codigo = "\n".join(linha for linha in powershell.splitlines() if not linha.lstrip().startswith("#"))
    for proibido in (
        "'reset'",
        "'clean'",
        "'stash'",
        "--hard",
        "'push'",
        "'rebase'",
        "--force",
        "Remove-Item",
    ):
        assert proibido not in codigo, proibido
    for so_ps7 in (" ?? ", "?.", " && ", " || ", "-Parallel"):  # o .bat usa o Windows PowerShell 5.1
        assert so_ps7 not in codigo, so_ps7


# ------------------------------------------------------------- repositório "GitHub" temporário


def _git(pasta: Path, *args: str, env: dict[str, str]) -> str:
    resultado = subprocess.run(
        ["git", "-C", str(pasta), *args], env=env, capture_output=True, text=True, encoding="utf-8"
    )
    assert resultado.returncode == 0, resultado.stderr
    return resultado.stdout.strip()


@pytest.fixture
def ambiente(tmp_path: Path) -> dict[str, str]:
    vazio = tmp_path / "gitconfig-vazio"
    vazio.write_text("", encoding="utf-8")
    proxies = {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"}
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("GIT_", "ALTERLIFE_")) and k.upper() not in proxies
    }
    env.update(
        {
            "GIT_CONFIG_GLOBAL": str(vazio),
            "GIT_CONFIG_NOSYSTEM": "1",  # sem o Git Credential Manager do sistema: nada de janela de login
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "Teste",
            "GIT_AUTHOR_EMAIL": "teste@exemplo.invalid",
            "GIT_COMMITTER_NAME": "Teste",
            "GIT_COMMITTER_EMAIL": "teste@exemplo.invalid",
            "NO_PROXY": "*",
            "no_proxy": "*",
        }
    )
    return env


@dataclass
class Remoto:
    url: str
    autor: Path
    env: dict[str, str]

    def publicar(self, mensagem: str, arquivos: dict[str, str | bytes], branch: str = BRANCH) -> str:
        for nome, conteudo in arquivos.items():
            caminho = self.autor / nome
            caminho.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(conteudo, bytes):
                caminho.write_bytes(conteudo)
            else:
                caminho.write_text(conteudo, encoding="utf-8")
        _git(self.autor, "add", "-f", "--", *arquivos, env=self.env)  # -f: também arquivos ignorados
        _git(self.autor, "commit", "-q", "-m", mensagem, env=self.env)
        _git(self.autor, "push", "-q", self.url, branch, env=self.env)
        return self.ponta(branch)

    def ponta(self, branch: str = BRANCH) -> str:
        return _git(Path(self.url), "rev-parse", f"refs/heads/{branch}", env=self.env)


@pytest.fixture
def remoto(tmp_path: Path, ambiente: dict[str, str]) -> Remoto:
    """Repositório com a mesma forma do projeto: o .bat na raiz, scripts/iniciar.cmd e a versão do estúdio."""
    autor = tmp_path / "autor"
    subprocess.run(["git", "init", "-q", "-b", OUTRA, str(autor)], env=ambiente, check=True)
    (autor / "scripts").mkdir()
    (autor / "scripts" / "iniciar.cmd").write_bytes(b"@echo off\r\n")
    (autor / "backend" / "src" / "alterlife").mkdir(parents=True)
    (autor / "backend" / "src" / "alterlife" / "__init__.py").write_text(
        '__version__ = "9.9.9"\n', encoding="utf-8"
    )
    (autor / ".gitignore").write_text("data/\nalterlife.toml\n", encoding="utf-8")
    (autor / "LEIA-ME.md").write_text("projeto\n", encoding="utf-8")
    shutil.copyfile(BAT, autor / "baixar-ou-atualizar.bat")
    _git(autor, "add", "-A", env=ambiente)
    _git(autor, "commit", "-q", "-m", "inicial", env=ambiente)
    _git(autor, "checkout", "-q", "-b", BRANCH, env=ambiente)
    (autor / "entrega.txt").write_text("entrega 1\n", encoding="utf-8")
    _git(autor, "add", "-A", env=ambiente)
    _git(autor, "commit", "-q", "-m", "entrega 1", env=ambiente)
    nuvem = tmp_path / "github" / "alterlife-studio.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(autor), str(nuvem)], env=ambiente, check=True)
    return Remoto(url=str(nuvem), autor=autor, env=ambiente)


def _clonar(remoto: Remoto, destino: Path, branch: str = BRANCH) -> Path:
    subprocess.run(
        ["git", "clone", "-q", "--branch", branch, remoto.url, str(destino)], env=remoto.env, check=True
    )
    return destino


def _porta_livre() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@dataclass
class Execucao:
    codigo: int
    saida: str


def rodar(
    bat: Path,
    ambiente: dict[str, str],
    url: str,
    respostas: Sequence[str] = (),
    *,
    branch: str = BRANCH,
    porta: int | None = None,
    extra: dict[str, str] | None = None,
) -> Execucao:
    env = dict(ambiente)
    env.update(
        {
            "ALTERLIFE_BAT": str(bat),
            "ALTERLIFE_BRANCH": branch,
            "ALTERLIFE_REPO_URL": url,
            "ALTERLIFE_SEM_PAUSA": "1",
            # Porta livre: um estúdio de verdade aberto neste computador não interfere no teste.
            "ALTERLIFE_PORT": str(porta or _porta_livre()),
        }
    )
    env.update(extra or {})
    processo = subprocess.run(
        [POWERSHELL or "pwsh", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", _comando_do_bat()],
        input="".join(f"{resposta}\n" for resposta in respostas).encode("utf-8"),
        env=env,
        capture_output=True,
        timeout=180,
    )
    return Execucao(processo.returncode, ANSI.sub("", _texto(processo.stdout + processo.stderr)))


def _texto(dados: bytes) -> str:
    """O .bat escreve em UTF-8. Se o Windows PowerShell 5.1 não aplicar isso à saída redirecionada, ela vem na
    página de código OEM do Windows (850 no português do Brasil)."""
    try:
        return dados.decode("utf-8")
    except UnicodeDecodeError:
        if os.name != "nt":
            return dados.decode("utf-8", "replace")
        import ctypes

        return dados.decode(f"cp{ctypes.windll.kernel32.GetOEMCP()}", "replace")


def _bat_com_branch(branch: str) -> bytes:
    """O .bat com outra branch na linha de configuração (o que se faz no Bloco de Notas)."""
    original = BAT.read_bytes()
    trocado = original.replace(
        f'set "ALTERLIFE_BRANCH={BRANCH}"'.encode(), f'set "ALTERLIFE_BRANCH={branch}"'.encode()
    )
    assert trocado != original
    return trocado


def _bat_avulso(pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    bat = pasta / "baixar-ou-atualizar.bat"
    shutil.copyfile(BAT, bat)
    return bat


class _Saude(http.server.BaseHTTPRequestHandler):
    """Imita o estúdio aberto: GET /api/health."""

    def do_GET(self) -> None:  # noqa: N802 (nome exigido pelo http.server)
        corpo = b'{"status":"ok","version":"9.9.9"}'
        self.send_response(200 if self.path == "/api/health" else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args: object) -> None:
        pass


class _ExigeLogin(http.server.BaseHTTPRequestHandler):
    """Imita um repositório privado sem credencial válida: 401 em tudo."""

    def do_GET(self) -> None:  # noqa: N802
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="GitHub"')
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args: object) -> None:
        pass


class _CaiNaTransferencia(http.server.BaseHTTPRequestHandler):
    """Confirma o acesso (lista as branches de um repositório de verdade) e cai ao transferir os dados: 502."""

    repositorio = ""
    env: dict[str, str] = {}

    def do_GET(self) -> None:  # noqa: N802
        if not self.path.endswith("/info/refs?service=git-upload-pack"):
            self.send_error(404)
            return
        refs = subprocess.run(
            ["git", "upload-pack", "--stateless-rpc", "--advertise-refs", self.repositorio],
            env=self.env,
            capture_output=True,
            check=True,
        ).stdout
        # Protocolo v0: para listar as branches o cliente não precisa de mais nada; para baixar, faz um POST.
        corpo = b"001e# service=git-upload-pack\n0000" + refs
        self.send_response(200)
        self.send_header("Content-Type", "application/x-git-upload-pack-advertisement")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_POST(self) -> None:  # noqa: N802
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.send_response(502)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args: object) -> None:
        pass


def _servidor(handler: type[http.server.BaseHTTPRequestHandler]) -> Iterator[int]:
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        yield servidor.server_address[1]
    finally:
        servidor.shutdown()
        servidor.server_close()


@pytest.fixture
def estudio_aberto() -> Iterator[int]:
    yield from _servidor(_Saude)


@pytest.fixture
def github_sem_acesso() -> Iterator[int]:
    yield from _servidor(_ExigeLogin)


@pytest.fixture
def github_que_cai(remoto: Remoto) -> Iterator[int]:
    atributos = {"repositorio": remoto.url, "env": remoto.env}
    yield from _servidor(type("_CaiNoRemoto", (_CaiNaTransferencia,), atributos))


# ------------------------------------------------------------- primeira vez


@precisa_powershell
def test_primeira_vez_baixa_na_pasta_sugerida_com_espacos_e_acentos(tmp_path, remoto, ambiente):
    pasta = tmp_path / "Área de Trabalho" / "AlterLife Studio"
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, ["", "n"])
    assert resultado.codigo == 0, resultado.saida
    copia = pasta / "alterlife-studio"
    assert _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == BRANCH
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == remoto.ponta()
    for trecho in (
        "Projeto baixado.",
        f"Branch:  {BRANCH}",
        "Versão:  commit",
        "entrega 1",
        "AlterLife Studio 9.9.9",
    ):
        assert trecho in resultado.saida
    assert "Concluído." in resultado.saida


@precisa_powershell
def test_primeira_vez_na_pasta_escolhida(tmp_path, remoto, ambiente):
    pasta = tmp_path / "Downloads"
    escolhida = tmp_path / "Meus Projetos" / "estudio novo"
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, [str(escolhida), "n"])
    assert resultado.codigo == 0, resultado.saida
    assert _git(escolhida, "rev-parse", "HEAD", env=ambiente) == remoto.ponta()
    assert not (pasta / "alterlife-studio").exists()


@precisa_powershell
def test_copia_ao_lado_do_bat_e_reconhecida_sem_baixar_outra(tmp_path, remoto, ambiente):
    pasta = tmp_path / "AlterLife Studio"
    copia = _clonar(remoto, pasta / "alterlife-studio")
    novo = remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 0, resultado.saida
    assert "vou atualizar essa cópia (não baixo outra)" in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == novo
    assert sorted(p.name for p in pasta.iterdir()) == ["alterlife-studio", "baixar-ou-atualizar.bat"]


@precisa_powershell
def test_pasta_de_destino_ocupada_e_recusada(tmp_path, remoto, ambiente):
    pasta = tmp_path / "AlterLife Studio"
    ocupada = pasta / "alterlife-studio"
    ocupada.mkdir(parents=True)
    (ocupada / "outro.txt").write_text("meu\n", encoding="utf-8")
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, [""])
    assert resultado.codigo == 1, resultado.saida
    assert "não está vazia" in resultado.saida
    assert (ocupada / "outro.txt").read_text(encoding="utf-8") == "meu\n"
    assert not (ocupada / ".git").exists()


@precisa_powershell
def test_destino_que_e_outro_repositorio_e_recusado(tmp_path, remoto, ambiente):
    pasta = tmp_path / "AlterLife Studio"
    outro = pasta / "alterlife-studio"
    subprocess.run(["git", "init", "-q", str(outro)], env=ambiente, check=True)
    _git(outro, "remote", "add", "origin", "https://github.com/outra-pessoa/outro-projeto.git", env=ambiente)
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, [""])
    assert resultado.codigo == 1, resultado.saida
    assert "repositório Git de outro projeto" in resultado.saida
    assert _git(outro, "remote", "get-url", "origin", env=ambiente).endswith("outro-projeto.git")


def _projeto_sem_git(pasta: Path) -> dict[Path, bytes]:
    """Os arquivos do estúdio sem o Git (como numa cópia baixada em ZIP), com dados do usuário."""
    arquivos = {
        pasta / "backend" / "src" / "alterlife" / "__init__.py": b'__version__ = "0.1.0"\n',
        pasta / "data" / "alterlife" / "studio.sqlite3": b"SQLite format 3\x00 projetos e aprovacoes",
        pasta / "alterlife.toml": b"[servidor]\nporta = 8750\n",
    }
    for caminho, conteudo in arquivos.items():
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(conteudo)
    return arquivos


@precisa_powershell
def test_bat_na_pasta_do_projeto_sem_git_para_sem_baixar_outra_dentro(tmp_path, remoto, ambiente):
    pasta = tmp_path / "AlterLife Studio do ZIP"
    arquivos = _projeto_sem_git(pasta)
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, ["", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert "tem os arquivos do AlterLife Studio, mas sem o Git" in resultado.saida
    assert "copie data\\alterlife e o alterlife.toml" in resultado.saida
    assert not (pasta / "alterlife-studio").exists() and not (pasta / ".git").exists()
    for caminho, conteudo in arquivos.items():
        assert caminho.read_bytes() == conteudo, caminho


@precisa_powershell
def test_destino_que_e_o_projeto_sem_git_e_recusado(tmp_path, remoto, ambiente):
    pasta = tmp_path / "AlterLife Studio"
    arquivos = _projeto_sem_git(pasta / "alterlife-studio")
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, ["", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert "já tem os arquivos do AlterLife Studio, mas sem o Git" in resultado.saida
    assert not (pasta / "alterlife-studio" / ".git").exists()
    for caminho, conteudo in arquivos.items():
        assert caminho.read_bytes() == conteudo, caminho


@precisa_powershell
@pytest.mark.parametrize("origem", ["https://github.com/outra-pessoa/alterlife-studio-copia.git", None])
def test_copia_com_outra_origem_para_sem_baixar_outra_dentro(tmp_path, remoto, ambiente, origem):
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    if origem:
        _git(copia, "remote", "set-url", "origin", origem, env=ambiente)
    else:
        _git(copia, "remote", "rename", "origin", "upstream", env=ambiente)
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert "mas ela não vem do repositório oficial" in resultado.saida
    assert (origem or "(nenhuma origem chamada origin)") in resultado.saida
    assert not (copia / "alterlife-studio").exists()
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_powershell
def test_branch_inexistente_para_sem_baixar(tmp_path, remoto, ambiente):
    pasta = tmp_path / "AlterLife Studio"
    resultado = rodar(_bat_avulso(pasta), ambiente, remoto.url, [""], branch="entrega/que-nao-existe")
    assert resultado.codigo == 1, resultado.saida
    assert "A branch 'entrega/que-nao-existe' não existe no repositório." in resultado.saida
    assert not (pasta / "alterlife-studio").exists()


# ------------------------------------------------------------- atualização


@precisa_powershell
def test_atualiza_so_por_avanco_e_preserva_dados_e_arquivos_fora_do_git(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "Área de Trabalho" / "AlterLife Studio" / "alterlife-studio")
    preservados = {
        "data/alterlife/studio.sqlite3": b"SQLite format 3\x00 projetos e aprovacoes",
        "alterlife.toml": b"[servidor]\nporta = 8750\n",
        "minhas notas.txt": b"anotacoes locais\n",
    }
    for nome, conteudo in preservados.items():
        (copia / nome).parent.mkdir(parents=True, exist_ok=True)
        (copia / nome).write_bytes(conteudo)
    remoto.publicar("entrega 2: correções", {"correcoes.txt": "a\n"})
    novo = remoto.publicar("entrega 3: atualizador", {"entrega.txt": "entrega 3\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 0, resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == novo
    assert "Cópia atualizada: 2 commit(s) novo(s)." in resultado.saida
    assert "entrega 2: correções" in resultado.saida and "entrega 3: atualizador" in resultado.saida
    for nome, conteudo in preservados.items():
        assert (copia / nome).read_bytes() == conteudo, nome


@precisa_powershell
def test_atualizacao_que_troca_o_proprio_bat_conclui(tmp_path, remoto, ambiente):
    # A parte PowerShell já está na memória quando o arquivo é trocado; o cmd não lê mais nada do .bat depois
    # dela (tudo na mesma linha, conferido em test_bat_e_lote_e_powershell_num_arquivo_so).
    copia = _clonar(remoto, tmp_path / "copia")
    bat_novo = BAT.read_bytes().replace(b"\r\n#>\r\n", b"\r\n#>\r\n# versao seguinte do atualizador\r\n", 1)
    assert bat_novo != BAT.read_bytes()
    novo = remoto.publicar("entrega 2: atualizador novo", {"baixar-ou-atualizar.bat": bat_novo})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 0, resultado.saida
    assert "Cópia atualizada: 1 commit(s) novo(s)." in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == novo
    assert (copia / "baixar-ou-atualizar.bat").read_bytes() == bat_novo


@precisa_powershell
def test_sem_novidades_conclui_sem_mudar_nada(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["n"])
    assert resultado.codigo == 0, resultado.saida
    assert "A cópia já estava atualizada: não há novidades no GitHub." in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_powershell
def test_arquivo_do_projeto_alterado_para_sem_mexer(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    (copia / "LEIA-ME.md").write_text("minha alteração\n", encoding="utf-8")
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert (
        "Há arquivos do projeto alterados nesta cópia" in resultado.saida and "LEIA-ME.md" in resultado.saida
    )
    assert (copia / "LEIA-ME.md").read_text(encoding="utf-8") == "minha alteração\n"
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_powershell
def test_commits_locais_divergentes_param_sem_mexer(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    (copia / "local.txt").write_text("local\n", encoding="utf-8")
    _git(copia, "add", "local.txt", env=ambiente)
    _git(copia, "commit", "-q", "-m", "commit local", env=ambiente)
    local = _git(copia, "rev-parse", "HEAD", env=ambiente)
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert "seguiram caminhos diferentes: há 1 commit(s) só nesta cópia e 1 só no GitHub" in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == local


@precisa_powershell
def test_commit_local_sem_novidades_so_avisa(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    (copia / "local.txt").write_text("local\n", encoding="utf-8")
    _git(copia, "add", "local.txt", env=ambiente)
    _git(copia, "commit", "-q", "-m", "commit local", env=ambiente)
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["n"])
    assert resultado.codigo == 0, resultado.saida
    assert "1 commit(s) local(is) que não estão no GitHub" in resultado.saida


@precisa_powershell
@pytest.mark.parametrize(
    "nome",
    [
        "notas.txt",  # fora do Git: o próprio Git recusaria
        "alterlife.toml",  # ignorado: o Git sobrescreveria sem avisar
    ],
)
def test_arquivo_fora_do_git_que_a_atualizacao_traria_e_preservado(tmp_path, remoto, ambiente, nome):
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    (copia / nome).write_text("meu conteúdo\n", encoding="utf-8")
    remoto.publicar(f"entrega 2: versiona {nome}", {nome: "conteúdo do repositório\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert "Para não sobrescrevê-los" in resultado.saida and nome in resultado.saida
    assert (copia / nome).read_text(encoding="utf-8") == "meu conteúdo\n"
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_powershell
def test_bat_baixado_dentro_da_copia_antiga_e_preservado_e_rodado_da_pasta_de_cima(
    tmp_path, remoto, ambiente
):
    # Cópia de uma versão anterior ao atualizador, com o .bat recém-baixado salvo dentro dela.
    _git(remoto.autor, "rm", "-q", "baixar-ou-atualizar.bat", env=ambiente)
    _git(remoto.autor, "commit", "-q", "-m", "versão sem o atualizador", env=ambiente)
    _git(remoto.autor, "push", "-q", remoto.url, BRANCH, env=ambiente)
    pasta = tmp_path / "AlterLife Studio"
    copia = _clonar(remoto, pasta / "alterlife-studio")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    novo = remoto.publicar("entrega: atualizador", {"baixar-ou-atualizar.bat": BAT.read_bytes()})
    baixado = copia / "baixar-ou-atualizar.bat"
    shutil.copyfile(BAT, baixado)
    dentro = rodar(baixado, ambiente, remoto.url, ["s", "n"])
    assert dentro.codigo == 1, dentro.saida
    assert "mova-o para a pasta de cima da cópia e rode-o" in dentro.saida
    assert baixado.read_bytes() == BAT.read_bytes()
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes
    # Movido para a pasta de cima, como a mensagem pede: reconhece a cópia ao lado e atualiza.
    fora = pasta / "baixar-ou-atualizar.bat"
    baixado.replace(fora)
    resultado = rodar(fora, ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 0, resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == novo
    assert (copia / "baixar-ou-atualizar.bat").read_bytes() == BAT.read_bytes()


@precisa_powershell
def test_copia_em_outra_branch_so_troca_com_confirmacao(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia", branch=OUTRA)
    recusada = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, [""])
    assert recusada.codigo == 1, recusada.saida
    assert f"A cópia está na branch '{OUTRA}'" in recusada.saida
    assert _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == OUTRA
    aceita = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert aceita.codigo == 0, aceita.saida
    assert _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == BRANCH
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == remoto.ponta()


@precisa_powershell
def test_troca_para_branch_local_mais_antiga_e_avanca(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    _git(copia, "checkout", "-q", "-b", OUTRA, f"origin/{OUTRA}", env=ambiente)
    novo = remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "s", "n"])
    assert resultado.codigo == 0, resultado.saida
    assert _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == BRANCH
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == novo
    assert "Cópia atualizada: 1 commit(s) novo(s)." in resultado.saida


@precisa_powershell
def test_branch_local_divergente_para_antes_de_trocar(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    (copia / "local.txt").write_text("local\n", encoding="utf-8")
    _git(copia, "add", "local.txt", env=ambiente)
    _git(copia, "commit", "-q", "-m", "commit local na branch da entrega", env=ambiente)
    _git(copia, "checkout", "-q", "-b", OUTRA, f"origin/{OUTRA}", env=ambiente)
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert "seguiram caminhos diferentes: há 1 commit(s) só nesta cópia e 1 só no GitHub" in resultado.saida
    assert _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == OUTRA  # não trocou


@precisa_powershell
def test_cancelar_depois_de_trocar_de_branch_diz_o_que_mudou(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    _git(copia, "checkout", "-q", "-b", OUTRA, f"origin/{OUTRA}", env=ambiente)
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert f"A cópia ficou na branch {BRANCH} (troca confirmada), sem as novidades" in resultado.saida
    assert _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == BRANCH
    assert not (copia / "novo.txt").exists()


@precisa_powershell
def test_bat_da_copia_editado_para_outra_branch_explica_o_caminho(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "AlterLife Studio" / "alterlife-studio")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    bat = copia / "baixar-ou-atualizar.bat"
    bat.write_bytes(_bat_com_branch("entrega/nova"))
    resultado = rodar(bat, ambiente, remoto.url, ["n"], branch="entrega/nova")
    assert resultado.codigo == 1, resultado.saida
    assert "O próprio baixar-ou-atualizar.bat desta cópia foi alterado" in resultado.saida
    assert "Copie este .bat para a pasta de cima" in resultado.saida and "AlterLife Studio" in resultado.saida
    assert bat.read_bytes() == _bat_com_branch("entrega/nova")  # a alteração continua lá
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_powershell
def test_atualizador_recebido_que_indica_outra_branch_avisa_e_a_troca_pede_confirmacao(
    tmp_path, remoto, ambiente
):
    copia = _clonar(remoto, tmp_path / "copia")
    seguinte = "entrega/seguinte"
    remoto.publicar(
        "entrega 2: próximas entregas na branch seguinte",
        {"baixar-ou-atualizar.bat": _bat_com_branch(seguinte)},
    )
    _git(remoto.autor, "checkout", "-q", "-b", seguinte, env=ambiente)
    ponta = remoto.publicar("entrega 3", {"novo.txt": "novo\n"}, branch=seguinte)
    bat = copia / "baixar-ou-atualizar.bat"
    primeira = rodar(bat, ambiente, remoto.url, ["s", "n"])
    assert primeira.codigo == 0, primeira.saida
    assert f"A versão recebida deste atualizador indica a branch '{seguinte}'" in primeira.saida
    assert (
        _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == BRANCH
    )  # nada de troca silenciosa
    # Na segunda vez o cmd lê a linha nova do .bat recebido.
    segunda = rodar(bat, ambiente, remoto.url, ["s", "n"], branch=seguinte)
    assert segunda.codigo == 0, segunda.saida
    assert f"Trocar a cópia para a branch '{seguinte}'?" in segunda.saida
    assert _git(copia, "rev-parse", "--abbrev-ref", "HEAD", env=ambiente) == seguinte
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == ponta


@precisa_powershell
def test_estudio_aberto_pede_para_fechar_antes(tmp_path, remoto, ambiente, estudio_aberto):
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["n"], porta=estudio_aberto)
    assert resultado.codigo == 1, resultado.saida
    assert (
        f"O AlterLife Studio está aberto (responde em http://127.0.0.1:{estudio_aberto})" in resultado.saida
    )
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_powershell
def test_python_da_copia_rodando_conta_como_estudio_aberto_em_qualquer_porta(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "Área de Trabalho" / "alterlife-studio")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    # Um ambiente virtual de verdade em backend/.venv, como o do scripts\start.ps1 (--copies: no Linux o
    # executável fica dentro da cópia, como no Windows).
    venv = copia / "backend" / ".venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", "--copies", str(venv)], check=True)
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    estudio = subprocess.Popen([str(python), "-c", "import time; time.sleep(120)"])
    try:
        resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["n"])
    finally:
        estudio.kill()
        estudio.wait()
    assert resultado.codigo == 1, resultado.saida
    assert "O AlterLife Studio está aberto (o Python desta cópia está em uso: python" in resultado.saida
    assert f"(PID {estudio.pid})" in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


# ------------------------------------------------------------- rede, acesso e Git


@precisa_powershell
def test_sem_rede_na_primeira_vez_nao_baixa_nada(tmp_path, ambiente):
    pasta = tmp_path / "AlterLife Studio"
    fora_do_ar = f"http://127.0.0.1:{_porta_livre()}/alterlife-studio.git"
    resultado = rodar(_bat_avulso(pasta), ambiente, fora_do_ar, [""])
    assert resultado.codigo == 2, resultado.saida
    assert "Não consegui falar com o GitHub" in resultado.saida
    assert not (pasta / "alterlife-studio").exists()


@precisa_powershell
def test_sem_rede_na_atualizacao_nao_altera_a_copia(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    fora_do_ar = f"http://127.0.0.1:{_porta_livre()}/alterlife-studio.git"
    _git(copia, "remote", "set-url", "origin", fora_do_ar, env=ambiente)
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, fora_do_ar, ["s", "n"])
    assert resultado.codigo == 2, resultado.saida
    assert "Não consegui falar com o GitHub" in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_powershell
def test_conexao_que_cai_depois_do_acesso_confirmado_nao_declara_sucesso(
    tmp_path, remoto, ambiente, github_que_cai
):
    url = f"http://127.0.0.1:{github_que_cai}/Coletex-AI/alterlife-studio.git"
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    _git(copia, "remote", "set-url", "origin", url, env=ambiente)
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, url, ["s", "n"])
    assert resultado.codigo == 2, resultado.saida
    assert f"Acesso ao repositório confirmado; a branch {BRANCH} existe." in resultado.saida
    assert "Não foi possível buscar as novidades" in resultado.saida
    assert "Concluído." not in resultado.saida and "Pronto" not in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes
    pasta = tmp_path / "Primeira Vez"
    primeira = rodar(_bat_avulso(pasta), ambiente, url, [""])
    assert primeira.codigo == 2, primeira.saida
    assert "Não foi possível baixar o projeto" in primeira.saida
    assert "Concluído." not in primeira.saida and "Projeto baixado." not in primeira.saida
    sobra = pasta / "alterlife-studio"  # o Git apaga o clone incompleto: dá para rodar o .bat de novo
    assert not sobra.exists() or not any(sobra.iterdir())


@precisa_powershell
def test_acesso_negado_explica_o_login_e_nao_mostra_credenciais(
    tmp_path, remoto, ambiente, github_sem_acesso
):
    copia = _clonar(remoto, tmp_path / "copia")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    privado = f"127.0.0.1:{github_sem_acesso}/Coletex-AI/alterlife-studio.git"
    _git(copia, "remote", "set-url", "origin", f"http://usuario:segredo123@{privado}", env=ambiente)
    resultado = rodar(copia / "baixar-ou-atualizar.bat", ambiente, f"http://{privado}", ["s", "n"])
    assert resultado.codigo == 2, resultado.saida
    assert "O GitHub recusou o acesso" in resultado.saida and "gh auth login" in resultado.saida
    assert "segredo123" not in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes
    primeira = rodar(_bat_avulso(tmp_path / "Outra Pasta"), ambiente, f"http://{privado}", [""])
    assert primeira.codigo == 2, primeira.saida
    assert "O GitHub recusou o acesso" in primeira.saida
    assert not (tmp_path / "Outra Pasta" / "alterlife-studio").exists()


@precisa_powershell
def test_sem_git_explica_como_instalar(tmp_path, ambiente):
    sem_git = tmp_path / "PATH sem git"
    sem_git.mkdir()
    pasta = tmp_path / "AlterLife Studio"
    resultado = rodar(
        _bat_avulso(pasta), ambiente, "http://127.0.0.1:9/x.git", [""], extra={"PATH": str(sem_git)}
    )
    assert resultado.codigo == 3, resultado.saida
    assert "O Git não está instalado" in resultado.saida and "winget install --id Git.Git" in resultado.saida
    assert not (pasta / "alterlife-studio").exists()


# ------------------------------------------------------------- o .bat inteiro pelo cmd.exe (só no Windows)

CMD = (os.environ.get("COMSPEC") or shutil.which("cmd.exe")) if os.name == "nt" else None
precisa_cmd = pytest.mark.skipif(
    CMD is None or shutil.which("powershell.exe") is None or shutil.which("git") is None,
    reason="não executado: precisa do cmd.exe do Windows (roda o .bat inteiro, inclusive o trecho de lote), "
    "do powershell.exe e do Git",
)


def rodar_pelo_cmd(bat: Path, ambiente: dict[str, str], url: str, respostas: Sequence[str] = ()) -> Execucao:
    """Como num duplo clique: cmd.exe /d /c <.bat>. A branch e o caminho do .bat vêm do próprio trecho de lote."""
    env = dict(ambiente)
    env.update({"ALTERLIFE_REPO_URL": url, "ALTERLIFE_SEM_PAUSA": "1", "ALTERLIFE_PORT": str(_porta_livre())})
    processo = subprocess.run(
        [CMD or "cmd.exe", "/d", "/c", str(bat)],
        input="".join(f"{resposta}\n" for resposta in respostas).encode("utf-8"),
        env=env,
        capture_output=True,
        timeout=180,
    )
    return Execucao(processo.returncode, ANSI.sub("", _texto(processo.stdout + processo.stderr)))


@precisa_cmd
def test_cmd_devolve_0_quando_a_atualizacao_troca_o_proprio_bat(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "Área de Trabalho" / "AlterLife Studio" / "alterlife-studio")
    atual = BAT.read_bytes()
    # A versão nova tem, exatamente onde o cmd continuaria a ler depois da linha do powershell.exe, uma linha
    # que sai com 99: se o cmd voltasse a ler o arquivo trocado, ela apareceria.
    fim = atual.index(b"\r\n", atual.index(b"\r\npowershell.exe ") + 2) + 2
    bat_novo = atual[:fim] + b"echo RELIDO-DEPOIS-DO-POWERSHELL & exit /b 99\r\n" + atual[fim:]
    novo = remoto.publicar("entrega 2: atualizador novo", {"baixar-ou-atualizar.bat": bat_novo})
    resultado = rodar_pelo_cmd(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 0, resultado.saida
    assert "Cópia atualizada: 1 commit(s) novo(s)." in resultado.saida and "Concluído." in resultado.saida
    assert "RELIDO-DEPOIS-DO-POWERSHELL" not in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == novo
    assert (copia / "baixar-ou-atualizar.bat").read_bytes() == bat_novo


@precisa_cmd
def test_cmd_devolve_1_quando_recusa_por_alteracao_local(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "Área de Trabalho" / "AlterLife Studio" / "alterlife-studio")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    (copia / "LEIA-ME.md").write_text("minha alteração\n", encoding="utf-8")
    remoto.publicar("entrega 2", {"novo.txt": "novo\n"})
    resultado = rodar_pelo_cmd(copia / "baixar-ou-atualizar.bat", ambiente, remoto.url, ["s", "n"])
    assert resultado.codigo == 1, resultado.saida
    assert "Há arquivos do projeto alterados nesta cópia" in resultado.saida
    assert "Não concluído (código 1)" in resultado.saida
    assert (copia / "LEIA-ME.md").read_text(encoding="utf-8") == "minha alteração\n"
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes


@precisa_cmd
def test_cmd_devolve_2_quando_o_git_nao_alcanca_o_repositorio(tmp_path, remoto, ambiente):
    copia = _clonar(remoto, tmp_path / "Área de Trabalho" / "AlterLife Studio" / "alterlife-studio")
    antes = _git(copia, "rev-parse", "HEAD", env=ambiente)
    fora_do_ar = f"http://127.0.0.1:{_porta_livre()}/alterlife-studio.git"
    _git(copia, "remote", "set-url", "origin", fora_do_ar, env=ambiente)
    resultado = rodar_pelo_cmd(copia / "baixar-ou-atualizar.bat", ambiente, fora_do_ar, ["s", "n"])
    assert resultado.codigo == 2, resultado.saida
    assert "Não consegui falar com o GitHub" in resultado.saida
    assert "Não concluído (código 2)" in resultado.saida
    assert _git(copia, "rev-parse", "HEAD", env=ambiente) == antes
