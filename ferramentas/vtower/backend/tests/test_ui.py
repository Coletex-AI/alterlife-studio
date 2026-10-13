"""Interface num navegador de verdade.

Roda com: pytest -m ui
Exige `pip install -e ".[dev,ui]"` e `playwright install chromium`.

Os seletores descrevem o layout Atlas: a biblioteca e uma grade de cartoes
(`.course-card`), as aulas moram no dialogo de detalhe (`.lesson-list`) e a
posse e uma barra de faixas (`.possession`), nao uma celula por aula.
"""

import json
import socket
import threading
import time
from urllib.parse import quote

import httpx
import pytest
import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.credentials import CredentialStore
from vtower.api.app import criar_app
from vtower.eventos import Broker, Evento
from vtower.fila import Fila
from vtower.models import Base, Item, Module, Project
from vtower.settings_store import salvar_settings
from vtower.states import Estado

pytestmark = pytest.mark.ui


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def app_no_ar(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)

    with Sessao() as s:
        p = Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart")
        m = Module(project=p, ordem=1, nome="Primeiros Passos")
        a1 = Item(module=m, ordem=1, titulo="Comece por aqui", source_url="https://x/1")
        a2 = Item(module=m, ordem=2, titulo="Exchanges", source_url="https://x/2")
        a2.estado = Estado.ARCHIVED
        s.add_all([a1, a2])
        salvar_settings(s, raiz_local=str(tmp_path))
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    porta = _porta_livre()
    servidor = uvicorn.Server(
        uvicorn.Config(
            criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore()),
            host="127.0.0.1",
            port=porta,
            log_level="error",
        )
    )
    threading.Thread(target=servidor.run, daemon=True).start()

    base = f"http://127.0.0.1:{porta}"
    limite = time.monotonic() + 15
    while time.monotonic() < limite:
        try:
            if httpx.get(f"{base}/api/health", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.05)
    else:
        pytest.fail("o servidor nao subiu a tempo")

    yield base, broker, Sessao
    servidor.should_exit = True
    fila.parar(timeout=5)


def _ir_para(page, tela: str) -> None:
    """Navega pela barra lateral.

    Os botoes nao tem `role="tab"`: sao `.nav-item` marcados por `data-tela`.
    """
    page.locator(f'.nav-item[data-tela="{tela}"]').click()


# --------------------------------------------------------------- biblioteca


def test_biblioteca_mostra_os_cursos_em_cartoes(page, app_no_ar):
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")

    cartao = page.locator(".course-card").first
    assert page.locator(".course-card").count() == 1
    assert cartao.locator("h3").inner_text() == "Criptocampos"
    # `inner_text` devolve o texto como e exibido, e o CSS poe em maiuscula.
    assert "CRIPTO" in cartao.locator(".card-category").inner_text().upper()
    assert "HOTMART" in cartao.locator(".cover-source").inner_text()
    # As duas aulas contam no cartao, mesmo sem a lista estar aberta.
    assert "2 aulas catalogadas" in cartao.locator("p").first.inner_text()


def test_abrir_o_cartao_lista_as_aulas(page, app_no_ar):
    """A hierarquia nao sumiu: ela mudou de lugar, para o dialogo."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")

    page.locator(".course-card").first.click()
    page.wait_for_selector("dialog[open] .lesson-list")

    lista = page.locator(".lesson-list").inner_text()
    assert "Primeiros Passos" in lista
    assert "Comece por aqui" in lista
    assert "Exchanges" in lista
    assert page.locator(".lesson-number").count() == 2


def test_barra_de_posse_reflete_o_estado(page, app_no_ar):
    """Uma aula arquivada e uma pendente: a barra mostra as duas faixas."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".possession")

    barra = page.locator(".course-card .possession").first
    assert barra.locator(".both").count() == 1, "a arquivada conta como preservada"
    assert barra.locator(".pending").count() == 1, "a pendente aparece como pendente"
    assert barra.locator(".local").count() == 0, "nada esta so no disco ainda"


def test_evento_sse_atualiza_a_posse_sem_recarregar(page, app_no_ar):
    """O ponto da fase inteira: a posse muda na tela enquanto voce olha."""
    base, broker, Sessao = app_no_ar
    page.goto(base)
    page.wait_for_selector(".possession")

    # Marcador na janela: se a pagina recarregar, ele some. E a prova de que
    # a tela se atualizou sozinha, e nao por um reload.
    page.evaluate("window.__marcador = 'vivo'")

    with Sessao() as s:
        item = s.query(Item).filter_by(titulo="Comece por aqui").one()
        item.estado = Estado.DOWNLOADED
        item_id = item.id
        s.commit()

    broker.publicar(Evento("item.estado", {"item_id": item_id, "estado": "downloaded"}))

    page.wait_for_selector(".course-card .possession .local", timeout=5000)
    assert page.locator(".course-card .possession .pending").count() == 0
    assert page.evaluate("window.__marcador") == "vivo", "a pagina recarregou"


def test_resumo_conta_a_posse(page, app_no_ar):
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".library-summary")

    texto = page.locator(".library-summary").inner_text()
    assert "1" in texto and "cursos na coleção" in texto
    assert "2" in texto and "aulas organizadas" in texto
    assert "preservadas" in texto


# --------------------------------------------------------------- navegacao


def test_trocar_de_tela(page, app_no_ar):
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")

    _ir_para(page, "fila")
    page.wait_for_selector("#btn-alternar-fila", state="attached")
    assert page.locator("#tela-biblioteca").is_hidden()

    _ir_para(page, "ajustes")
    page.wait_for_selector("#campo-concorrencia", state="attached")
    assert page.locator("#tela-fila").is_hidden()


def test_pausar_muda_o_indicador_do_cabecalho(page, app_no_ar):
    base, _, _ = app_no_ar
    page.goto(base)
    _ir_para(page, "fila")
    page.wait_for_selector("#btn-alternar-fila")

    page.locator("#btn-alternar-fila").click()
    page.wait_for_function(
        "() => document.getElementById('indicador-status')"
        "?.classList.contains('pausada') === true",
        timeout=5000,
    )
    assert "Pausada" in page.locator("#texto-status").inner_text()


def test_foco_de_teclado_alcanca_a_navegacao_e_e_visivel(page, app_no_ar):
    """So de teclado da para chegar as abas, e da para ver onde se esta."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")

    # O primeiro Tab cai na logo; a navegacao vem logo depois.
    for _ in range(8):
        page.keyboard.press("Tab")
        if "aba" in page.evaluate("document.activeElement.className"):
            break
    else:
        pytest.fail("a navegacao nao e alcancavel pelo teclado")

    contorno = page.evaluate(
        "getComputedStyle(document.activeElement).outlineWidth"
    )
    assert contorno not in ("", "0px"), "a aba focada nao mostra contorno"


def test_layout_estreito_esconde_o_secundario(page, app_no_ar):
    """Ate 800px some o enfeite da lateral, nao o conteudo nem a posse."""
    base, _, _ = app_no_ar
    page.set_viewport_size({"width": 780, "height": 700})
    page.goto(base)
    page.wait_for_selector(".course-card")

    assert page.locator(".sidebar .workspace").is_hidden()
    assert page.locator(".summary-transfer").is_hidden()
    assert page.locator(".course-card").first.is_visible()
    assert page.locator(".possession").first.is_visible()


# ------------------------------------------------------------ preferencias


def test_preferencias_recusam_concorrencia_absurda(page, app_no_ar):
    """O erro que aparece na tela e a mensagem do backend, nao uma inventada."""
    base, _, _ = app_no_ar
    page.goto(base)
    _ir_para(page, "ajustes")
    page.wait_for_selector("#campo-concorrencia", state="attached")

    page.fill("#campo-concorrencia", "999")
    page.get_by_role("button", name="Salvar", exact=True).click()

    aviso = page.locator('.aviso[data-tom="erro"][data-papel="resposta"]')
    aviso.wait_for(timeout=5000)
    assert "entre 1 e 32" in aviso.inner_text()


def test_preferencias_nao_adicionam_mais_curso(page, app_no_ar):
    """Adicionar curso vive na Biblioteca. Preferencias e so configuracao."""
    base, _, _ = app_no_ar
    page.goto(base)
    _ir_para(page, "ajustes")
    page.wait_for_selector("#campo-concorrencia", state="attached")

    assert page.locator("#campo-url").count() == 0
    assert page.get_by_role("button", name="Ver vídeos").count() == 0
    assert page.get_by_role("button", name="Adicionar tudo").count() == 0


def test_preferencias_mostram_o_token_da_extensao(page, app_no_ar):
    base, _, _ = app_no_ar
    page.goto(base)
    _ir_para(page, "ajustes")
    page.wait_for_selector("#campo-api_token", state="attached")

    campo = page.locator("#campo-api_token")
    assert len(campo.input_value()) > 20
    assert campo.get_attribute("readonly") is not None


# --------------------------------------------------------- selecao de videos


def _previa_falsa(page, quantidade=5):
    """Responde a previa sem rede, para o teste nao depender do YouTube."""
    itens = [
        {
            "ordem": n + 1,
            "titulo": f"Vídeo {n + 1}" if n % 2 else f"Aula longa {n + 1}",
            "url": f"https://youtu.be/v{n}",
            "duracao_s": 60 if n % 2 else 1800,
        }
        for n in range(quantidade)
    ]
    page.route(
        "**/api/preview",
        lambda rota: rota.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "plataforma": "youtube",
                    "projeto_nome": "Canal de Teste",
                    "origem_url": "https://youtube.com/@x",
                    "itens": itens,
                }
            ),
        ),
    )
    return itens


def _pedir_previa(page, base, quantidade):
    """Abre o modal da Biblioteca, intercepta a previa e clica em Ver videos."""
    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")

    itens = _previa_falsa(page, quantidade)
    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    return itens


def test_ver_videos_lista_a_previa(page, app_no_ar):
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 5)

    page.wait_for_selector(".selecao-lista .video")
    assert page.locator(".video").count() == 5
    assert "5 de 5" in page.locator(".selecao-contagem").inner_text()


def test_a_previa_toma_o_lugar_do_formulario(page, app_no_ar):
    """Achando videos, a lista substitui os campos — nao se empilha embaixo.

    O form tem `display: grid` inline, que vence o `[hidden]` do navegador:
    esconder de verdade exige mexer no style.
    """
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 5)
    page.wait_for_selector(".selecao-lista .video")

    assert page.locator("#form-adicionar-curso").is_hidden()


def test_tudo_vem_marcado_e_o_botao_conta(page, app_no_ar):
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 4)
    page.wait_for_selector(".video")

    assert page.locator(".video input:checked").count() == 4
    assert "Adicionar 4" in page.locator(".selecao-rodape .botao-largo").inner_text()


def test_desmarcar_muda_a_contagem(page, app_no_ar):
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 4)
    page.wait_for_selector(".video")

    page.locator(".video input").first.uncheck()
    assert "Adicionar 3" in page.locator(".selecao-rodape .botao-largo").inner_text()


def test_filtro_de_duracao_esconde_os_curtos(page, app_no_ar):
    """Metade dos videos tem 1 minuto, metade tem 30."""
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 6)
    page.wait_for_selector(".video")

    page.fill('.selecao-filtros input[type="number"]', "10")
    page.wait_for_function(
        "() => document.querySelectorAll('.video:not([hidden])').length === 3"
    )
    assert "3 de 3" in page.locator(".selecao-contagem").inner_text()


def test_filtro_de_texto(page, app_no_ar):
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 6)
    page.wait_for_selector(".video")

    page.fill('.selecao-filtros input[type="search"]', "longa")
    page.wait_for_function(
        "() => document.querySelectorAll('.video:not([hidden])').length === 3"
    )


def test_adicionar_manda_so_os_marcados(page, app_no_ar):
    """A prova do recurso: o que vai para o backend e a selecao, nao a lista."""
    base, _, _ = app_no_ar

    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")
    _previa_falsa(page, 5)

    enviados = []
    page.route(
        "**/api/resolve",
        lambda rota: (
            enviados.append(json.loads(rota.request.post_data)),
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {
                        "id": 9,
                        "nome": "Canal de Teste",
                        "categoria": "X",
                        "criados": 2,
                        "atualizados": 0,
                        "removidos": 0,
                    }
                ),
            ),
        )[-1],
    )

    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    page.get_by_role("button", name="Desmarcar todos").click()
    page.locator(".video input").nth(0).check()
    page.locator(".video input").nth(2).check()
    page.get_by_role("button", name="Adicionar 2").click()

    page.wait_for_function("() => true", timeout=2000)
    assert enviados, "o cliente nao chamou /api/resolve"
    itens = enviados[0]["itens"]
    assert len(itens) == 2
    assert [i["url"] for i in itens] == ["https://youtu.be/v0", "https://youtu.be/v2"]


def test_link_sem_videos_avisa(page, app_no_ar):
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 0)

    page.wait_for_selector(".vazio")
    assert "não tem vídeos" in page.locator(".vazio").inner_text()


def test_catalogar_tudo_nao_manda_lista_de_itens(page, app_no_ar):
    """O atalho antigo continua existindo, e continua mandando a origem crua."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")

    enviados = []
    page.route(
        "**/api/resolve",
        lambda rota: (
            enviados.append(json.loads(rota.request.post_data)),
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {"id": 9, "nome": "Canal", "categoria": "X",
                     "criados": 3, "atualizados": 0, "removidos": 0}
                ),
            ),
        )[-1],
    )

    page.fill('#form-adicionar-curso input[name="url"]', "https://youtu.be/abc")
    page.get_by_role("button", name="Catalogar tudo").click()

    page.wait_for_function("() => true", timeout=2000)
    assert enviados, "o cliente nao chamou /api/resolve"
    assert "itens" not in enviados[0], "o atalho nao deve mandar selecao"
    assert enviados[0]["url"] == "https://youtu.be/abc"


def test_parametro_adicionar_abre_o_modal_com_a_previa(page, app_no_ar):
    """E como a extensao entrega um link do YouTube ao dashboard."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")
    _previa_falsa(page, 4)

    alvo = "https://youtube.com/@x/videos"
    page.goto(f"{base}/?adicionar={quote(alvo, safe='')}")

    page.wait_for_selector(".selecao-lista .video")
    assert page.locator(".video").count() == 4
    # O parametro sai da barra de enderecos: um F5 nao repete a acao.
    assert "adicionar=" not in page.url


def test_previa_que_falha_mantem_o_modal_aberto(page, app_no_ar):
    """Quem errou o link precisa do formulario na tela para corrigir."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")

    page.route(
        "**/api/preview",
        lambda rota: rota.fulfill(
            status=502,
            content_type="application/json",
            body=json.dumps({"detail": "falhou ao ler a origem (network): sem rede"}),
        ),
    )

    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()

    page.wait_for_selector("#toast.show", timeout=5000)
    assert "sem rede" in page.locator("#toast").inner_text()
    # O formulario continua la, com o link digitado.
    assert page.locator("#form-adicionar-curso").is_visible()
    assert page.locator('#form-adicionar-curso input[name="url"]').input_value()


def test_selecao_tem_o_menu_de_qualidade(page, app_no_ar):
    base, _, _ = app_no_ar
    _pedir_previa(page, base, 3)
    page.wait_for_selector(".selecao-lista .video")

    menu = page.locator(".selecao-qualidade")
    assert menu.count() == 1
    assert menu.input_value() == "", "nasce em Padrao"
    opcoes = page.eval_on_selector_all(
        ".selecao-qualidade option", "els => els.map(e => e.value)"
    )
    assert opcoes == ["", "1080p", "720p", "480p", "audio"]


def test_qualidade_escolhida_vai_no_resolve(page, app_no_ar):
    base, _, _ = app_no_ar

    page.goto(base)
    page.wait_for_selector(".course-card")
    page.locator("#btn-abrir-adicionar").click()
    page.wait_for_selector("#form-adicionar-curso", state="attached")
    _previa_falsa(page, 3)

    enviados = []
    page.route(
        "**/api/resolve",
        lambda rota: (
            enviados.append(json.loads(rota.request.post_data)),
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {"id": 9, "nome": "Canal", "categoria": "X", "qualidade": "720p",
                     "criados": 3, "atualizados": 0, "removidos": 0}
                ),
            ),
        )[-1],
    )

    page.fill('#form-adicionar-curso input[name="url"]', "https://youtube.com/@x/videos")
    page.get_by_role("button", name="Ver vídeos").click()
    page.wait_for_selector(".video")

    page.select_option(".selecao-qualidade", "720p")
    page.get_by_role("button", name="Adicionar 3").click()

    page.wait_for_function("() => true", timeout=2000)
    assert enviados, "o cliente nao chamou /api/resolve"
    assert enviados[0]["qualidade"] == "720p"


def test_mudar_a_qualidade_do_curso_no_dialogo(page, app_no_ar):
    """E o caminho dos cursos que nascem pela extensao, sem passar pela selecao."""
    base, _, _ = app_no_ar
    page.goto(base)
    page.wait_for_selector(".course-card")

    enviados = []

    def rota_projeto(rota):
        if rota.request.method == "PATCH":
            enviados.append(json.loads(rota.request.post_data))
            rota.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {"id": 1, "nome": "Criptocampos", "categoria": "Cripto",
                     "qualidade": "480p"}
                ),
            )
        else:
            rota.continue_()

    page.route("**/api/projects/*", rota_projeto)

    page.locator(".course-card").first.click()
    page.wait_for_selector("#select-qualidade-projeto")
    assert page.locator("#select-qualidade-projeto").input_value() == ""

    page.select_option("#select-qualidade-projeto", "480p")
    page.wait_for_selector("#toast.show", timeout=5000)

    assert enviados, "o cliente nao chamou o PATCH"
    assert enviados[0] == {"qualidade": "480p"}
